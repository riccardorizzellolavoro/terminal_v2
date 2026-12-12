"use client";

import React, { useEffect, useRef } from "react";

export function TvTechnicalWidget({ symbol }: { symbol: string }) {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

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
        "https://s3.tradingview.com/external-embedding/embed-widget-technical-analysis.js";
      script.type = "text/javascript";
      script.async = true;
      script.text = JSON.stringify({
        interval: "1D",
        width: "100%",
        isTransparent: true,
        height: 290,
        symbol,
        showIntervalTabs: true,
        displayMode: "single",
        locale: "en",
        colorTheme: "dark",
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
  }, [symbol]);

  return (
    <div className="mt-2 border border-[#1f1f1f] bg-[#0c0c0c] overflow-hidden">
      <div
        key={symbol}
        ref={containerRef}
        className="tradingview-widget-container w-full"
        style={{ height: "290px" }}
      />
    </div>
  );
}
