"""Market chart and batch quote endpoints."""

from fastapi import APIRouter, HTTPException, Query, Request

from app.models.common import ApiResponse
from app.models.market import ChartData, QuotesBatchData, Timeframe
from app.providers.registry import normalize_symbol


router = APIRouter(prefix="/api/market", tags=["market"])


@router.get("/chart/{ticker}", response_model=ApiResponse[ChartData])
async def get_market_chart(
    ticker: str,
    request: Request,
    timeframe: Timeframe = Query(default="1Y"),
    refresh: bool = Query(default=False),
) -> ApiResponse[ChartData]:
    try:
        symbol = normalize_symbol(ticker)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    cache = request.app.state.cache
    registry = request.app.state.registry
    settings = request.app.state.settings
    ttl = settings.ttls.get(f"chart_{timeframe}", 300)

    payload, meta = await cache.get_or_fetch(
        cache_key=f"market:chart:{symbol}:{timeframe}",
        category="chart",
        provider_name="yfinance",
        fetcher=lambda: registry.fetch_chart_with_fallback(symbol, timeframe),
        ttl_seconds=ttl,
        force_refresh=refresh,
    )
    return ApiResponse[ChartData](data=ChartData(**payload), meta=meta)


@router.get("/quotes", response_model=ApiResponse[QuotesBatchData])
async def get_market_quotes(
    request: Request,
    symbols: str = Query(..., description="Comma-separated ticker list"),
    refresh: bool = Query(default=False),
) -> ApiResponse[QuotesBatchData]:
    raw_list = [s.strip() for s in symbols.split(",") if s.strip()]
    if not raw_list:
        raise HTTPException(status_code=400, detail="At least one symbol is required")

    try:
        norm_list = sorted({normalize_symbol(s) for s in raw_list})
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    cache = request.app.state.cache
    registry = request.app.state.registry
    settings = request.app.state.settings
    cache_key = f"market:quotes:{','.join(norm_list)}"

    payload, meta = await cache.get_or_fetch(
        cache_key=cache_key,
        category="quote",
        provider_name="yfinance",
        fetcher=lambda: registry.fetch_quotes_with_fallback(norm_list),
        ttl_seconds=settings.ttls.get("quote", 60),
        force_refresh=refresh,
    )
    return ApiResponse[QuotesBatchData](data=QuotesBatchData(**payload), meta=meta)
