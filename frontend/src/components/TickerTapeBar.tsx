"use client";

import React, { useEffect, useRef } from "react";
import { useTerminal } from "@/context/TerminalContext";

const TAPE_SYMBOLS = [
  { proName: "NASDAQ:AAPL", title: "AAPL" },
  { proName: "MIL:UCG", title: "UCG.MI" },
  { proName: "SP:SPX", title: "S&P 500" },
  { proName: "BINANCE:BTCUSDT", title: "BTC/USDT" },
  { proName: "FX:EURUSD", title: "EUR/USD" },
  { proName: "CME_MINI:ES1!", title: "ES1!" },
  { proName: "COMEX:GC1!", title: "GOLD" },
  { proName: "NYMEX:CL1!", title: "WTI" },
  { proName: "TVC:US10Y", title: "US10Y" },
  { proName: "TVC:DXY", title: "DXY" },
];

export function TickerTapeBar() {
  const { showTickerTape } = useTerminal();
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el || !showTickerTape) return;

    let disposed = false;
    const timer = setTimeout(() => {
      if (disposed || !containerRef.current) return;
      const target = containerRef.current;
      target.innerHTML = "";

      const widgetDiv = document.createElement("div");
      widgetDiv.className = "tradingview-widget-container__widget";
      target.appendChild(widgetDiv);

      const script = document.createElement("script");
      script.src =
        "https://s3.tradingview.com/external-embedding/embed-widget-ticker-tape.js";
      script.type = "text/javascript";
      script.async = true;
      script.text = JSON.stringify({
        symbols: TAPE_SYMBOLS,
        showSymbolLogo: false,
        isTransparent: true,
        displayMode: "compact",
        colorTheme: "dark",
        locale: "en",
      });
      target.appendChild(script);
    }, 35);

    return () => {
      disposed = true;
      clearTimeout(timer);
      if (containerRef.current) {
        containerRef.current.innerHTML = "";
      }
    };
  }, [showTickerTape]);

  if (!showTickerTape) return null;

  return (
    <div className="h-[46px] shrink-0 overflow-hidden border-b border-[#1f1f1f] bg-[#0b0b0b]">
      <div
        ref={containerRef}
        className="tradingview-widget-container h-full w-full"
      />
    </div>
  );
}
