"""Multi-market TradingView screener schemas."""

from pydantic import BaseModel
from app.symbols.normalizer import AssetCategory


class ScreenerRow(BaseModel):
    """Single row emitted by the multi-market scanner."""

    tv_symbol: str
    exchange: str
    ticker: str
    description: str
    category: AssetCategory
    currency: str = "USD"
    price: float | None = None
    change_abs: float | None = None
    change_pct: float | None = None
    volume: float | None = None
    rsi: float | None = None
    macd: float | None = None
    macd_signal: float | None = None
    recommend_all: float | None = None
    rating_label: str = "NEUTRAL"
    sma20: float | None = None
    sma50: float | None = None
    market_cap: float | None = None
    pe_trailing: float | None = None


class ScreenerData(BaseModel):
    """Screener result payload."""

    market: str
    total_count: int
    sort_by: str
    order: str
    rows: list[ScreenerRow]
