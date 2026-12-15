export const VERDICT_STYLES = {
  MATCHES: {
    bg: "bg-[#B7F397]",
    text: "text-[#0D0D0D]",
    border: "border-[#0D0D0D]",
    dot: "bg-emerald-600",
    description: "Accurate to original primary source",
  },
  ROUNDED: {
    bg: "bg-[#B7F397]",
    text: "text-[#0D0D0D]",
    border: "border-[#0D0D0D]",
    dot: "bg-[#16A34A]",
    description: "Numbers or statistics exaggerated / simplified",
  },
  CHANGED: {
    bg: "bg-[#16A34A]",
    text: "text-white",
    border: "border-[#0D0D0D]",
    dot: "bg-[#16A34A]",
    description: "Meaning, scope, or context altered over time",
  },
  MISQUOTED: {
    bg: "bg-[#0D0D0D]",
    text: "text-[#B7F397]",
    border: "border-[#0D0D0D]",
    dot: "bg-rose-600",
    description: "Attributed falsely or wording twisted",
  },
  "NO SOURCE FOUND": {
    bg: "bg-rose-600",
    text: "text-white",
    border: "border-[#0D0D0D]",
    dot: "bg-rose-600",
    description: "Dead end or circular reporting — no verified origin",
  },
};

export const PIPELINE_STEPS = [
  {
    id: "01_split",
    num: "01",
    title: "Split",
    subtitle: "Gemini ADK splits claim into atomic facts",
  },
  {
    id: "02_ledger",
    num: "02",
    title: "Ledger",
    subtitle: "TinyFish Search & Fetch builds repeat ledger",
  },
  {
    id: "03_trace",
    num: "03",
    title: "Trace",
    subtitle: "TinyResearch follows links to primary source",
  },
  {
    id: "04_verify",
    num: "04",
    title: "Verify",
    subtitle: "Python checks verbatim quote, HTTP 200 & dates",
  },
  {
    id: "05_verdict",
    num: "05",
    title: "Verdict",
    subtitle: "Gemini flags drift against primary source",
  },
  {
    id: "06_show",
    num: "06",
    title: "Show",
    subtitle: "Timeline UI & Langfuse observability trace",
  },
];
