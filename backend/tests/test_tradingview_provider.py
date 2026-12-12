"""Mocked httpx unit tests for TradingViewScannerProvider across markets."""

import asyncio
import httpx

from app.providers.tradingview_provider import TradingViewScannerProvider, compute_rating_label


def test_rating_labels():
    assert compute_rating_label(0.6) == "STRONG BUY"
    assert compute_rating_label(0.2) == "BUY"
    assert compute_rating_label(0.0) == "NEUTRAL"
    assert compute_rating_label(-0.2) == "SELL"
    assert compute_rating_label(-0.7) == "STRONG SELL"
    assert compute_rating_label(None) == "NEUTRAL"


def test_tradingview_symbol_search_strips_html(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "symbols": [
                    {
                        "symbol": "<em>UCG</em>",
                        "description": "<em>UniCredit</em> S.p.A.",
                        "type": "stock",
                        "exchange": "MIL",
                    },
                    {
                        "symbol": "BTCUSDT",
                        "description": "Bitcoin / Tether",
                        "type": "spot",
                        "exchange": "BINANCE",
                    },
                ]
            },
        )

    transport = httpx.MockTransport(handler)
    orig_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **kw: orig_client(*a, transport=transport, **kw))

    provider = TradingViewScannerProvider()
    results = asyncio.run(provider.search_symbols("UCG"))
    assert len(results) == 2
    assert results[0].tv_symbol == "MIL:UCG"
    assert results[0].description == "UniCredit S.p.A."
    assert results[0].yfinance_symbol == "UCG.MI"
    assert results[1].category == "CRYPTO"


def test_tradingview_scan_market_and_global_snapshot(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        if "/crypto/scan" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "totalCount": 5000,
                    "data": [
                        {
                            "s": "BINANCE:BTCUSDT",
                            "d": [
                                "BTCUSDT",
                                "Bitcoin / Tether",
                                "spot",
                                "BINANCE",
                                "USDT",
                                48000.0,
                                1000.0,
                                2.13,
                                47000.0,
                                48500.0,
                                46900.0,
                                32000.0,
                                58.2,
                                410.0,
                                350.0,
                                0.55,
                                46000.0,
                                44000.0,
                                None,
                                None,
                                69000.0,
                                35000.0,
                                3.1,
                            ],
                        }
                    ],
                },
            )
        if "/global/scan" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "totalCount": 2,
                    "data": [
                        {
                            "s": "FX:EURUSD",
                            "d": [
                                "EURUSD",
                                "Euro / US Dollar",
                                "forex",
                                "FX",
                                "USD",
                                1.0785,
                                0.002,
                                0.19,
                                1.076,
                                1.08,
                                1.075,
                                0.0,
                                35.0,
                                -0.002,
                                -0.001,
                                -0.4,
                                1.08,
                                1.09,
                                None,
                                None,
                                1.12,
                                1.04,
                                0.8,
                            ],
                        },
                        {
                            "s": "CME_MINI:ES1!",
                            "d": [
                                "ES1!",
                                "E-mini S&P 500",
                                "futures",
                                "CME_MINI",
                                "USD",
                                7068.75,
                                15.75,
                                0.22,
                                7050.0,
                                7080.0,
                                7040.0,
                                120000.0,
                                44.0,
                                -5.0,
                                -2.0,
                                -0.6,
                                7100.0,
                                7000.0,
                                None,
                                None,
                                7500.0,
                                6200.0,
                                1.5,
                            ],
                        },
                    ],
                },
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    orig_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **kw: orig_client(*a, transport=transport, **kw))

    provider = TradingViewScannerProvider()
    screener = asyncio.run(provider.scan_market("crypto"))
    assert screener.total_count == 5000
    assert screener.rows[0].tv_symbol == "BINANCE:BTCUSDT"
    assert screener.rows[0].rating_label == "STRONG BUY"

    snaps = asyncio.run(provider.get_symbols_snapshot(["FX:EURUSD", "CME_MINI:ES1!"]))
    assert snaps["FX:EURUSD"]["category"] == "FOREX"
    assert snaps["CME_MINI:ES1!"]["category"] == "FUTURES"
    assert snaps["CME_MINI:ES1!"]["rating_label"] == "STRONG SELL"
