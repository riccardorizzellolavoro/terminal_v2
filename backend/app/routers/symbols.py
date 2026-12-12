"""Multi-market TradingView symbol search and EXCHANGE:SYMBOL resolution endpoints."""

from fastapi import APIRouter, HTTPException, Query, Request

from app.models.common import ApiResponse
from app.models.symbols import SymbolSearchData
from app.symbols.normalizer import SymbolInfo, clean_raw_symbol, normalize_tv_symbol, save_symbol_mapping


router = APIRouter(prefix="/api/symbols", tags=["symbols"])


@router.get("/search", response_model=ApiResponse[SymbolSearchData])
async def search_symbols(
    request: Request,
    q: str = Query(..., min_length=1, max_length=64),
    category: str | None = Query(default=None),
    limit: int = Query(default=12, ge=1, le=30),
    refresh: bool = Query(default=False),
) -> ApiResponse[SymbolSearchData]:
    cache = request.app.state.cache
    registry = request.app.state.registry
    db = request.app.state.db
    settings = request.app.state.settings
    scanner = registry.get_scanner_provider()

    q_norm = q.strip().upper()
    cat_norm = category.strip().upper() if category else "ALL"

    async def _fetch() -> tuple[dict, str]:
        results: list[SymbolInfo] = []
        if scanner is not None:
            results = await scanner.search_symbols(q.strip(), category=category, limit=limit)
            for item in results:
                save_symbol_mapping(db, item)
            return SymbolSearchData(query=q.strip(), results=results).model_dump(), scanner.name

        # Fallback if no scanner registered
        info = normalize_tv_symbol(q_norm)
        return SymbolSearchData(query=q.strip(), results=[info]).model_dump(), "local_normalizer"

    payload, meta = await cache.get_or_fetch(
        cache_key=f"symbols:search:{q_norm}:{cat_norm}:{limit}",
        category="search",
        provider_name="tradingview",
        fetcher=_fetch,
        ttl_seconds=settings.ttls.get("search", 600),
        force_refresh=refresh,
    )
    return ApiResponse[SymbolSearchData](data=SymbolSearchData(**payload), meta=meta)


@router.get("/resolve", response_model=SymbolInfo)
async def resolve_symbol_endpoint(
    request: Request,
    q: str = Query(..., min_length=1, max_length=64),
) -> SymbolInfo:
    try:
        cleaned = clean_raw_symbol(q)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    registry = request.app.state.registry
    db = request.app.state.db
    return await registry.resolve_symbol(cleaned, db)
