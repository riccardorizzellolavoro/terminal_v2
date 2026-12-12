"""Abstract DataProvider interfaces so sources can be swapped without touching UI code."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Iterable

from app.models.fundamentals import FundamentalsData
from app.models.macro import MacroData
from app.models.market import ChartData, QuoteSummary, Timeframe
from app.models.news import RawNewsItem
from app.models.screener import ScreenerData
from app.models.sec import SecExcerptData, SecFilingsData
from app.symbols.normalizer import SymbolInfo


class DataProvider(ABC):
    """Base interface for all pluggable OpenDesk data adapters."""

    name: str
    capabilities: set[str]

    def supports(self, capability: str) -> bool:
        return capability in self.capabilities


class ScannerProvider(DataProvider, ABC):
    """Provides multi-market symbol search, screeners, and live quote/technical snapshots."""

    @abstractmethod
    async def search_symbols(
        self,
        query: str,
        category: str | None = None,
        limit: int = 12,
    ) -> list[SymbolInfo]:
        """Search symbols across stocks, crypto, forex, futures, indices, bonds, CFDs."""

    @abstractmethod
    async def scan_market(
        self,
        market: str,
        sort_by: str | None = None,
        order: str = "desc",
        limit: int = 40,
    ) -> ScreenerData:
        """Scan and sort a market screener."""

    @abstractmethod
    async def get_symbols_snapshot(self, tv_symbols: list[str]) -> dict[str, dict[str, Any]]:
        """Batch fetch quote, technical indicators, and metadata for EXCHANGE:SYMBOL tokens."""


class MarketDataProvider(DataProvider, ABC):
    """Provides OHLCV charts and quotes."""

    @abstractmethod
    async def get_chart(self, symbol: str, timeframe: Timeframe) -> ChartData:
        """Fetch OHLCV bars, SMA 20/50 overlays, and quote summary."""

    @abstractmethod
    async def get_quotes(self, symbols: Iterable[str]) -> dict[str, QuoteSummary]:
        """Fetch latest quotes for multiple symbols."""


class FundamentalsProvider(DataProvider, ABC):
    """Provides valuation multiples and financial statements."""

    @abstractmethod
    async def get_fundamentals(self, symbol: str) -> FundamentalsData:
        """Fetch fundamentals and historical financial summary."""


class SecFilingsProvider(DataProvider, ABC):
    """Provides regulatory filings and plain-text excerpts."""

    @abstractmethod
    async def get_filings(
        self,
        symbol: str,
        forms: tuple[str, ...] = ("10-K", "10-Q", "8-K"),
        limit: int = 20,
    ) -> SecFilingsData:
        """Fetch recent SEC filings for a symbol."""

    @abstractmethod
    async def get_filing_excerpt(
        self,
        symbol: str,
        accession_number: str,
        primary_document: str,
        max_chars: int = 12000,
    ) -> SecExcerptData:
        """Fetch cleaned plain-text excerpt from a specific filing."""


class MacroProvider(DataProvider, ABC):
    """Provides macroeconomic indicators and yield curves."""

    @abstractmethod
    async def get_macro(self) -> MacroData:
        """Fetch macroeconomic series."""


class NewsProvider(DataProvider, ABC):
    """Provides raw financial headlines prior to algorithmic deduplication."""

    @abstractmethod
    async def get_raw_news(self) -> list[RawNewsItem]:
        """Fetch raw news items across configured feeds."""
