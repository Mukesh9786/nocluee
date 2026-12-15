import React, { useEffect, useRef, useState } from "react";
import { Bot, Loader2, Send, Trash2, X } from "lucide-react";

export default function Chatbot({ result }) {
  const [open, setOpen] = useState(false);
  const [message, setMessage] = useState("");
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content: "Ask me to explain a verdict, evidence, or source result.",
    },
  ]);
  const [isLoading, setIsLoading] = useState(false);
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, open]);

  const sendMessage = async (event) => {
    event?.preventDefault();
    const text = message.trim();
    if (!text || isLoading) return;

    const history = messages
      .filter((item) => item.role === "user" || item.role === "assistant")
      .slice(-20);
    setMessages((current) => [...current, { role: "user", content: text }]);
    setMessage("");
    setIsLoading(true);

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: text,
          history,
          claim_context: result ? JSON.stringify(result).slice(0, 4000) : null,
        }),
      });

      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.detail || `Chat request failed (${response.status})`);
      }
      setMessages((current) => [
        ...current,
        { role: "assistant", content: data.message },
      ]);
    } catch (error) {
      setMessages((current) => [
        ...current,
        {
          role: "assistant",
          content: `Error: ${error.message || "Could not reach the chatbot."}`,
        },
      ]);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <>
      {!open && (
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="fixed bottom-5 right-5 z-40 flex h-14 items-center gap-2 border-2 border-[#0D0D0D] bg-[#FF5500] px-4 font-mono text-xs font-bold uppercase tracking-wider text-white shadow-brutal transition-transform hover:-translate-y-0.5"
          aria-label="Open assistant"
        >
          <Bot className="h-5 w-5" />
          Assistant
        </button>
      )}

      {open && (
        <aside className="fixed bottom-5 right-5 z-40 flex h-[min(620px,calc(100vh-40px))] w-[min(380px,calc(100vw-40px))] flex-col border-2 border-[#0D0D0D] bg-[#F6F4EF] shadow-brutal">
          <div className="flex h-14 items-center justify-between border-b-2 border-[#0D0D0D] bg-[#0D0D0D] px-4 text-white">
            <div className="flex items-center gap-2">
              <Bot className="h-5 w-5 text-[#DFFF4F]" />
              <div>
                <div className="text-sm font-bold">Reality Check Assistant</div>
                <div className="font-mono text-[9px] uppercase tracking-[0.14em] text-white/60">
                  Gemini · Result-aware
                </div>
              </div>
            </div>
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={() =>
                  setMessages([
                    {
                      role: "assistant",
                      content: "Conversation cleared. Ask me about the latest result.",
                    },
                  ])
                }
                className="p-2 text-white/70 hover:text-[#DFFF4F]"
                aria-label="Clear conversation"
              >
                <Trash2 className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={() => setOpen(false)}
                className="p-2 text-white/70 hover:text-white"
                aria-label="Close assistant"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
          </div>

          <div className="flex-1 overflow-y-auto p-3 space-y-3" aria-live="polite">
            {messages.map((item, index) => (
              <div
                key={`${item.role}-${index}`}
                className={`flex ${item.role === "user" ? "justify-end" : "justify-start"}`}
              >
                <div
                  className={`max-w-[86%] whitespace-pre-wrap border-2 border-[#0D0D0D] px-3 py-2 text-sm leading-relaxed ${
                    item.role === "user"
                      ? "bg-[#FF5500] text-white shadow-brutal-sm"
                      : "bg-white text-[#0D0D0D]"
                  }`}
                >
                  {item.content}
                </div>
              </div>
            ))}
            {isLoading && (
              <div className="flex justify-start">
                <div className="flex items-center gap-2 border-2 border-[#0D0D0D] bg-white px-3 py-2 text-xs">
                  <Loader2 className="h-4 w-4 animate-spin text-[#FF5500]" />
                  Thinking
                </div>
              </div>
            )}
            <div ref={endRef} />
          </div>

          <form onSubmit={sendMessage} className="border-t-2 border-[#0D0D0D] bg-white p-3">
            <div className="flex gap-2">
              <input
                value={message}
                onChange={(event) => setMessage(event.target.value)}
                maxLength={2000}
                placeholder="Ask about this result..."
                className="min-w-0 flex-1 border-2 border-[#0D0D0D] px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-[#FF5500]"
              />
              <button
                type="submit"
                disabled={!message.trim() || isLoading}
                className="flex h-10 w-10 items-center justify-center border-2 border-[#0D0D0D] bg-[#DFFF4F] text-[#0D0D0D] disabled:cursor-not-allowed disabled:opacity-50"
                aria-label="Send message"
              >
                <Send className="h-4 w-4" />
              </button>
            </div>
          </form>
        </aside>
      )}
    </>
  );
}
