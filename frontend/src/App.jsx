import React, { useEffect, useState } from "react";
import Header from "./components/Header";
import HeroInput from "./components/HeroInput";
import StepProgress from "./components/StepProgress";
import VerdictBanner from "./components/VerdictBanner";
import Timeline from "./components/Timeline";
import Chatbot from "./components/Chatbot";
import { PIPELINE_STEPS } from "./constants/verdicts";

const DEFAULT_SAMPLES = [
  {
    id: "remote-productivity",
    label: "Remote Work Productivity",
    tag: "ROUNDED",
    claim:
      "A Harvard study proved that 90% of remote workers are less productive and burnout doubled in 2024.",
  },
  {
    id: "ai-jobs-quote",
    label: "AI Engineering Jobs Quote",
    tag: "MISQUOTED",
    claim:
      "OpenAI's CEO admitted AI will eliminate 80% of all software engineering jobs within 2 years.",
  },
];

function initialStepStates() {
  return Object.fromEntries(
    PIPELINE_STEPS.map((s) => [s.id, { status: "idle", detail: "" }])
  );
}

export default function App() {
  const [claim, setClaim] = useState(DEFAULT_SAMPLES[0].claim);
  const [samples, setSamples] = useState(DEFAULT_SAMPLES);
  const [mockMode, setMockMode] = useState(false);
  const [health, setHealth] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [stepStates, setStepStates] = useState(initialStepStates);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    fetch("/api/health")
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data) {
          setHealth(data);
        }
      })
      .catch(() => {});

    fetch("/api/samples")
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (Array.isArray(data) && data.length > 0) {
          setSamples(data);
        }
      })
      .catch(() => {});
  }, []);

  const handleTraceClaim = async (overrideClaim) => {
    const targetClaim = (overrideClaim ?? claim).trim();
    if (targetClaim.length < 5 || isLoading) return;

    setIsLoading(true);
    setError("");
    setResult(null);
    setStepStates(initialStepStates());

    try {
      const response = await fetch("/api/check/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          claim: targetClaim,
          mock_mode: mockMode,
          fallback_to_mock: true,
        }),
      });

      if (!response.ok || !response.body) {
        const fallbackRes = await fetch("/api/check", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            claim: targetClaim,
            mock_mode: mockMode,
            fallback_to_mock: true,
          }),
        });
        if (!fallbackRes.ok) {
          throw new Error(`Request failed (${fallbackRes.status})`);
        }
        const json = await fallbackRes.json();
        setResult(json);
        return;
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const chunks = buffer.split("\n\n");
        buffer = chunks.pop() || "";

        for (const chunk of chunks) {
          const lines = chunk.split("\n");
          let eventType = "message";
          let dataStr = "";

          for (const line of lines) {
            if (line.startsWith("event:")) {
              eventType = line.slice(6).trim();
            } else if (line.startsWith("data:")) {
              dataStr += line.slice(5).trim();
            }
          }

          if (!dataStr) continue;
          const parsed = JSON.parse(dataStr);

          if (eventType === "step") {
            setStepStates((prev) => ({
              ...prev,
              [parsed.step]: { status: parsed.status, detail: parsed.detail },
            }));
          } else if (eventType === "result") {
            setResult(parsed);
          } else if (eventType === "error") {
            throw new Error(parsed.detail || "Pipeline error");
          }
        }
      }
    } catch (err) {
      setError(err.message || "Failed to trace claim.");
    } finally {
      setIsLoading(false);
    }
  };

  const handleSelectSample = (sampleClaim) => {
    setClaim(sampleClaim);
    handleTraceClaim(sampleClaim);
  };

  return (
    <div className="min-h-screen flex flex-col swiss-grid-bg">
      <Header
        mockMode={mockMode}
        onToggleMockMode={() => setMockMode((v) => !v)}
        langfuseUrl={result?.langfuse_trace_url}
        health={health}
      />

      <main className="flex-1 pb-16">
        <HeroInput
          claim={claim}
          onChangeClaim={setClaim}
          onSubmit={() => handleTraceClaim()}
          isLoading={isLoading}
          samples={samples}
          onSelectSample={handleSelectSample}
        />

        <StepProgress stepStates={stepStates} isLoading={isLoading} />

        {error && (
          <div className="max-w-6xl mx-auto px-4 sm:px-6 pt-6">
            <div className="border-2 border-[#0D0D0D] bg-rose-100 text-rose-900 p-4 font-mono text-xs sm:text-sm">
              ERROR: {error}
            </div>
          </div>
        )}

        {result && (
          <>
            <VerdictBanner result={result} />
            <Timeline
              timeline={result.timeline}
              droppedEntries={result.dropped_entries}
            />
          </>
        )}
      </main>

      <Chatbot result={result} />

      <footer className="border-t-2 border-[#0D0D0D] bg-[#F6F4EF] py-4">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 flex flex-wrap items-center justify-between gap-2 font-mono text-[11px] uppercase tracking-[0.18em] text-[#0D0D0D]/70">
          <span>REALITY CHECK ENGINE · BANGALORE · NOCLUE × TINYFISH</span>
          <span>6-STEP PROVENANCE PIPELINE · FASTAPI + ADK + TINYFISH + LANGFUSE</span>
        </div>
      </footer>
    </div>
  );
}
