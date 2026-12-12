"""Unit tests for universal TradingView EXCHANGE:SYMBOL normalization across all asset classes."""

from app.symbols.normalizer import (
    lookup_symbol_mapping,
    normalize_tv_symbol,
    save_symbol_mapping,
)


def test_global_stocks_and_etfs():
    us = normalize_tv_symbol("NASDAQ:AAPL")
    assert us.category == "STOCK"
    assert us.yfinance_symbol == "AAPL"
    assert us.sec_eligible is True

    jpm = normalize_tv_symbol("NYSE:JPM")
    assert jpm.sec_eligible is True
    assert jpm.yfinance_symbol == "JPM"

    eu_it = normalize_tv_symbol("MIL:UCG")
    assert eu_it.category == "STOCK"
    assert eu_it.yfinance_symbol == "UCG.MI"
    assert eu_it.sec_eligible is False

    eu_de = normalize_tv_symbol("XETR:SAP")
    assert eu_de.yfinance_symbol == "SAP.DE"
    assert eu_de.sec_eligible is False

    uk = normalize_tv_symbol("LSE:AZN")
    assert uk.yfinance_symbol == "AZN.L"

    jp = normalize_tv_symbol("TSE:7203")
    assert jp.yfinance_symbol == "7203.T"

    etf = normalize_tv_symbol("AMEX:SPY", tv_type="fund")
    assert etf.category == "ETF"
    assert etf.sec_eligible is False


def test_crypto_forex_futures_indices_bonds_cfd_economy():
    btc = normalize_tv_symbol("BINANCE:BTCUSDT")
    assert btc.category == "CRYPTO"
    assert btc.yfinance_symbol == "BTC-USD"
    assert btc.coingecko_id == "bitcoin"
    assert btc.sec_eligible is False

    eth = normalize_tv_symbol("COINBASE:ETHUSD")
    assert eth.category == "CRYPTO"
    assert eth.yfinance_symbol == "ETH-USD"
    assert eth.coingecko_id == "ethereum"

    fx = normalize_tv_symbol("FX:EURUSD")
    assert fx.category == "FOREX"
    assert fx.yfinance_symbol == "EURUSD=X"

    usdjpy = normalize_tv_symbol("OANDA:USDJPY")
    assert usdjpy.category == "FOREX"
    assert usdjpy.yfinance_symbol == "USDJPY=X"

    es = normalize_tv_symbol("CME_MINI:ES1!")
    assert es.category == "FUTURES"
    assert es.yfinance_symbol == "ES=F"

    gold = normalize_tv_symbol("COMEX:GC1!")
    assert gold.category == "FUTURES"
    assert gold.yfinance_symbol == "GC=F"

    spx = normalize_tv_symbol("SP:SPX")
    assert spx.category == "INDEX"
    assert spx.yfinance_symbol == "^GSPC"

    bond = normalize_tv_symbol("TVC:US10Y")
    assert bond.category == "BOND"
    assert bond.yfinance_symbol == "^TNX"

    cfd = normalize_tv_symbol("OANDA:SPX500USD", tv_type="cfd")
    assert cfd.category == "CFD"

    econ = normalize_tv_symbol("ECONOMICS:USCPI")
    assert econ.category == "ECONOMY"


def test_bare_shortcuts_and_sqlite_persistence(temp_db):
    assert normalize_tv_symbol("EURUSD").tv_symbol == "FX:EURUSD"
    assert normalize_tv_symbol("BTCUSDT").tv_symbol == "BINANCE:BTCUSDT"
    assert normalize_tv_symbol("ES1!").tv_symbol == "CME_MINI:ES1!"
    assert normalize_tv_symbol("UCG").tv_symbol == "MIL:UCG"

    info = normalize_tv_symbol("MIL:UCG", description="UniCredit S.p.A.")
    save_symbol_mapping(temp_db, info)
    found = lookup_symbol_mapping(temp_db, "UCG")
    assert found is not None
    assert found.tv_symbol == "MIL:UCG"
    assert found.yfinance_symbol == "UCG.MI"
