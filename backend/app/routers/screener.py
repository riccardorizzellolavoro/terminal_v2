"""Multi-market TradingView screener endpoint."""

from fastapi import APIRouter, HTTPException, Query, Request

from app.models.common import ApiResponse
from app.models.screener import ScreenerData
from app.providers.tradingview_provider import MARKET_ENDPOINT_MAP


router = APIRouter(prefix="/api/screener", tags=["screener"])


@router.get("/{market}", response_model=ApiResponse[ScreenerData])
async def scan_market_endpoint(
    market: str,
    request: Request,
    sort_by: str | None = Query(default=None),
    order: str = Query(default="desc"),
    limit: int = Query(default=40, ge=1, le=100),
    refresh: bool = Query(default=False),
) -> ApiResponse[ScreenerData]:
    market_key = market.strip().lower()
    if market_key not in MARKET_ENDPOINT_MAP:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported screener market '{market}'. Valid: {', '.join(sorted(MARKET_ENDPOINT_MAP))}",
        )

    cache = request.app.state.cache
    registry = request.app.state.registry
    settings = request.app.state.settings
    scanner = registry.get_scanner_provider()
    if scanner is None:
        raise HTTPException(status_code=503, detail="No ScannerProvider registered")

    sort_key = sort_by or "default"
    order_key = "asc" if order.lower() == "asc" else "desc"

    async def _fetch() -> tuple[dict, str]:
        res = await scanner.scan_market(
            market_key,
            sort_by=sort_by,
            order=order_key,
            limit=limit,
        )
        return res.model_dump(), scanner.name

    payload, meta = await cache.get_or_fetch(
        cache_key=f"screener:{market_key}:{sort_key}:{order_key}:{limit}",
        category="screener",
        provider_name=scanner.name,
        fetcher=_fetch,
        ttl_seconds=settings.ttls.get("screener", 60),
        force_refresh=refresh,
    )
    return ApiResponse[ScreenerData](data=ScreenerData(**payload), meta=meta)
