"use client";

import type { CacheMeta } from "@/lib/types";

function formatShortTime(iso: string): string {
  try {
    const d = new Date(iso);
    return d.toISOString().slice(11, 19) + "Z";
  } catch {
    return iso;
  }
}

export function StatusBadge({ meta }: { meta?: CacheMeta | null }) {
  if (!meta) return null;

  if (meta.stale) {
    return (
      <span
        title={`Stale snapshot served (${meta.provider} @ ${meta.fetched_at})${
          meta.stale_reason ? `: ${meta.stale_reason}` : ""
        }`}
        className="inline-flex items-center gap-1 border border-[#ff9800]/60 bg-[#ff9800]/15 px-1.5 py-0.5 text-[10px] font-semibold tracking-wider text-[#ff9800]"
      >
        <span className="h-1.5 w-1.5 rounded-full bg-[#ff9800]" />
        STALE {formatShortTime(meta.fetched_at)}
      </span>
    );
  }

  if (meta.cache_hit) {
    return (
      <span
        title={`Cached via ${meta.provider} @ ${meta.fetched_at}`}
        className="inline-flex items-center gap-1 border border-[#262626] bg-[#161616] px-1.5 py-0.5 text-[10px] text-[#888888]"
      >
        <span className="h-1.5 w-1.5 rounded-full bg-[#666666]" />
        CACHED {formatShortTime(meta.fetched_at)}
      </span>
    );
  }

  return (
    <span
      title={`Live via ${meta.provider} @ ${meta.fetched_at}`}
      className="inline-flex items-center gap-1 border border-[#00c853]/40 bg-[#00c853]/10 px-1.5 py-0.5 text-[10px] text-[#00c853]"
    >
      <span className="h-1.5 w-1.5 rounded-full bg-[#00c853]" />
      LIVE
    </span>
  );
}
