"""Market quote, OHLCV chart, and SMA indicator schemas."""

from typing import Literal
from pydantic import BaseModel


Timeframe = Literal["1D", "1W", "1M", "1Y", "5Y"]


class QuoteSummary(BaseModel):
    """Latest quote summary for an equity, ETF, or crypto symbol."""

    symbol: str
    name: str | None = None
    asset_class: str = "equity"
    currency: str = "USD"
    price: float | None = None
    change: float | None = None
    change_pct: float | None = None
    volume: float | None = None
    high: float | None = None
    low: float | None = None


class OHLCVBar(BaseModel):
    """Single candlestick + volume bar formatted for TradingView lightweight-charts."""

    time: str | int
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0


class SMAPoint(BaseModel):
    """Single moving-average line point."""

    time: str | int
    value: float


class ChartData(BaseModel):
    """Full chart payload including quote strip, OHLCV bars, and SMA overlays."""

    symbol: str
    timeframe: Timeframe
    asset_class: str = "equity"
    currency: str = "USD"
    quote: QuoteSummary
    bars: list[OHLCVBar]
    sma20: list[SMAPoint]
    sma50: list[SMAPoint]


class QuotesBatchData(BaseModel):
    """Batch quote lookup keyed by normalized symbol."""

    quotes: dict[str, QuoteSummary]
