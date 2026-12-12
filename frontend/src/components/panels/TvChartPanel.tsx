"use client";

import React, { useEffect, useRef, useState } from "react";
import { Lock, Maximize2, Minimize2, Unlock } from "lucide-react";
import { StatusBadge } from "@/components/StatusBadge";
import { useTerminal } from "@/context/TerminalContext";
import { fetchAssetProfile } from "@/lib/api";
import { categoryBadgeClasses } from "@/lib/commandParser";
import type { AssetProfileData, CacheMeta, TvInterval } from "@/lib/types";

const INTERVAL_OPTIONS: Array<{ label: string; value: TvInterval }> = [
  { label: "1m", value: "1" },
  { label: "15m", value: "15" },
  { label: "1H", value: "60" },
  { label: "1D", value: "D" },
  { label: "1W", value: "W" },
];

function fmtPrice(val: number | null | undefined): string {
  if (val === null || val === undefined) return "--";
  if (Math.abs(val) < 10) return val.toFixed(4);
  if (Math.abs(val) >= 1000) {
    return val.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }
  return val.toFixed(2);
}

export function TvChartPanel() {
  const {
    chartSymbol,
    chartLocked,
    toggleChartLock,
    focusedPanel,
    setActivePanel,
    maximizedPanel,
    toggleMaximize,
    globalSymbol,
    setLatestAssetProfile,
  } = useTerminal();

  const [interval, setInterval] = useState<TvInterval>("D");
  const [profile, setProfile] = useState<AssetProfileData | null>(null);
  const [meta, setMeta] = useState<CacheMeta | null>(null);

  const widgetContainerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let cancelled = false;
    fetchAssetProfile(chartSymbol, false)
      .then((res) => {
        if (cancelled) return;
        setProfile(res.data);
        setMeta(res.meta);
        if (chartSymbol === globalSymbol) {
          setLatestAssetProfile(res.data);
        }
      })
      .catch(() => {
        // Chart widget renders independently
      });
    return () => {
      cancelled = true;
    };
  }, [chartSymbol, globalSymbol, setLatestAssetProfile]);

  // Mount official TradingView Advanced Chart Widget with StrictMode-safe delayed injection
  useEffect(() => {
    const container = widgetContainerRef.current;
    if (!container) return;

    let disposed = false;
    const timer = setTimeout(() => {
      if (disposed || !widgetContainerRef.current) return;
      const target = widgetContainerRef.current;
      target.innerHTML = "";

      const widgetSlot = document.createElement("div");
      widgetSlot.className = "tradingview-widget-container__widget h-full w-full";
      widgetSlot.style.height = "100%";
      widgetSlot.style.width = "100%";
      target.appendChild(widgetSlot);

      const script = document.createElement("script");
      script.src =
        "https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js";
      script.type = "text/javascript";
      script.async = true;
      script.text = JSON.stringify({
        autosize: true,
        symbol: chartSymbol,
        interval,
        timezone: "Etc/UTC",
        theme: "dark",
        style: "1",
        locale: "en",
        backgroundColor: "#0a0a0a",
        gridColor: "rgba(31, 31, 31, 0.8)",
        hide_top_toolbar: false,
        hide_legend: false,
        allow_symbol_change: false,
        save_image: false,
        calendar: false,
        support_host: "https://www.tradingview.com",
      });
      target.appendChild(script);
    }, 35);

    return () => {
      disposed = true;
      clearTimeout(timer);
      if (widgetContainerRef.current) {
        widgetContainerRef.current.innerHTML = "";
      }
    };
  }, [chartSymbol, interval]);

  const isUp = (profile?.change_pct ?? 0) >= 0;
  const isMax = maximizedPanel === "chart";
  const category = profile?.symbol_info?.category ?? "STOCK";

  return (
    <section
      onMouseDownCapture={() => setActivePanel("chart")}
      className={`flex h-full min-h-[280px] flex-col bg-[#111111] ${
        focusedPanel === "chart" ? "ring-1 ring-inset ring-[#ff9800]" : ""
      }`}
    >
      {/* Header Strip */}
      <div className="flex flex-wrap items-center justify-between gap-1 border-b border-[#1f1f1f] bg-[#161616] px-2.5 py-1.5 text-[11px]">
        <div className="flex items-center gap-1.5 min-w-0">
          <span className="font-bold text-[#ff9800]">[GP]</span>
          <span className="font-bold text-[#e5e5e5]">{chartSymbol}</span>
          <span
            className={`border px-1 py-0 text-[9px] font-semibold ${categoryBadgeClasses(
              category
            )}`}
          >
            {category}
          </span>
          {profile?.price !== null && profile?.price !== undefined && (
            <>
              <span className="font-semibold text-[#e5e5e5]">
                {fmtPrice(profile.price)}
              </span>
              <span className={isUp ? "text-[#00c853]" : "text-[#ff1744]"}>
                {profile.change_pct !== null && profile.change_pct !== undefined
                  ? `${isUp ? "+" : ""}${profile.change_pct.toFixed(2)}%`
                  : "--"}
              </span>
            </>
          )}
        </div>

        <div className="flex items-center gap-1.5">
          <StatusBadge meta={meta} />

          {/* Timeframe Hotkeys */}
          <div className="flex border border-[#262626]">
            {INTERVAL_OPTIONS.map((opt) => (
              <button
                key={opt.value}
                type="button"
                onClick={() => setInterval(opt.value)}
                className={`px-1.5 py-0.5 text-[10px] font-semibold transition-colors ${
                  interval === opt.value
                    ? "bg-[#ff9800] text-[#0a0a0a]"
                    : "bg-[#111111] text-[#888888] hover:text-[#e5e5e5]"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={toggleChartLock}
            title={chartLocked ? "Unlock chart from pinned symbol" : "Lock chart to current symbol"}
            className={`border p-1 ${
              chartLocked
                ? "border-[#ff9800] bg-[#ff9800]/15 text-[#ff9800]"
                : "border-[#262626] text-[#888888] hover:text-[#e5e5e5]"
            }`}
          >
            {chartLocked ? <Lock className="h-3 w-3" /> : <Unlock className="h-3 w-3" />}
          </button>

          <button
            type="button"
            onClick={() => toggleMaximize("chart")}
            title={isMax ? "Restore 2x2 grid (z)" : "Maximize chart 1x1 (z)"}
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

      {/* Official TradingView Advanced Chart Embed Container */}
      <div className="relative flex-1 min-h-0 w-full bg-[#0a0a0a]">
        <div
          key={`${chartSymbol}-${interval}`}
          ref={widgetContainerRef}
          className="tradingview-widget-container h-full w-full"
        />
      </div>
    </section>
  );
}
