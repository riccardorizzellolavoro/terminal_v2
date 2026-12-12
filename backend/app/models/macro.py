"""Macroeconomic benchmarks (TradingView global yields/FX/commodities) and FRED indicators."""

from pydantic import BaseModel


class MacroPoint(BaseModel):
    """Single date/value observation."""

    date: str
    value: float


class MacroIndicator(BaseModel):
    """Macroeconomic indicator with latest value, delta, and trend history."""

    series_id: str
    name: str
    unit: str
    latest_value: float
    previous_value: float | None = None
    change: float | None = None
    date: str
    history: list[MacroPoint]


class MacroBenchmark(BaseModel):
    """Live global yield, currency, or commodity benchmark from TradingView."""

    tv_symbol: str
    name: str
    category: str
    unit: str = ""
    price: float | None = None
    change_abs: float | None = None
    change_pct: float | None = None
    rsi: float | None = None
    rating_label: str = "NEUTRAL"


class MacroData(BaseModel):
    """Combined global market benchmarks + FRED macroeconomic series."""

    benchmarks: list[MacroBenchmark] = []
    indicators: list[MacroIndicator] = []
