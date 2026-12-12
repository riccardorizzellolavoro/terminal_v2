"use client";

import React, { useState } from "react";
import { Maximize2, Minimize2, Plus, RefreshCw, X } from "lucide-react";
import { useTerminal } from "@/context/TerminalContext";
import { addWatchlistSymbol, deleteWatchlistSymbol } from "@/lib/api";
import { categoryBadgeClasses } from "@/lib/commandParser";
import type { AssetCategory } from "@/lib/types";

const WATCHLIST_CATEGORIES = [
  "ALL",
  "STOCK",
  "ETF",
  "CRYPTO",
  "FOREX",
  "FUTURES",
  "BOND",
  "INDEX",
];

function fmtPrice(val: number | null | undefined): string {
  if (val === null || val === undefined) return "--";
  if (Math.abs(val) < 10) return val.toFixed(4);
  if (Math.abs(val) >= 1000) {
    return val.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }
  return val.toFixed(2);
}

export function WatchlistPanel() {
  const {
    watchlist,
    watchlistCategory,
    setWatchlistCategory,
    watchlistLoading,
    reloadWatchlist,
    globalSymbol,
    setGlobalSymbol,
    selectedWatchlistIndex,
    setSelectedWatchlistIndex,
    focusedPanel,
    setActivePanel,
    maximizedPanel,
    toggleMaximize,
  } = useTerminal();

  const [newSymbol, setNewSymbol] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    const sym = newSymbol.trim().toUpperCase();
    if (!sym) return;
    setSubmitting(true);
    setErr(null);
    try {
      await addWatchlistSymbol(sym);
      setNewSymbol("");
      await reloadWatchlist(true);
    } catch (error) {
      setErr(error instanceof Error ? error.message : "Failed to add symbol");
    } finally {
      setSubmitting(false);
    }
  };

  const handleRemove = async (e: React.MouseEvent, symbol: string) => {
    e.stopPropagation();
    try {
      await deleteWatchlistSymbol(symbol);
      await reloadWatchlist(false);
    } catch {
      // ignore
    }
  };

  const hasStale = watchlist.some((w) => w.stale);
  const isMax = maximizedPanel === "watchlist";

  return (
    <section
      onMouseDownCapture={() => setActivePanel("watchlist")}
      className={`flex h-full min-h-[240px] flex-col bg-[#111111] ${
        focusedPanel === "watchlist" ? "ring-1 ring-inset ring-[#ff9800]" : ""
      }`}
    >
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-1 border-b border-[#1f1f1f] bg-[#161616] px-2.5 py-1.5 text-[11px]">
        <div className="flex items-center gap-2">
          <span className="font-bold text-[#ff9800]">[WL]</span>
          <span className="font-semibold text-[#e5e5e5]">WATCHLIST</span>
          <span className="hidden sm:inline text-[10px] text-[#777777]">[J/K]</span>
          {hasStale && (
            <span className="border border-[#ff9800]/50 bg-[#ff9800]/10 px-1 py-0.5 text-[9px] text-[#ff9800]">
              STALE
            </span>
          )}
        </div>

        <div className="flex items-center gap-1.5">
          <form onSubmit={handleAdd} className="flex items-center border border-[#262626] bg-[#0a0a0a]">
            <input
              type="text"
              value={newSymbol}
              onChange={(e) => setNewSymbol(e.target.value.toUpperCase())}
              placeholder="+ EXCH:SYM"
              aria-label="Add symbol to watchlist"
              className="w-24 bg-transparent px-1.5 py-0.5 text-[10px] uppercase text-[#e5e5e5] placeholder:text-[#555555] focus:outline-none"
            />
            <button
              type="submit"
              disabled={submitting}
              title="Add to watchlist"
              className="border-l border-[#262626] px-1.5 py-0.5 text-[#ff9800] hover:bg-[#1a1a1a]"
            >
              <Plus className="h-3 w-3" />
            </button>
          </form>

          <button
            type="button"
            onClick={() => reloadWatchlist(true)}
            title="Refresh watchlist quotes"
            className="border border-[#262626] p-1 text-[#888888] hover:border-[#404040] hover:text-[#e5e5e5]"
          >
            <RefreshCw className={`h-3 w-3 ${watchlistLoading ? "animate-spin text-[#ff9800]" : ""}`} />
          </button>

          <button
            type="button"
            onClick={() => toggleMaximize("watchlist")}
            title={isMax ? "Restore 2x2 grid (z)" : "Maximize watchlist 1x1 (z)"}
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

      {/* Category Filter Strip */}
      <div className="flex flex-wrap gap-1 border-b border-[#1f1f1f] bg-[#121212] px-2.5 py-1">
        {WATCHLIST_CATEGORIES.map((cat) => (
          <button
            key={cat}
            type="button"
            onClick={() => setWatchlistCategory(cat)}
            className={`border px-1.5 py-0 text-[9px] font-semibold ${
              watchlistCategory === cat
                ? "border-[#ff9800] bg-[#ff9800]/15 text-[#ff9800]"
                : "border-[#222222] bg-[#0c0c0c] text-[#777777] hover:text-[#e5e5e5]"
            }`}
          >
            {cat}
          </button>
        ))}
      </div>

      {err && (
        <div className="border-b border-[#ff1744]/40 bg-[#ff1744]/10 px-2.5 py-1 text-[10px] text-[#ff1744]">
          {err}
        </div>
      )}

      {/* Dense Watchlist Table */}
      <div className="flex-1 overflow-auto text-[11px]">
        <table className="w-full border-collapse text-left">
          <thead className="sticky top-0 bg-[#141414]">
            <tr className="border-b border-[#1f1f1f] text-[10px] text-[#888888]">
              <th className="px-2.5 py-1">SYMBOL</th>
              <th className="px-2 py-1 hidden sm:table-cell">CAT</th>
              <th className="px-2 py-1 text-right">LAST</th>
              <th className="px-2 py-1 text-right">CHG %</th>
              <th className="px-2 py-1 text-right hidden md:table-cell">RSI</th>
              <th className="px-2 py-1 text-right w-8">DEL</th>
            </tr>
          </thead>
          <tbody>
            {watchlist.map((item, idx) => {
              const isSelected =
                item.symbol === globalSymbol || idx === selectedWatchlistIndex;
              const isUp = (item.change_pct ?? 0) >= 0;
              return (
                <tr
                  key={item.symbol}
                  onClick={() => {
                    setSelectedWatchlistIndex(idx);
                    setGlobalSymbol(item.symbol, item.asset_class as AssetCategory);
                  }}
                  className={`cursor-pointer border-b border-[#181818] transition-colors ${
                    isSelected
                      ? "bg-[#ff9800]/15 text-[#ff9800]"
                      : "hover:bg-[#181818] text-[#d4d4d4]"
                  }`}
                >
                  <td className="px-2.5 py-1.5 font-bold">
                    <div className="flex items-center gap-1.5">
                      <span
                        className={`inline-block h-1.5 w-1.5 ${
                          item.symbol === globalSymbol ? "bg-[#ff9800]" : "bg-transparent"
                        }`}
                      />
                      <span>{item.symbol}</span>
                      {item.label && (
                        <span className="hidden lg:inline truncate max-w-[110px] font-normal text-[10px] text-[#666666]">
                          {item.label}
                        </span>
                      )}
                    </div>
                  </td>
                  <td className="px-2 py-1.5 hidden sm:table-cell">
                    <span
                      className={`border px-1 py-0 text-[9px] font-semibold ${categoryBadgeClasses(
                        item.asset_class
                      )}`}
                    >
                      {item.asset_class}
                    </span>
                  </td>
                  <td className="px-2 py-1.5 text-right font-semibold text-[#e5e5e5]">
                    {fmtPrice(item.price)}
                  </td>
                  <td
                    className={`px-2 py-1.5 text-right font-semibold ${
                      item.change_pct === null || item.change_pct === undefined
                        ? "text-[#666666]"
                        : isUp
                        ? "text-[#00c853]"
                        : "text-[#ff1744]"
                    }`}
                  >
                    {item.change_pct !== null && item.change_pct !== undefined
                      ? `${isUp ? "+" : ""}${item.change_pct.toFixed(2)}%`
                      : "--"}
                  </td>
                  <td className="px-2 py-1.5 text-right hidden md:table-cell text-[#999999]">
                    {item.rsi !== null && item.rsi !== undefined ? item.rsi.toFixed(1) : "--"}
                  </td>
                  <td className="px-2 py-1.5 text-right">
                    <button
                      type="button"
                      onClick={(e) => handleRemove(e, item.symbol)}
                      title={`Remove ${item.symbol}`}
                      className="p-0.5 text-[#555555] hover:text-[#ff1744]"
                    >
                      <X className="h-3 w-3" />
                    </button>
                  </td>
                </tr>
              );
            })}
            {!watchlistLoading && watchlist.length === 0 && (
              <tr>
                <td colSpan={6} className="px-3 py-6 text-center text-[#666666]">
                  NO SYMBOLS IN {watchlistCategory} CATEGORY.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
