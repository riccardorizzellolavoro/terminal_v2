import type {
  AiProvider,
  AnalystQueryResponse,
  ApiResponse,
  AssetProfileData,
  HealthResponse,
  MacroData,
  NewsFeedData,
  ScreenerData,
  SecExcerptData,
  SecFilingsData,
  SymbolInfo,
  SymbolSearchData,
  WatchlistItem,
} from "./types";

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });

  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      detail = body.detail || body.reason || detail;
    } catch {
      // ignore non-json body
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export function fetchHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/api/health");
}

export function searchSymbols(
  q: string,
  category?: string | null,
  limit = 10
): Promise<ApiResponse<SymbolSearchData>> {
  const params = new URLSearchParams({
    q,
    limit: String(limit),
  });
  if (category) params.set("category", category);
  return requestJson<ApiResponse<SymbolSearchData>>(
    `/api/symbols/search?${params.toString()}`
  );
}

export function resolveSymbol(q: string): Promise<SymbolInfo> {
  const params = new URLSearchParams({ q });
  return requestJson<SymbolInfo>(`/api/symbols/resolve?${params.toString()}`);
}

export function fetchScreener(
  market: string,
  sortBy?: string,
  order: "asc" | "desc" = "desc",
  refresh = false
): Promise<ApiResponse<ScreenerData>> {
  const params = new URLSearchParams({
    order,
    limit: "40",
    refresh: String(refresh),
  });
  if (sortBy) params.set("sort_by", sortBy);
  return requestJson<ApiResponse<ScreenerData>>(
    `/api/screener/${encodeURIComponent(market)}?${params.toString()}`
  );
}

export function fetchAssetProfile(
  tvSymbol: string,
  refresh = false
): Promise<ApiResponse<AssetProfileData>> {
  const params = new URLSearchParams({ refresh: String(refresh) });
  return requestJson<ApiResponse<AssetProfileData>>(
    `/api/asset/${encodeURIComponent(tvSymbol)}?${params.toString()}`
  );
}

export function fetchSecFilings(
  tvSymbol: string,
  refresh = false
): Promise<ApiResponse<SecFilingsData>> {
  const params = new URLSearchParams({
    forms: "10-K,10-Q,8-K",
    limit: "25",
    refresh: String(refresh),
  });
  return requestJson<ApiResponse<SecFilingsData>>(
    `/api/sec/${encodeURIComponent(tvSymbol)}?${params.toString()}`
  );
}

export function fetchSecExcerpt(
  tvSymbol: string,
  accessionNumber: string,
  document: string
): Promise<ApiResponse<SecExcerptData>> {
  const params = new URLSearchParams({
    accession_number: accessionNumber,
    document,
  });
  return requestJson<ApiResponse<SecExcerptData>>(
    `/api/sec/${encodeURIComponent(tvSymbol)}/excerpt?${params.toString()}`
  );
}

export function fetchMacro(refresh = false): Promise<ApiResponse<MacroData>> {
  const params = new URLSearchParams({ refresh: String(refresh) });
  return requestJson<ApiResponse<MacroData>>(`/api/macro?${params.toString()}`);
}

export function fetchNews(
  ticker?: string | null,
  refresh = false
): Promise<ApiResponse<NewsFeedData>> {
  const params = new URLSearchParams({
    limit: "40",
    refresh: String(refresh),
  });
  if (ticker) {
    params.set("ticker", ticker);
  }
  return requestJson<ApiResponse<NewsFeedData>>(`/api/news?${params.toString()}`);
}

export function fetchWatchlist(
  category?: string | null,
  refreshQuotes = true
): Promise<WatchlistItem[]> {
  const params = new URLSearchParams({
    refresh_quotes: String(refreshQuotes),
  });
  if (category && category !== "ALL") {
    params.set("category", category);
  }
  return requestJson<WatchlistItem[]>(`/api/watchlist?${params.toString()}`);
}

export function addWatchlistSymbol(symbol: string): Promise<WatchlistItem> {
  return requestJson<WatchlistItem>("/api/watchlist", {
    method: "POST",
    body: JSON.stringify({ symbol }),
  });
}

export function deleteWatchlistSymbol(symbol: string): Promise<{ deleted: string }> {
  return requestJson<{ deleted: string }>(
    `/api/watchlist/${encodeURIComponent(symbol)}`,
    { method: "DELETE" }
  );
}

export function queryAiAnalyst(params: {
  question: string;
  ticker: string;
  category: string;
  provider: AiProvider;
  model?: string;
  apiKey?: string;
  context: {
    asset_profile?: Record<string, unknown> | null;
    technicals?: Record<string, unknown> | null;
    fundamentals?: Record<string, unknown> | null;
    sec_excerpt?: string | null;
    sec_meta?: Record<string, string> | null;
  };
}): Promise<AnalystQueryResponse> {
  return requestJson<AnalystQueryResponse>("/api/ai/analyze", {
    method: "POST",
    headers: params.apiKey ? { "X-OpenDesk-AI-Key": params.apiKey } : undefined,
    body: JSON.stringify({
      question: params.question,
      ticker: params.ticker,
      category: params.category,
      provider: params.provider,
      model: params.model || undefined,
      context: {
        asset_profile: params.context.asset_profile ?? undefined,
        technicals: params.context.technicals ?? undefined,
        fundamentals: params.context.fundamentals ?? undefined,
        sec_excerpt: params.context.sec_excerpt ?? undefined,
        sec_meta: params.context.sec_meta ?? undefined,
      },
    }),
  });
}
