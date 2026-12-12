"use client";

import React, { useEffect, useState } from "react";
import { Bot, Send, Trash2, X } from "lucide-react";
import { useTerminal } from "@/context/TerminalContext";
import { fetchSecExcerpt, queryAiAnalyst } from "@/lib/api";
import type { AiProvider } from "@/lib/types";

interface ChatTurn {
  role: "user" | "assistant" | "error";
  content: string;
  meta?: string;
}

const STORAGE_KEY_PROVIDER = "opendesk_ai_provider";
const STORAGE_KEY_MODEL = "opendesk_ai_model";
const STORAGE_KEY_APIKEY = "opendesk_ai_key";

const DEFAULT_MODELS: Record<AiProvider, string> = {
  openai: "gpt-4o-mini",
  anthropic: "claude-3-5-haiku-latest",
  gemini: "gemini-2.5-flash",
};

export function AiAnalystSidebar() {
  const {
    aiSidebarOpen,
    setAiSidebarOpen,
    globalSymbol,
    globalCategory,
    latestAssetProfile,
    selectedSecFiling,
  } = useTerminal();

  const [provider, setProvider] = useState<AiProvider>("openai");
  const [model, setModel] = useState<string>(DEFAULT_MODELS.openai);
  const [apiKey, setApiKey] = useState<string>("");

  const [attachScanner, setAttachScanner] = useState(true);
  const [attachFa, setAttachFa] = useState(true);
  const [attachSec, setAttachSec] = useState(true);

  const [secExcerpt, setSecExcerpt] = useState<string | null>(null);
  const [secLoading, setSecLoading] = useState(false);

  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [messages, setMessages] = useState<ChatTurn[]>([]);

  useEffect(() => {
    try {
      const savedProv = localStorage.getItem(STORAGE_KEY_PROVIDER) as AiProvider | null;
      const savedModel = localStorage.getItem(STORAGE_KEY_MODEL);
      const savedKey = localStorage.getItem(STORAGE_KEY_APIKEY);
      if (savedProv && savedProv in DEFAULT_MODELS) {
        setProvider(savedProv);
      }
      if (savedModel) setModel(savedModel);
      if (savedKey) setApiKey(savedKey);
    } catch {
      // ignore storage restrictions
    }
  }, []);

  useEffect(() => {
    if (!selectedSecFiling) {
      setSecExcerpt(null);
      return;
    }
    let cancelled = false;
    setSecLoading(true);
    fetchSecExcerpt(
      globalSymbol,
      selectedSecFiling.accession_number,
      selectedSecFiling.primary_document
    )
      .then((res) => {
        if (!cancelled) setSecExcerpt(res.data.text);
      })
      .catch(() => {
        if (!cancelled) setSecExcerpt(null);
      })
      .finally(() => {
        if (!cancelled) setSecLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedSecFiling, globalSymbol]);

  if (!aiSidebarOpen) return null;

  const handleProviderChange = (next: AiProvider) => {
    setProvider(next);
    setModel(DEFAULT_MODELS[next]);
    try {
      localStorage.setItem(STORAGE_KEY_PROVIDER, next);
      localStorage.setItem(STORAGE_KEY_MODEL, DEFAULT_MODELS[next]);
    } catch {
      // ignore
    }
  };

  const handleSaveKey = (val: string) => {
    setApiKey(val);
    try {
      localStorage.setItem(STORAGE_KEY_APIKEY, val);
    } catch {
      // ignore
    }
  };

  const handleClearKey = () => {
    setApiKey("");
    try {
      localStorage.removeItem(STORAGE_KEY_APIKEY);
    } catch {
      // ignore
    }
  };

  const handleAsk = async (e: React.FormEvent) => {
    e.preventDefault();
    const q = question.trim();
    if (!q || asking) return;

    setMessages((prev) => [...prev, { role: "user", content: q }]);
    setQuestion("");
    setAsking(true);

    try {
      const profileSnapshot = latestAssetProfile
        ? {
            tv_symbol: latestAssetProfile.symbol_info.tv_symbol,
            category: latestAssetProfile.symbol_info.category,
            description: latestAssetProfile.symbol_info.description,
            price: latestAssetProfile.price,
            change_pct: latestAssetProfile.change_pct,
            volume: latestAssetProfile.volume,
            currency: latestAssetProfile.currency,
            week52_high: latestAssetProfile.week52_high,
            week52_low: latestAssetProfile.week52_low,
          }
        : null;

      const res = await queryAiAnalyst({
        question: q,
        ticker: globalSymbol,
        category: globalCategory,
        provider,
        model: model.trim() || undefined,
        apiKey: apiKey.trim() || undefined,
        context: {
          asset_profile: attachScanner ? profileSnapshot : null,
          technicals:
            attachScanner && latestAssetProfile
              ? (latestAssetProfile.technicals as unknown as Record<string, unknown>)
              : null,
          fundamentals:
            attachFa && latestAssetProfile?.fundamentals
              ? (latestAssetProfile.fundamentals as unknown as Record<string, unknown>)
              : null,
          sec_excerpt: attachSec ? secExcerpt : null,
          sec_meta:
            attachSec && selectedSecFiling
              ? {
                  form: selectedSecFiling.form,
                  filing_date: selectedSecFiling.filing_date,
                }
              : null,
        },
      });
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: res.answer,
          meta: `${res.provider}/${res.model} · grounded: ${res.context_sources_used.join(", ")}`,
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: "error",
          content: err instanceof Error ? err.message : "AI query failed",
        },
      ]);
    } finally {
      setAsking(false);
    }
  };

  return (
    <aside className="flex w-full sm:w-[340px] shrink-0 flex-col border-l border-[#1f1f1f] bg-[#0e0e0e] text-[11px]">
      {/* Drawer Header */}
      <div className="flex items-center justify-between border-b border-[#1f1f1f] bg-[#161616] px-2.5 py-1.5">
        <div className="flex items-center gap-1.5 font-bold text-[#ff9800]">
          <Bot className="h-3.5 w-3.5" />
          <span>BYOK AI ANALYST</span>
          <span className="text-[10px] font-normal text-[#777777]">(OPTIONAL)</span>
        </div>
        <button
          type="button"
          onClick={() => setAiSidebarOpen(false)}
          className="text-[#888888] hover:text-[#e5e5e5]"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      </div>

      {/* BYOK Settings */}
      <div className="space-y-1.5 border-b border-[#1f1f1f] bg-[#111111] p-2.5">
        <div className="grid grid-cols-2 gap-1.5">
          <select
            value={provider}
            onChange={(e) => handleProviderChange(e.target.value as AiProvider)}
            className="border border-[#262626] bg-[#0a0a0a] px-1.5 py-1 text-[11px] text-[#e5e5e5] focus:border-[#ff9800] focus:outline-none"
          >
            <option value="openai">OpenAI</option>
            <option value="anthropic">Anthropic</option>
            <option value="gemini">Gemini</option>
          </select>
          <input
            type="text"
            value={model}
            onChange={(e) => {
              setModel(e.target.value);
              try {
                localStorage.setItem(STORAGE_KEY_MODEL, e.target.value);
              } catch {
                // ignore
              }
            }}
            placeholder="Model ID"
            className="border border-[#262626] bg-[#0a0a0a] px-1.5 py-1 text-[11px] text-[#e5e5e5] focus:border-[#ff9800] focus:outline-none"
          />
        </div>

        <div className="flex items-center gap-1">
          <input
            type="password"
            value={apiKey}
            onChange={(e) => handleSaveKey(e.target.value)}
            placeholder="API Key (stored in localStorage or .env)"
            className="flex-1 border border-[#262626] bg-[#0a0a0a] px-1.5 py-1 text-[11px] text-[#e5e5e5] placeholder:text-[#555555] focus:border-[#ff9800] focus:outline-none"
          />
          {apiKey && (
            <button
              type="button"
              onClick={handleClearKey}
              title="Clear stored key"
              className="border border-[#262626] p-1 text-[#888888] hover:text-[#ff1744]"
            >
              <Trash2 className="h-3 w-3" />
            </button>
          )}
        </div>

        {/* Grounded Context Checkboxes */}
        <div className="flex flex-wrap items-center gap-2 pt-0.5 text-[10px] text-[#888888]">
          <span className="font-semibold text-[#ff9800]">{globalSymbol}:</span>
          <label className="inline-flex items-center gap-1 cursor-pointer">
            <input
              type="checkbox"
              checked={attachScanner}
              onChange={(e) => setAttachScanner(e.target.checked)}
              className="accent-[#ff9800]"
            />
            Scanner/Tech
          </label>
          <label className="inline-flex items-center gap-1 cursor-pointer">
            <input
              type="checkbox"
              checked={attachFa}
              onChange={(e) => setAttachFa(e.target.checked)}
              className="accent-[#ff9800]"
            />
            FA
          </label>
          <label className="inline-flex items-center gap-1 cursor-pointer">
            <input
              type="checkbox"
              checked={attachSec}
              onChange={(e) => setAttachSec(e.target.checked)}
              className="accent-[#ff9800]"
            />
            SEC {secLoading ? "(...)" : selectedSecFiling ? `(${selectedSecFiling.form})` : "(none)"}
          </label>
        </div>
      </div>

      {/* Chat Transcript */}
      <div className="flex-1 space-y-2 overflow-auto p-2.5">
        {messages.length === 0 && (
          <div className="border border-[#1f1f1f] bg-[#121212] p-2.5 text-[10px] leading-relaxed text-[#777777]">
            Optional BYOK assistant. Supply a key above (or in backend <code>.env</code>) to ask questions grounded in {globalSymbol}&apos;s scanner metrics, technicals, fundamentals, or SEC filing text across any asset class.
          </div>
        )}
        {messages.map((m, idx) => (
          <div
            key={idx}
            className={`border p-2 ${
              m.role === "user"
                ? "border-[#ff9800]/40 bg-[#ff9800]/5 text-[#e5e5e5]"
                : m.role === "error"
                ? "border-[#ff1744]/50 bg-[#ff1744]/10 text-[#ff1744]"
                : "border-[#222222] bg-[#141414] text-[#d4d4d4]"
            }`}
          >
            <div className="mb-1 text-[9px] font-bold uppercase tracking-wider text-[#888888]">
              {m.role === "user" ? "YOU" : m.role === "error" ? "ERROR" : "ANALYST"}
            </div>
            <div className="whitespace-pre-wrap leading-relaxed">{m.content}</div>
            {m.meta && (
              <div className="mt-1.5 border-t border-[#222222] pt-1 text-[9px] text-[#666666]">
                {m.meta}
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Question Input */}
      <form onSubmit={handleAsk} className="flex border-t border-[#1f1f1f] bg-[#111111] p-2 gap-1.5">
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder={`Ask about ${globalSymbol}...`}
          className="flex-1 border border-[#262626] bg-[#0a0a0a] px-2 py-1 text-[11px] text-[#e5e5e5] placeholder:text-[#555555] focus:border-[#ff9800] focus:outline-none"
        />
        <button
          type="submit"
          disabled={asking}
          className="border border-[#ff9800]/60 bg-[#ff9800]/15 px-2.5 py-1 text-[#ff9800] hover:bg-[#ff9800] hover:text-[#0a0a0a] disabled:opacity-50"
        >
          <Send className="h-3.5 w-3.5" />
        </button>
      </form>
    </aside>
  );
}
