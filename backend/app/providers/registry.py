"""Provider registry, multi-market symbol resolution, and fallback orchestration."""

from __future__ import annotations

import re
from typing import Any, Iterable

from app.db import Database
from app.models.asset import AssetProfileData, TechnicalSnapshot
from app.models.fundamentals import FundamentalsData
from app.providers.base import (
    DataProvider,
    FundamentalsProvider,
    MacroProvider,
    MarketDataProvider,
    NewsProvider,
    ScannerProvider,
    SecFilingsProvider,
)
from app.symbols.normalizer import (
    BARE_SYMBOL_SHORTCUTS,
    SymbolInfo,
    clean_raw_symbol,
    lookup_symbol_mapping,
    normalize_tv_symbol,
    save_symbol_mapping,
)

CRYPTO_BASE_TO_PAIR = {
    "BTC": "BTC-USD",
    "ETH": "ETH-USD",
    "SOL": "SOL-USD",
    "XRP": "XRP-USD",
    "DOGE": "DOGE-USD",
    "ADA": "ADA-USD",
    "AVAX": "AVAX-USD",
    "LINK": "LINK-USD",
    "BNB": "BNB-USD",
}


def normalize_symbol(raw_symbol: str) -> str:
    """Normalize a user-supplied ticker cleanly (preserving EXCHANGE:SYMBOL or bare ticker)."""
    cleaned = re.sub(r"[^A-Za-z0-9.\-!^=/:]", "", raw_symbol.strip().upper())
    if not cleaned:
        raise ValueError("Ticker symbol cannot be empty")
    return cleaned


def is_crypto_symbol(symbol: str) -> bool:
    """Return True if the normalized symbol represents a supported crypto asset."""
    sym = normalize_symbol(symbol)
    if ":" in sym:
        ex, tk = sym.split(":", 1)
        if ex in {"BINANCE", "COINBASE", "BYBIT", "KRAKEN", "OKX", "KUCOIN"}:
            return True
        sym = tk
    return sym in CRYPTO_BASE_TO_PAIR or (sym.endswith("-USD") and sym.split("-")[0] in CRYPTO_BASE_TO_PAIR)


def to_canonical_crypto_pair(symbol: str) -> str:
    """Convert BTC / BINANCE:BTCUSDT -> BTC-USD while keeping BTC-USD unchanged."""
    sym = normalize_symbol(symbol)
    if ":" in sym:
        sym = sym.split(":", 1)[1]
    if sym.endswith("-USD"):
        return sym
    for suffix in ("USDT", "USDC", "USD"):
        if sym.endswith(suffix) and len(sym) > len(suffix):
            base = sym[: -len(suffix)]
            return f"{base}-USD"
    return CRYPTO_BASE_TO_PAIR.get(sym, sym)


class ProviderRegistry:
    """Registry holding pluggable DataProvider instances keyed by capability."""

    def __init__(self) -> None:
        self._providers: list[DataProvider] = []

    def register(self, provider: DataProvider) -> None:
        self._providers.append(provider)

    def list_by_capability(self) -> dict[str, list[str]]:
        summary: dict[str, list[str]] = {}
        for provider in self._providers:
            for cap in sorted(provider.capabilities):
                summary.setdefault(cap, []).append(provider.name)
        return summary

    def get_scanner_provider(self) -> ScannerProvider | None:
        for p in self._providers:
            if isinstance(p, ScannerProvider):
                return p
        return None

    def get_market_providers(self, symbol: str) -> list[MarketDataProvider]:
        providers = [p for p in self._providers if isinstance(p, MarketDataProvider)]
        if is_crypto_symbol(symbol):
            crypto_first = [p for p in providers if p.name == "coingecko"]
            others = [p for p in providers if p.name != "coingecko"]
            return crypto_first + others
        equity_first = [p for p in providers if p.name != "coingecko"]
        crypto_last = [p for p in providers if p.name == "coingecko"]
        return equity_first + crypto_last

    def get_fundamentals_provider(self) -> FundamentalsProvider:
        for p in self._providers:
            if isinstance(p, FundamentalsProvider):
                return p
        raise RuntimeError("No FundamentalsProvider registered")

    def get_sec_provider(self) -> SecFilingsProvider:
        for p in self._providers:
            if isinstance(p, SecFilingsProvider):
                return p
        raise RuntimeError("No SecFilingsProvider registered")

    def get_macro_provider(self) -> MacroProvider:
        for p in self._providers:
            if isinstance(p, MacroProvider):
                return p
        raise RuntimeError("No MacroProvider registered")

    def get_news_provider(self) -> NewsProvider:
        for p in self._providers:
            if isinstance(p, NewsProvider):
                return p
        raise RuntimeError("No NewsProvider registered")

    async def resolve_symbol(self, raw: str, db: Database) -> SymbolInfo:
        """Resolve EXCHANGE:SYMBOL or bare ticker via SQLite -> shortcuts -> TradingView search."""
        cleaned = clean_raw_symbol(raw)

        cached = lookup_symbol_mapping(db, cleaned)
        if cached is not None:
            return cached

        if ":" in cleaned or cleaned in BARE_SYMBOL_SHORTCUTS:
            info = normalize_tv_symbol(cleaned)
            save_symbol_mapping(db, info)
            return info

        scanner = self.get_scanner_provider()
        if scanner is not None:
            try:
                matches = await scanner.search_symbols(cleaned, limit=5)
                if matches:
                    exact = next((m for m in matches if m.ticker == cleaned), matches[0])
                    save_symbol_mapping(db, exact)
                    return exact
            except Exception:
                pass

        fallback = normalize_tv_symbol(cleaned)
        save_symbol_mapping(db, fallback)
        return fallback

    async def fetch_asset_profile_with_fallback(
        self,
        info: SymbolInfo,
    ) -> tuple[dict[str, Any], str]:
        """Build unified AssetProfileData via TradingView snapshot + equity fundamentals enrichment or fallback."""
        scanner = self.get_scanner_provider()
        tv_snap: dict[str, Any] | None = None
        provider_names: list[str] = []

        if scanner is not None:
            try:
                snap_map = await scanner.get_symbols_snapshot([info.tv_symbol])
                tv_snap = snap_map.get(info.tv_symbol)
                if tv_snap is not None:
                    provider_names.append(scanner.name)
            except Exception:
                tv_snap = None

        fundamentals: FundamentalsData | None = None
        if info.category in ("STOCK", "ETF") and info.yfinance_symbol:
            try:
                fa_provider = self.get_fundamentals_provider()
                fundamentals = await fa_provider.get_fundamentals(info.yfinance_symbol)
                provider_names.append(fa_provider.name)
            except Exception:
                fundamentals = None

        # Fallback quote via yfinance / CoinGecko if TradingView snapshot failed
        fallback_quote = None
        if tv_snap is None:
            yf_sym = info.yfinance_symbol or info.ticker
            for mp in self.get_market_providers(yf_sym):
                try:
                    quotes = await mp.get_quotes([yf_sym])
                    fallback_quote = quotes.get(yf_sym)
                    if fallback_quote is not None:
                        provider_names.append(mp.name)
                        break
                except Exception:
                    continue

        if tv_snap is None and fundamentals is None and fallback_quote is None:
            raise RuntimeError(f"All asset providers failed for {info.tv_symbol}")

        if tv_snap is not None:
            merged_info = tv_snap["symbol_info"]
            # Preserve sec_eligible/yfinance mapping cleanly
            profile = AssetProfileData(
                symbol_info=merged_info,
                price=tv_snap["price"],
                change=tv_snap["change_abs"],
                change_pct=tv_snap["change_pct"],
                open=tv_snap["open"],
                high=tv_snap["high"],
                low=tv_snap["low"],
                volume=tv_snap["volume"],
                currency=tv_snap["currency"],
                week52_high=tv_snap["week52_high"] or (fundamentals.week52_high if fundamentals else None),
                week52_low=tv_snap["week52_low"] or (fundamentals.week52_low if fundamentals else None),
                technicals=TechnicalSnapshot(
                    rsi=tv_snap["rsi"],
                    macd=tv_snap["macd"],
                    macd_signal=tv_snap["macd_signal"],
                    recommend_all=tv_snap["recommend_all"],
                    rating_label=tv_snap["rating_label"],
                    sma20=tv_snap["sma20"],
                    sma50=tv_snap["sma50"],
                    volatility_d=tv_snap["volatility_d"],
                ),
                fundamentals=fundamentals,
            )
        else:
            profile = AssetProfileData(
                symbol_info=info,
                price=fallback_quote.price if fallback_quote else None,
                change=fallback_quote.change if fallback_quote else None,
                change_pct=fallback_quote.change_pct if fallback_quote else None,
                high=fallback_quote.high if fallback_quote else None,
                low=fallback_quote.low if fallback_quote else None,
                volume=fallback_quote.volume if fallback_quote else None,
                currency=fallback_quote.currency if fallback_quote else (fundamentals.currency if fundamentals else "USD"),
                week52_high=fundamentals.week52_high if fundamentals else None,
                week52_low=fundamentals.week52_low if fundamentals else None,
                fundamentals=fundamentals,
            )

        provider_label = "+".join(dict.fromkeys(provider_names)) or "tradingview"
        return profile.model_dump(), provider_label

    async def fetch_watchlist_quotes_with_fallback(
        self,
        tv_symbols: list[str],
        db: Database,
    ) -> tuple[dict[str, Any], str]:
        """Batch-enrich multi-asset watchlist via TradingView global scanner, with yfinance fallback."""
        cleaned = [s.strip().upper() for s in tv_symbols if s.strip()]
        if not cleaned:
            return {"quotes": {}}, "tradingview"

        scanner = self.get_scanner_provider()
        quotes_out: dict[str, dict[str, Any]] = {}
        used: list[str] = []

        if scanner is not None:
            try:
                snap_map = await scanner.get_symbols_snapshot(cleaned)
                for tv_sym, snap in snap_map.items():
                    quotes_out[tv_sym] = {
                        "price": snap["price"],
                        "change": snap["change_abs"],
                        "change_pct": snap["change_pct"],
                        "currency": snap["currency"],
                        "rsi": snap["rsi"],
                        "rating_label": snap["rating_label"],
                        "name": snap["description"],
                    }
                if quotes_out:
                    used.append(scanner.name)
            except Exception:
                pass

        missing = [s for s in cleaned if s not in quotes_out]
        if missing:
            yf_pairs: list[tuple[str, str]] = []
            for tv_sym in missing:
                info = await self.resolve_symbol(tv_sym, db)
                if info.yfinance_symbol:
                    yf_pairs.append((tv_sym, info.yfinance_symbol))

            if yf_pairs:
                yf_syms = [yf for _, yf in yf_pairs]
                for mp in self.get_market_providers(yf_syms[0]):
                    try:
                        res = await mp.get_quotes(yf_syms)
                        for tv_sym, yf_sym in yf_pairs:
                            q = res.get(yf_sym)
                            if q is not None:
                                quotes_out[tv_sym] = {
                                    "price": q.price,
                                    "change": q.change,
                                    "change_pct": q.change_pct,
                                    "currency": q.currency,
                                    "rsi": None,
                                    "rating_label": None,
                                    "name": q.name,
                                }
                        if res:
                            used.append(mp.name)
                            break
                    except Exception:
                        continue

        if not quotes_out and cleaned:
            raise RuntimeError("All watchlist quote providers failed")

        return {"quotes": quotes_out}, "+".join(dict.fromkeys(used)) or "tradingview"

    async def fetch_chart_with_fallback(self, symbol: str, timeframe: str) -> tuple[dict, str]:
        """Try ordered market providers for symbol chart and return (dict_payload, provider_name)."""
        last_exc: Exception | None = None
        for provider in self.get_market_providers(symbol):
            try:
                chart = await provider.get_chart(symbol, timeframe)  # type: ignore[arg-type]
                if not chart.bars:
                    raise ValueError(f"Empty bars returned for {symbol}")
                return chart.model_dump(), provider.name
            except Exception as exc:
                last_exc = exc
        raise last_exc or RuntimeError(f"No market provider available for {symbol}")

    async def fetch_quotes_with_fallback(self, symbols: Iterable[str]) -> tuple[dict, str]:
        sym_list = [normalize_symbol(s) for s in symbols]
        crypto_syms = [s for s in sym_list if is_crypto_symbol(s)]
        equity_syms = [s for s in sym_list if not is_crypto_symbol(s)]

        combined: dict[str, dict] = {}
        used_providers: list[str] = []

        if crypto_syms:
            for provider in self.get_market_providers(crypto_syms[0]):
                try:
                    quotes = await provider.get_quotes(crypto_syms)
                    if quotes:
                        for k, v in quotes.items():
                            combined[k] = v.model_dump()
                        used_providers.append(provider.name)
                        break
                except Exception:
                    continue

        if equity_syms:
            for provider in self.get_market_providers(equity_syms[0]):
                try:
                    quotes = await provider.get_quotes(equity_syms)
                    for k, v in quotes.items():
                        combined[k] = v.model_dump()
                    used_providers.append(provider.name)
                    break
                except Exception:
                    continue

        if not combined and sym_list:
            raise RuntimeError("All quote providers failed")

        provider_label = "+".join(dict.fromkeys(used_providers)) or "yfinance"
        return {"quotes": combined}, provider_label
