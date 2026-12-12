"""Unified multi-asset profile (quote + technicals + optional equity fundamentals)."""

from pydantic import BaseModel
from app.models.fundamentals import FundamentalsData
from app.symbols.normalizer import SymbolInfo


class TechnicalSnapshot(BaseModel):
    """Technical indicator snapshot computed/returned for any asset class."""

    rsi: float | None = None
    macd: float | None = None
    macd_signal: float | None = None
    recommend_all: float | None = None
    rating_label: str = "NEUTRAL"
    sma20: float | None = None
    sma50: float | None = None
    volatility_d: float | None = None


class AssetProfileData(BaseModel):
    """Unified FA payload across Stocks, ETFs, Crypto, FX, Futures, Bonds, Indices, CFDs."""

    symbol_info: SymbolInfo
    price: float | None = None
    change: float | None = None
    change_pct: float | None = None
    open: float | None = None
    high: float | None = None
    low: float | None = None
    volume: float | None = None
    currency: str = "USD"
    week52_high: float | None = None
    week52_low: float | None = None
    technicals: TechnicalSnapshot = TechnicalSnapshot()
    fundamentals: FundamentalsData | None = None
