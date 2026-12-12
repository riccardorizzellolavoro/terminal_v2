"""Unit tests for CacheStore TTLs, singleflight coalescing, rate limiter, DB migration, and STALE fallback."""

import asyncio
from datetime import datetime, timedelta, timezone
import sqlite3
import time

import pytest

from app.cache.rate_limiter import AsyncRateLimiter
from app.cache.store import CacheStore, UpstreamUnavailableError
from app.db import Database


def test_cache_hit_and_ttl_refresh(temp_db):
    store = CacheStore(temp_db)
    calls = 0

    async def fetcher():
        nonlocal calls
        calls += 1
        return {"price": 100 + calls}, "test_provider"

    data1, meta1 = asyncio.run(
        store.get_or_fetch(
            cache_key="quote:AAPL",
            category="quote",
            provider_name="test_provider",
            fetcher=fetcher,
            ttl_seconds=300,
        )
    )
    assert calls == 1
    assert data1["price"] == 101
    assert meta1.cache_hit is False

    data2, meta2 = asyncio.run(
        store.get_or_fetch(
            cache_key="quote:AAPL",
            category="quote",
            provider_name="test_provider",
            fetcher=fetcher,
            ttl_seconds=300,
        )
    )
    assert calls == 1
    assert data2["price"] == 101
    assert meta2.cache_hit is True

    past = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat().replace("+00:00", "Z")
    with temp_db.connection() as conn:
        conn.execute("UPDATE cache_entries SET expires_at = ? WHERE cache_key = ?", (past, "quote:AAPL"))

    data3, meta3 = asyncio.run(
        store.get_or_fetch(
            cache_key="quote:AAPL",
            category="quote",
            provider_name="test_provider",
            fetcher=fetcher,
            ttl_seconds=300,
        )
    )
    assert calls == 2
    assert data3["price"] == 102
    assert meta3.cache_hit is False
    assert len(store.list_snapshots("quote:AAPL")) == 2


def test_singleflight_coalesces_concurrent_requests(temp_db):
    store = CacheStore(temp_db)
    calls = 0

    async def slow_fetcher():
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.05)
        return {"ok": True}, "tradingview"

    async def run_parallel():
        return await asyncio.gather(
            *(
                store.get_or_fetch(
                    cache_key="screener:crypto",
                    category="screener",
                    provider_name="tradingview",
                    fetcher=slow_fetcher,
                    ttl_seconds=60,
                )
                for _ in range(5)
            )
        )

    results = asyncio.run(run_parallel())
    assert calls == 1
    assert all(r[0]["ok"] is True for r in results)


def test_async_rate_limiter_enforces_interval():
    limiter = AsyncRateLimiter(min_interval=0.05)

    async def run_two():
        t0 = time.monotonic()
        await limiter.acquire("tv")
        await limiter.acquire("tv")
        return time.monotonic() - t0

    elapsed = asyncio.run(run_two())
    assert elapsed >= 0.04


def test_stale_fallback_when_upstream_fails(temp_db):
    store = CacheStore(temp_db)

    async def good_fetch():
        return {"value": 42}, "fred"

    _, meta1 = asyncio.run(
        store.get_or_fetch(
            cache_key="macro:summary",
            category="macro",
            provider_name="fred",
            fetcher=good_fetch,
            ttl_seconds=60,
        )
    )
    assert meta1.stale is False

    past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat().replace("+00:00", "Z")
    with temp_db.connection() as conn:
        conn.execute("UPDATE cache_entries SET expires_at = ? WHERE cache_key = ?", (past, "macro:summary"))

    async def failing_fetch():
        raise TimeoutError("HTTP 429 Too Many Requests")

    data_stale, meta_stale = asyncio.run(
        store.get_or_fetch(
            cache_key="macro:summary",
            category="macro",
            provider_name="fred",
            fetcher=failing_fetch,
            ttl_seconds=60,
        )
    )
    assert data_stale == {"value": 42}
    assert meta_stale.stale is True
    assert "429" in (meta_stale.stale_reason or "")


def test_raises_when_upstream_fails_with_no_prior_cache(temp_db):
    store = CacheStore(temp_db)

    async def failing_fetch():
        raise RuntimeError("Network down")

    with pytest.raises(UpstreamUnavailableError):
        asyncio.run(
            store.get_or_fetch(
                cache_key="quote:MISSING",
                category="quote",
                provider_name="yfinance",
                fetcher=failing_fetch,
                ttl_seconds=60,
            )
        )


def test_v1_to_v2_watchlist_migration(tmp_path):
    db_file = tmp_path / "legacy_v1.db"
    conn = sqlite3.connect(str(db_file))
    conn.execute(
        """
        CREATE TABLE watchlist_items (
            symbol TEXT PRIMARY KEY,
            asset_class TEXT NOT NULL DEFAULT 'equity',
            label TEXT,
            sort_order INTEGER NOT NULL DEFAULT 0,
            added_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        "INSERT INTO watchlist_items VALUES ('AAPL', 'equity', 'Apple', 0, '2026-01-01T00:00:00Z')"
    )
    conn.commit()
    conn.close()

    db = Database(db_file, seed_watchlist=True)
    with db.connection() as c:
        rows = c.execute("SELECT symbol, exchange, asset_class FROM watchlist_items").fetchall()
    symbols = {r["symbol"] for r in rows}
    assert "NASDAQ:AAPL" in symbols
    assert "CME_MINI:ES1!" in symbols
    assert "TVC:US10Y" in symbols
