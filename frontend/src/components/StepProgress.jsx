import React from "react";
import { Check, Loader2 } from "lucide-react";
import { PIPELINE_STEPS } from "../constants/verdicts";

export default function StepProgress({ stepStates, isLoading }) {
  return (
    <section className="max-w-6xl mx-auto px-4 sm:px-6 pt-8">
      <div className="flex items-center justify-between mb-3">
        <div className="font-mono text-xs font-semibold uppercase tracking-[0.18em] text-[#0D0D0D]/80">
          HOW IT WORKS · 6-STEP VERIFICATION PIPELINE
        </div>
        {isLoading && (
          <div className="font-mono text-xs text-[#FF5500] font-semibold uppercase tracking-wider flex items-center gap-1.5">
            <Loader2 className="w-3.5 h-3.5 animate-spin" />
            <span>Executing sequentially</span>
          </div>
        )}
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        {PIPELINE_STEPS.map((step) => {
          const state = stepStates[step.id] || { status: "idle", detail: "" };
          const isActive = state.status === "active";
          const isDone = state.status === "done";
          const isShowCard = step.id === "06_show";

          let cardClass = "bg-[#FFFDF9] text-[#0D0D0D]";
          if (isShowCard && (isDone || isActive)) {
            cardClass = "bg-[#0D0D0D] text-white shadow-brutal";
          } else if (isActive) {
            cardClass = "bg-[#FF5500] text-white shadow-brutal";
          } else if (isDone) {
            cardClass = "bg-white text-[#0D0D0D] shadow-brutal-sm";
          }

          return (
            <div
              key={step.id}
              className={`border-2 border-[#0D0D0D] p-3.5 flex flex-col justify-between transition-all ${cardClass}`}
            >
              <div>
                <div className="flex items-center justify-between mb-2">
                  <span
                    className={`font-mono text-xs font-bold ${
                      isShowCard && (isDone || isActive)
                        ? "text-[#DFFF4F]"
                        : isActive
                        ? "text-white"
                        : "text-[#FF5500]"
                    }`}
                  >
                    {step.num}
                  </span>
                  {isActive && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                  {isDone && (
                    <span
                      className={`w-4 h-4 flex items-center justify-center border border-[#0D0D0D] ${
                        isShowCard
                          ? "bg-[#DFFF4F] text-[#0D0D0D]"
                          : "bg-[#DFFF4F] text-[#0D0D0D]"
                      }`}
                    >
                      <Check className="w-3 h-3 stroke-[3]" />
                    </span>
                  )}
                </div>

                <div className="font-bold text-base leading-tight mb-1">
                  {step.title}
                </div>
                <p
                  className={`text-xs leading-snug ${
                    isActive
                      ? "text-white/90"
                      : isShowCard && isDone
                      ? "text-white/80"
                      : "text-[#0D0D0D]/70"
                  }`}
                >
                  {state.detail || step.subtitle}
                </p>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
