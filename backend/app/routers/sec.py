"""SEC EDGAR filings and graceful non-US/non-equity overview endpoints."""

from fastapi import APIRouter, HTTPException, Query, Request

from app.cache.store import compute_content_hash
from app.db import utc_now_iso
from app.models.common import ApiResponse, CacheMeta
from app.models.sec import SecExcerptData, SecFilingsData
from app.symbols.normalizer import clean_raw_symbol


router = APIRouter(prefix="/api/sec", tags=["sec"])


@router.get("/{ticker}/excerpt", response_model=ApiResponse[SecExcerptData])
async def get_sec_excerpt(
    ticker: str,
    request: Request,
    accession_number: str = Query(..., min_length=5),
    document: str = Query(..., min_length=3),
    refresh: bool = Query(default=False),
) -> ApiResponse[SecExcerptData]:
    try:
        cleaned = clean_raw_symbol(ticker)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    cache = request.app.state.cache
    registry = request.app.state.registry
    db = request.app.state.db
    settings = request.app.state.settings
    provider = registry.get_sec_provider()

    info = await registry.resolve_symbol(cleaned, db)
    edgar_ticker = info.ticker

    async def _fetch() -> tuple[dict, str]:
        data = await provider.get_filing_excerpt(edgar_ticker, accession_number, document)
        return data.model_dump(), provider.name

    payload, meta = await cache.get_or_fetch(
        cache_key=f"sec:excerpt:{edgar_ticker}:{accession_number}:{document}",
        category="sec",
        provider_name=provider.name,
        fetcher=_fetch,
        ttl_seconds=settings.ttls.get("sec_excerpt", 86400),
        force_refresh=refresh,
    )
    return ApiResponse[SecExcerptData](data=SecExcerptData(**payload), meta=meta)


@router.get("/{ticker}", response_model=ApiResponse[SecFilingsData])
async def get_sec_filings(
    ticker: str,
    request: Request,
    forms: str = Query(default="10-K,10-Q,8-K"),
    limit: int = Query(default=20, ge=1, le=50),
    refresh: bool = Query(default=False),
) -> ApiResponse[SecFilingsData]:
    try:
        cleaned = clean_raw_symbol(ticker)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    cache = request.app.state.cache
    registry = request.app.state.registry
    db = request.app.state.db
    settings = request.app.state.settings

    info = await registry.resolve_symbol(cleaned, db)

    if not info.sec_eligible:
        overview: dict | None = None
        provider_used = "symbol_normalizer"
        try:
            profile_dict, provider_used = await registry.fetch_asset_profile_with_fallback(info)
            overview = {
                "description": info.description or profile_dict.get("symbol_info", {}).get("description"),
                "exchange": info.exchange,
                "category": info.category,
                "currency": profile_dict.get("currency"),
                "price": profile_dict.get("price"),
                "change_pct": profile_dict.get("change_pct"),
                "rsi": (profile_dict.get("technicals") or {}).get("rsi"),
                "rating_label": (profile_dict.get("technicals") or {}).get("rating_label"),
            }
        except Exception:
            overview = {
                "description": info.description,
                "exchange": info.exchange,
                "category": info.category,
            }

        data = SecFilingsData(
            symbol=info.ticker,
            tv_symbol=info.tv_symbol,
            category=info.category,
            sec_eligible=False,
            cik="",
            entity_name=info.description or info.tv_symbol,
            filings=[],
            asset_note=(
                f"SEC EDGAR filings apply only to US-reporting equities. "
                f"{info.tv_symbol} is classified as {info.category} on {info.exchange}."
            ),
            market_overview=overview,
        )
        dumped = data.model_dump()
        _, content_hash = compute_content_hash(dumped)
        now_iso = utc_now_iso()
        return ApiResponse[SecFilingsData](
            data=data,
            meta=CacheMeta(
                provider=provider_used,
                fetched_at=now_iso,
                expires_at=now_iso,
                cache_hit=False,
                stale=False,
                stale_reason=None,
                content_hash=content_hash,
            ),
        )

    form_tuple = tuple(sorted({f.strip().upper() for f in forms.split(",") if f.strip()}))
    provider = registry.get_sec_provider()
    edgar_ticker = info.ticker

    async def _fetch() -> tuple[dict, str]:
        data = await provider.get_filings(edgar_ticker, forms=form_tuple, limit=limit)
        dumped = data.model_dump()
        dumped["tv_symbol"] = info.tv_symbol
        dumped["category"] = info.category
        dumped["sec_eligible"] = True
        return dumped, provider.name

    payload, meta = await cache.get_or_fetch(
        cache_key=f"sec:filings:{edgar_ticker}:{','.join(form_tuple)}:{limit}",
        category="sec",
        provider_name=provider.name,
        fetcher=_fetch,
        ttl_seconds=settings.ttls.get("sec", 3600),
        force_refresh=refresh,
    )
    return ApiResponse[SecFilingsData](data=SecFilingsData(**payload), meta=meta)
