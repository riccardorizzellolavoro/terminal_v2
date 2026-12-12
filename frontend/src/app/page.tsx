"use client";

import { AiAnalystSidebar } from "@/components/AiAnalystSidebar";
import { CommandBar } from "@/components/CommandBar";
import { TickerTapeBar } from "@/components/TickerTapeBar";
import { WorkspaceGrid } from "@/components/WorkspaceGrid";
import { TerminalProvider } from "@/context/TerminalContext";

export default function TerminalPage() {
  return (
    <TerminalProvider>
      <div className="flex min-h-screen lg:h-screen lg:overflow-hidden flex-col bg-[#0a0a0a] text-[#e5e5e5]">
        <CommandBar />
        <TickerTapeBar />
        <div className="flex flex-1 min-h-0">
          <WorkspaceGrid />
          <AiAnalystSidebar />
        </div>
      </div>
    </TerminalProvider>
  );
}
