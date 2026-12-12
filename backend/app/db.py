"""SQLite database initialization, WAL setup, v1->v2 migration, and connection helper."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import threading
from typing import Iterator

DEFAULT_WATCHLIST = [
    ("NASDAQ:AAPL", "NASDAQ", "AAPL", "STOCK", "Apple Inc."),
    ("MIL:UCG", "MIL", "UCG", "STOCK", "UniCredit S.p.A."),
    ("AMEX:SPY", "AMEX", "SPY", "ETF", "SPDR S&P 500 ETF"),
    ("BINANCE:BTCUSDT", "BINANCE", "BTCUSDT", "CRYPTO", "Bitcoin / Tether"),
    ("COINBASE:ETHUSD", "COINBASE", "ETHUSD", "CRYPTO", "Ethereum / USD"),
    ("FX:EURUSD", "FX", "EURUSD", "FOREX", "Euro / US Dollar"),
    ("CME_MINI:ES1!", "CME_MINI", "ES1!", "FUTURES", "E-mini S&P 500 Futures"),
    ("COMEX:GC1!", "COMEX", "GC1!", "FUTURES", "Gold Futures"),
    ("TVC:US10Y", "TVC", "US10Y", "BOND", "US 10Y Treasury Yield"),
    ("TVC:DXY", "TVC", "DXY", "INDEX", "US Dollar Index"),
]

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS cache_entries (
    cache_key     TEXT PRIMARY KEY,
    category      TEXT NOT NULL,
    provider      TEXT NOT NULL,
    payload_json  TEXT NOT NULL,
    content_hash  TEXT NOT NULL,
    fetched_at    TEXT NOT NULL,
    expires_at    TEXT NOT NULL,
    last_error    TEXT
);
CREATE INDEX IF NOT EXISTS idx_cache_category ON cache_entries(category);

CREATE TABLE IF NOT EXISTS snapshot_history (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    cache_key     TEXT NOT NULL,
    category      TEXT NOT NULL,
    provider      TEXT NOT NULL,
    payload_json  TEXT NOT NULL,
    content_hash  TEXT NOT NULL,
    captured_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_snapshot_key_time ON snapshot_history(cache_key, captured_at DESC);

CREATE TABLE IF NOT EXISTS symbol_mappings (
    tv_symbol        TEXT PRIMARY KEY,
    exchange         TEXT NOT NULL,
    ticker           TEXT NOT NULL,
    category         TEXT NOT NULL,
    description      TEXT,
    yfinance_symbol  TEXT,
    coingecko_id     TEXT,
    sec_eligible     INTEGER NOT NULL DEFAULT 0,
    updated_at       TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_symbol_ticker ON symbol_mappings(ticker);

CREATE TABLE IF NOT EXISTS watchlist_items (
    symbol        TEXT PRIMARY KEY,
    exchange      TEXT NOT NULL DEFAULT '',
    ticker        TEXT NOT NULL DEFAULT '',
    asset_class   TEXT NOT NULL DEFAULT 'STOCK',
    label         TEXT,
    sort_order    INTEGER NOT NULL DEFAULT 0,
    added_at      TEXT NOT NULL
);
"""


def utc_now_iso() -> str:
    """Return current UTC time as ISO-8601 string with Z suffix."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class Database:
    """Thread-safe SQLite database wrapper with deterministic WAL setup and v1->v2 migration."""

    def __init__(self, db_path: Path, seed_watchlist: bool = True) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.init_schema(seed_watchlist=seed_watchlist)

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        """Yield a SQLite connection in WAL mode and close it deterministically."""
        conn = sqlite3.connect(str(self.db_path), timeout=15.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA foreign_keys=ON;")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_schema(self, seed_watchlist: bool = True) -> None:
        """Create required tables, migrate legacy v1 watchlist_items if needed, and seed defaults."""
        with self._lock:
            with self.connection() as conn:
                conn.executescript(SCHEMA_SQL)

                cols = {
                    row["name"]
                    for row in conn.execute("PRAGMA table_info(watchlist_items)").fetchall()
                }
                if "exchange" not in cols or "ticker" not in cols:
                    conn.execute("DROP TABLE watchlist_items")
                    conn.executescript(SCHEMA_SQL)

                if seed_watchlist:
                    count = conn.execute("SELECT COUNT(*) FROM watchlist_items").fetchone()[0]
                    if count == 0:
                        now = utc_now_iso()
                        conn.executemany(
                            """
                            INSERT INTO watchlist_items (symbol, exchange, ticker, asset_class, label, sort_order, added_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                            """,
                            [
                                (symbol, exchange, ticker, asset_class, label, idx, now)
                                for idx, (symbol, exchange, ticker, asset_class, label) in enumerate(DEFAULT_WATCHLIST)
                            ],
                        )
