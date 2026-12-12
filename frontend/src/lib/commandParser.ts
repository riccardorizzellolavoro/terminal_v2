import type { AssetCategory } from "./types";

export const SCREENER_MARKETS = [
  "stocks",
  "america",
  "italy",
  "germany",
  "uk",
  "japan",
  "crypto",
  "forex",
  "futures",
  "bonds",
  "cfd",
] as const;

export type ScreenerMarket = (typeof SCREENER_MARKETS)[number];

export type ParsedCommand =
  | { type: "GP"; symbol: string }
  | { type: "FA"; symbol: string }
  | { type: "SEC"; symbol: string }
  | { type: "SCAN"; market: string }
  | { type: "TOP" }
  | { type: "MACRO" }
  | { type: "WL" }
  | { type: "SYMBOL"; symbol: string }
  | { type: "UNKNOWN"; raw: string };

export interface CommandSuggestion {
  command: string;
  description: string;
  category?: AssetCategory;
}

const SYMBOL_REGEX = /^[A-Z0-9._\-!^=/:]{1,32}$/;

export function categoryBadgeClasses(category: string): string {
  switch (category.toUpperCase()) {
    case "STOCK":
      return "border-[#ff9800]/50 bg-[#ff9800]/10 text-[#ff9800]";
    case "ETF":
      return "border-[#29b6f6]/50 bg-[#29b6f6]/10 text-[#29b6f6]";
    case "CRYPTO":
      return "border-[#ab47bc]/60 bg-[#ab47bc]/15 text-[#ce93d8]";
    case "FOREX":
      return "border-[#00c853]/50 bg-[#00c853]/10 text-[#00c853]";
    case "FUTURES":
      return "border-[#ff7043]/60 bg-[#ff7043]/15 text-[#ffab91]";
    case "INDEX":
      return "border-[#42a5f5]/50 bg-[#42a5f5]/10 text-[#90caf9]";
    case "BOND":
      return "border-[#ec407a]/60 bg-[#ec407a]/15 text-[#f48fb1]";
    case "CFD":
    case "ECONOMY":
      return "border-[#78909c]/60 bg-[#78909c]/15 text-[#b0bec5]";
    default:
      return "border-[#333333] bg-[#161616] text-[#a3a3a3]";
  }
}

export function parseCommand(raw: string): ParsedCommand {
  const normalized = raw
    .trim()
    .replace(/^\/+/, "")
    .trim()
    .toUpperCase()
    .replace(/\s+/g, " ");
  if (!normalized) {
    return { type: "UNKNOWN", raw };
  }

  if (normalized === "TOP") return { type: "TOP" };
  if (normalized === "MACRO") return { type: "MACRO" };
  if (normalized === "WL") return { type: "WL" };
  if (normalized === "SCAN") return { type: "SCAN", market: "stocks" };

  const parts = normalized.split(" ");
  if (parts.length === 2) {
    const [first, second] = parts;
    if (first === "SCAN") {
      const mkt = second.toLowerCase();
      if ((SCREENER_MARKETS as readonly string[]).includes(mkt)) {
        return { type: "SCAN", market: mkt };
      }
      return { type: "UNKNOWN", raw };
    }
    if (!SYMBOL_REGEX.test(first)) {
      return { type: "UNKNOWN", raw };
    }
    if (second === "GP") return { type: "GP", symbol: first };
    if (second === "FA") return { type: "FA", symbol: first };
    if (second === "SEC") return { type: "SEC", symbol: first };
    return { type: "UNKNOWN", raw };
  }

  if (parts.length === 1 && SYMBOL_REGEX.test(parts[0])) {
    return { type: "SYMBOL", symbol: parts[0] };
  }

  return { type: "UNKNOWN", raw };
}

export function buildStaticSuggestions(
  input: string,
  activeSymbol: string
): CommandSuggestion[] {
  const q = input.trim().replace(/^\/+/, "").toUpperCase();

  const baseGlobals: CommandSuggestion[] = [
    { command: "SCAN crypto", description: "Crypto screener (Volume, RSI, Rating)" },
    { command: "SCAN stocks", description: "US Stocks screener" },
    { command: "SCAN italy", description: "Borsa Italiana (MIL) screener" },
    { command: "SCAN forex", description: "Forex majors & crosses screener" },
    { command: "SCAN futures", description: "Commodities & index futures screener" },
    { command: "SCAN bonds", description: "Global sovereign yields screener" },
    { command: "TOP", description: "Deduplicated global news wire" },
    { command: "MACRO", description: "Global yields, DXY, Gold, Oil & FRED" },
    { command: "WL", description: "Focus multi-asset watchlist" },
  ];

  if (!q) {
    return [
      { command: `${activeSymbol} GP`, description: "TradingView Advanced Chart" },
      { command: `${activeSymbol} FA`, description: "Stats, technicals & valuation" },
      { command: `${activeSymbol} SEC`, description: "SEC EDGAR / market overview" },
      ...baseGlobals.slice(0, 5),
    ];
  }

  const parts = q.split(/\s+/).filter(Boolean);
  if (parts.length === 2 && parts[0] !== "SCAN") {
    const [sym, mnem] = parts;
    const ops: Array<[string, string]> = [
      ["GP", `Chart ${sym} in TradingView Advanced Chart`],
      ["FA", `Fundamentals & technicals for ${sym}`],
      ["SEC", `SEC EDGAR / asset overview for ${sym}`],
    ];
    return ops
      .filter(([m]) => m.startsWith(mnem))
      .map(([m, description]) => ({ command: `${sym} ${m}`, description }));
  }

  return baseGlobals.filter((g) => g.command.toUpperCase().includes(q));
}
