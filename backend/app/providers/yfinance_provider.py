"""yfinance adapter for equities, ETFs, crypto fallback, OHLCV charts, and fundamentals."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import math
from typing import Any, Iterable

import yfinance as yf

from app.models.fundamentals import FinancialPeriodRow, FundamentalsData
from app.models.market import ChartData, OHLCVBar, QuoteSummary, SMAPoint, Timeframe
from app.providers.base import FundamentalsProvider, MarketDataProvider
from app.providers.registry import is_crypto_symbol, to_canonical_crypto_pair


TIMEFRAME_PARAMS: dict[Timeframe, tuple[str, str, int, bool]] = {
    # timeframe -> (yf_period, yf_interval, display_limit, intraday_unix_ts)
    "1D": ("5d", "15m", 48, True),
    "1W": ("1mo", "1h", 65, True),
    "1M": ("4mo", "1d", 30, False),
    "1Y": ("2y", "1d", 252, False),
    "5Y": ("6y", "1wk", 260, False),
}


def clean_float(value: Any, decimals: int | None = 4) -> float | None:
    """Convert numeric value to finite float, returning None for NaN/Inf/None."""
    if value is None:
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(num):
        return None
    return round(num, decimals) if decimals is not None else num


def compute_sma(bars: list[OHLCVBar], period: int) -> list[SMAPoint]:
    """Compute simple moving average points aligned with bar timestamps."""
    if period <= 0 or len(bars) < period:
        return []
    points: list[SMAPoint] = []
    rolling_sum = 0.0
    for idx, bar in enumerate(bars):
        rolling_sum += bar.close
        if idx >= period:
            rolling_sum -= bars[idx - period].close
        if idx >= period - 1:
            avg = rolling_sum / period
            if math.isfinite(avg):
                points.append(SMAPoint(time=bar.time, value=round(avg, 4)))
    return points


def _normalize_yf_symbol(symbol: str) -> str:
    sym = symbol.strip().upper()
    if is_crypto_symbol(sym):
        return to_canonical_crypto_pair(sym)
    return sym


def _infer_asset_class(symbol: str, info: dict[str, Any] | None = None) -> str:
    if is_crypto_symbol(symbol):
        return "crypto"
    quote_type = (info or {}).get("quoteType", "")
    if isinstance(quote_type, str) and quote_type.upper() == "ETF":
        return "etf"
    return "equity"


class YFinanceProvider(MarketDataProvider, FundamentalsProvider):
    """Free starter adapter backed by yfinance."""

    name = "yfinance"
    capabilities = {"market", "fundamentals"}

    async def get_chart(self, symbol: str, timeframe: Timeframe) -> ChartData:
        return await asyncio.to_thread(self._get_chart_sync, symbol, timeframe)

    async def get_quotes(self, symbols: Iterable[str]) -> dict[str, QuoteSummary]:
        sym_list = [s.strip().upper() for s in symbols if s.strip()]
        if not sym_list:
            return {}
        return await asyncio.to_thread(self._get_quotes_sync, sym_list)

    async def get_fundamentals(self, symbol: str) -> FundamentalsData:
        return await asyncio.to_thread(self._get_fundamentals_sync, symbol)

    def _get_chart_sync(self, symbol: str, timeframe: Timeframe) -> ChartData:
        yf_symbol = _normalize_yf_symbol(symbol)
        period, interval, limit, is_intraday = TIMEFRAME_PARAMS[timeframe]

        ticker = yf.Ticker(yf_symbol)
        df = ticker.history(period=period, interval=interval, auto_adjust=False)
        if df is None or df.empty:
            raise ValueError(f"No market history found for {yf_symbol}")

        seen_times: set[str | int] = set()
        all_bars: list[OHLCVBar] = []

        for idx, row in df.iterrows():
            open_p = clean_float(row.get("Open"))
            high_p = clean_float(row.get("High"))
            low_p = clean_float(row.get("Low"))
            close_p = clean_float(row.get("Close"))
            vol = clean_float(row.get("Volume"), decimals=2) or 0.0
            if None in (open_p, high_p, low_p, close_p):
                continue

            ts = idx.to_pydatetime() if hasattr(idx, "to_pydatetime") else idx
            if isinstance(ts, datetime):
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=timezone.utc)
                time_val: str | int = (
                    int(ts.timestamp())
                    if is_intraday
                    else ts.astimezone(timezone.utc).strftime("%Y-%m-%d")
                )
            else:
                time_val = str(ts)[:10]

            if time_val in seen_times:
                continue
            seen_times.add(time_val)

            all_bars.append(
                OHLCVBar(
                    time=time_val,
                    open=open_p,
                    high=high_p,
                    low=low_p,
                    close=close_p,
                    volume=vol,
                )
            )

        if not all_bars:
            raise ValueError(f"No valid OHLCV bars for {yf_symbol}")

        all_bars.sort(key=lambda b: b.time)
        sma20_all = compute_sma(all_bars, 20)
        sma50_all = compute_sma(all_bars, 50)

        bars = all_bars[-limit:]
        allowed_times = {b.time for b in bars}
        sma20 = [pt for pt in sma20_all if pt.time in allowed_times]
        sma50 = [pt for pt in sma50_all if pt.time in allowed_times]

        quote = self._build_quote_from_ticker(ticker, symbol.strip().upper(), all_bars)

        return ChartData(
            symbol=symbol.strip().upper(),
            timeframe=timeframe,
            asset_class=quote.asset_class,
            currency=quote.currency,
            quote=quote,
            bars=bars,
            sma20=sma20,
            sma50=sma50,
        )

    def _build_quote_from_ticker(
        self,
        ticker: yf.Ticker,
        display_symbol: str,
        bars: list[OHLCVBar] | None = None,
    ) -> QuoteSummary:
        fast: dict[str, Any] = {}
        try:
            fi = ticker.fast_info
            if fi is not None:
                fast = {
                    "last_price": getattr(fi, "last_price", None),
                    "previous_close": getattr(fi, "previous_close", None),
                    "regular_market_previous_close": getattr(fi, "regular_market_previous_close", None),
                    "currency": getattr(fi, "currency", None),
                    "day_high": getattr(fi, "day_high", None),
                    "day_low": getattr(fi, "day_low", None),
                    "last_volume": getattr(fi, "last_volume", None),
                    "quote_type": getattr(fi, "quote_type", None),
                }
        except Exception:
            fast = {}

        price = clean_float(fast.get("last_price"))
        prev_close = clean_float(
            fast.get("regular_market_previous_close") or fast.get("previous_close")
        )

        if price is None and bars:
            price = bars[-1].close
        if prev_close is None and bars and len(bars) >= 2:
            prev_close = bars[-2].close

        change = None
        change_pct = None
        if price is not None and prev_close not in (None, 0.0):
            change = round(price - prev_close, 4)
            change_pct = round((change / prev_close) * 100.0, 2)

        high = clean_float(fast.get("day_high")) or (bars[-1].high if bars else None)
        low = clean_float(fast.get("day_low")) or (bars[-1].low if bars else None)
        volume = clean_float(fast.get("last_volume"), decimals=2) or (bars[-1].volume if bars else None)

        asset_class = _infer_asset_class(
            display_symbol,
            {"quoteType": fast.get("quote_type")},
        )

        return QuoteSummary(
            symbol=display_symbol,
            asset_class=asset_class,
            currency=str(fast.get("currency") or "USD"),
            price=price,
            change=change,
            change_pct=change_pct,
            volume=volume,
            high=high,
            low=low,
        )

    def _get_quotes_sync(self, symbols: list[str]) -> dict[str, QuoteSummary]:
        results: dict[str, QuoteSummary] = {}
        for raw_sym in symbols:
            yf_sym = _normalize_yf_symbol(raw_sym)
            try:
                ticker = yf.Ticker(yf_sym)
                hist = ticker.history(period="5d", interval="1d", auto_adjust=False)
                bars: list[OHLCVBar] = []
                if hist is not None and not hist.empty:
                    for idx, row in hist.iterrows():
                        o = clean_float(row.get("Open"))
                        h = clean_float(row.get("High"))
                        l = clean_float(row.get("Low"))
                        c = clean_float(row.get("Close"))
                        v = clean_float(row.get("Volume"), decimals=2) or 0.0
                        if None not in (o, h, l, c):
                            bars.append(
                                OHLCVBar(
                                    time=str(idx)[:10],
                                    open=o,
                                    high=h,
                                    low=l,
                                    close=c,
                                    volume=v,
                                )
                            )
                quote = self._build_quote_from_ticker(ticker, raw_sym, bars)
                if quote.price is not None:
                    results[raw_sym] = quote
            except Exception:
                continue
        if not results and symbols:
            raise ValueError("Unable to retrieve quotes from yfinance")
        return results

    def _get_fundamentals_sync(self, symbol: str) -> FundamentalsData:
        display_symbol = symbol.strip().upper()
        yf_symbol = _normalize_yf_symbol(display_symbol)
        ticker = yf.Ticker(yf_symbol)
        info = ticker.info or {}
        if not info or (
            info.get("shortName") is None
            and info.get("longName") is None
            and info.get("marketCap") is None
        ):
            raise ValueError(f"No fundamentals found for {yf_symbol}")

        financials: list[FinancialPeriodRow] = []
        try:
            inc = ticker.income_stmt
            if inc is not None and not inc.empty:
                for col in list(inc.columns)[:4]:
                    period_label = (
                        col.strftime("%Y-%m-%d")
                        if hasattr(col, "strftime")
                        else str(col)[:10]
                    )
                    series = inc[col]
                    financials.append(
                        FinancialPeriodRow(
                            period=period_label,
                            revenue=clean_float(
                                series.get("Total Revenue") if clean_float(series.get("Total Revenue")) is not None else series.get("Operating Revenue"),
                                decimals=2,
                            ),
                            gross_profit=clean_float(series.get("Gross Profit"), decimals=2),
                            operating_income=clean_float(series.get("Operating Income"), decimals=2),
                            net_income=clean_float(series.get("Net Income"), decimals=2),
                            eps=clean_float(series.get("Diluted EPS") if clean_float(series.get("Diluted EPS")) is not None else series.get("Basic EPS"), decimals=2),
                        )
                    )
        except Exception:
            financials = []

        div_yield = clean_float(info.get("dividendYield"), decimals=4)
        # yfinance dividendYield can be percentage (e.g., 0.44) or decimal depending on version
        if div_yield is not None and div_yield > 0.2:
            div_yield = round(div_yield / 100.0, 4)

        return FundamentalsData(
            symbol=display_symbol,
            name=info.get("longName") or info.get("shortName"),
            sector=info.get("sector"),
            industry=info.get("industry"),
            currency=str(info.get("currency") or "USD"),
            market_cap=clean_float(info.get("marketCap"), decimals=0),
            pe_trailing=clean_float(info.get("trailingPE"), decimals=2),
            pe_forward=clean_float(info.get("forwardPE"), decimals=2),
            peg_ratio=clean_float(info.get("pegRatio") or info.get("trailingPegRatio"), decimals=2),
            pb_ratio=clean_float(info.get("priceToBook"), decimals=2),
            ev_ebitda=clean_float(info.get("enterpriseToEbitda"), decimals=2),
            profit_margin=clean_float(info.get("profitMargins"), decimals=4),
            roe=clean_float(info.get("returnOnEquity"), decimals=4),
            debt_to_equity=clean_float(info.get("debtToEquity"), decimals=2),
            dividend_yield=div_yield,
            revenue_ttm=clean_float(info.get("totalRevenue"), decimals=0),
            net_income_ttm=clean_float(info.get("netIncomeToCommon"), decimals=0),
            eps_ttm=clean_float(info.get("trailingEps"), decimals=2),
            week52_high=clean_float(info.get("fiftyTwoWeekHigh"), decimals=2),
            week52_low=clean_float(info.get("fiftyTwoWeekLow"), decimals=2),
            financials=financials,
        )
