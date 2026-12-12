export type AssetCategory =
  | "STOCK"
  | "ETF"
  | "CRYPTO"
  | "FOREX"
  | "FUTURES"
  | "INDEX"
  | "BOND"
  | "CFD"
  | "ECONOMY";

export type TvInterval = "1" | "15" | "60" | "D" | "W";

export interface CacheMeta {
  provider: string;
  fetched_at: string;
  expires_at: string;
  cache_hit: boolean;
  stale: boolean;
  stale_reason: string | null;
  content_hash: string;
}

export interface ApiResponse<T> {
  data: T;
  meta: CacheMeta;
}

export interface HealthResponse {
  status: string;
  sqlite: string;
  cache_entries: number;
  watchlist_items: number;
  symbol_mappings: number;
  providers: Record<string, string[]>;
}

export interface SymbolInfo {
  tv_symbol: string;
  exchange: string;
  ticker: string;
  category: AssetCategory;
  description: string | null;
  yfinance_symbol: string | null;
  coingecko_id: string | null;
  sec_eligible: boolean;
}

export interface SymbolSearchData {
  query: string;
  results: SymbolInfo[];
}

export interface ScreenerRow {
  tv_symbol: string;
  exchange: string;
  ticker: string;
  description: string;
  category: AssetCategory;
  currency: string;
  price: number | null;
  change_abs: number | null;
  change_pct: number | null;
  volume: number | null;
  rsi: number | null;
  macd: number | null;
  macd_signal: number | null;
  recommend_all: number | null;
  rating_label: string;
  sma20: number | null;
  sma50: number | null;
  market_cap: number | null;
  pe_trailing: number | null;
}

export interface ScreenerData {
  market: string;
  total_count: number;
  sort_by: string;
  order: string;
  rows: ScreenerRow[];
}

export interface TechnicalSnapshot {
  rsi: number | null;
  macd: number | null;
  macd_signal: number | null;
  recommend_all: number | null;
  rating_label: string;
  sma20: number | null;
  sma50: number | null;
  volatility_d: number | null;
}

export interface FinancialPeriodRow {
  period: string;
  revenue: number | null;
  gross_profit: number | null;
  operating_income: number | null;
  net_income: number | null;
  eps: number | null;
}

export interface FundamentalsData {
  symbol: string;
  name: string | null;
  sector: string | null;
  industry: string | null;
  currency: string;
  market_cap: number | null;
  pe_trailing: number | null;
  pe_forward: number | null;
  peg_ratio: number | null;
  pb_ratio: number | null;
  ev_ebitda: number | null;
  profit_margin: number | null;
  roe: number | null;
  debt_to_equity: number | null;
  dividend_yield: number | null;
  revenue_ttm: number | null;
  net_income_ttm: number | null;
  eps_ttm: number | null;
  week52_high: number | null;
  week52_low: number | null;
  financials: FinancialPeriodRow[];
}

export interface AssetProfileData {
  symbol_info: SymbolInfo;
  price: number | null;
  change: number | null;
  change_pct: number | null;
  open: number | null;
  high: number | null;
  low: number | null;
  volume: number | null;
  currency: string;
  week52_high: number | null;
  week52_low: number | null;
  technicals: TechnicalSnapshot;
  fundamentals: FundamentalsData | null;
}

export interface SecFiling {
  accession_number: string;
  form: string;
  filing_date: string;
  report_date: string | null;
  description: string | null;
  primary_document: string;
  url: string;
}

export interface SecFilingsData {
  symbol: string;
  tv_symbol: string;
  category: string;
  sec_eligible: boolean;
  cik: string;
  entity_name: string;
  filings: SecFiling[];
  asset_note: string | null;
  market_overview: Record<string, string | number | null> | null;
}

export interface SecExcerptData {
  symbol: string;
  cik: string;
  accession_number: string;
  primary_document: string;
  url: string;
  text: string;
  truncated: boolean;
}

export interface MacroPoint {
  date: string;
  value: number;
}

export interface MacroIndicator {
  series_id: string;
  name: string;
  unit: string;
  latest_value: number;
  previous_value: number | null;
  change: number | null;
  date: string;
  history: MacroPoint[];
}

export interface MacroBenchmark {
  tv_symbol: string;
  name: string;
  category: string;
  unit: string;
  price: number | null;
  change_abs: number | null;
  change_pct: number | null;
  rsi: number | null;
  rating_label: string;
}

export interface MacroData {
  benchmarks: MacroBenchmark[];
  indicators: MacroIndicator[];
}

export interface NewsArticle {
  id: string;
  title: string;
  url: string;
  source: string;
  tier: number;
  published_at: string;
  summary: string;
  duplicate_count: number;
  other_sources: string[];
  score: number;
}

export interface NewsFeedData {
  articles: NewsArticle[];
  total_ingested: number;
  total_deduplicated: number;
}

export interface WatchlistItem {
  symbol: string;
  exchange: string;
  ticker: string;
  asset_class: string;
  label: string | null;
  sort_order: number;
  added_at: string;
  price: number | null;
  change: number | null;
  change_pct: number | null;
  currency: string;
  rsi: number | null;
  rating_label: string | null;
  stale: boolean;
}

export type AiProvider = "openai" | "anthropic" | "gemini";

export interface AnalystQueryResponse {
  answer: string;
  provider: string;
  model: string;
  context_sources_used: string[];
}
