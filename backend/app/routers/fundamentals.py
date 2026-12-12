"""Company fundamentals and valuation endpoints."""

from fastapi import APIRouter, HTTPException, Query, Request

from app.models.common import ApiResponse
from app.models.fundamentals import FundamentalsData
from app.providers.registry import normalize_symbol


router = APIRouter(prefix="/api/fundamentals", tags=["fundamentals"])


@router.get("/{ticker}", response_model=ApiResponse[FundamentalsData])
async def get_fundamentals(
    ticker: str,
    request: Request,
    refresh: bool = Query(default=False),
) -> ApiResponse[FundamentalsData]:
    try:
        symbol = normalize_symbol(ticker)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    cache = request.app.state.cache
    registry = request.app.state.registry
    settings = request.app.state.settings
    provider = registry.get_fundamentals_provider()

    async def _fetch() -> tuple[dict, str]:
        data = await provider.get_fundamentals(symbol)
        return data.model_dump(), provider.name

    payload, meta = await cache.get_or_fetch(
        cache_key=f"fundamentals:{symbol}",
        category="fundamentals",
        provider_name=provider.name,
        fetcher=_fetch,
        ttl_seconds=settings.ttls.get("fundamentals", 43200),
        force_refresh=refresh,
    )
    return ApiResponse[FundamentalsData](data=FundamentalsData(**payload), meta=meta)
