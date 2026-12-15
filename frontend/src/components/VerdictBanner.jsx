import React from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  FileSearch,
  ShieldCheck,
} from "lucide-react";
import { VERDICT_STYLES } from "../constants/verdicts";

export default function VerdictBanner({ result }) {
  const style = VERDICT_STYLES[result.verdict] || VERDICT_STYLES.CHANGED;
  const primary = result.primary_source;
  const vs = result.verification_summary;

  return (
    <section className="max-w-6xl mx-auto px-4 sm:px-6 pt-8">
      {result.fallback_reason && (
        <div className="mb-4 border-2 border-[#0D0D0D] bg-[#B7F397] px-4 py-2.5 flex items-center gap-2.5 text-xs font-mono">
          <AlertTriangle className="w-4 h-4 shrink-0 text-[#0D0D0D]" />
          <span>{result.fallback_reason}</span>
        </div>
      )}

      <div className="border-2 border-[#0D0D0D] bg-white shadow-brutal">
        {/* Top bar */}
        <div className="border-b-2 border-[#0D0D0D] px-5 py-4 flex flex-wrap items-center justify-between gap-3 bg-[#FFFDF9]">
          <div className="flex flex-wrap items-center gap-3">
            <span className="font-mono text-xs uppercase tracking-[0.16em] text-[#0D0D0D]/60">
              FINAL VERDICT
            </span>
            <span
              className={`px-3.5 py-1 border-2 font-mono text-sm font-bold tracking-wider uppercase ${style.bg} ${style.text} ${style.border}`}
            >
              {result.verdict}
            </span>
            <span className="font-mono text-[11px] uppercase px-2 py-0.5 border border-[#0D0D0D]/30 text-[#0D0D0D]/70">
              {result.mode === "live" ? "LIVE API" : "DEMO VERIFIED"} ·{" "}
              {result.duration_ms}ms
            </span>
          </div>

          <a
            href={result.langfuse_trace_url || result.langfuse_dashboard_url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 font-mono text-xs font-semibold uppercase tracking-wider px-3 py-1.5 border-2 border-[#0D0D0D] bg-[#0D0D0D] text-[#B7F397] hover:bg-[#16A34A] hover:text-white transition-colors"
          >
            <Activity className="w-3.5 h-3.5" />
            <span>
              {result.langfuse_trace_url ? "Open Langfuse Trace" : "Langfuse Dashboard"}
            </span>
            <ExternalLink className="w-3 h-3" />
          </a>
        </div>

        {/* Summary + Primary Source Grid */}
        <div className="grid md:grid-cols-12 divide-y-2 md:divide-y-0 md:divide-x-2 divide-[#0D0D0D]">
          {/* Left: Verdict analysis & atomic claims */}
          <div className="md:col-span-5 p-5 space-y-4">
            <div>
              <div className="font-mono text-[11px] uppercase tracking-[0.15em] text-[#0D0D0D]/60 mb-1.5">
                WHAT CHANGED
              </div>
              <p className="text-base font-medium leading-relaxed">
                {result.verdict_summary}
              </p>
            </div>

            <div>
              <div className="font-mono text-[11px] uppercase tracking-[0.15em] text-[#0D0D0D]/60 mb-2">
                01 · ATOMIC CHECKABLE CLAIMS ({result.atomic_claims.length})
              </div>
              <ul className="space-y-1.5">
                {result.atomic_claims.map((c, idx) => (
                  <li
                    key={idx}
                    className="flex items-start gap-2 text-xs sm:text-sm bg-[#F6F4EF] border border-[#0D0D0D]/30 px-2.5 py-1.5"
                  >
                    <span className="font-mono text-[#16A34A] font-bold">
                      0{idx + 1}
                    </span>
                    <span>{c}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="pt-2 border-t border-[#0D0D0D]/15 flex flex-wrap gap-2 font-mono text-[11px]">
              <span className="inline-flex items-center gap-1 px-2 py-1 bg-[#F6F4EF] border border-[#0D0D0D]">
                <ShieldCheck className="w-3.5 h-3.5 text-emerald-700" />
                {vs.verified_count}/{vs.total_candidates} Verified
              </span>
              <span className="inline-flex items-center gap-1 px-2 py-1 bg-[#F6F4EF] border border-[#0D0D0D]">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-700" />
                {vs.live_links_ok} Live HTTP 200
              </span>
              {vs.dropped_count > 0 && (
                <span className="inline-flex items-center gap-1 px-2 py-1 bg-rose-50 border border-rose-600 text-rose-800">
                  {vs.dropped_count} Dropped
                </span>
              )}
            </div>
          </div>

          {/* Right: Original Primary Source */}
          <div className="md:col-span-7 p-5 bg-[#FFFDF9]">
            <div className="flex items-center gap-2 font-mono text-[11px] uppercase tracking-[0.15em] text-[#16A34A] font-bold mb-2">
              <FileSearch className="w-4 h-4" />
              <span>03 · EARLIEST ORIGINAL PRIMARY SOURCE</span>
            </div>

            {primary.found ? (
              <div className="space-y-3">
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <h2 className="text-xl font-bold leading-snug">
                    {primary.publisher}
                  </h2>
                  <span className="font-mono text-xs px-2 py-0.5 bg-[#0D0D0D] text-white">
                    {primary.published_date}
                  </span>
                </div>

                {primary.title && (
                  <div className="text-sm font-semibold text-[#0D0D0D]/80">
                    {primary.title}
                  </div>
                )}

                {primary.exact_wording && (
                  <blockquote className="border-l-4 border-[#16A34A] bg-[#F6F4EF] p-3.5 text-sm sm:text-base font-medium leading-relaxed">
                    “{primary.exact_wording}”
                  </blockquote>
                )}

                {primary.cited_brief && (
                  <p className="text-xs sm:text-sm text-[#0D0D0D]/75 leading-relaxed">
                    <span className="font-mono uppercase text-[10px] font-bold mr-1.5 px-1.5 py-0.5 border border-[#0D0D0D]/30">
                      TinyResearch Brief
                    </span>
                    {primary.cited_brief}
                  </p>
                )}

                {primary.url && (
                  <a
                    href={primary.url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1.5 font-mono text-xs text-[#16A34A] hover:underline break-all"
                  >
                    <span>{primary.url}</span>
                    <ExternalLink className="w-3 h-3 shrink-0" />
                  </a>
                )}
              </div>
            ) : (
              <div className="border-2 border-dashed border-rose-600 bg-rose-50 p-5 space-y-2">
                <div className="font-mono text-sm font-bold text-rose-700 uppercase">
                  No Original Source Found
                </div>
                <p className="text-sm text-rose-950/85 leading-relaxed">
                  {primary.cited_brief ||
                    "Tracing citations yielded no verified primary study, official transcript, or live HTTP 200 record."}
                </p>
              </div>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
