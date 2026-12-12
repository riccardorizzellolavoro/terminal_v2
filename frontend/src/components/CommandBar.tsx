"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import { Activity, Bot, ChevronRight, Minimize2, Terminal } from "lucide-react";
import { useTerminal } from "@/context/TerminalContext";
import { searchSymbols } from "@/lib/api";
import {
  buildStaticSuggestions,
  categoryBadgeClasses,
  type CommandSuggestion,
} from "@/lib/commandParser";

export function CommandBar() {
  const {
    globalSymbol,
    globalCategory,
    executeCommand,
    setGlobalSymbol,
    commandNotice,
    backendOnline,
    aiSidebarOpen,
    setAiSidebarOpen,
    showTickerTape,
    setShowTickerTape,
    maximizedPanel,
    toggleMaximize,
  } = useTerminal();

  const [input, setInput] = useState("");
  const [open, setOpen] = useState(false);
  const [activeIdx, setActiveIdx] = useState(0);
  const [remoteSuggestions, setRemoteSuggestions] = useState<CommandSuggestion[]>([]);
  const [utcClock, setUtcClock] = useState("--:--:-- UTC");

  const inputRef = useRef<HTMLInputElement>(null);
  const wrapperRef = useRef<HTMLDivElement>(null);

  const staticSuggestions = useMemo(
    () => buildStaticSuggestions(input, globalSymbol),
    [input, globalSymbol]
  );

  // Debounced live TradingView multi-market symbol search when typing a ticker/query
  useEffect(() => {
    const clean = input.trim().replace(/^\/+/, "");
    if (!clean || clean.includes(" ") || clean.toUpperCase() === "SCAN") {
      setRemoteSuggestions([]);
      return;
    }

    let cancelled = false;
    const timer = setTimeout(async () => {
      try {
        const res = await searchSymbols(clean, null, 7);
        if (cancelled) return;
        setRemoteSuggestions(
          res.data.results.map((item) => ({
            command: item.tv_symbol,
            description: item.description || `${item.exchange} ${item.category}`,
            category: item.category,
          }))
        );
      } catch {
        if (!cancelled) setRemoteSuggestions([]);
      }
    }, 180);

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [input]);

  const suggestions = useMemo(() => {
    const merged: CommandSuggestion[] = [];
    const seen = new Set<string>();
    for (const s of [...staticSuggestions, ...remoteSuggestions]) {
      if (!seen.has(s.command)) {
        seen.add(s.command);
        merged.push(s);
      }
    }
    return merged.slice(0, 10);
  }, [staticSuggestions, remoteSuggestions]);

  useEffect(() => {
    const updateClock = () => {
      setUtcClock(new Date().toISOString().slice(11, 19) + " UTC");
    };
    updateClock();
    const t = setInterval(updateClock, 1000);
    return () => clearInterval(t);
  }, []);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      const inInput =
        target &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.tagName === "SELECT" ||
          target.isContentEditable);

      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        e.stopPropagation();
        inputRef.current?.focus();
        inputRef.current?.select();
        setOpen(true);
        return;
      }

      if (!inInput && !e.metaKey && !e.ctrlKey && !e.altKey && e.key === "/") {
        e.preventDefault();
        e.stopPropagation();
        requestAnimationFrame(() => {
          inputRef.current?.focus();
          inputRef.current?.select();
          setOpen(true);
        });
        return;
      }

      if (e.key === "Escape") {
        setOpen(false);
        inputRef.current?.blur();
      }
    };

    window.addEventListener("keydown", onKeyDown, true);
    return () => window.removeEventListener("keydown", onKeyDown, true);
  }, []);

  useEffect(() => {
    const onClickOutside = (e: MouseEvent) => {
      if (wrapperRef.current && !wrapperRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", onClickOutside);
    return () => document.removeEventListener("mousedown", onClickOutside);
  }, []);

  const submitCommand = async (cmdText: string, directCategory?: CommandSuggestion["category"]) => {
    if (directCategory) {
      setGlobalSymbol(cmdText, directCategory);
      setInput("");
      setOpen(false);
      requestAnimationFrame(() => inputRef.current?.blur());
      return;
    }
    const ok = await executeCommand(cmdText);
    if (ok) {
      setInput("");
      setOpen(false);
      requestAnimationFrame(() => inputRef.current?.blur());
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      setOpen(false);
      requestAnimationFrame(() => inputRef.current?.blur());
      return;
    }

    if (e.key === "ArrowDown") {
      e.preventDefault();
      setOpen(true);
      setActiveIdx((prev) => (suggestions.length ? (prev + 1) % suggestions.length : 0));
      return;
    }

    if (e.key === "ArrowUp") {
      e.preventDefault();
      setOpen(true);
      setActiveIdx((prev) =>
        suggestions.length ? (prev - 1 + suggestions.length) % suggestions.length : 0
      );
      return;
    }

    if (e.key === "Tab" && open && suggestions[activeIdx]) {
      e.preventDefault();
      setInput(suggestions[activeIdx].command);
      return;
    }

    if (e.key === "Enter") {
      e.preventDefault();
      if (input.trim()) {
        void submitCommand(input);
      } else if (open && suggestions[activeIdx]) {
        void submitCommand(suggestions[activeIdx].command, suggestions[activeIdx].category);
      }
    }
  };

  return (
    <header className="sticky top-0 z-40 flex h-10 shrink-0 items-center justify-between border-b border-[#1f1f1f] bg-[#0d0d0d] px-2.5 text-xs">
      {/* Brand + Active EXCHANGE:SYMBOL + Category Pill */}
      <div className="flex items-center gap-2 shrink-0">
        <div className="flex items-center gap-1.5 font-bold tracking-wider text-[#ff9800]">
          <Terminal className="h-3.5 w-3.5" />
          <span>OPENDESK</span>
        </div>
        <span className="border border-[#ff9800]/50 bg-[#ff9800]/10 px-1.5 py-0.5 text-[11px] font-bold text-[#ff9800]">
          {globalSymbol}
        </span>
        <span
          className={`hidden sm:inline border px-1 py-0.5 text-[9px] font-semibold ${categoryBadgeClasses(
            globalCategory
          )}`}
        >
          {globalCategory}
        </span>
      </div>

      {/* Center Multi-Market Command Input */}
      <div ref={wrapperRef} className="relative mx-2.5 flex-1 max-w-2xl">
        <div className="flex items-center border border-[#262626] bg-[#0a0a0a] focus-within:border-[#ff9800]">
          <ChevronRight className="ml-2 h-3.5 w-3.5 text-[#ff9800] shrink-0" />
          <input
            ref={inputRef}
            type="text"
            value={input}
            onFocus={() => {
              setOpen(true);
              setActiveIdx(0);
            }}
            onChange={(e) => {
              const val = e.target.value.replace(/^\/+/, "").toUpperCase();
              setInput(val);
              setOpen(true);
              setActiveIdx(0);
            }}
            onKeyDown={handleKeyDown}
            placeholder="EXCHANGE:SYMBOL [GP|FA|SEC] | SCAN crypto | MACRO | TOP [/]"
            aria-label="Global terminal command bar"
            className="w-full bg-transparent px-2 py-1 text-xs uppercase tracking-wide text-[#ff9800] placeholder:text-[#555555] focus:outline-none"
          />
          <span className="mr-2 hidden md:inline text-[10px] text-[#555555] shrink-0">
            ENTER
          </span>
        </div>

        {open && suggestions.length > 0 && (
          <div className="absolute left-0 right-0 top-full z-50 mt-0.5 max-h-72 overflow-auto border border-[#2b2b2b] bg-[#111111] shadow-2xl">
            {suggestions.map((s, idx) => (
              <button
                key={`${s.command}-${idx}`}
                type="button"
                onMouseDown={(e) => {
                  e.preventDefault();
                  void submitCommand(s.command, s.category);
                }}
                onMouseEnter={() => setActiveIdx(idx)}
                className={`flex w-full items-center justify-between gap-2 px-2.5 py-1.5 text-left text-xs ${
                  idx === activeIdx
                    ? "bg-[#ff9800]/15 text-[#ff9800]"
                    : "text-[#d4d4d4] hover:bg-[#191919]"
                }`}
              >
                <div className="flex items-center gap-2 min-w-0">
                  <span className="font-semibold tracking-wide shrink-0">{s.command}</span>
                  {s.category && (
                    <span
                      className={`border px-1 py-0 text-[9px] font-semibold shrink-0 ${categoryBadgeClasses(
                        s.category
                      )}`}
                    >
                      {s.category}
                    </span>
                  )}
                </div>
                <span className="truncate text-[11px] text-[#777777]">{s.description}</span>
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Right Status Strip */}
      <div className="flex items-center gap-1.5 shrink-0">
        {commandNotice && (
          <span className="hidden xl:inline border border-[#ff9800]/40 bg-[#ff9800]/10 px-2 py-0.5 text-[10px] text-[#ff9800]">
            {commandNotice}
          </span>
        )}

        {maximizedPanel && (
          <button
            type="button"
            onClick={() => toggleMaximize(maximizedPanel)}
            title="Restore 2x2 grid (z or Esc)"
            className="flex items-center gap-1 border border-[#ff9800]/60 bg-[#ff9800]/15 px-1.5 py-0.5 text-[10px] font-semibold text-[#ff9800]"
          >
            <Minimize2 className="h-3 w-3" />
            <span className="hidden sm:inline">2x2 [Z]</span>
          </button>
        )}

        <button
          type="button"
          onClick={() => setShowTickerTape((v) => !v)}
          title="Toggle TradingView Ticker Tape bar"
          className={`hidden sm:flex items-center gap-1 border px-1.5 py-0.5 text-[10px] ${
            showTickerTape
              ? "border-[#ff9800] bg-[#ff9800]/15 text-[#ff9800]"
              : "border-[#262626] bg-[#141414] text-[#888888] hover:text-[#e5e5e5]"
          }`}
        >
          <Activity className="h-3 w-3" />
          <span>TAPE</span>
        </button>

        <div className="hidden md:flex items-center gap-1.5 px-1 text-[11px] text-[#888888]">
          <span
            className={`h-2 w-2 rounded-full ${
              backendOnline === true
                ? "bg-[#00c853]"
                : backendOnline === false
                ? "bg-[#ff1744]"
                : "bg-[#666666]"
            }`}
            title={backendOnline ? "FastAPI backend connected" : "Backend offline"}
          />
          <span>{backendOnline === false ? "OFF" : "API"}</span>
        </div>

        <span className="hidden lg:inline text-[11px] text-[#777777]">{utcClock}</span>

        <button
          type="button"
          onClick={() => setAiSidebarOpen((v) => !v)}
          title="Toggle optional BYOK AI Analyst Sidebar (Alt+A)"
          className={`flex items-center gap-1 border px-2 py-0.5 text-[11px] font-medium transition-colors ${
            aiSidebarOpen
              ? "border-[#ff9800] bg-[#ff9800]/15 text-[#ff9800]"
              : "border-[#262626] bg-[#141414] text-[#a3a3a3] hover:border-[#404040] hover:text-[#e5e5e5]"
          }`}
        >
          <Bot className="h-3.5 w-3.5" />
          <span>AI</span>
        </button>
      </div>
    </header>
  );
}
