"""CoinGecko public API adapter for cryptocurrency OHLCV charts and quotes."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable

import httpx

from app.models.market import ChartData, OHLCVBar, QuoteSummary, Timeframe
from app.providers.base import MarketDataProvider
from app.providers.registry import to_canonical_crypto_pair
from app.providers.yfinance_provider import clean_float, compute_sma


COINGECKO_ID_MAP = {
    "BTC-USD": ("bitcoin", "Bitcoin"),
    "ETH-USD": ("ethereum", "Ethereum"),
    "SOL-USD": ("solana", "Solana"),
    "XRP-USD": ("ripple", "XRP"),
    "DOGE-USD": ("dogecoin", "Dogecoin"),
    "ADA-USD": ("cardano", "Cardano"),
    "AVAX-USD": ("avalanche-2", "Avalanche"),
    "LINK-USD": ("chainlink", "Chainlink"),
    "BNB-USD": ("binancecoin", "BNB"),
}

COINGECKO_DAYS: dict[Timeframe, tuple[str, bool]] = {
    "1D": ("1", True),
    "1W": ("7", True),
    "1M": ("30", False),
    "1Y": ("365", False),
    "5Y": ("365", False),
}


class CoinGeckoProvider(MarketDataProvider):
    """Public CoinGecko adapter (no API key required)."""

    name = "coingecko"
    capabilities = {"market"}

    def __init__(self, timeout: float = 10.0) -> None:
        self.timeout = timeout
        self.base_url = "https://api.coingecko.com/api/v3"

    def _resolve_coin(self, symbol: str) -> tuple[str, str, str]:
        canonical = to_canonical_crypto_pair(symbol)
        if canonical not in COINGECKO_ID_MAP:
            raise ValueError(f"Unsupported CoinGecko symbol: {symbol}")
        coin_id, display_name = COINGECKO_ID_MAP[canonical]
        return canonical, coin_id, display_name

    async def get_chart(self, symbol: str, timeframe: Timeframe) -> ChartData:
        canonical, coin_id, display_name = self._resolve_coin(symbol)
        days, is_intraday = COINGECKO_DAYS[timeframe]

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            ohlc_resp = await client.get(
                f"{self.base_url}/coins/{coin_id}/ohlc",
                params={"vs_currency": "usd", "days": days},
            )
            ohlc_resp.raise_for_status()
            raw_ohlc = ohlc_resp.json()

            price_resp = await client.get(
                f"{self.base_url}/simple/price",
                params={
                    "ids": coin_id,
                    "vs_currencies": "usd",
                    "include_24hr_change": "true",
                    "include_24hr_vol": "true",
                },
            )
            price_resp.raise_for_status()
            raw_price = price_resp.json().get(coin_id, {})

        if not isinstance(raw_ohlc, list) or not raw_ohlc:
            raise ValueError(f"Empty CoinGecko OHLC payload for {coin_id}")

        bars_by_time: dict[str | int, OHLCVBar] = {}
        for entry in raw_ohlc:
            if not isinstance(entry, list) or len(entry) < 5:
                continue
            ts_ms, o, h, l, c = entry[:5]
            open_p = clean_float(o)
            high_p = clean_float(h)
            low_p = clean_float(l)
            close_p = clean_float(c)
            if None in (open_p, high_p, low_p, close_p):
                continue

            dt = datetime.fromtimestamp(float(ts_ms) / 1000.0, tz=timezone.utc)
            time_key: str | int = (
                int(dt.timestamp()) if is_intraday else dt.strftime("%Y-%m-%d")
            )
            if time_key in bars_by_time and not is_intraday:
                prev = bars_by_time[time_key]
                bars_by_time[time_key] = OHLCVBar(
                    time=time_key,
                    open=prev.open,
                    high=max(prev.high, high_p),
                    low=min(prev.low, low_p),
                    close=close_p,
                    volume=0.0,
                )
            else:
                bars_by_time[time_key] = OHLCVBar(
                    time=time_key,
                    open=open_p,
                    high=high_p,
                    low=low_p,
                    close=close_p,
                    volume=0.0,
                )

        bars = sorted(bars_by_time.values(), key=lambda b: b.time)
        if not bars:
            raise ValueError(f"No valid CoinGecko bars for {coin_id}")

        sma20 = compute_sma(bars, 20)
        sma50 = compute_sma(bars, 50)

        last_price = clean_float(raw_price.get("usd")) or bars[-1].close
        pct_24h = clean_float(raw_price.get("usd_24h_change"), decimals=2)
        change = None
        if pct_24h is not None and last_price is not None:
            prev_price = last_price / (1.0 + pct_24h / 100.0)
            change = round(last_price - prev_price, 4)

        quote = QuoteSummary(
            symbol=symbol.strip().upper(),
            name=display_name,
            asset_class="crypto",
            currency="USD",
            price=last_price,
            change=change,
            change_pct=pct_24h,
            volume=clean_float(raw_price.get("usd_24h_vol"), decimals=2),
            high=bars[-1].high,
            low=bars[-1].low,
        )

        return ChartData(
            symbol=symbol.strip().upper(),
            timeframe=timeframe,
            asset_class="crypto",
            currency="USD",
            quote=quote,
            bars=bars,
            sma20=sma20,
            sma50=sma50,
        )

    async def get_quotes(self, symbols: Iterable[str]) -> dict[str, QuoteSummary]:
        resolved: list[tuple[str, str, str]] = []
        for sym in symbols:
            try:
                _, coin_id, display_name = self._resolve_coin(sym)
                resolved.append((sym.strip().upper(), coin_id, display_name))
            except ValueError:
                continue

        if not resolved:
            return {}

        ids_param = ",".join(sorted({coin_id for _, coin_id, _ in resolved}))
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(
                f"{self.base_url}/simple/price",
                params={
                    "ids": ids_param,
                    "vs_currencies": "usd",
                    "include_24hr_change": "true",
                    "include_24hr_vol": "true",
                },
            )
            resp.raise_for_status()
            data = resp.json()

        quotes: dict[str, QuoteSummary] = {}
        for display_sym, coin_id, display_name in resolved:
            item = data.get(coin_id)
            if not isinstance(item, dict):
                continue
            price = clean_float(item.get("usd"))
            pct = clean_float(item.get("usd_24h_change"), decimals=2)
            change = None
            if price is not None and pct is not None:
                prev = price / (1.0 + pct / 100.0)
                change = round(price - prev, 4)
            quotes[display_sym] = QuoteSummary(
                symbol=display_sym,
                name=display_name,
                asset_class="crypto",
                currency="USD",
                price=price,
                change=change,
                change_pct=pct,
                volume=clean_float(item.get("usd_24h_vol"), decimals=2),
            )
        return quotes
