# OpenDesk Terminal

Local-first, modular, Bloomberg-inspired Web-TUI personal financial terminal with **full TradingView multi-market coverage** (Global Stocks, ETFs, Crypto, Forex, Indices, Futures, Bonds, CFDs, Economy).

## Quick Start

### Windows (PowerShell)
```powershell
.\dev.ps1
```

### Linux / macOS
```bash
./dev.sh
```

Then open **http://localhost:3000**.

## Supported Multi-Market Notation
- **Global Stocks & ETFs:** `NASDAQ:AAPL`, `NYSE:JPM`, `MIL:UCG`, `XETR:SAP`, `LSE:AZN`, `TSE:7203`, `AMEX:SPY`
- **Crypto:** `BINANCE:BTCUSDT`, `COINBASE:ETHUSD`, `BYBIT:SOLUSDT`
- **Forex:** `FX:EURUSD`, `OANDA:USDJPY`, `FX:GBPUSD`
- **Indices:** `SP:SPX`, `NASDAQ:NDX`, `TVC:DXY`, `TVC:NI225`, `INDEX:FTSEMIB`
- **Futures & Commodities:** `CME_MINI:ES1!`, `COMEX:GC1!`, `NYMEX:CL1!`, `CBOT:ZC1!`
- **Bonds & Yields:** `TVC:US10Y`, `TVC:US02Y`, `TVC:DE10Y`, `TVC:IT10Y`
- **CFDs & Economy:** `OANDA:SPX500USD`, `ECONOMICS:USCPI`, `ECONOMICS:EUIR`

## Command Mnemonics & Keyboard Shortcuts

Focus the global command bar anytime with **`/`** or **`Ctrl/Cmd + K`** (supports live multi-market search):

| Command | Action |
| :--- | :--- |
| `<EXCHANGE:SYMBOL> GP` | Load symbol in TradingView Advanced Chart (`1m`, `15m`, `1H`, `1D`, `1W`) |
| `<EXCHANGE:SYMBOL> FA` | Load scanner technicals (RSI, MACD, SMA, Rating) + equity valuation/income statement |
| `<EXCHANGE:SYMBOL> SEC` | Load SEC EDGAR filings (US stocks) or non-US/non-equity market overview |
| `SCAN <MARKET>` | Multi-market screener (`stocks`, `america`, `italy`, `germany`, `uk`, `japan`, `crypto`, `forex`, `futures`, `bonds`, `cfd`) |
| `TOP` | Aggregated, algorithmically deduplicated global headlines |
| `MACRO` | Global sovereign yields, DXY, Gold, Crude Oil & FRED macro series |
| `WL` | Focus categorized multi-asset watchlist |

### Shortcuts
- `/` or `Cmd/Ctrl + K` — Focus command bar with live multi-market autocomplete
- `z` — Maximize/restore active panel (`1x1` ↔ `2x2`)
- `j` / `k` or `↑` / `↓` (outside inputs) — Navigate watchlist & switch active symbol
- `Alt + A` — Toggle optional BYOK AI Analyst sidebar
- `Esc` — Dismiss command dropdown or restore maximized `2x2` grid
