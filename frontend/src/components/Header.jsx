import React from "react";
import { Activity, ExternalLink, FlaskConical, Radio } from "lucide-react";

export default function Header({
  mockMode,
  onToggleMockMode,
  langfuseUrl,
  health,
}) {
  const dashboardUrl =
    langfuseUrl || health?.langfuse_dashboard_url || "https://cloud.langfuse.com";

  return (
    <header className="border-b-2 border-[#0D0D0D] bg-[#F6F4EF] sticky top-0 z-30">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 bg-[#16A34A] border-2 border-[#0D0D0D] shadow-brutal-sm flex items-center justify-center font-mono font-bold text-white text-sm">
            RC
          </div>
          <div>
            <div className="font-bold tracking-tight text-base sm:text-lg leading-none">
              REALITY CHECK ENGINE
            </div>
            <div className="font-mono text-[10px] tracking-[0.18em] text-[#0D0D0D]/70 uppercase mt-0.5">
              NOCLUE × TINYFISH · ADK + LANGFUSE
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2 sm:gap-3">
          <button
            type="button"
            onClick={onToggleMockMode}
            title="Toggle Demo/Fallback Mode for live pitching"
            className={`flex items-center gap-2 px-3 py-1.5 border-2 border-[#0D0D0D] font-mono text-xs font-semibold uppercase tracking-wider transition-all shadow-brutal-sm active:translate-x-[1px] active:translate-y-[1px] ${
              mockMode
                ? "bg-[#B7F397] text-[#0D0D0D]"
                : "bg-white text-[#0D0D0D] hover:bg-[#0D0D0D] hover:text-white"
            }`}
          >
            {mockMode ? (
              <>
                <FlaskConical className="w-3.5 h-3.5" />
                <span>Demo Mode: ON</span>
              </>
            ) : (
              <>
                <Radio className="w-3.5 h-3.5 text-[#16A34A]" />
                <span>Live API</span>
              </>
            )}
          </button>

          <a
            href={dashboardUrl}
            target="_blank"
            rel="noreferrer"
            className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 border-2 border-[#0D0D0D] bg-white hover:bg-[#0D0D0D] hover:text-white font-mono text-xs font-medium uppercase tracking-wider transition-colors"
          >
            <Activity className="w-3.5 h-3.5 text-[#16A34A]" />
            <span>{langfuseUrl ? "Langfuse Trace" : "Langfuse"}</span>
            <ExternalLink className="w-3 h-3" />
          </a>
        </div>
      </div>
    </header>
  );
}
