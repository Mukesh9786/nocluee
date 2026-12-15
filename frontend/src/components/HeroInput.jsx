import React from "react";
import { ArrowRight, Loader2, Sparkles } from "lucide-react";

export default function HeroInput({
  claim,
  onChangeClaim,
  onSubmit,
  isLoading,
  samples,
  onSelectSample,
}) {
  const handleKeyDown = (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter" && !isLoading) {
      e.preventDefault();
      onSubmit();
    }
  };

  return (
    <section className="bg-[#0D0D0D] text-white border-b-2 border-[#0D0D0D]">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 py-10 sm:py-12">
        <div className="flex items-center gap-2 font-mono text-xs tracking-[0.2em] text-[#B7F397] uppercase mb-4">
          <span className="inline-block w-2.5 h-2.5 bg-[#16A34A]" />
          <span>03 · CLAIM PROVENANCE TRACER</span>
        </div>

        <h1 className="text-4xl sm:text-5xl md:text-6xl font-bold tracking-tight leading-[1.03] mb-4">
          Paste any claim.
          <span className="block text-[#16A34A]">Trace it to the source.</span>
        </h1>

        <p className="text-white/75 text-base sm:text-lg max-w-2xl mb-7 leading-relaxed">
          Trace every article or post that repeated a viral statement back to its
          earliest verified primary source—and flag exactly what was{" "}
          <span className="font-mono text-xs px-1.5 py-0.5 bg-[#B7F397] text-[#0D0D0D] font-bold">
            ROUNDED
          </span>{" "}
          <span className="font-mono text-xs px-1.5 py-0.5 border border-white/40 text-white">
            CHANGED
          </span>{" "}
          <span className="font-mono text-xs px-1.5 py-0.5 border border-white/40 text-white">
            MISQUOTED
          </span>{" "}
          or{" "}
          <span className="font-mono text-xs px-1.5 py-0.5 border border-white/40 text-white">
            NO SOURCE FOUND
          </span>
          .
        </p>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            onSubmit();
          }}
          className="bg-[#F6F4EF] text-[#0D0D0D] border-2 border-[#0D0D0D] shadow-brutal-orange p-4 sm:p-5"
        >
          <label
            htmlFor="claim-textarea"
            className="block font-mono text-[11px] uppercase tracking-[0.16em] text-[#0D0D0D]/70 mb-2"
          >
            Input Viral Statement or Headline
          </label>
          <textarea
            id="claim-textarea"
            rows={3}
            value={claim}
            onChange={(e) => onChangeClaim(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder='e.g. "A Harvard study proved that 90% of remote workers are less productive and burnout doubled in 2024."'
            className="w-full bg-white border-2 border-[#0D0D0D] p-3.5 text-base sm:text-lg font-medium focus:outline-none focus:ring-2 focus:ring-[#16A34A] resize-y"
          />

          <div className="mt-4 flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1 font-mono text-[11px] uppercase tracking-wider text-[#0D0D0D]/70 mr-1">
                <Sparkles className="w-3.5 h-3.5 text-[#16A34A]" />
                Try sample:
              </span>
              {samples.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => onSelectSample(s.claim)}
                  className="text-left px-3 py-1.5 border-2 border-[#0D0D0D] bg-white hover:bg-[#B7F397] font-mono text-xs font-semibold transition-colors shadow-brutal-sm"
                >
                  {s.label}
                  <span className="ml-2 text-[10px] px-1 py-0.5 bg-[#0D0D0D] text-white">
                    {s.tag}
                  </span>
                </button>
              ))}
            </div>

            <button
              type="submit"
              disabled={isLoading || claim.trim().length < 5}
              className="inline-flex items-center justify-center gap-2 px-6 py-3 bg-[#16A34A] hover:bg-[#15803D] disabled:opacity-50 disabled:cursor-not-allowed text-white font-bold text-sm sm:text-base uppercase tracking-wider border-2 border-[#0D0D0D] shadow-brutal transition-all active:translate-x-[2px] active:translate-y-[2px]"
            >
              {isLoading ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>Tracing Pipeline...</span>
                </>
              ) : (
                <>
                  <span>Trace Claim</span>
                  <ArrowRight className="w-4 h-4" />
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </section>
  );
}
