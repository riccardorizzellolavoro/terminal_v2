"""Universal EXCHANGE:SYMBOL parser, category classifier, and multi-provider mapper."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel

from app.db import Database, utc_now_iso


AssetCategory = Literal[
    "STOCK",
    "ETF",
    "CRYPTO",
    "FOREX",
    "FUTURES",
    "INDEX",
    "BOND",
    "CFD",
    "ECONOMY",
]

US_EQUITY_EXCHANGES = {"NASDAQ", "NYSE", "AMEX", "ARCA", "BATS", "OTC"}

EXCHANGE_TO_YF_SUFFIX: dict[str, str] = {
    "NASDAQ": "",
    "NYSE": "",
    "AMEX": "",
    "ARCA": "",
    "BATS": "",
    "OTC": "",
    "MIL": ".MI",
    "XETR": ".DE",
    "FWB": ".DE",
    "LSE": ".L",
    "TSE": ".T",
    "EURONEXT": ".PA",
    "EPA": ".PA",
    "AMS": ".AS",
    "SIX": ".SW",
    "BME": ".MC",
    "TSX": ".TO",
    "HKEX": ".HK",
    "ASX": ".AX",
    "NSE": ".NS",
}

CRYPTO_EXCHANGES = {
    "BINANCE",
    "COINBASE",
    "BYBIT",
    "KRAKEN",
    "BITSTAMP",
    "OKX",
    "KUCOIN",
    "CRYPTO",
    "GEMINI",
}

FOREX_EXCHANGES = {"FX", "FX_IDC", "SAXO", "FOREXCOM", "ICE"}

FUTURES_EXCHANGES = {
    "CME",
    "CME_MINI",
    "COMEX",
    "NYMEX",
    "CBOT",
    "CBOT_MINI",
    "EUREX",
    "ICEUS",
    "ICEEUR",
}

SPECIAL_YF_MAP: dict[str, str] = {
    "SP:SPX": "^GSPC",
    "NASDAQ:NDX": "^NDX",
    "DJ:DJI": "^DJI",
    "TVC:DXY": "DX-Y.NYB",
    "TVC:NI225": "^N225",
    "INDEX:FTSEMIB": "FTSEMIB.MI",
    "TVC:VIX": "^VIX",
    "TVC:US10Y": "^TNX",
    "TVC:GOLD": "GC=F",
    "TVC:SILVER": "SI=F",
    "TVC:USOIL": "CL=F",
    "CME_MINI:ES1!": "ES=F",
    "CME_MINI:NQ1!": "NQ=F",
    "COMEX:GC1!": "GC=F",
    "COMEX:SI1!": "SI=F",
    "NYMEX:CL1!": "CL=F",
    "NYMEX:NG1!": "NG=F",
    "CBOT:ZC1!": "ZC=F",
    "CBOT:ZW1!": "ZW=F",
    "CBOT:ZS1!": "ZS=F",
}

COINGECKO_BASE_IDS: dict[str, str] = {
    "BTC": "bitcoin",
    "ETH": "ethereum",
    "SOL": "solana",
    "XRP": "ripple",
    "DOGE": "dogecoin",
    "ADA": "cardano",
    "AVAX": "avalanche-2",
    "LINK": "chainlink",
    "BNB": "binancecoin",
    "DOT": "polkadot",
    "MATIC": "matic-network",
    "LTC": "litecoin",
}

BARE_SYMBOL_SHORTCUTS: dict[str, tuple[str, AssetCategory, str]] = {
    "AAPL": ("NASDAQ:AAPL", "STOCK", "Apple Inc."),
    "MSFT": ("NASDAQ:MSFT", "STOCK", "Microsoft Corp."),
    "NVDA": ("NASDAQ:NVDA", "STOCK", "NVIDIA Corp."),
    "AMZN": ("NASDAQ:AMZN", "STOCK", "Amazon.com Inc."),
    "GOOGL": ("NASDAQ:GOOGL", "STOCK", "Alphabet Inc."),
    "META": ("NASDAQ:META", "STOCK", "Meta Platforms Inc."),
    "TSLA": ("NASDAQ:TSLA", "STOCK", "Tesla Inc."),
    "JPM": ("NYSE:JPM", "STOCK", "JPMorgan Chase & Co."),
    "SPY": ("AMEX:SPY", "ETF", "SPDR S&P 500 ETF Trust"),
    "QQQ": ("NASDAQ:QQQ", "ETF", "Invesco QQQ Trust"),
    "UCG": ("MIL:UCG", "STOCK", "UniCredit S.p.A."),
    "SAP": ("XETR:SAP", "STOCK", "SAP SE"),
    "AZN": ("LSE:AZN", "STOCK", "AstraZeneca PLC"),
    "7203": ("TSE:7203", "STOCK", "Toyota Motor Corp."),
    "BTC": ("BINANCE:BTCUSDT", "CRYPTO", "Bitcoin / Tether"),
    "BTCUSDT": ("BINANCE:BTCUSDT", "CRYPTO", "Bitcoin / Tether"),
    "BTC-USD": ("COINBASE:BTCUSD", "CRYPTO", "Bitcoin / USD"),
    "BTCUSD": ("COINBASE:BTCUSD", "CRYPTO", "Bitcoin / USD"),
    "ETH": ("COINBASE:ETHUSD", "CRYPTO", "Ethereum / USD"),
    "ETHUSDT": ("BINANCE:ETHUSDT", "CRYPTO", "Ethereum / Tether"),
    "ETH-USD": ("COINBASE:ETHUSD", "CRYPTO", "Ethereum / USD"),
    "ETHUSD": ("COINBASE:ETHUSD", "CRYPTO", "Ethereum / USD"),
    "SOL": ("BYBIT:SOLUSDT", "CRYPTO", "Solana / Tether"),
    "SOLUSDT": ("BYBIT:SOLUSDT", "CRYPTO", "Solana / Tether"),
    "SOL-USD": ("COINBASE:SOLUSD", "CRYPTO", "Solana / USD"),
    "EURUSD": ("FX:EURUSD", "FOREX", "Euro / US Dollar"),
    "USDJPY": ("OANDA:USDJPY", "FOREX", "US Dollar / Japanese Yen"),
    "GBPUSD": ("FX:GBPUSD", "FOREX", "British Pound / US Dollar"),
    "USDCHF": ("FX:USDCHF", "FOREX", "US Dollar / Swiss Franc"),
    "SPX": ("SP:SPX", "INDEX", "S&P 500 Index"),
    "NDX": ("NASDAQ:NDX", "INDEX", "Nasdaq 100 Index"),
    "DXY": ("TVC:DXY", "INDEX", "US Dollar Index"),
    "NI225": ("TVC:NI225", "INDEX", "Nikkei 225 Index"),
    "FTSEMIB": ("INDEX:FTSEMIB", "INDEX", "FTSE MIB Index"),
    "ES1!": ("CME_MINI:ES1!", "FUTURES", "E-mini S&P 500 Futures"),
    "NQ1!": ("CME_MINI:NQ1!", "FUTURES", "E-mini Nasdaq-100 Futures"),
    "GC1!": ("COMEX:GC1!", "FUTURES", "Gold Futures"),
    "CL1!": ("NYMEX:CL1!", "FUTURES", "WTI Crude Oil Futures"),
    "ZC1!": ("CBOT:ZC1!", "FUTURES", "Corn Futures"),
    "US10Y": ("TVC:US10Y", "BOND", "US 10-Year Treasury Yield"),
    "US02Y": ("TVC:US02Y", "BOND", "US 2-Year Treasury Yield"),
    "DE10Y": ("TVC:DE10Y", "BOND", "Germany 10-Year Bund Yield"),
    "IT10Y": ("TVC:IT10Y", "BOND", "Italy 10-Year BTP Yield"),
    "JP10Y": ("TVC:JP10Y", "BOND", "Japan 10-Year JGB Yield"),
    "SPX500USD": ("OANDA:SPX500USD", "CFD", "S&P 500 CFD"),
    "USCPI": ("ECONOMICS:USCPI", "ECONOMY", "US Consumer Price Index"),
    "EUIR": ("ECONOMICS:EUIR", "ECONOMY", "Euro Area Interest Rate"),
}


class SymbolInfo(BaseModel):
    """Canonical normalized symbol metadata across TradingView and fallback providers."""

    tv_symbol: str
    exchange: str
    ticker: str
    category: AssetCategory
    description: str | None = None
    yfinance_symbol: str | None = None
    coingecko_id: str | None = None
    sec_eligible: bool = False


def clean_raw_symbol(raw: str) -> str:
    """Validate and uppercase an input symbol or EXCHANGE:SYMBOL token."""
    cleaned = re.sub(r"[^A-Za-z0-9._\-!^=/:]", "", raw.strip().upper())
    if not cleaned:
        raise ValueError("Symbol cannot be empty")
    return cleaned


def map_tv_type_to_category(
    tv_type: str | None,
    exchange: str,
    ticker: str,
) -> AssetCategory:
    """Classify a symbol using TradingView's type field plus exchange/ticker heuristics."""
    t = (tv_type or "").strip().lower()
    ex = exchange.strip().upper()
    tk = ticker.strip().upper()

    if t in ("fund", "etf", "dr") or (ex == "AMEX" and tk in ("SPY", "IWM", "DIA", "QQQ")):
        return "ETF"
    if t in ("stock", "dr"):
        return "STOCK"
    if t in ("crypto", "spot", "swap") or ex in CRYPTO_EXCHANGES:
        return "CRYPTO"
    if t == "forex" or ex in FOREX_EXCHANGES:
        return "FOREX"
    if t == "futures" or ex in FUTURES_EXCHANGES or tk.endswith("!"):
        return "FUTURES"
    if t == "bond" or (ex == "TVC" and re.match(r"^[A-Z]{2}\d{2}Y$", tk)):
        return "BOND"
    if t == "index" or ex in ("SP", "INDEX", "DJ"):
        return "INDEX"
    if t == "cfd":
        return "CFD"
    if t in ("economic", "economy") or ex == "ECONOMICS":
        return "ECONOMY"

    if ex == "OANDA":
        return "FOREX" if len(tk) == 6 and tk.isalpha() else "CFD"
    if ex == "TVC":
        return "INDEX"
    return "STOCK"


def _extract_crypto_base(ticker: str) -> str | None:
    tk = ticker.upper().replace("-", "")
    for quote in ("USDT", "USDC", "BUSD", "USD", "EUR"):
        if tk.endswith(quote) and len(tk) > len(quote):
            return tk[: -len(quote)]
    if tk in COINGECKO_BASE_IDS:
        return tk
    return None


def to_coingecko_id(ticker: str, category: AssetCategory = "CRYPTO") -> str | None:
    if category != "CRYPTO":
        return None
    base = _extract_crypto_base(ticker)
    return COINGECKO_BASE_IDS.get(base or "")


def to_yfinance_symbol(exchange: str, ticker: str, category: AssetCategory) -> str | None:
    """Map canonical TradingView EXCHANGE:SYMBOL to yfinance symbol notation."""
    tv_sym = f"{exchange}:{ticker}" if exchange else ticker
    if tv_sym in SPECIAL_YF_MAP:
        return SPECIAL_YF_MAP[tv_sym]

    ex = exchange.upper()
    tk = ticker.upper()

    if category == "CRYPTO":
        base = _extract_crypto_base(tk)
        return f"{base}-USD" if base else None

    if category == "FOREX":
        clean_fx = tk.replace("/", "").replace("-", "")
        if len(clean_fx) == 6 and clean_fx.isalpha():
            return f"{clean_fx}=X"
        return None

    if category == "FUTURES":
        root = re.sub(r"\d*!$", "", tk)
        return f"{root}=F" if root else None

    if category in ("STOCK", "ETF"):
        if ex in EXCHANGE_TO_YF_SUFFIX:
            return f"{tk}{EXCHANGE_TO_YF_SUFFIX[ex]}"
        return tk

    if category == "INDEX":
        return f"^{tk}" if not tk.startswith("^") else tk

    return None


def is_sec_eligible(exchange: str, category: AssetCategory) -> bool:
    """SEC EDGAR filings apply to US-listed operating stocks (not crypto, FX, futures, EU/Asia stocks)."""
    return category == "STOCK" and exchange.upper() in US_EQUITY_EXCHANGES


def normalize_tv_symbol(
    raw: str,
    *,
    tv_type: str | None = None,
    description: str | None = None,
    category_override: AssetCategory | None = None,
) -> SymbolInfo:
    """Normalize an EXCHANGE:SYMBOL or bare ticker into a canonical SymbolInfo."""
    cleaned = clean_raw_symbol(raw)

    if ":" in cleaned:
        exchange, ticker = cleaned.split(":", 1)
        exchange = exchange.strip().upper()
        ticker = ticker.strip().upper()
        if not exchange or not ticker:
            raise ValueError(f"Invalid EXCHANGE:SYMBOL format: {raw}")
        category = category_override or map_tv_type_to_category(tv_type, exchange, ticker)
        tv_symbol = f"{exchange}:{ticker}"
        desc = description or (
            BARE_SYMBOL_SHORTCUTS[ticker][2]
            if ticker in BARE_SYMBOL_SHORTCUTS and BARE_SYMBOL_SHORTCUTS[ticker][0] == tv_symbol
            else None
        )
    else:
        if cleaned in BARE_SYMBOL_SHORTCUTS:
            tv_symbol, shortcut_cat, shortcut_desc = BARE_SYMBOL_SHORTCUTS[cleaned]
            exchange, ticker = tv_symbol.split(":", 1)
            category = category_override or (
                map_tv_type_to_category(tv_type, exchange, ticker) if tv_type else shortcut_cat
            )
            desc = description or shortcut_desc
        else:
            # Sensible default for bare US tickers
            exchange = "NASDAQ"
            ticker = cleaned
            tv_symbol = f"{exchange}:{ticker}"
            category = category_override or map_tv_type_to_category(tv_type, exchange, ticker)
            desc = description

    return SymbolInfo(
        tv_symbol=tv_symbol,
        exchange=exchange,
        ticker=ticker,
        category=category,
        description=desc,
        yfinance_symbol=to_yfinance_symbol(exchange, ticker, category),
        coingecko_id=to_coingecko_id(ticker, category),
        sec_eligible=is_sec_eligible(exchange, category),
    )


def save_symbol_mapping(db: Database, info: SymbolInfo) -> None:
    """Persist resolved symbol mapping into SQLite symbol_mappings."""
    now = utc_now_iso()
    with db._lock:
        with db.connection() as conn:
            conn.execute(
                """
                INSERT INTO symbol_mappings (
                    tv_symbol, exchange, ticker, category, description,
                    yfinance_symbol, coingecko_id, sec_eligible, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(tv_symbol) DO UPDATE SET
                    exchange = excluded.exchange,
                    ticker = excluded.ticker,
                    category = excluded.category,
                    description = COALESCE(excluded.description, symbol_mappings.description),
                    yfinance_symbol = COALESCE(excluded.yfinance_symbol, symbol_mappings.yfinance_symbol),
                    coingecko_id = COALESCE(excluded.coingecko_id, symbol_mappings.coingecko_id),
                    sec_eligible = excluded.sec_eligible,
                    updated_at = excluded.updated_at
                """,
                (
                    info.tv_symbol,
                    info.exchange,
                    info.ticker,
                    info.category,
                    info.description,
                    info.yfinance_symbol,
                    info.coingecko_id,
                    1 if info.sec_eligible else 0,
                    now,
                ),
            )


def lookup_symbol_mapping(db: Database, query: str) -> SymbolInfo | None:
    """Look up an exact EXCHANGE:SYMBOL or bare ticker in SQLite symbol_mappings."""
    cleaned = clean_raw_symbol(query)
    with db.connection() as conn:
        if ":" in cleaned:
            row = conn.execute(
                "SELECT * FROM symbol_mappings WHERE tv_symbol = ?",
                (cleaned,),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT * FROM symbol_mappings WHERE ticker = ? ORDER BY updated_at DESC LIMIT 1",
                (cleaned,),
            ).fetchone()

    if row is None:
        return None
    return SymbolInfo(
        tv_symbol=row["tv_symbol"],
        exchange=row["exchange"],
        ticker=row["ticker"],
        category=row["category"],
        description=row["description"],
        yfinance_symbol=row["yfinance_symbol"],
        coingecko_id=row["coingecko_id"],
        sec_eligible=bool(row["sec_eligible"]),
    )
