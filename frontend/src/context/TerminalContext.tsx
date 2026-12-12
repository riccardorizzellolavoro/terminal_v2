"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { fetchHealth, fetchWatchlist, resolveSymbol } from "@/lib/api";
import { parseCommand } from "@/lib/commandParser";
import type {
  AssetCategory,
  AssetProfileData,
  SecFiling,
  WatchlistItem,
} from "@/lib/types";

export type PanelId = "chart" | "intel" | "watchlist" | "news_macro";
export type TopRightTab = "SCAN" | "FA" | "SEC";
export type BottomRightTab = "TOP" | "MACRO";

interface TerminalContextValue {
  globalSymbol: string;
  globalCategory: AssetCategory;
  setGlobalSymbol: (symbol: string, category?: AssetCategory) => void;
  resolveAndSetSymbol: (raw: string) => Promise<string>;

  chartLocked: boolean;
  chartSymbol: string;
  toggleChartLock: () => void;

  intelLocked: boolean;
  intelSymbol: string;
  toggleIntelLock: () => void;

  topRightTab: TopRightTab;
  setTopRightTab: (tab: TopRightTab) => void;
  scanMarket: string;
  setScanMarket: (market: string) => void;

  bottomRightTab: BottomRightTab;
  setBottomRightTab: (tab: BottomRightTab) => void;

  activePanel: PanelId;
  setActivePanel: (panel: PanelId) => void;
  focusedPanel: PanelId | null;
  focusPanel: (panel: PanelId) => void;
  maximizedPanel: PanelId | null;
  toggleMaximize: (panel?: PanelId) => void;

  showTickerTape: boolean;
  setShowTickerTape: React.Dispatch<React.SetStateAction<boolean>>;

  commandNotice: string | null;
  executeCommand: (raw: string) => Promise<boolean>;

  watchlist: WatchlistItem[];
  watchlistCategory: string;
  setWatchlistCategory: (cat: string) => void;
  watchlistLoading: boolean;
  selectedWatchlistIndex: number;
  setSelectedWatchlistIndex: (idx: number) => void;
  reloadWatchlist: (refreshQuotes?: boolean) => Promise<void>;

  backendOnline: boolean | null;
  aiSidebarOpen: boolean;
  setAiSidebarOpen: React.Dispatch<React.SetStateAction<boolean>>;

  latestAssetProfile: AssetProfileData | null;
  setLatestAssetProfile: (p: AssetProfileData | null) => void;
  selectedSecFiling: SecFiling | null;
  setSelectedSecFiling: (f: SecFiling | null) => void;
}

const TerminalContext = createContext<TerminalContextValue | null>(null);

export function TerminalProvider({ children }: { children: React.ReactNode }) {
  const [globalSymbol, setGlobalSymbolState] = useState<string>("NASDAQ:AAPL");
  const [globalCategory, setGlobalCategory] = useState<AssetCategory>("STOCK");

  const [chartLocked, setChartLocked] = useState<boolean>(false);
  const [chartPinnedSymbol, setChartPinnedSymbol] = useState<string>("NASDAQ:AAPL");
  const [intelLocked, setIntelLocked] = useState<boolean>(false);
  const [intelPinnedSymbol, setIntelPinnedSymbol] = useState<string>("NASDAQ:AAPL");

  const [topRightTab, setTopRightTab] = useState<TopRightTab>("FA");
  const [scanMarket, setScanMarket] = useState<string>("stocks");
  const [bottomRightTab, setBottomRightTab] = useState<BottomRightTab>("TOP");

  const [activePanel, setActivePanel] = useState<PanelId>("chart");
  const [focusedPanel, setFocusedPanel] = useState<PanelId | null>(null);
  const [maximizedPanel, setMaximizedPanel] = useState<PanelId | null>(null);
  const [showTickerTape, setShowTickerTape] = useState<boolean>(false);

  const [commandNotice, setCommandNotice] = useState<string | null>(null);

  const [watchlist, setWatchlist] = useState<WatchlistItem[]>([]);
  const [watchlistCategory, setWatchlistCategory] = useState<string>("ALL");
  const [watchlistLoading, setWatchlistLoading] = useState<boolean>(true);
  const [selectedWatchlistIndex, setSelectedWatchlistIndex] = useState<number>(0);

  const [backendOnline, setBackendOnline] = useState<boolean | null>(null);
  const [aiSidebarOpen, setAiSidebarOpen] = useState<boolean>(false);

  const [latestAssetProfile, setLatestAssetProfile] = useState<AssetProfileData | null>(null);
  const [selectedSecFiling, setSelectedSecFiling] = useState<SecFiling | null>(null);

  const noticeTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const focusTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const showNotice = useCallback((msg: string) => {
    setCommandNotice(msg);
    if (noticeTimeoutRef.current) clearTimeout(noticeTimeoutRef.current);
    noticeTimeoutRef.current = setTimeout(() => setCommandNotice(null), 3200);
  }, []);

  const focusPanel = useCallback((panel: PanelId) => {
    setActivePanel(panel);
    setFocusedPanel(panel);
    if (focusTimeoutRef.current) clearTimeout(focusTimeoutRef.current);
    focusTimeoutRef.current = setTimeout(() => setFocusedPanel(null), 1600);
  }, []);

  const toggleMaximize = useCallback(
    (panel?: PanelId) => {
      const target = panel ?? activePanel;
      setMaximizedPanel((prev) => (prev === target ? null : target));
    },
    [activePanel]
  );

  const setGlobalSymbol = useCallback(
    (symbol: string, category?: AssetCategory) => {
      const upper = symbol.trim().toUpperCase();
      if (!upper) return;
      setGlobalSymbolState(upper);
      if (category) setGlobalCategory(category);
      setSelectedSecFiling(null);
      const wlIdx = watchlist.findIndex((item) => item.symbol === upper);
      if (wlIdx >= 0) {
        setSelectedWatchlistIndex(wlIdx);
        if (!category) {
          setGlobalCategory(watchlist[wlIdx].asset_class as AssetCategory);
        }
      }
    },
    [watchlist]
  );

  const resolveAndSetSymbol = useCallback(
    async (raw: string): Promise<string> => {
      try {
        const info = await resolveSymbol(raw);
        setGlobalSymbol(info.tv_symbol, info.category);
        return info.tv_symbol;
      } catch {
        const upper = raw.trim().toUpperCase();
        setGlobalSymbol(upper);
        return upper;
      }
    },
    [setGlobalSymbol]
  );

  const toggleChartLock = useCallback(() => {
    setChartLocked((prev) => {
      const next = !prev;
      if (next) setChartPinnedSymbol(globalSymbol);
      return next;
    });
  }, [globalSymbol]);

  const toggleIntelLock = useCallback(() => {
    setIntelLocked((prev) => {
      const next = !prev;
      if (next) setIntelPinnedSymbol(globalSymbol);
      return next;
    });
  }, [globalSymbol]);

  const reloadWatchlist = useCallback(
    async (refreshQuotes = true) => {
      setWatchlistLoading(true);
      try {
        const items = await fetchWatchlist(watchlistCategory, refreshQuotes);
        setWatchlist(items);
        if (items.length > 0 && selectedWatchlistIndex >= items.length) {
          setSelectedWatchlistIndex(0);
        }
      } catch {
        // Keep existing list on transient error
      } finally {
        setWatchlistLoading(false);
      }
    },
    [watchlistCategory, selectedWatchlistIndex]
  );

  useEffect(() => {
    let active = true;
    const check = async () => {
      try {
        await fetchHealth();
        if (active) setBackendOnline(true);
      } catch {
        if (active) setBackendOnline(false);
      }
    };
    check();
    const timer = setInterval(check, 20000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, []);

  useEffect(() => {
    reloadWatchlist(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [watchlistCategory]);

  // Global keyboard shortcuts: Alt+A (AI), z (1x1 maximize), Esc (restore), j/k (watchlist)
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      const inInput =
        target &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.tagName === "SELECT" ||
          target.isContentEditable);

      if (e.altKey && e.key.toLowerCase() === "a") {
        e.preventDefault();
        setAiSidebarOpen((prev) => !prev);
        return;
      }

      if (inInput || e.metaKey || e.ctrlKey || e.altKey) return;

      if (e.key.toLowerCase() === "z") {
        e.preventDefault();
        toggleMaximize();
        return;
      }

      if (e.key === "Escape" && maximizedPanel !== null) {
        e.preventDefault();
        setMaximizedPanel(null);
        return;
      }

      if (watchlist.length > 0 && (e.key === "j" || e.key === "ArrowDown")) {
        e.preventDefault();
        const nextIdx = Math.min(watchlist.length - 1, selectedWatchlistIndex + 1);
        setSelectedWatchlistIndex(nextIdx);
        setGlobalSymbol(
          watchlist[nextIdx].symbol,
          watchlist[nextIdx].asset_class as AssetCategory
        );
        focusPanel("watchlist");
      } else if (watchlist.length > 0 && (e.key === "k" || e.key === "ArrowUp")) {
        e.preventDefault();
        const nextIdx = Math.max(0, selectedWatchlistIndex - 1);
        setSelectedWatchlistIndex(nextIdx);
        setGlobalSymbol(
          watchlist[nextIdx].symbol,
          watchlist[nextIdx].asset_class as AssetCategory
        );
        focusPanel("watchlist");
      }
    };

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [
    watchlist,
    selectedWatchlistIndex,
    setGlobalSymbol,
    focusPanel,
    toggleMaximize,
    maximizedPanel,
  ]);

  const executeCommand = useCallback(
    async (raw: string): Promise<boolean> => {
      const trimmed = raw.trim();
      if (!trimmed) return false;

      const parsed = parseCommand(trimmed);
      if (parsed.type === "UNKNOWN") {
        showNotice(`UNKNOWN CMD: "${trimmed}". TRY: NASDAQ:AAPL GP, MIL:UCG FA, SCAN crypto, MACRO`);
        return false;
      }

      const resolveCanonical = async (sym: string) => {
        try {
          const info = await resolveSymbol(sym);
          return info;
        } catch {
          return null;
        }
      };

      switch (parsed.type) {
        case "GP": {
          const info = await resolveCanonical(parsed.symbol);
          const resolvedSym = info?.tv_symbol ?? parsed.symbol;
          if (chartLocked) {
            setChartPinnedSymbol(resolvedSym);
          } else {
            setGlobalSymbol(resolvedSym, info?.category);
          }
          focusPanel("chart");
          showNotice(`${resolvedSym} GP`);
          return true;
        }

        case "FA": {
          const info = await resolveCanonical(parsed.symbol);
          const resolvedSym = info?.tv_symbol ?? parsed.symbol;
          if (intelLocked) {
            setIntelPinnedSymbol(resolvedSym);
          } else {
            setGlobalSymbol(resolvedSym, info?.category);
          }
          setTopRightTab("FA");
          focusPanel("intel");
          showNotice(`${resolvedSym} FA`);
          return true;
        }

        case "SEC": {
          const info = await resolveCanonical(parsed.symbol);
          const resolvedSym = info?.tv_symbol ?? parsed.symbol;
          if (intelLocked) {
            setIntelPinnedSymbol(resolvedSym);
          } else {
            setGlobalSymbol(resolvedSym, info?.category);
          }
          setTopRightTab("SEC");
          focusPanel("intel");
          showNotice(`${resolvedSym} SEC`);
          return true;
        }

        case "SCAN":
          setScanMarket(parsed.market);
          setTopRightTab("SCAN");
          focusPanel("intel");
          showNotice(`SCAN ${parsed.market.toUpperCase()}`);
          return true;

        case "TOP":
          setBottomRightTab("TOP");
          focusPanel("news_macro");
          showNotice("TOP WIRE");
          return true;

        case "MACRO":
          setBottomRightTab("MACRO");
          focusPanel("news_macro");
          showNotice("GLOBAL MACRO");
          return true;

        case "WL":
          focusPanel("watchlist");
          showNotice("WATCHLIST FOCUSED (J/K)");
          return true;

        case "SYMBOL": {
          const info = await resolveCanonical(parsed.symbol);
          const resolvedSym = info?.tv_symbol ?? parsed.symbol;
          setGlobalSymbol(resolvedSym, info?.category);
          showNotice(`ACTIVE -> ${resolvedSym}`);
          return true;
        }
      }
    },
    [chartLocked, intelLocked, focusPanel, setGlobalSymbol, showNotice]
  );

  const chartSymbol = chartLocked ? chartPinnedSymbol : globalSymbol;
  const intelSymbol = intelLocked ? intelPinnedSymbol : globalSymbol;

  const value = useMemo<TerminalContextValue>(
    () => ({
      globalSymbol,
      globalCategory,
      setGlobalSymbol,
      resolveAndSetSymbol,
      chartLocked,
      chartSymbol,
      toggleChartLock,
      intelLocked,
      intelSymbol,
      toggleIntelLock,
      topRightTab,
      setTopRightTab,
      scanMarket,
      setScanMarket,
      bottomRightTab,
      setBottomRightTab,
      activePanel,
      setActivePanel,
      focusedPanel,
      focusPanel,
      maximizedPanel,
      toggleMaximize,
      showTickerTape,
      setShowTickerTape,
      commandNotice,
      executeCommand,
      watchlist,
      watchlistCategory,
      setWatchlistCategory,
      watchlistLoading,
      selectedWatchlistIndex,
      setSelectedWatchlistIndex,
      reloadWatchlist,
      backendOnline,
      aiSidebarOpen,
      setAiSidebarOpen,
      latestAssetProfile,
      setLatestAssetProfile,
      selectedSecFiling,
      setSelectedSecFiling,
    }),
    [
      globalSymbol,
      globalCategory,
      setGlobalSymbol,
      resolveAndSetSymbol,
      chartLocked,
      chartSymbol,
      toggleChartLock,
      intelLocked,
      intelSymbol,
      toggleIntelLock,
      topRightTab,
      scanMarket,
      bottomRightTab,
      activePanel,
      focusedPanel,
      focusPanel,
      maximizedPanel,
      toggleMaximize,
      showTickerTape,
      commandNotice,
      executeCommand,
      watchlist,
      watchlistCategory,
      watchlistLoading,
      selectedWatchlistIndex,
      reloadWatchlist,
      backendOnline,
      aiSidebarOpen,
      latestAssetProfile,
      selectedSecFiling,
    ]
  );

  return <TerminalContext.Provider value={value}>{children}</TerminalContext.Provider>;
}

export function useTerminal(): TerminalContextValue {
  const ctx = useContext(TerminalContext);
  if (!ctx) throw new Error("useTerminal must be used inside TerminalProvider");
  return ctx;
}
