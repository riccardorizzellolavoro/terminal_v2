"use client";

import { IntelScreenerPanel } from "@/components/panels/IntelScreenerPanel";
import { NewsMacroPanel } from "@/components/panels/NewsMacroPanel";
import { TvChartPanel } from "@/components/panels/TvChartPanel";
import { WatchlistPanel } from "@/components/panels/WatchlistPanel";
import { useTerminal } from "@/context/TerminalContext";

export function WorkspaceGrid() {
  const { maximizedPanel } = useTerminal();

  if (maximizedPanel === "chart") {
    return (
      <main className="grid flex-1 min-h-0 grid-cols-1 grid-rows-1 bg-[#1f1f1f]">
        <div className="min-h-0 overflow-hidden">
          <TvChartPanel />
        </div>
      </main>
    );
  }

  if (maximizedPanel === "intel") {
    return (
      <main className="grid flex-1 min-h-0 grid-cols-1 grid-rows-1 bg-[#1f1f1f]">
        <div className="min-h-0 overflow-hidden">
          <IntelScreenerPanel />
        </div>
      </main>
    );
  }

  if (maximizedPanel === "watchlist") {
    return (
      <main className="grid flex-1 min-h-0 grid-cols-1 grid-rows-1 bg-[#1f1f1f]">
        <div className="min-h-0 overflow-hidden">
          <WatchlistPanel />
        </div>
      </main>
    );
  }

  if (maximizedPanel === "news_macro") {
    return (
      <main className="grid flex-1 min-h-0 grid-cols-1 grid-rows-1 bg-[#1f1f1f]">
        <div className="min-h-0 overflow-hidden">
          <NewsMacroPanel />
        </div>
      </main>
    );
  }

  return (
    <main className="grid flex-1 min-h-0 grid-cols-1 gap-[1px] bg-[#1f1f1f] lg:grid-cols-2 lg:grid-rows-2">
      <div className="min-h-0 overflow-hidden">
        <TvChartPanel />
      </div>
      <div className="min-h-0 overflow-hidden">
        <IntelScreenerPanel />
      </div>
      <div className="min-h-0 overflow-hidden">
        <WatchlistPanel />
      </div>
      <div className="min-h-0 overflow-hidden">
        <NewsMacroPanel />
      </div>
    </main>
  );
}
