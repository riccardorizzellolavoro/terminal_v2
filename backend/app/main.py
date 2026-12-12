"""OpenDesk Terminal FastAPI application factory and lifespan setup."""

from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.cache.rate_limiter import AsyncRateLimiter
from app.cache.store import CacheStore, UpstreamUnavailableError
from app.config import Settings
from app.db import Database
from app.providers.coingecko_provider import CoinGeckoProvider
from app.providers.fred_provider import FredMacroProvider
from app.providers.registry import ProviderRegistry
from app.providers.rss_news_provider import RssNewsProvider
from app.providers.sec_edgar_provider import SecEdgarProvider
from app.providers.tradingview_provider import TradingViewScannerProvider
from app.providers.yfinance_provider import YFinanceProvider
from app.routers import (
    ai,
    asset,
    fundamentals,
    macro,
    market,
    news,
    screener,
    sec,
    snapshots,
    symbols,
    watchlist,
)


def build_default_registry(settings: Settings) -> ProviderRegistry:
    """Register all zero-paid-API-key multi-market data adapters."""
    registry = ProviderRegistry()
    limiter = AsyncRateLimiter(settings.tv_min_interval_seconds)
    registry.register(
        TradingViewScannerProvider(
            rate_limiter=limiter,
            timeout=settings.http_timeout,
        )
    )
    registry.register(YFinanceProvider())
    registry.register(CoinGeckoProvider(timeout=settings.http_timeout))
    registry.register(
        SecEdgarProvider(
            user_agent=settings.sec_user_agent,
            timeout=settings.http_timeout,
        )
    )
    registry.register(FredMacroProvider(timeout=settings.http_timeout))
    registry.register(
        RssNewsProvider(
            feeds=settings.rss_feeds,
            user_agent=settings.sec_user_agent,
            timeout=settings.http_timeout,
        )
    )
    return registry


def create_app(
    *,
    settings: Settings | None = None,
    registry: ProviderRegistry | None = None,
    seed_watchlist: bool = True,
) -> FastAPI:
    """Application factory supporting deterministic testing and production runs."""
    cfg = settings or Settings()

    @asynccontextmanager
    async def lifespan(fastapi_app: FastAPI):
        db = Database(cfg.opendesk_db_path, seed_watchlist=seed_watchlist)
        fastapi_app.state.settings = cfg
        fastapi_app.state.db = db
        fastapi_app.state.cache = CacheStore(db)
        fastapi_app.state.registry = registry or build_default_registry(cfg)
        yield

    application = FastAPI(
        title="OpenDesk Terminal API",
        version="0.2.0",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.exception_handler(UpstreamUnavailableError)
    async def handle_upstream_unavailable(_request: Request, exc: UpstreamUnavailableError) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={
                "detail": "Upstream data provider failed and no cached snapshot is available.",
                "reason": str(exc),
            },
        )

    @application.get("/api/health")
    async def health(request: Request) -> dict:
        reg: ProviderRegistry = request.app.state.registry
        db: Database = request.app.state.db
        with db.connection() as conn:
            cache_count = conn.execute("SELECT COUNT(*) FROM cache_entries").fetchone()[0]
            watchlist_count = conn.execute("SELECT COUNT(*) FROM watchlist_items").fetchone()[0]
            mapping_count = conn.execute("SELECT COUNT(*) FROM symbol_mappings").fetchone()[0]
        return {
            "status": "ok",
            "sqlite": "connected",
            "cache_entries": cache_count,
            "watchlist_items": watchlist_count,
            "symbol_mappings": mapping_count,
            "providers": reg.list_by_capability(),
        }

    application.include_router(symbols.router)
    application.include_router(screener.router)
    application.include_router(asset.router)
    application.include_router(market.router)
    application.include_router(fundamentals.router)
    application.include_router(sec.router)
    application.include_router(macro.router)
    application.include_router(news.router)
    application.include_router(watchlist.router)
    application.include_router(snapshots.router)
    application.include_router(ai.router)

    return application


app = create_app()
