"""Multi-asset categorized watchlist schemas."""

from pydantic import BaseModel, Field


class WatchlistItem(BaseModel):
    """Stored multi-asset watchlist row."""

    symbol: str
    exchange: str = ""
    ticker: str = ""
    asset_class: str = "STOCK"
    label: str | None = None
    sort_order: int = 0
    added_at: str


class WatchlistCreateRequest(BaseModel):
    """Request body to add an EXCHANGE:SYMBOL or bare ticker to the watchlist."""

    symbol: str = Field(..., min_length=1, max_length=32)
    asset_class: str | None = None
    label: str | None = None


class WatchlistItemWithQuote(WatchlistItem):
    """Watchlist item enriched with live or cached quote & RSI metrics."""

    price: float | None = None
    change: float | None = None
    change_pct: float | None = None
    currency: str = "USD"
    rsi: float | None = None
    rating_label: str | None = None
    stale: bool = False
