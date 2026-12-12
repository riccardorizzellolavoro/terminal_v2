"use client";

import React, { useEffect, useState } from "react";
import { ExternalLink, Maximize2, Minimize2, RefreshCw } from "lucide-react";
import { StatusBadge } from "@/components/StatusBadge";
import { useTerminal } from "@/context/TerminalContext";
import { fetchMacro, fetchNews } from "@/lib/api";
import { categoryBadgeClasses } from "@/lib/commandParser";
import type {
  AssetCategory,
  CacheMeta,
  MacroData,
  MacroPoint,
  NewsFeedData,
} from "@/lib/types";

function formatRelTime(iso: string): string {
  try {
    const diffMin = Math.max(
      0,
      Math.floor((Date.now() - new Date(iso).getTime()) / 60000)
    );
    if (diffMin < 60) return `${diffMin}m`;
    const h = Math.floor(diffMin / 60);
    if (h < 24) return `${h}h`;
    return `${Math.floor(h / 24)}d`;
  } catch {
    return "--";
  }
}

function MiniSparkline({ points, positive }: { points: MacroPoint[]; positive: boolean }) {
  if (points.length < 2) return null;
  const vals = points.map((p) => p.value);
  const min = Math.min(...vals);
  const max = Math.max(...vals);
  const range = max - min || 1;
  const w = 72;
  const h = 20;

  const path = points
    .map((pt, idx) => {
      const x = (idx / (points.length - 1)) * w;
      const y = h - ((pt.value - min) / range) * (h - 4) - 2;
      return `${idx === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");

  return (
    <svg width={w} height={h} className="overflow-visible">
      <path
        d={path}
        fill="none"
        stroke={positive ? "#00c853" : "#ff1744"}
        strokeWidth="1.5"
      />
    </svg>
  );
}

export function NewsMacroPanel() {
  const {
    bottomRightTab,
    setBottomRightTab,
    focusedPanel,
    setActivePanel,
    maximizedPanel,
    toggleMaximize,
    globalSymbol,
    setGlobalSymbol,
  } = useTerminal();

  const [filterByTicker, setFilterByTicker] = useState(false);

  const [newsData, setNewsData] = useState<NewsFeedData | null>(null);
  const [newsMeta, setNewsMeta] = useState<CacheMeta | null>(null);
  const [newsLoading, setNewsLoading] = useState(false);
  const [newsError, setNewsError] = useState<string | null>(null);

  const [macroData, setMacroData] = useState<MacroData | null>(null);
  const [macroMeta, setMacroMeta] = useState<CacheMeta | null>(null);
  const [macroLoading, setMacroLoading] = useState(false);
  const [macroError, setMacroError] = useState<string | null>(null);

  const shortTicker = globalSymbol.includes(":")
    ? globalSymbol.split(":")[1]
    : globalSymbol;

  const loadNews = async (refresh = false) => {
    setNewsLoading(true);
    setNewsError(null);
    try {
      const res = await fetchNews(filterByTicker ? shortTicker : null, refresh);
      setNewsData(res.data);
      setNewsMeta(res.meta);
    } catch (err) {
      setNewsError(err instanceof Error ? err.message : "Failed to fetch news");
    } finally {
      setNewsLoading(false);
    }
  };

  const loadMacro = async (refresh = false) => {
    setMacroLoading(true);
    setMacroError(null);
    try {
      const res = await fetchMacro(refresh);
      setMacroData(res.data);
      setMacroMeta(res.meta);
    } catch (err) {
      setMacroError(err instanceof Error ? err.message : "Failed to fetch macro");
    } finally {
      setMacroLoading(false);
    }
  };

  useEffect(() => {
    if (bottomRightTab === "TOP") {
      void loadNews(false);
    } else {
      void loadMacro(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [bottomRightTab, filterByTicker, shortTicker]);

  const activeMeta = bottomRightTab === "TOP" ? newsMeta : macroMeta;
  const isLoading = bottomRightTab === "TOP" ? newsLoading : macroLoading;
  const isMax = maximizedPanel === "news_macro";

  return (
    <section
      onMouseDownCapture={() => setActivePanel("news_macro")}
      className={`flex h-full min-h-[240px] flex-col bg-[#111111] ${
        focusedPanel === "news_macro" ? "ring-1 ring-inset ring-[#ff9800]" : ""
      }`}
    >
      {/* Header */}
      <div className="flex items-center justify-between border-b border-[#1f1f1f] bg-[#161616] px-2.5 py-1.5 text-[11px]">
        <div className="flex items-center gap-2">
          <div className="flex border border-[#262626]">
            {(["TOP", "MACRO"] as const).map((tab) => (
              <button
                key={tab}
                type="button"
                onClick={() => setBottomRightTab(tab)}
                className={`px-2 py-0.5 text-[10px] font-bold tracking-wider ${
                  bottomRightTab === tab
                    ? "bg-[#ff9800] text-[#0a0a0a]"
                    : "bg-[#111111] text-[#888888] hover:text-[#e5e5e5]"
                }`}
              >
                {tab}
              </button>
            ))}
          </div>

          {bottomRightTab === "TOP" && newsData && (
            <>
              <button
                type="button"
                onClick={() => setFilterByTicker((v) => !v)}
                className={`border px-1.5 py-0.5 text-[10px] ${
                  filterByTicker
                    ? "border-[#ff9800] bg-[#ff9800]/15 text-[#ff9800]"
                    : "border-[#262626] text-[#888888] hover:text-[#e5e5e5]"
                }`}
              >
                {filterByTicker ? `FILTER: ${shortTicker}` : "ALL WIRE"}
              </button>
              <span className="hidden xl:inline text-[10px] text-[#666666]">
                {newsData.total_deduplicated}/{newsData.total_ingested} DEDUP
              </span>
            </>
          )}
        </div>

        <div className="flex items-center gap-1.5">
          <StatusBadge meta={activeMeta} />
          <button
            type="button"
            onClick={() => (bottomRightTab === "TOP" ? loadNews(true) : loadMacro(true))}
            title="Force refresh"
            className="border border-[#262626] p-1 text-[#888888] hover:border-[#404040] hover:text-[#e5e5e5]"
          >
            <RefreshCw className={`h-3 w-3 ${isLoading ? "animate-spin text-[#ff9800]" : ""}`} />
          </button>
          <button
            type="button"
            onClick={() => toggleMaximize("news_macro")}
            title={isMax ? "Restore 2x2 grid (z)" : "Maximize panel 1x1 (z)"}
            className={`border p-1 ${
              isMax
                ? "border-[#ff9800] bg-[#ff9800]/15 text-[#ff9800]"
                : "border-[#262626] text-[#888888] hover:text-[#e5e5e5]"
            }`}
          >
            {isMax ? <Minimize2 className="h-3 w-3" /> : <Maximize2 className="h-3 w-3" />}
          </button>
        </div>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-auto text-[11px]">
        {bottomRightTab === "TOP" ? (
          newsLoading && !newsData ? (
            <div className="flex h-full items-center justify-center text-[#888888]">
              AGGREGATING & DEDUPLICATING RSS FEEDS...
            </div>
          ) : newsError ? (
            <div className="flex h-full items-center justify-center px-4 text-center text-[#ff1744]">
              {newsError}
            </div>
          ) : newsData ? (
            <ul className="divide-y divide-[#1a1a1a]">
              {newsData.articles.map((art) => (
                <li
                  key={art.id}
                  className="flex items-start justify-between gap-2 px-2.5 py-1.5 hover:bg-[#171717]"
                >
                  <div className="min-w-0 flex-1">
                    <a
                      href={art.url}
                      target="_blank"
                      rel="noreferrer"
                      className="group inline-flex items-start gap-1 font-medium text-[#e5e5e5] hover:text-[#ff9800]"
                    >
                      <span className="line-clamp-2">{art.title}</span>
                      <ExternalLink className="mt-0.5 h-2.5 w-2.5 shrink-0 opacity-0 group-hover:opacity-100" />
                    </a>
                    <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-[10px] text-[#777777]">
                      <span
                        className={`border px-1 ${
                          art.tier === 1
                            ? "border-[#ff9800]/50 text-[#ff9800]"
                            : art.tier === 2
                            ? "border-[#29b6f6]/50 text-[#29b6f6]"
                            : "border-[#333333] text-[#888888]"
                        }`}
                      >
                        T{art.tier}
                      </span>
                      <span className="text-[#999999]">{art.source}</span>
                      {art.duplicate_count > 0 && (
                        <span
                          title={`Also covered by: ${art.other_sources.join(", ")}`}
                          className="border border-[#262626] bg-[#161616] px-1 text-[#ff9800]"
                        >
                          +{art.duplicate_count} dup
                        </span>
                      )}
                    </div>
                  </div>
                  <span className="shrink-0 text-[10px] text-[#777777]">
                    {formatRelTime(art.published_at)}
                  </span>
                </li>
              ))}
            </ul>
          ) : null
        ) : macroLoading && !macroData ? (
          <div className="flex h-full items-center justify-center text-[#888888]">
            FETCHING GLOBAL BENCHMARKS & FRED MACRO...
          </div>
        ) : macroError ? (
          <div className="flex h-full items-center justify-center px-4 text-center text-[#ff1744]">
            {macroError}
          </div>
        ) : macroData ? (
          <div className="space-y-2 p-2">
            {/* Global TradingView Benchmarks (Yields, DXY, Gold, Crude Oil) */}
            {macroData.benchmarks.length > 0 && (
              <div>
                <div className="mb-1 text-[10px] font-bold tracking-wider text-[#ff9800]">
                  GLOBAL BENCHMARKS (YIELDS · DXY · COMMODITIES)
                </div>
                <div className="border border-[#1f1f1f]">
                  <table className="w-full border-collapse text-left">
                    <thead>
                      <tr className="border-b border-[#1f1f1f] bg-[#151515] text-[10px] text-[#888888]">
                        <th className="px-2 py-1">BENCHMARK</th>
                        <th className="px-2 py-1 text-right">PRICE / YLD</th>
                        <th className="px-2 py-1 text-right">CHG %</th>
                        <th className="px-2 py-1 text-right hidden sm:table-cell">RSI</th>
                      </tr>
                    </thead>
                    <tbody>
                      {macroData.benchmarks.map((b) => {
                        const isUp = (b.change_pct ?? 0) >= 0;
                        return (
                          <tr
                            key={b.tv_symbol}
                            onClick={() =>
                              setGlobalSymbol(b.tv_symbol, b.category as AssetCategory)
                            }
                            className="cursor-pointer border-b border-[#181818] hover:bg-[#191919]"
                          >
                            <td className="px-2 py-1.5">
                              <div className="flex items-center gap-1.5">
                                <span className="font-bold text-[#e5e5e5]">{b.tv_symbol}</span>
                                <span
                                  className={`border px-1 py-0 text-[9px] font-semibold ${categoryBadgeClasses(
                                    b.category
                                  )}`}
                                >
                                  {b.category}
                                </span>
                              </div>
                              <div className="text-[10px] text-[#777777]">{b.name}</div>
                            </td>
                            <td className="px-2 py-1.5 text-right font-bold text-[#e5e5e5]">
                              {b.price !== null ? `${b.price.toFixed(2)}${b.unit === "%" ? "%" : ""}` : "--"}
                            </td>
                            <td
                              className={`px-2 py-1.5 text-right font-semibold ${
                                b.change_pct === null
                                  ? "text-[#666666]"
                                  : isUp
                                  ? "text-[#00c853]"
                                  : "text-[#ff1744]"
                              }`}
                            >
                              {b.change_pct !== null
                                ? `${isUp ? "+" : ""}${b.change_pct.toFixed(2)}%`
                                : "--"}
                            </td>
                            <td className="px-2 py-1.5 text-right hidden sm:table-cell text-[#999999]">
                              {b.rsi !== null ? b.rsi.toFixed(1) : "--"}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {/* FRED US Macro Series */}
            {macroData.indicators.length > 0 && (
              <div>
                <div className="mb-1 text-[10px] font-bold tracking-wider text-[#ff9800]">
                  US MACRO SERIES (FRED)
                </div>
                <div className="border border-[#1f1f1f]">
                  <table className="w-full border-collapse text-left">
                    <thead>
                      <tr className="border-b border-[#1f1f1f] bg-[#151515] text-[10px] text-[#888888]">
                        <th className="px-2 py-1">SERIES</th>
                        <th className="px-2 py-1 text-right">LATEST</th>
                        <th className="px-2 py-1 text-right">CHG</th>
                        <th className="px-2 py-1 hidden sm:table-cell">TREND</th>
                        <th className="px-2 py-1 text-right">DATE</th>
                      </tr>
                    </thead>
                    <tbody>
                      {macroData.indicators.map((ind) => {
                        const chg = ind.change ?? 0;
                        const isUp = chg >= 0;
                        const isInvertedSpread =
                          ind.series_id === "T10Y2Y" && ind.latest_value < 0;
                        return (
                          <tr
                            key={ind.series_id}
                            className="border-b border-[#181818] hover:bg-[#171717]"
                          >
                            <td className="px-2 py-1.5">
                              <div className="font-semibold text-[#e5e5e5]">{ind.name}</div>
                              <div className="text-[10px] text-[#666666]">{ind.series_id}</div>
                            </td>
                            <td
                              className={`px-2 py-1.5 text-right font-bold ${
                                isInvertedSpread ? "text-[#ff1744]" : "text-[#e5e5e5]"
                              }`}
                            >
                              {ind.latest_value.toFixed(2)}
                              {ind.unit}
                            </td>
                            <td
                              className={`px-2 py-1.5 text-right ${
                                ind.change === null
                                  ? "text-[#666666]"
                                  : isUp
                                  ? "text-[#00c853]"
                                  : "text-[#ff1744]"
                              }`}
                            >
                              {ind.change !== null
                                ? `${isUp ? "+" : ""}${ind.change.toFixed(2)}`
                                : "--"}
                            </td>
                            <td className="px-2 py-1.5 hidden sm:table-cell">
                              <MiniSparkline points={ind.history} positive={isUp} />
                            </td>
                            <td className="px-2 py-1.5 text-right text-[10px] text-[#777777]">
                              {ind.date}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        ) : null}
      </div>
    </section>
  );
}
