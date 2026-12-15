import React, { useState } from "react";
import {
  ChevronDown,
  ChevronUp,
  ExternalLink,
  FilterX,
  Quote,
  ShieldCheck,
} from "lucide-react";
import { VERDICT_STYLES } from "../constants/verdicts";

function HighlightedQuote({ text, highlights }) {
  if (!highlights || highlights.length === 0) {
    return <span>“{text}”</span>;
  }

  const escaped = highlights
    .filter((h) => h && h.trim().length > 1)
    .map((h) => h.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));

  if (escaped.length === 0) {
    return <span>“{text}”</span>;
  }

  const regex = new RegExp(`(${escaped.join("|")})`, "gi");
  const parts = text.split(regex);

  return (
    <span>
      “
      {parts.map((part, i) => {
        const isMatch = escaped.some((pattern) =>
          new RegExp(`^${pattern}$`, "i").test(part)
        );
        return isMatch ? (
          <mark
            key={i}
            className="bg-[#B7F397] text-[#0D0D0D] px-1 py-0.5 font-semibold border-b-2 border-[#16A34A]"
          >
            {part}
          </mark>
        ) : (
          <React.Fragment key={i}>{part}</React.Fragment>
        );
      })}
      ”
    </span>
  );
}

const ROLE_LABELS = {
  PRIMARY_SOURCE: "EARLIEST PRIMARY SOURCE",
  INTERMEDIATE_REPEAT: "DOWNSTREAM REPEAT",
  USER_CLAIM: "SUBMITTED CLAIM (LATEST)",
};

export default function Timeline({ timeline, droppedEntries }) {
  const [showDropped, setShowDropped] = useState(false);

  return (
    <section className="max-w-6xl mx-auto px-4 sm:px-6 py-10">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-6">
        <div>
          <div className="font-mono text-xs uppercase tracking-[0.18em] text-[#16A34A] font-bold">
            CHRONOLOGICAL PROVENANCE LEDGER
          </div>
          <h2 className="text-2xl sm:text-3xl font-bold tracking-tight">
            Earliest Primary Source → Latest Claim
          </h2>
        </div>
        <div className="font-mono text-xs text-[#0D0D0D]/70">
          {timeline.length} chronological node(s)
        </div>
      </div>

      {/* Vertical Timeline */}
      <div className="relative pl-6 sm:pl-9 space-y-6">
        <div
          aria-hidden="true"
          className="absolute left-[11px] sm:left-[17px] top-3 bottom-3 w-[2px] bg-[#0D0D0D]"
        />

        {timeline.map((node, index) => {
          const style = VERDICT_STYLES[node.verdict] || VERDICT_STYLES.CHANGED;
          const isPrimary = node.role === "PRIMARY_SOURCE";
          const isUserClaim = node.role === "USER_CLAIM";

          return (
            <div key={node.id} className="relative">
              {/* Timeline marker dot */}
              <div
                className={`absolute -left-6 sm:-left-9 top-5 w-6 h-6 sm:w-8 sm:h-8 border-2 border-[#0D0D0D] flex items-center justify-center font-mono text-[10px] font-bold ${
                  isPrimary
                    ? "bg-[#B7F397] text-[#0D0D0D]"
                    : isUserClaim
                    ? "bg-[#16A34A] text-white"
                    : "bg-white text-[#0D0D0D]"
                }`}
              >
                {isPrimary ? "T0" : isUserClaim ? "END" : `T${index}`}
              </div>

              {/* Card */}
              <article
                className={`border-2 border-[#0D0D0D] p-5 transition-all ${
                  isPrimary
                    ? "bg-[#FFFDF9] shadow-brutal"
                    : isUserClaim
                    ? "bg-white shadow-brutal-orange"
                    : "bg-white shadow-brutal-sm"
                }`}
              >
                {/* Meta header */}
                <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold px-2.5 py-0.5 bg-[#0D0D0D] text-white">
                      {node.published_date}
                    </span>
                    <span className="font-mono text-[11px] uppercase tracking-wider px-2 py-0.5 border border-[#0D0D0D]/40 text-[#0D0D0D]/80">
                      {ROLE_LABELS[node.role] || node.role}
                    </span>
                    {node.http_status === 200 && (
                      <span className="inline-flex items-center gap-1 font-mono text-[10px] uppercase px-2 py-0.5 bg-emerald-50 border border-emerald-700 text-emerald-800">
                        <ShieldCheck className="w-3 h-3" />
                        HTTP 200 · VERIFIED
                      </span>
                    )}
                  </div>

                  <span
                    className={`px-3 py-1 border-2 font-mono text-xs font-bold uppercase tracking-wider ${style.bg} ${style.text} ${style.border}`}
                  >
                    {node.verdict}
                  </span>
                </div>

                {/* Publisher + Title + URL */}
                <div className="mb-3">
                  <div className="text-lg sm:text-xl font-bold leading-snug">
                    {node.publisher}
                  </div>
                  {node.title && node.title !== node.publisher && (
                    <div className="text-sm text-[#0D0D0D]/75 font-medium mt-0.5">
                      {node.title}
                    </div>
                  )}
                  {node.url && (
                    <a
                      href={node.url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 font-mono text-xs text-[#16A34A] hover:underline mt-1 break-all"
                    >
                      <span>{node.url}</span>
                      <ExternalLink className="w-3 h-3 shrink-0" />
                    </a>
                  )}
                </div>

                {/* Highlighted exact_wording box */}
                <div className="border-2 border-[#0D0D0D] bg-[#F6F4EF] p-4 mb-3">
                  <div className="flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-[0.16em] text-[#0D0D0D]/60 mb-1.5">
                    <Quote className="w-3 h-3 text-[#16A34A]" />
                    <span>EXACT WORDING</span>
                  </div>
                  <p className="text-sm sm:text-base leading-relaxed font-medium">
                    <HighlightedQuote
                      text={node.exact_wording}
                      highlights={node.highlighted_segments}
                    />
                  </p>
                </div>

                {/* Diff note */}
                <div className="text-xs sm:text-sm text-[#0D0D0D]/80 flex items-start gap-2">
                  <span className="font-mono text-[10px] uppercase font-bold px-1.5 py-0.5 bg-[#0D0D0D]/10 shrink-0 mt-0.5">
                    DELTA
                  </span>
                  <span>{node.diff_note}</span>
                </div>
              </article>
            </div>
          );
        })}
      </div>

      {/* Step 04 Dropped Entries Drawer */}
      {droppedEntries && droppedEntries.length > 0 && (
        <div className="mt-8 border-2 border-[#0D0D0D] bg-white">
          <button
            type="button"
            onClick={() => setShowDropped((v) => !v)}
            className="w-full px-4 py-3 flex items-center justify-between font-mono text-xs font-semibold uppercase tracking-wider hover:bg-[#F6F4EF] transition-colors"
          >
            <span className="inline-flex items-center gap-2 text-rose-700">
              <FilterX className="w-4 h-4" />
              <span>
                Step 04 Python Verifier dropped {droppedEntries.length} unverified/failed candidate(s)
              </span>
            </span>
            {showDropped ? (
              <ChevronUp className="w-4 h-4" />
            ) : (
              <ChevronDown className="w-4 h-4" />
            )}
          </button>

          {showDropped && (
            <div className="border-t-2 border-[#0D0D0D] p-4 space-y-2 bg-[#FFFDF9]">
              {droppedEntries.map((item, idx) => (
                <div
                  key={idx}
                  className="border border-[#0D0D0D]/30 p-3 text-xs font-mono space-y-1 bg-white"
                >
                  <div className="font-bold">
                    {item.publisher} ({item.published_date})
                  </div>
                  <div className="text-[#0D0D0D]/70 break-all">{item.url}</div>
                  <div className="text-rose-700">Reason: {item.reason}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
