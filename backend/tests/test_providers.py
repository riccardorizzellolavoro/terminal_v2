"""Unit tests for SEC EDGAR, FRED CSV, CoinGecko, and yfinance helper parsing."""

import asyncio
import math

import httpx
import pytest

from app.models.market import OHLCVBar
from app.providers.coingecko_provider import CoinGeckoProvider
from app.providers.fred_provider import FredMacroProvider, compute_cpi_yoy, parse_fred_csv
from app.providers.rss_news_provider import parse_rss_or_atom
from app.providers.sec_edgar_provider import SecEdgarProvider
from app.providers.yfinance_provider import clean_float, compute_sma


def test_yfinance_clean_float_and_sma():
    assert clean_float(float("nan")) is None
    assert clean_float(float("inf")) is None
    assert clean_float(123.45678, decimals=2) == 123.46

    bars = [
        OHLCVBar(time=f"2026-01-{i+1:02d}", open=10.0, high=11.0, low=9.0, close=float(i + 1), volume=100)
        for i in range(5)
    ]
    sma3 = compute_sma(bars, 3)
    assert len(sma3) == 3
    assert math.isclose(sma3[0].value, 2.0)
    assert math.isclose(sma3[-1].value, 4.0)


def test_fred_csv_parsing_and_cpi_yoy():
    csv_sample = "DATE,DGS10\n2026-12-01,4.15\n2026-12-02,.\n2026-12-03,4.22\n"
    pts = parse_fred_csv(csv_sample)
    assert len(pts) == 2
    assert pts[0].value == 4.15
    assert pts[1].value == 4.22

    # 13 monthly points rising from 100 to 103 -> 3.0% YoY
    cpi_pts = parse_fred_csv(
        "DATE,CPIAUCSL\n" + "\n".join(f"2025-{m:02d}-01,100.0" for m in range(1, 13)) + "\n2026-01-01,103.0\n"
    )
    yoy = compute_cpi_yoy(cpi_pts)
    assert len(yoy) == 1
    assert yoy[0].value == 3.0


def test_sec_edgar_user_agent_and_url_generation(monkeypatch):
    seen_user_agents: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_user_agents.append(request.headers.get("User-Agent", ""))
        if "company_tickers.json" in str(request.url):
            return httpx.Response(
                200,
                json={"0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."}},
            )
        if "CIK0000320193.json" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "name": "Apple Inc.",
                    "filings": {
                        "recent": {
                            "accessionNumber": ["0000320193-25-000079", "0000320193-25-000010"],
                            "form": ["10-K", "4"],
                            "filingDate": ["2025-11-01", "2025-10-15"],
                            "reportDate": ["2025-09-27", "2025-10-14"],
                            "primaryDocument": ["aapl-10k.htm", "form4.xml"],
                            "primaryDocDescription": ["10-K", "Form 4"],
                        }
                    },
                },
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    orig_client = httpx.AsyncClient

    def mocked_client(*args, **kwargs):
        kwargs["transport"] = transport
        return orig_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", mocked_client)

    provider = SecEdgarProvider(user_agent="OpenDeskTest/1.0 (qa@opendesk.local)")
    filings_data = asyncio.run(provider.get_filings("AAPL", forms=("10-K", "10-Q", "8-K")))

    assert filings_data.cik == "0000320193"
    assert len(filings_data.filings) == 1
    assert filings_data.filings[0].form == "10-K"
    assert filings_data.filings[0].url == "https://www.sec.gov/Archives/edgar/data/320193/000032019325000079/aapl-10k.htm"
    assert all(ua == "OpenDeskTest/1.0 (qa@opendesk.local)" for ua in seen_user_agents)


def test_coingecko_chart_parsing(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        if "/ohlc" in str(request.url):
            return httpx.Response(
                200,
                json=[
                    [1700000000000, 90000, 91000, 89500, 90500],
                    [1700086400000, 90500, 92000, 90000, 91800],
                ],
            )
        if "/simple/price" in str(request.url):
            return httpx.Response(
                200,
                json={"bitcoin": {"usd": 91800, "usd_24h_change": 1.44, "usd_24h_vol": 25000000000}},
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    orig_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **kw: orig_client(*a, transport=transport, **kw))

    provider = CoinGeckoProvider()
    chart = asyncio.run(provider.get_chart("BTC-USD", "1M"))
    assert chart.asset_class == "crypto"
    assert len(chart.bars) == 2
    assert chart.quote.price == 91800.0


def test_fred_provider_computes_2s10s_spread(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        sid = request.url.params.get("id")
        if sid == "DGS10":
            return httpx.Response(200, text="DATE,DGS10\n2026-12-09,4.20\n2026-12-10,4.30\n")
        if sid == "DGS2":
            return httpx.Response(200, text="DATE,DGS2\n2026-12-09,4.10\n2026-12-10,4.12\n")
        if sid == "DFF":
            return httpx.Response(200, text="DATE,DFF\n2026-12-09,4.58\n2026-12-10,4.58\n")
        if sid == "CPIAUCSL":
            rows = "\n".join(f"2025-{m:02d}-01,300.0" for m in range(1, 13)) + "\n2026-01-01,309.0\n"
            return httpx.Response(200, text="DATE,CPIAUCSL\n" + rows)
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    orig_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **kw: orig_client(*a, transport=transport, **kw))

    macro = asyncio.run(FredMacroProvider().get_macro())
    by_id = {ind.series_id: ind for ind in macro.indicators}
    assert "DGS10" in by_id
    assert "DGS2" in by_id
    assert "T10Y2Y" in by_id
    assert math.isclose(by_id["T10Y2Y"].latest_value, 0.18)
    assert math.isclose(by_id["CPI_YOY"].latest_value, 3.0)


def test_rss_and_atom_parsing():
    rss = """<?xml version="1.0"?>
    <rss version="2.0"><channel>
      <item>
        <title>Fed holds rates &amp; eyes inflation</title>
        <link>https://example.com/1</link>
        <pubDate>Sat, 12 Dec 2026 14:00:00 GMT</pubDate>
        <description>&lt;p&gt;Central bank commentary.&lt;/p&gt;</description>
      </item>
    </channel></rss>"""
    items = parse_rss_or_atom(rss, source="CNBC", tier=1, weight=1.0)
    assert len(items) == 1
    assert items[0].title == "Fed holds rates & eyes inflation"
    assert items[0].summary == "Central bank commentary."
