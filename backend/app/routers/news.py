"""Deterministic, deduplicated financial news endpoints."""

from fastapi import APIRouter, Query, Request

from app.models.common import ApiResponse
from app.models.news import NewsFeedData, RawNewsItem
from app.services.news_engine import deduplicate_and_rank


router = APIRouter(prefix="/api/news", tags=["news"])


@router.get("", response_model=ApiResponse[NewsFeedData])
async def get_news_feed(
    request: Request,
    ticker: str | None = Query(default=None),
    limit: int = Query(default=40, ge=1, le=100),
    refresh: bool = Query(default=False),
) -> ApiResponse[NewsFeedData]:
    cache = request.app.state.cache
    registry = request.app.state.registry
    settings = request.app.state.settings
    provider = registry.get_news_provider()

    async def _fetch_raw() -> tuple[dict, str]:
        raw_items = await provider.get_raw_news()
        return {"items": [item.model_dump() for item in raw_items]}, provider.name

    raw_payload, meta = await cache.get_or_fetch(
        cache_key="news:raw_feed",
        category="news",
        provider_name=provider.name,
        fetcher=_fetch_raw,
        ttl_seconds=settings.ttls.get("news", 300),
        force_refresh=refresh,
    )

    raw_models = [RawNewsItem(**item) for item in raw_payload.get("items", [])]
    ranked = deduplicate_and_rank(raw_models, ticker=ticker, limit=limit)
    return ApiResponse[NewsFeedData](data=ranked, meta=meta)
