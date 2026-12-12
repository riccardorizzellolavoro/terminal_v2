"""FastAPI contract tests across all TradingView asset classes, screener, SEC, macro, watchlist, AI, and stale fallback."""

import httpx


def test_health_endpoint(api_client):
    client, _ = api_client
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["sqlite"] == "connected"
    assert "scanner" in body["providers"]
    assert body["watchlist_items"] >= 10


def test_symbol_search_and_resolve(api_client):
    client, _ = api_client

    search = client.get("/api/symbols/search?q=UCG")
    assert search.status_code == 200
    results = search.json()["data"]["results"]
    assert results[0]["tv_symbol"] == "MIL:UCG"
    assert results[0]["category"] == "STOCK"
    assert results[0]["yfinance_symbol"] == "UCG.MI"

    resolved = client.get("/api/symbols/resolve?q=EURUSD")
    assert resolved.status_code == 200
    assert resolved.json()["tv_symbol"] == "FX:EURUSD"
    assert resolved.json()["category"] == "FOREX"


def test_multi_asset_profiles_and_stale_fallback(api_client):
    client, providers = api_client

    for tv_sym, expected_cat in [
        ("NASDAQ:AAPL", "STOCK"),
        ("MIL:UCG", "STOCK"),
        ("BINANCE:BTCUSDT", "CRYPTO"),
        ("FX:EURUSD", "FOREX"),
        ("CME_MINI:ES1!", "FUTURES"),
        ("TVC:US10Y", "BOND"),
    ]:
        resp = client.get(f"/api/asset/{tv_sym}")
        assert resp.status_code == 200, f"Failed for {tv_sym}: {resp.text}"
        body = resp.json()
        assert body["data"]["symbol_info"]["tv_symbol"] == tv_sym
        assert body["data"]["symbol_info"]["category"] == expected_cat
        assert body["meta"]["stale"] is False

    # Simulate total upstream failure for BINANCE:BTCUSDT -> returns cached STALE snapshot!
    providers["scanner"].should_fail = True
    providers["market"].should_fail = True
    stale_resp = client.get("/api/asset/BINANCE:BTCUSDT?refresh=true")
    assert stale_resp.status_code == 200
    assert stale_resp.json()["meta"]["stale"] is True
    assert stale_resp.json()["data"]["symbol_info"]["tv_symbol"] == "BINANCE:BTCUSDT"


def test_screener_markets_and_stale_fallback(api_client):
    client, providers = api_client

    crypto_scan = client.get("/api/screener/crypto")
    assert crypto_scan.status_code == 200
    assert crypto_scan.json()["data"]["rows"][0]["tv_symbol"] == "BINANCE:BTCUSDT"

    italy_scan = client.get("/api/screener/italy")
    assert italy_scan.status_code == 200
    assert italy_scan.json()["data"]["rows"][0]["tv_symbol"] == "MIL:UCG"

    # Outage on cached screener serves STALE
    providers["scanner"].should_fail = True
    stale_scan = client.get("/api/screener/crypto?refresh=true")
    assert stale_scan.status_code == 200
    assert stale_scan.json()["meta"]["stale"] is True

    bad_market = client.get("/api/screener/mars")
    assert bad_market.status_code == 400


def test_sec_us_equity_vs_non_us_and_non_equity(api_client):
    client, _ = api_client

    # US equity -> EDGAR filings
    us_sec = client.get("/api/sec/NASDAQ:AAPL")
    assert us_sec.status_code == 200
    us_data = us_sec.json()["data"]
    assert us_data["sec_eligible"] is True
    assert us_data["filings"][0]["form"] == "10-K"

    # European stock -> graceful non-US overview (no error)
    eu_sec = client.get("/api/sec/MIL:UCG")
    assert eu_sec.status_code == 200
    eu_data = eu_sec.json()["data"]
    assert eu_data["sec_eligible"] is False
    assert eu_data["filings"] == []
    assert "MIL:UCG" in eu_data["asset_note"]
    assert eu_data["market_overview"]["price"] == 77.69

    # Crypto -> graceful non-equity overview
    fx_sec = client.get("/api/sec/FX:EURUSD")
    assert fx_sec.status_code == 200
    assert fx_sec.json()["data"]["sec_eligible"] is False


def test_macro_news_and_categorized_watchlist(api_client):
    client, _ = api_client

    macro = client.get("/api/macro")
    assert macro.status_code == 200
    macro_data = macro.json()["data"]
    assert len(macro_data["indicators"]) == 1
    assert any(b["tv_symbol"] == "TVC:US10Y" for b in macro_data["benchmarks"])

    news = client.get("/api/news")
    assert news.status_code == 200
    assert news.json()["data"]["total_deduplicated"] == 1

    # Filter watchlist by category
    crypto_wl = client.get("/api/watchlist?category=CRYPTO")
    assert crypto_wl.status_code == 200
    assert all(item["asset_class"] == "CRYPTO" for item in crypto_wl.json())

    # Add & delete new asset
    added = client.post("/api/watchlist", json={"symbol": "COMEX:SI1!"})
    assert added.status_code == 201
    assert added.json()["symbol"] == "COMEX:SI1!"
    assert added.json()["asset_class"] == "FUTURES"

    deleted = client.delete("/api/watchlist/COMEX:SI1!")
    assert deleted.status_code == 200


def test_ai_analyst_across_asset_classes(api_client, monkeypatch):
    client, _ = api_client

    no_key = client.post(
        "/api/ai/analyze",
        json={"question": "Summarize setup", "ticker": "BINANCE:BTCUSDT", "category": "CRYPTO"},
    )
    assert no_key.status_code == 400

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "BINANCE:BTCUSDT RSI is 33.3 (oversold zone)."}}]},
        )

    transport = httpx.MockTransport(handler)
    orig_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **kw: orig_client(*a, transport=transport, **kw))

    res = client.post(
        "/api/ai/analyze",
        json={
            "question": "Check RSI",
            "ticker": "BINANCE:BTCUSDT",
            "category": "CRYPTO",
            "provider": "openai",
            "api_key": "sk-test",
            "context": {
                "asset_profile": {"price": 48088.29},
                "technicals": {"rsi": 33.3, "rating_label": "SELL"},
            },
        },
    )
    assert res.status_code == 200
    assert set(res.json()["context_sources_used"]) == {"asset_profile", "technicals"}
