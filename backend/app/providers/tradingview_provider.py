"""Async rate-limited TradingView Scanner & Multi-Market Symbol Search adapter."""

from __future__ import annotations

import html
import math
import re
from typing import Any

import httpx

from app.cache.rate_limiter import AsyncRateLimiter
from app.models.screener import ScreenerData, ScreenerRow
from app.providers.base import ScannerProvider
from app.symbols.normalizer import SymbolInfo, normalize_tv_symbol


TAG_RE = re.compile(r"<[^>]+>")

SCANNER_COLUMNS = [
    "name",
    "description",
    "type",
    "exchange",
    "currency",
    "close",
    "change_abs",
    "change",
    "open",
    "high",
    "low",
    "volume",
    "RSI",
    "MACD.macd",
    "MACD.signal",
    "Recommend.All",
    "SMA20",
    "SMA50",
    "market_cap_basic",
    "price_earnings_ttm",
    "price_52_week_high",
    "price_52_week_low",
    "Volatility.D",
]

MARKET_ENDPOINT_MAP: dict[str, str] = {
    "stocks": "america",
    "america": "america",
    "us": "america",
    "italy": "italy",
    "germany": "germany",
    "uk": "uk",
    "japan": "japan",
    "france": "france",
    "global": "global",
    "crypto": "crypto",
    "forex": "forex",
    "fx": "forex",
    "futures": "futures",
    "bonds": "bonds",
    "cfd": "cfd",
}

MARKET_DEFAULT_SORT: dict[str, str] = {
    "america": "market_cap_basic",
    "italy": "market_cap_basic",
    "germany": "market_cap_basic",
    "uk": "market_cap_basic",
    "japan": "market_cap_basic",
    "france": "market_cap_basic",
    "global": "volume",
    "crypto": "volume",
    "forex": "change",
    "futures": "volume",
    "bonds": "change",
    "cfd": "change",
}

ALLOWED_SORT_COLUMNS = {
    "close",
    "change",
    "change_abs",
    "volume",
    "RSI",
    "Recommend.All",
    "market_cap_basic",
    "price_earnings_ttm",
}


def _strip_html(val: Any) -> str:
    return TAG_RE.sub("", html.unescape(str(val or ""))).strip()


def _finite(val: Any, decimals: int | None = 4) -> float | None:
    if val is None:
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(num):
        return None
    return round(num, decimals) if decimals is not None else num


def compute_rating_label(recommend_all: float | None) -> str:
    """Convert TradingView Recommend.All score [-1..+1] into human terminal label."""
    if recommend_all is None:
        return "NEUTRAL"
    if recommend_all >= 0.5:
        return "STRONG BUY"
    if recommend_all >= 0.1:
        return "BUY"
    if recommend_all <= -0.5:
        return "STRONG SELL"
    if recommend_all <= -0.1:
        return "SELL"
    return "NEUTRAL"


def _row_dict_from_tv(tv_symbol: str, values: list[Any]) -> dict[str, Any]:
    raw_map = dict(zip(SCANNER_COLUMNS, values))
    tv_type = raw_map.get("type")
    desc = str(raw_map.get("description") or raw_map.get("name") or tv_symbol)
    info = normalize_tv_symbol(tv_symbol, tv_type=tv_type, description=desc)

    rec = _finite(raw_map.get("Recommend.All"), decimals=3)
    return {
        "symbol_info": info,
        "tv_symbol": info.tv_symbol,
        "exchange": info.exchange,
        "ticker": info.ticker,
        "description": desc,
        "category": info.category,
        "currency": str(raw_map.get("currency") or "USD"),
        "price": _finite(raw_map.get("close"), decimals=5),
        "change_abs": _finite(raw_map.get("change_abs"), decimals=5),
        "change_pct": _finite(raw_map.get("change"), decimals=2),
        "open": _finite(raw_map.get("open"), decimals=5),
        "high": _finite(raw_map.get("high"), decimals=5),
        "low": _finite(raw_map.get("low"), decimals=5),
        "volume": _finite(raw_map.get("volume"), decimals=2),
        "rsi": _finite(raw_map.get("RSI"), decimals=2),
        "macd": _finite(raw_map.get("MACD.macd"), decimals=4),
        "macd_signal": _finite(raw_map.get("MACD.signal"), decimals=4),
        "recommend_all": rec,
        "rating_label": compute_rating_label(rec),
        "sma20": _finite(raw_map.get("SMA20"), decimals=4),
        "sma50": _finite(raw_map.get("SMA50"), decimals=4),
        "market_cap": _finite(raw_map.get("market_cap_basic"), decimals=0),
        "pe_trailing": _finite(raw_map.get("price_earnings_ttm"), decimals=2),
        "week52_high": _finite(raw_map.get("price_52_week_high"), decimals=4),
        "week52_low": _finite(raw_map.get("price_52_week_low"), decimals=4),
        "volatility_d": _finite(raw_map.get("Volatility.D"), decimals=2),
    }


class TradingViewScannerProvider(ScannerProvider):
    """Primary multi-market TradingView scanner & symbol search provider."""

    name = "tradingview"
    capabilities = {"scanner", "symbol_search"}

    def __init__(
        self,
        *,
        rate_limiter: AsyncRateLimiter | None = None,
        timeout: float = 10.0,
    ) -> None:
        self.rate_limiter = rate_limiter or AsyncRateLimiter(0.15)
        self.timeout = timeout
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Origin": "https://www.tradingview.com",
            "Referer": "https://www.tradingview.com/",
        }

    async def search_symbols(
        self,
        query: str,
        category: str | None = None,
        limit: int = 12,
    ) -> list[SymbolInfo]:
        q = query.strip()
        if not q:
            return []

        search_type = ""
        if category:
            cat_map = {
                "STOCK": "stock",
                "ETF": "fund",
                "CRYPTO": "crypto",
                "FOREX": "forex",
                "FUTURES": "futures",
                "INDEX": "index",
                "BOND": "bond",
                "CFD": "cfd",
                "ECONOMY": "economic",
            }
            search_type = cat_map.get(category.upper(), "")

        await self.rate_limiter.acquire("tv_search")
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(
                "https://symbol-search.tradingview.com/symbol_search/v3/",
                params={
                    "text": q,
                    "hl": "0",
                    "exchange": "",
                    "lang": "en",
                    "search_type": search_type,
                    "domain": "production",
                },
                headers=self.headers,
            )
            resp.raise_for_status()
            payload = resp.json()

        raw_symbols = payload.get("symbols") or []
        results: list[SymbolInfo] = []
        seen: set[str] = set()

        for entry in raw_symbols:
            if not isinstance(entry, dict):
                continue
            ex = _strip_html(entry.get("exchange")).upper()
            sym = _strip_html(entry.get("symbol")).upper()
            if not ex or not sym:
                continue
            tv_type = _strip_html(entry.get("type")).lower()
            desc = _strip_html(entry.get("description"))
            try:
                info = normalize_tv_symbol(f"{ex}:{sym}", tv_type=tv_type, description=desc)
            except ValueError:
                continue
            if category and info.category != category.upper():
                continue
            if info.tv_symbol in seen:
                continue
            seen.add(info.tv_symbol)
            results.append(info)
            if len(results) >= limit:
                break
        return results

    async def scan_market(
        self,
        market: str,
        sort_by: str | None = None,
        order: str = "desc",
        limit: int = 40,
    ) -> ScreenerData:
        key = market.strip().lower()
        tv_market = MARKET_ENDPOINT_MAP.get(key)
        if tv_market is None:
            raise ValueError(f"Unsupported screener market: {market}")

        effective_sort = (
            sort_by
            if sort_by in ALLOWED_SORT_COLUMNS
            else MARKET_DEFAULT_SORT.get(tv_market, "volume")
        )
        effective_order = "asc" if order.lower() == "asc" else "desc"

        filters = [{"left": "close", "operation": "nempty"}]
        if effective_sort != "change":
            filters.append({"left": effective_sort, "operation": "nempty"})

        body = {
            "filter": filters,
            "options": {"lang": "en"},
            "markets": [tv_market] if tv_market != "global" else [],
            "columns": SCANNER_COLUMNS,
            "sort": {"sortBy": effective_sort, "sortOrder": effective_order},
            "range": [0, max(1, min(limit, 100))],
        }
        if tv_market == "global":
            body.pop("markets", None)

        await self.rate_limiter.acquire("tv_scanner")
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                f"https://scanner.tradingview.com/{tv_market}/scan",
                json=body,
                headers=self.headers,
            )
            resp.raise_for_status()
            data = resp.json()

        rows: list[ScreenerRow] = []
        for item in data.get("data") or []:
            tv_sym = item.get("s")
            vals = item.get("d")
            if not tv_sym or not isinstance(vals, list):
                continue
            parsed = _row_dict_from_tv(tv_sym, vals)
            rows.append(
                ScreenerRow(
                    tv_symbol=parsed["tv_symbol"],
                    exchange=parsed["exchange"],
                    ticker=parsed["ticker"],
                    description=parsed["description"],
                    category=parsed["category"],
                    currency=parsed["currency"],
                    price=parsed["price"],
                    change_abs=parsed["change_abs"],
                    change_pct=parsed["change_pct"],
                    volume=parsed["volume"],
                    rsi=parsed["rsi"],
                    macd=parsed["macd"],
                    macd_signal=parsed["macd_signal"],
                    recommend_all=parsed["recommend_all"],
                    rating_label=parsed["rating_label"],
                    sma20=parsed["sma20"],
                    sma50=parsed["sma50"],
                    market_cap=parsed["market_cap"],
                    pe_trailing=parsed["pe_trailing"],
                )
            )

        return ScreenerData(
            market=key,
            total_count=int(data.get("totalCount") or len(rows)),
            sort_by=effective_sort,
            order=effective_order,
            rows=rows,
        )

    async def get_symbols_snapshot(self, tv_symbols: list[str]) -> dict[str, dict[str, Any]]:
        cleaned = [s.strip().upper() for s in tv_symbols if s.strip()]
        if not cleaned:
            return {}

        body = {
            "symbols": {"tickers": cleaned},
            "columns": SCANNER_COLUMNS,
        }

        await self.rate_limiter.acquire("tv_scanner")
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                "https://scanner.tradingview.com/global/scan",
                json=body,
                headers=self.headers,
            )
            resp.raise_for_status()
            data = resp.json()

        snapshots: dict[str, dict[str, Any]] = {}
        for item in data.get("data") or []:
            tv_sym = str(item.get("s") or "").upper()
            vals = item.get("d")
            if not tv_sym or not isinstance(vals, list):
                continue
            snapshots[tv_sym] = _row_dict_from_tv(tv_sym, vals)
        return snapshots
