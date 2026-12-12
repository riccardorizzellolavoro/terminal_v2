"""Unified multi-asset profile endpoint (quote + technicals + equity fundamentals)."""

from fastapi import APIRouter, HTTPException, Query, Request

from app.models.asset import AssetProfileData
from app.models.common import ApiResponse
from app.symbols.normalizer import clean_raw_symbol


router = APIRouter(prefix="/api/asset", tags=["asset"])


@router.get("/{tv_symbol:path}", response_model=ApiResponse[AssetProfileData])
async def get_asset_profile(
    tv_symbol: str,
    request: Request,
    refresh: bool = Query(default=False),
) -> ApiResponse[AssetProfileData]:
    try:
        cleaned = clean_raw_symbol(tv_symbol)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    cache = request.app.state.cache
    registry = request.app.state.registry
    db = request.app.state.db
    settings = request.app.state.settings

    info = await registry.resolve_symbol(cleaned, db)

    payload, meta = await cache.get_or_fetch(
        cache_key=f"asset:profile:{info.tv_symbol}",
        category="asset",
        provider_name="tradingview",
        fetcher=lambda: registry.fetch_asset_profile_with_fallback(info),
        ttl_seconds=settings.ttls.get("asset", 60),
        force_refresh=refresh,
    )
    return ApiResponse[AssetProfileData](data=AssetProfileData(**payload), meta=meta)
