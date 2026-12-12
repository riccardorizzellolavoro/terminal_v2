"use client";

import React, { useEffect, useState } from "react";
import {
  ArrowDown,
  ArrowUp,
  Bot,
  ExternalLink,
  Info,
  Lock,
  Maximize2,
  Minimize2,
  RefreshCw,
  Unlock,
} from "lucide-react";
import { StatusBadge } from "@/components/StatusBadge";
import { TvTechnicalWidget } from "@/components/panels/TvTechnicalWidget";
import { useTerminal } from "@/context/TerminalContext";
import { fetchAssetProfile, fetchScreener, fetchSecFilings } from "@/lib/api";
import { SCREENER_MARKETS, categoryBadgeClasses } from "@/lib/commandParser";
import type {
  AssetProfileData,
  CacheMeta,
  ScreenerData,
  SecFiling,
  SecFilingsData,
} from "@/lib/types";

function fmtNum(val: number | null | undefined, digits = 2): string {
  if (val === null || val === undefined) return "--";
  return val.toFixed(digits);
}

function fmtPrice(val: number | null | undefined): string {
  if (val === null || val === undefined) return "--";
  if (Math.abs(val) < 10) return val.toFixed(4);
  if (Math.abs(val) >= 1000) {
    return val.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }
  return val.toFixed(2);
}

function fmtPct(val: number | null | undefined): string {
  if (val === null || val === undefined) return "--";
  return `${(val * 100).toFixed(2)}%`;
}

function fmtCompact(val: number | null | undefined): string {
  if (val === null || val === undefined) return "--";
  const abs = Math.abs(val);
  const sign = val < 0 ? "-" : "";
  if (abs >= 1e12) return `${sign}$${(abs / 1e12).toFixed(2)}T`;
  if (abs >= 1e9) return `${sign}$${(abs / 1e9).toFixed(2)}B`;
  if (abs >= 1e6) return `${sign}$${(abs / 1e6).toFixed(1)}M`;
  if (abs >= 1e3) return `${sign}${(abs / 1e3).toFixed(1)}K`;
  return `${sign}${abs.toFixed(0)}`;
}

function ratingBadgeClass(label: string): string {
  if (label.includes("BUY")) {
    return "border-[#00c853]/50 bg-[#00c853]/10 text-[#00c853]";
  }
  if (label.includes("SELL")) {
    return "border-[#ff1744]/50 bg-[#ff1744]/10 text-[#ff1744]";
  }
  return "border-[#404040] bg-[#1a1a1a] text-[#a3a3a3]";
}

export function IntelScreenerPanel() {
  const {
    intelSymbol,
    intelLocked,
    toggleIntelLock,
    topRightTab,
    setTopRightTab,
    scanMarket,
    setScanMarket,
    focusedPanel,
    setActivePanel,
    maximizedPanel,
    toggleMaximize,
    globalSymbol,
    setGlobalSymbol,
    setLatestAssetProfile,
    selectedSecFiling,
    setSelectedSecFiling,
    setAiSidebarOpen,
  } = useTerminal();

  const [sortBy, setSortBy] = useState<string | undefined>(undefined);
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("desc");
  const [showTvGauge, setShowTvGauge] = useState(false);

  const [scanData, setScanData] = useState<ScreenerData | null>(null);
  const [scanMeta, setScanMeta] = useState<CacheMeta | null>(null);
  const [scanLoading, setScanLoading] = useState(false);
  const [scanError, setScanError] = useState<string | null>(null);

  const [faData, setFaData] = useState<AssetProfileData | null>(null);
  const [faMeta, setFaMeta] = useState<CacheMeta | null>(null);
  const [faLoading, setFaLoading] = useState(false);
  const [faError, setFaError] = useState<string | null>(null);

  const [secData, setSecData] = useState<SecFilingsData | null>(null);
  const [secMeta, setSecMeta] = useState<CacheMeta | null>(null);
  const [secLoading, setSecLoading] = useState(false);
  const [secError, setSecError] = useState<string | null>(null);

  const loadScan = async (refresh = false) => {
    setScanLoading(true);
    setScanError(null);
    try {
      const res = await fetchScreener(scanMarket, sortBy, sortOrder, refresh);
      setScanData(res.data);
      setScanMeta(res.meta);
    } catch (err) {
      setScanError(err instanceof Error ? err.message : "Failed to load screener");
    } finally {
      setScanLoading(false);
    }
  };

  const loadFa = async (refresh = false) => {
    if (!refresh) setFaData(null);
    setFaLoading(true);
    setFaError(null);
    try {
      const res = await fetchAssetProfile(intelSymbol, refresh);
      setFaData(res.data);
      setFaMeta(res.meta);
      if (intelSymbol === globalSymbol) {
        setLatestAssetProfile(res.data);
      }
    } catch (err) {
      setFaData(null);
      setFaError(err instanceof Error ? err.message : "Failed to load asset profile");
    } finally {
      setFaLoading(false);
    }
  };

  const loadSec = async (refresh = false) => {
    if (!refresh) setSecData(null);
    setSecLoading(true);
    setSecError(null);
    try {
      const res = await fetchSecFilings(intelSymbol, refresh);
      setSecData(res.data);
      setSecMeta(res.meta);
    } catch (err) {
      setSecData(null);
      setSecError(err instanceof Error ? err.message : "Failed to load SEC filings");
    } finally {
      setSecLoading(false);
    }
  };

  useEffect(() => {
    if (topRightTab === "SCAN") {
      void loadScan(false);
    } else if (topRightTab === "FA") {
      void loadFa(false);
    } else {
      void loadSec(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [topRightTab, intelSymbol, scanMarket, sortBy, sortOrder]);

  const handleSort = (col: string) => {
    if (sortBy === col) {
      setSortOrder((prev) => (prev === "desc" ? "asc" : "desc"));
    } else {
      setSortBy(col);
      setSortOrder("desc");
    }
  };

  const activeMeta =
    topRightTab === "SCAN" ? scanMeta : topRightTab === "FA" ? faMeta : secMeta;
  const isLoading =
    topRightTab === "SCAN" ? scanLoading : topRightTab === "FA" ? faLoading : secLoading;
  const isMax = maximizedPanel === "intel";

  const handleAttachSecToAi = (filing: SecFiling) => {
    setSelectedSecFiling(filing);
    setAiSidebarOpen(true);
  };

  const handleRefresh = () => {
    if (topRightTab === "SCAN") void loadScan(true);
    else if (topRightTab === "FA") void loadFa(true);
    else void loadSec(true);
  };

  return (
    <section
      onMouseDownCapture={() => setActivePanel("intel")}
      className={`flex h-full min-h-[280px] flex-col bg-[#111111] ${
        focusedPanel === "intel" ? "ring-1 ring-inset ring-[#ff9800]" : ""
      }`}
    >
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-1 border-b border-[#1f1f1f] bg-[#161616] px-2.5 py-1.5 text-[11px]">
        <div className="flex items-center gap-2">
          <div className="flex border border-[#262626]">
            {(["SCAN", "FA", "SEC"] as const).map((tab) => (
              <button
                key={tab}
                type="button"
                onClick={() => setTopRightTab(tab)}
                className={`px-2 py-0.5 text-[10px] font-bold tracking-wider ${
                  topRightTab === tab
                    ? "bg-[#ff9800] text-[#0a0a0a]"
                    : "bg-[#111111] text-[#888888] hover:text-[#e5e5e5]"
                }`}
              >
                {tab}
              </button>
            ))}
          </div>

          {topRightTab === "SCAN" ? (
            <span className="font-bold uppercase text-[#e5e5e5]">
              {scanMarket}{" "}
              {scanData && (
                <span className="font-normal text-[10px] text-[#777777]">
                  ({scanData.total_count.toLocaleString()})
                </span>
              )}
            </span>
          ) : (
            <div className="flex items-center gap-1.5">
              <span className="font-bold text-[#e5e5e5]">{intelSymbol}</span>
              {faData?.symbol_info?.category && topRightTab === "FA" && (
                <span
                  className={`border px-1 py-0 text-[9px] font-semibold ${categoryBadgeClasses(
                    faData.symbol_info.category
                  )}`}
                >
                  {faData.symbol_info.category}
                </span>
              )}
            </div>
          )}
        </div>

        <div className="flex items-center gap-1.5">
          <StatusBadge meta={activeMeta} />
          <button
            type="button"
            onClick={handleRefresh}
            title="Force refresh"
            className="border border-[#262626] p-1 text-[#888888] hover:border-[#404040] hover:text-[#e5e5e5]"
          >
            <RefreshCw className={`h-3 w-3 ${isLoading ? "animate-spin text-[#ff9800]" : ""}`} />
          </button>
          {topRightTab !== "SCAN" && (
            <button
              type="button"
              onClick={toggleIntelLock}
              title={intelLocked ? "Unlock panel from pinned symbol" : "Lock panel to current symbol"}
              className={`border p-1 ${
                intelLocked
                  ? "border-[#ff9800] bg-[#ff9800]/15 text-[#ff9800]"
                  : "border-[#262626] text-[#888888] hover:text-[#e5e5e5]"
              }`}
            >
              {intelLocked ? <Lock className="h-3 w-3" /> : <Unlock className="h-3 w-3" />}
            </button>
          )}
          <button
            type="button"
            onClick={() => toggleMaximize("intel")}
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

      {/* Body */}
      <div className="flex-1 overflow-auto p-2 text-[11px]">
        {topRightTab === "SCAN" ? (
          <div className="space-y-2">
            {/* Market Selector Pills */}
            <div className="flex flex-wrap gap-1 border-b border-[#1f1f1f] pb-1.5">
              {SCREENER_MARKETS.map((mkt) => (
                <button
                  key={mkt}
                  type="button"
                  onClick={() => {
                    setSortBy(undefined);
                    setScanMarket(mkt);
                  }}
                  className={`border px-1.5 py-0.5 text-[10px] uppercase font-semibold ${
                    scanMarket === mkt
                      ? "border-[#ff9800] bg-[#ff9800]/15 text-[#ff9800]"
                      : "border-[#262626] bg-[#0d0d0d] text-[#888888] hover:text-[#e5e5e5]"
                  }`}
                >
                  {mkt}
                </button>
              ))}
            </div>

            {scanLoading && !scanData ? (
              <div className="py-8 text-center text-[#888888]">
                SCANNING {scanMarket.toUpperCase()} MARKET...
              </div>
            ) : scanError ? (
              <div className="py-8 text-center text-[#ff1744]">{scanError}</div>
            ) : scanData ? (
              <div className="overflow-x-auto border border-[#1f1f1f]">
                <table className="w-full border-collapse text-right">
                  <thead>
                    <tr className="border-b border-[#1f1f1f] bg-[#161616] text-[10px] text-[#888888]">
                      <th className="px-2 py-1 text-left">SYMBOL</th>
                      {[
                        ["close", "PRICE"],
                        ["change", "CHG %"],
                        ["volume", "VOL"],
                        ["RSI", "RSI"],
                        ["Recommend.All", "RATING"],
                      ].map(([col, label]) => (
                        <th key={col} className="px-2 py-1">
                          <button
                            type="button"
                            onClick={() => handleSort(col)}
                            className="inline-flex items-center gap-0.5 hover:text-[#ff9800]"
                          >
                            <span>{label}</span>
                            {sortBy === col &&
                              (sortOrder === "desc" ? (
                                <ArrowDown className="h-2.5 w-2.5 text-[#ff9800]" />
                              ) : (
                                <ArrowUp className="h-2.5 w-2.5 text-[#ff9800]" />
                              ))}
                          </button>
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {scanData.rows.map((row) => {
                      const isUp = (row.change_pct ?? 0) >= 0;
                      const isActive = row.tv_symbol === globalSymbol;
                      return (
                        <tr
                          key={row.tv_symbol}
                          onClick={() => setGlobalSymbol(row.tv_symbol, row.category)}
                          className={`cursor-pointer border-b border-[#181818] hover:bg-[#191919] ${
                            isActive ? "bg-[#ff9800]/15" : ""
                          }`}
                        >
                          <td className="px-2 py-1.5 text-left">
                            <div className="font-bold text-[#e5e5e5]">{row.tv_symbol}</div>
                            <div className="truncate max-w-[160px] text-[10px] text-[#777777]">
                              {row.description}
                            </div>
                          </td>
                          <td className="px-2 py-1.5 font-semibold text-[#e5e5e5]">
                            {fmtPrice(row.price)}
                          </td>
                          <td
                            className={`px-2 py-1.5 font-semibold ${
                              row.change_pct === null
                                ? "text-[#666666]"
                                : isUp
                                ? "text-[#00c853]"
                                : "text-[#ff1744]"
                            }`}
                          >
                            {row.change_pct !== null
                              ? `${isUp ? "+" : ""}${row.change_pct.toFixed(2)}%`
                              : "--"}
                          </td>
                          <td className="px-2 py-1.5 text-[#999999]">
                            {fmtCompact(row.volume)}
                          </td>
                          <td className="px-2 py-1.5 text-[#cccccc]">
                            {row.rsi !== null ? row.rsi.toFixed(1) : "--"}
                          </td>
                          <td className="px-2 py-1.5">
                            <span
                              className={`inline-block border px-1 py-0.5 text-[9px] font-bold ${ratingBadgeClass(
                                row.rating_label
                              )}`}
                            >
                              {row.rating_label}
                            </span>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            ) : null}
          </div>
        ) : topRightTab === "FA" ? (
          faLoading && !faData ? (
            <div className="flex h-full items-center justify-center text-[#888888]">
              FETCHING PROFILE & TECHNICALS FOR {intelSymbol}...
            </div>
          ) : faError ? (
            <div className="flex h-full flex-col items-center justify-center gap-1 text-center text-[#ff1744]">
              <span>NO DATA FOR {intelSymbol}</span>
              <span className="text-[10px] text-[#777777]">{faError}</span>
            </div>
          ) : faData ? (
            <div className="space-y-2.5">
              {/* Asset Subheader */}
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1f1f1f] pb-1.5 text-[10px] text-[#888888]">
                <span className="truncate max-w-[260px] text-[#cccccc] font-semibold">
                  {faData.symbol_info.description || faData.fundamentals?.name || faData.symbol_info.tv_symbol}
                </span>
                <div className="flex items-center gap-2">
                  <span>
                    52W: {fmtPrice(faData.week52_low)} – {fmtPrice(faData.week52_high)}{" "}
                    {faData.currency}
                  </span>
                  <button
                    type="button"
                    onClick={() => setShowTvGauge((v) => !v)}
                    className={`border px-1.5 py-0.5 text-[9px] font-semibold ${
                      showTvGauge
                        ? "border-[#ff9800] bg-[#ff9800]/15 text-[#ff9800]"
                        : "border-[#262626] text-[#888888] hover:text-[#e5e5e5]"
                    }`}
                  >
                    TV GAUGE
                  </button>
                </div>
              </div>

              {/* Technical Indicators Strip (ALL markets) */}
              <div className="grid grid-cols-3 sm:grid-cols-6 gap-px bg-[#1f1f1f] border border-[#1f1f1f]">
                <div className="bg-[#0e0e0e] px-2 py-1.5">
                  <div className="text-[9px] text-[#777777]">LAST</div>
                  <div className="font-bold text-[#e5e5e5]">{fmtPrice(faData.price)}</div>
                </div>
                <div className="bg-[#0e0e0e] px-2 py-1.5">
                  <div className="text-[9px] text-[#777777]">CHG %</div>
                  <div
                    className={`font-bold ${
                      (faData.change_pct ?? 0) >= 0 ? "text-[#00c853]" : "text-[#ff1744]"
                    }`}
                  >
                    {faData.change_pct !== null
                      ? `${faData.change_pct >= 0 ? "+" : ""}${faData.change_pct.toFixed(2)}%`
                      : "--"}
                  </div>
                </div>
                <div className="bg-[#0e0e0e] px-2 py-1.5">
                  <div className="text-[9px] text-[#777777]">RSI (14)</div>
                  <div className="font-semibold text-[#e5e5e5]">
                    {fmtNum(faData.technicals.rsi, 1)}
                  </div>
                </div>
                <div className="bg-[#0e0e0e] px-2 py-1.5">
                  <div className="text-[9px] text-[#777777]">SMA 20</div>
                  <div className="font-semibold text-[#29b6f6]">
                    {fmtPrice(faData.technicals.sma20)}
                  </div>
                </div>
                <div className="bg-[#0e0e0e] px-2 py-1.5">
                  <div className="text-[9px] text-[#777777]">SMA 50</div>
                  <div className="font-semibold text-[#ff9800]">
                    {fmtPrice(faData.technicals.sma50)}
                  </div>
                </div>
                <div className="bg-[#0e0e0e] px-2 py-1.5">
                  <div className="text-[9px] text-[#777777]">TECH RATING</div>
                  <span
                    className={`inline-block border px-1 py-0 text-[9px] font-bold ${ratingBadgeClass(
                      faData.technicals.rating_label
                    )}`}
                  >
                    {faData.technicals.rating_label}
                  </span>
                </div>
              </div>

              {/* Equity Valuation & Income Statement (when STOCK/ETF) */}
              {faData.fundamentals && (
                <>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-px bg-[#1f1f1f] border border-[#1f1f1f]">
                    {[
                      ["MKT CAP", fmtCompact(faData.fundamentals.market_cap)],
                      ["P/E (TTM)", fmtNum(faData.fundamentals.pe_trailing)],
                      ["FWD P/E", fmtNum(faData.fundamentals.pe_forward)],
                      ["EV/EBITDA", fmtNum(faData.fundamentals.ev_ebitda)],
                      ["P/B", fmtNum(faData.fundamentals.pb_ratio)],
                      ["NET MARGIN", fmtPct(faData.fundamentals.profit_margin)],
                      ["ROE", fmtPct(faData.fundamentals.roe)],
                      ["DIV YIELD", fmtPct(faData.fundamentals.dividend_yield)],
                    ].map(([label, val]) => (
                      <div key={label} className="bg-[#0e0e0e] px-2 py-1.5">
                        <div className="text-[9px] tracking-wider text-[#777777]">{label}</div>
                        <div className="font-semibold text-[#e5e5e5]">{val}</div>
                      </div>
                    ))}
                  </div>

                  {faData.fundamentals.financials.length > 0 && (
                    <div>
                      <div className="mb-1 text-[10px] font-bold tracking-wider text-[#ff9800]">
                        INCOME STATEMENT SUMMARY
                      </div>
                      <div className="overflow-x-auto border border-[#1f1f1f]">
                        <table className="w-full border-collapse text-right">
                          <thead>
                            <tr className="border-b border-[#1f1f1f] bg-[#161616] text-[10px] text-[#888888]">
                              <th className="px-2 py-1 text-left">PERIOD</th>
                              <th className="px-2 py-1">REVENUE</th>
                              <th className="px-2 py-1">GROSS</th>
                              <th className="px-2 py-1">OP INC</th>
                              <th className="px-2 py-1">NET INC</th>
                              <th className="px-2 py-1">EPS</th>
                            </tr>
                          </thead>
                          <tbody>
                            {faData.fundamentals.financials.map((row) => (
                              <tr
                                key={row.period}
                                className="border-b border-[#191919] hover:bg-[#171717]"
                              >
                                <td className="px-2 py-1 text-left text-[#cccccc]">
                                  {row.period}
                                </td>
                                <td className="px-2 py-1">{fmtCompact(row.revenue)}</td>
                                <td className="px-2 py-1">{fmtCompact(row.gross_profit)}</td>
                                <td className="px-2 py-1">{fmtCompact(row.operating_income)}</td>
                                <td className="px-2 py-1">{fmtCompact(row.net_income)}</td>
                                <td className="px-2 py-1">{fmtNum(row.eps)}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  )}
                </>
              )}

              {/* Embedded TradingView Technical Gauge for non-equities or when toggled */}
              {(showTvGauge || !faData.fundamentals) && (
                <TvTechnicalWidget symbol={faData.symbol_info.tv_symbol} />
              )}
            </div>
          ) : null
        ) : secLoading && !secData ? (
          <div className="flex h-full items-center justify-center text-[#888888]">
            FETCHING SEC EDGAR / ASSET OVERVIEW FOR {intelSymbol}...
          </div>
        ) : secError ? (
          <div className="flex h-full flex-col items-center justify-center gap-1 text-center text-[#ff1744]">
            <span>UNAVAILABLE FOR {intelSymbol}</span>
            <span className="text-[10px] text-[#777777]">{secError}</span>
          </div>
        ) : secData && !secData.sec_eligible ? (
          <div className="space-y-2.5">
            <div className="flex items-start gap-2 border border-[#ff9800]/40 bg-[#ff9800]/10 p-2.5 text-[#e5e5e5]">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#ff9800]" />
              <div>
                <div className="font-bold text-[#ff9800]">
                  NON-US / NON-EQUITY ASSET OVERVIEW ({secData.tv_symbol})
                </div>
                <div className="mt-1 text-[11px] text-[#cccccc]">{secData.asset_note}</div>
              </div>
            </div>

            {secData.market_overview && (
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-px bg-[#1f1f1f] border border-[#1f1f1f]">
                {Object.entries(secData.market_overview).map(([k, v]) => (
                  <div key={k} className="bg-[#0e0e0e] px-2.5 py-2">
                    <div className="text-[9px] uppercase text-[#777777]">{k}</div>
                    <div className="font-semibold text-[#e5e5e5]">
                      {v === null || v === undefined ? "--" : String(v)}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        ) : secData ? (
          <div className="border border-[#1f1f1f]">
            <table className="w-full border-collapse text-left">
              <thead>
                <tr className="border-b border-[#1f1f1f] bg-[#161616] text-[10px] text-[#888888]">
                  <th className="px-2 py-1">FORM</th>
                  <th className="px-2 py-1">FILED</th>
                  <th className="px-2 py-1">DOCUMENT</th>
                  <th className="px-2 py-1 text-right">ACTIONS</th>
                </tr>
              </thead>
              <tbody>
                {secData.filings.map((f) => {
                  const isSelected =
                    selectedSecFiling?.accession_number === f.accession_number;
                  return (
                    <tr
                      key={f.accession_number}
                      className={`border-b border-[#191919] hover:bg-[#181818] ${
                        isSelected ? "bg-[#ff9800]/10" : ""
                      }`}
                    >
                      <td className="px-2 py-1.5">
                        <span
                          className={`inline-block border px-1 py-0.5 text-[10px] font-bold ${
                            f.form === "10-K"
                              ? "border-[#ff9800]/60 text-[#ff9800]"
                              : f.form === "10-Q"
                              ? "border-[#29b6f6]/60 text-[#29b6f6]"
                              : "border-[#404040] text-[#cccccc]"
                          }`}
                        >
                          {f.form}
                        </span>
                      </td>
                      <td className="px-2 py-1.5 text-[#cccccc]">{f.filing_date}</td>
                      <td className="px-2 py-1.5 max-w-[180px] truncate text-[#999999]">
                        {f.description || f.primary_document}
                      </td>
                      <td className="px-2 py-1.5 text-right">
                        <div className="inline-flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => handleAttachSecToAi(f)}
                            title="Load filing excerpt into AI Analyst"
                            className="inline-flex items-center gap-0.5 border border-[#262626] px-1.5 py-0.5 text-[10px] text-[#cccccc] hover:border-[#ff9800] hover:text-[#ff9800]"
                          >
                            <Bot className="h-2.5 w-2.5" />
                            <span>AI</span>
                          </button>
                          <a
                            href={f.url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-0.5 border border-[#262626] px-1.5 py-0.5 text-[10px] text-[#ff9800] hover:border-[#ff9800]"
                          >
                            <span>EDGAR</span>
                            <ExternalLink className="h-2.5 w-2.5" />
                          </a>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : null}
      </div>
    </section>
  );
}
