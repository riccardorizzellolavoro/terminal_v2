"""Shared fixtures and fake/mocked providers for OpenDesk multi-market backend tests."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

from fastapi.testclient import TestClient
import pytest

from app.config import Settings
from app.db import Database
from app.main import create_app
from app.models.fundamentals import FinancialPeriodRow, FundamentalsData
from app.models.macro import MacroData, MacroIndicator, MacroPoint
from app.models.market import ChartData, OHLCVBar, QuoteSummary, SMAPoint, Timeframe
from app.models.news import RawNewsItem
from app.models.screener import ScreenerData, ScreenerRow
from app.models.sec import SecExcerptData, SecFiling, SecFilingsData
from app.providers.base import (
    FundamentalsProvider,
    MacroProvider,
    MarketDataProvider,
    NewsProvider,
    ScannerProvider,
    SecFilingsProvider,
)
from app.providers.registry import ProviderRegistry
from app.symbols.normalizer import SymbolInfo, normalize_tv_symbol


class FakeScannerProvider(ScannerProvider):
    name = "fake_tradingview"
    capabilities = {"scanner", "symbol_search"}

    def __init__(self) -> None:
        self.should_fail = False

    async def search_symbols(
        self,
        query: str,
        category: str | None = None,
        limit: int = 12,
    ) -> list[SymbolInfo]:
        if self.should_fail:
            raise ConnectionError("Simulated TradingView search outage")
        sample = [
            normalize_tv_symbol("NASDAQ:AAPL", tv_type="stock", description="Apple Inc."),
            normalize_tv_symbol("MIL:UCG", tv_type="stock", description="UniCredit S.p.A."),
            normalize_tv_symbol("BINANCE:BTCUSDT", tv_type="spot", description="Bitcoin / Tether"),
            normalize_tv_symbol("FX:EURUSD", tv_type="forex", description="Euro / US Dollar"),
            normalize_tv_symbol("CME_MINI:ES1!", tv_type="futures", description="E-mini S&P 500 Futures"),
            normalize_tv_symbol("TVC:US10Y", tv_type="bond", description="US 10Y Treasury Yield"),
        ]
        q = query.upper()
        matched = [s for s in sample if q in s.tv_symbol or q in (s.description or "").upper()]
        if category:
            matched = [s for s in matched if s.category == category.upper()]
        return matched[:limit]

    async def scan_market(
        self,
        market: str,
        sort_by: str | None = None,
        order: str = "desc",
        limit: int = 40,
    ) -> ScreenerData:
        if self.should_fail:
            raise ConnectionError("Simulated TradingView scanner outage")
        row_map = {
            "crypto": ScreenerRow(
                tv_symbol="BINANCE:BTCUSDT",
                exchange="BINANCE",
                ticker="BTCUSDT",
                description="Bitcoin / Tether",
                category="CRYPTO",
                currency="USDT",
                price=48000.0,
                change_abs=900.0,
                change_pct=1.91,
                volume=150000.0,
                rsi=42.5,
                macd=-120.0,
                macd_signal=-90.0,
                recommend_all=0.25,
                rating_label="BUY",
            ),
            "italy": ScreenerRow(
                tv_symbol="MIL:UCG",
                exchange="MIL",
                ticker="UCG",
                description="UniCredit S.p.A.",
                category="STOCK",
                currency="EUR",
                price=77.69,
                change_abs=-1.52,
                change_pct=-1.92,
                volume=5200000.0,
                rsi=48.3,
                recommend_all=-0.27,
                rating_label="SELL",
            ),
        }
        default_row = ScreenerRow(
            tv_symbol="NASDAQ:AAPL",
            exchange="NASDAQ",
            ticker="AAPL",
            description="Apple Inc.",
            category="STOCK",
            currency="USD",
            price=338.65,
            change_abs=-2.78,
            change_pct=-0.81,
            volume=41300000.0,
            rsi=40.6,
            recommend_all=-0.34,
            rating_label="SELL",
            market_cap=4920000000000.0,
            pe_trailing=37.7,
        )
        row = row_map.get(market, default_row)
        return ScreenerData(
            market=market,
            total_count=1,
            sort_by=sort_by or "volume",
            order=order,
            rows=[row],
        )

    async def get_symbols_snapshot(self, tv_symbols: list[str]) -> dict[str, dict[str, Any]]:
        if self.should_fail:
            raise ConnectionError("Simulated TradingView global snapshot outage")

        prices = {
            "NASDAQ:AAPL": (338.65, -2.78, -0.81, "USD", 40.6, "SELL", "stock", "Apple Inc."),
            "MIL:UCG": (77.69, -1.52, -1.92, "EUR", 48.3, "SELL", "stock", "UniCredit S.p.A."),
            "BINANCE:BTCUSDT": (48088.29, 1110.0, 2.38, "USDT", 33.3, "SELL", "spot", "Bitcoin / Tether"),
            "FX:EURUSD": (1.0783, 0.002, 0.18, "USD", 31.5, "SELL", "forex", "Euro / US Dollar"),
            "CME_MINI:ES1!": (7068.75, 15.75, 0.22, "USD", 35.9, "STRONG SELL", "futures", "E-mini S&P 500 Futures"),
            "TVC:US10Y": (4.897, -0.014, -0.29, "%", None, "NEUTRAL", "bond", "US 10Y Treasury Yield"),
            "TVC:DXY": (105.49, -0.20, -0.19, "", 69.6, "BUY", "index", "US Dollar Index"),
        }
        out: dict[str, dict[str, Any]] = {}
        for sym in tv_symbols:
            up = sym.upper()
            p, ca, cp, cur, rsi, rating, tv_t, desc = prices.get(
                up,
                (100.0, 1.0, 1.0, "USD", 50.0, "NEUTRAL", "stock", up),
            )
            info = normalize_tv_symbol(up, tv_type=tv_t, description=desc)
            out[up] = {
                "symbol_info": info,
                "tv_symbol": info.tv_symbol,
                "exchange": info.exchange,
                "ticker": info.ticker,
                "description": desc,
                "category": info.category,
                "currency": cur,
                "price": p,
                "change_abs": ca,
                "change_pct": cp,
                "open": p,
                "high": p * 1.01,
                "low": p * 0.99,
                "volume": 1000000.0,
                "rsi": rsi,
                "macd": 0.5,
                "macd_signal": 0.4,
                "recommend_all": 0.15 if rating == "BUY" else -0.2,
                "rating_label": rating,
                "sma20": p * 0.98,
                "sma50": p * 0.95,
                "market_cap": 1000000000.0 if info.category == "STOCK" else None,
                "pe_trailing": 25.0 if info.category == "STOCK" else None,
                "week52_high": p * 1.15,
                "week52_low": p * 0.80,
                "volatility_d": 1.25,
            }
        return out


class FakeMarketProvider(MarketDataProvider):
    name = "fake_market"
    capabilities = {"market"}

    def __init__(self) -> None:
        self.should_fail = False
        self.price_override = 185.5

    async def get_chart(self, symbol: str, timeframe: Timeframe) -> ChartData:
        if self.should_fail:
            raise ConnectionError("Simulated market upstream outage")
        bars = [
            OHLCVBar(time="2026-01-02", open=180.0, high=183.0, low=179.0, close=182.0, volume=1000000),
            OHLCVBar(time="2026-01-03", open=182.0, high=186.0, low=181.5, close=self.price_override, volume=1200000),
        ]
        return ChartData(
            symbol=symbol,
            timeframe=timeframe,
            asset_class="equity",
            currency="USD",
            quote=QuoteSummary(
                symbol=symbol,
                name=f"{symbol} Corp",
                asset_class="equity",
                currency="USD",
                price=self.price_override,
                change=3.5,
                change_pct=1.92,
                volume=1200000,
                high=186.0,
                low=179.0,
            ),
            bars=bars,
            sma20=[SMAPoint(time="2026-01-03", value=183.75)],
            sma50=[],
        )

    async def get_quotes(self, symbols: Iterable[str]) -> dict[str, QuoteSummary]:
        if self.should_fail:
            raise ConnectionError("Simulated quotes outage")
        return {
            s: QuoteSummary(
                symbol=s,
                name=f"{s} Inc",
                asset_class="crypto" if "BTC" in s else "equity",
                currency="USD",
                price=self.price_override,
                change=1.25,
                change_pct=0.68,
            )
            for s in symbols
        }


class FakeFundamentalsProvider(FundamentalsProvider):
    name = "fake_fundamentals"
    capabilities = {"fundamentals"}

    def __init__(self) -> None:
        self.should_fail = False

    async def get_fundamentals(self, symbol: str) -> FundamentalsData:
        if self.should_fail:
            raise RuntimeError("Simulated fundamentals outage")
        return FundamentalsData(
            symbol=symbol,
            name=f"{symbol} Inc.",
            sector="Technology",
            industry="Consumer Electronics",
            market_cap=3000000000000.0,
            pe_trailing=28.5,
            pe_forward=25.2,
            pb_ratio=42.1,
            profit_margin=0.26,
            roe=1.45,
            revenue_ttm=390000000000.0,
            eps_ttm=6.5,
            financials=[
                FinancialPeriodRow(
                    period="2025-09-30",
                    revenue=390000000000.0,
                    gross_profit=175000000000.0,
                    operating_income=120000000000.0,
                    net_income=98000000000.0,
                    eps=6.5,
                )
            ],
        )


class FakeSecProvider(SecFilingsProvider):
    name = "fake_sec"
    capabilities = {"sec"}

    def __init__(self) -> None:
        self.should_fail = False

    async def get_filings(
        self,
        symbol: str,
        forms: tuple[str, ...] = ("10-K", "10-Q", "8-K"),
        limit: int = 20,
    ) -> SecFilingsData:
        if self.should_fail:
            raise RuntimeError("SEC rate limited")
        return SecFilingsData(
            symbol=symbol,
            cik="0000320193",
            entity_name="Apple Inc.",
            filings=[
                SecFiling(
                    accession_number="0000320193-25-000079",
                    form="10-K",
                    filing_date="2025-11-01",
                    report_date="2025-09-27",
                    description="10-K Annual Report",
                    primary_document="aapl-20250927.htm",
                    url="https://www.sec.gov/Archives/edgar/data/320193/000032019325000079/aapl-20250927.htm",
                )
            ],
        )

    async def get_filing_excerpt(
        self,
        symbol: str,
        accession_number: str,
        primary_document: str,
        max_chars: int = 12000,
    ) -> SecExcerptData:
        return SecExcerptData(
            symbol=symbol,
            cik="0000320193",
            accession_number=accession_number,
            primary_document=primary_document,
            url="https://www.sec.gov/Archives/edgar/data/320193/000032019325000079/aapl-20250927.htm",
            text="Sample cleaned 10-K risk factors and MD&A excerpt.",
            truncated=False,
        )


class FakeMacroProvider(MacroProvider):
    name = "fake_macro"
    capabilities = {"macro"}

    async def get_macro(self) -> MacroData:
        return MacroData(
            indicators=[
                MacroIndicator(
                    series_id="DGS10",
                    name="US 10Y Treasury",
                    unit="%",
                    latest_value=4.25,
                    previous_value=4.20,
                    change=0.05,
                    date="2026-12-10",
                    history=[MacroPoint(date="2026-12-09", value=4.20), MacroPoint(date="2026-12-10", value=4.25)],
                )
            ]
        )


class FakeNewsProvider(NewsProvider):
    name = "fake_news"
    capabilities = {"news"}

    async def get_raw_news(self) -> list[RawNewsItem]:
        return [
            RawNewsItem(
                title="Federal Reserve signals steady rates ahead of December CPI print",
                url="https://example.com/fed-t1",
                source="FT Markets",
                tier=1,
                weight=1.0,
                published_at="2026-12-12T16:00:00Z",
                summary="Officials cited balanced inflation risks.",
            ),
            RawNewsItem(
                title="UPDATE 1-Federal Reserve signals steady rates ahead of December CPI",
                url="https://example.com/fed-t3",
                source="Yahoo Finance",
                tier=3,
                weight=0.7,
                published_at="2026-12-12T16:05:00Z",
                summary="Wire pickup.",
            ),
        ]


@pytest.fixture()
def temp_db(tmp_path: Path) -> Database:
    return Database(tmp_path / "test_opendesk.db", seed_watchlist=True)


@pytest.fixture()
def fake_providers() -> dict[str, object]:
    return {
        "scanner": FakeScannerProvider(),
        "market": FakeMarketProvider(),
        "fundamentals": FakeFundamentalsProvider(),
        "sec": FakeSecProvider(),
        "macro": FakeMacroProvider(),
        "news": FakeNewsProvider(),
    }


@pytest.fixture()
def api_client(tmp_path: Path, fake_providers: dict[str, object]):
    registry = ProviderRegistry()
    for p in fake_providers.values():
        registry.register(p)  # type: ignore[arg-type]

    cfg = Settings(
        opendesk_db_path=tmp_path / "api_test.db",
        ttls={
            "search": 600,
            "screener": 60,
            "asset": 60,
            "quote": 60,
            "chart_1D": 60,
            "chart_1W": 300,
            "chart_1M": 300,
            "chart_1Y": 3600,
            "chart_5Y": 3600,
            "fundamentals": 43200,
            "sec": 3600,
            "sec_excerpt": 86400,
            "macro": 300,
            "news": 300,
        },
    )
    app = create_app(settings=cfg, registry=registry, seed_watchlist=True)
    with TestClient(app) as client:
        yield client, fake_providers
