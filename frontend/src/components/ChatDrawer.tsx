"use client";

import { useEffect, useRef, useState } from "react";
import {
  Bot,
  ExternalLink,
  Loader2,
  Send,
  Sparkles,
  Wrench,
  X,
} from "lucide-react";
import { API_BASE, getAuthHeaders } from "@/lib/api";
import type { ChatSource, Scholarship } from "@/lib/types";

interface Message {
  role: "user" | "assistant";
  content: string;
  sources?: ChatSource[];
  tools?: string[];
}

const GLOBAL_PROMPTS = [
  "Which fully funded master's scholarships am I eligible for right now?",
  "What deadlines are closing in the next 60 days?",
  "Compare the top scholarships in Europe for my profile.",
];

export function ChatDrawer({
  open,
  onClose,
  scholarship,
}: {
  open: boolean;
  onClose: () => void;
  scholarship: Scholarship | null;
}) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    setMessages([]);
  }, [scholarship?.id]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 144)}px`;
  }, [input]);

  if (!open) return null;

  const suggestions = scholarship
    ? [
        `Am I eligible for ${scholarship.title}?`,
        "What exact documents and tests are required?",
        "Summarize the funding coverage and deadline.",
      ]
    : GLOBAL_PROMPTS;

  async function sendMessage(text: string) {
    const trimmed = text.trim();
    if (!trimmed || loading) return;

    const nextMessages: Message[] = [...messages, { role: "user", content: trimmed }];
    setMessages([...nextMessages, { role: "assistant", content: "", sources: [], tools: [] }]);
    setInput("");
    setLoading(true);

    try {
      const resp = await fetch(`${API_BASE}/api/agent/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...getAuthHeaders(),
        },
        body: JSON.stringify({
          scholarship_id: scholarship?.id || null,
          messages: nextMessages.map((m) => ({ role: m.role, content: m.content })),
        }),
      });

      if (!resp.ok || !resp.body) {
        throw new Error(`Agent returned HTTP ${resp.status}`);
      }

      const reader = resp.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const events = buffer.split("\n\n");
        buffer = events.pop() || "";

        for (const evt of events) {
          const line = evt.trim();
          if (!line.startsWith("data:")) continue;
          const jsonStr = line.slice(5).trim();
          if (!jsonStr) continue;
          try {
            const payload = JSON.parse(jsonStr);
            setMessages((prev) => {
              const copy = [...prev];
              const last = { ...copy[copy.length - 1] };
              if (payload.type === "sources") {
                last.sources = payload.sources || [];
              } else if (payload.type === "tool") {
                last.tools = [...(last.tools || []), payload.name];
              } else if (payload.type === "token") {
                last.content = (last.content || "") + (payload.text || "");
              }
              copy[copy.length - 1] = last;
              return copy;
            });
          } catch {
            // ignore malformed SSE line
          }
        }
      }
    } catch (err) {
      setMessages((prev) => {
        const copy = [...prev];
        copy[copy.length - 1] = {
          role: "assistant",
          content: `Could not reach the Scholar AI Guide API (${
            err instanceof Error ? err.message : String(err)
          }). Make sure the backend and LLM provider are running.`,
        };
        return copy;
      });
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <div
        className="fixed inset-0 bg-[#0B1120]/40 backdrop-blur-[2px]"
        onClick={onClose}
      />
      <div className="relative z-10 animate-slide-in-right flex h-full w-full max-w-lg flex-col border-l border-slate-200/80 bg-white shadow-drawer dark:border-slate-800 dark:bg-[#0F172A]">
        {/* Header */}
        <div className="flex items-start justify-between border-b border-slate-100 px-5 py-4 dark:border-slate-800">
          <div className="flex items-start gap-3">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-[#3B82F6] to-[#6366F1] text-white shadow-sm">
              <Bot className="h-[18px] w-[18px]" />
            </div>
            <div>
              <h2 className="font-display text-sm font-semibold text-[#0F172A] dark:text-white">
                {scholarship ? "Program AI Guide" : "Scholar AI Guide"}
              </h2>
              <p className="text-xs text-[#64748B] dark:text-slate-400 line-clamp-1">
                {scholarship
                  ? `Scoped to ${scholarship.title}`
                  : "Citation-grounded answers from official crawled pages"}
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            aria-label="Close AI Guide"
            className="rounded-lg p-1.5 text-[#94A3B8] hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto px-5 py-4 space-y-4 scrollbar-thin">
          {messages.length === 0 && (
            <div className="rounded-2xl border border-indigo-200/60 bg-gradient-to-br from-[#3B82F6]/[0.05] to-[#6366F1]/[0.08] p-4 space-y-3 dark:border-indigo-500/20 dark:from-[#3B82F6]/10 dark:to-[#6366F1]/10">
              <div className="flex items-center gap-2 text-xs font-semibold text-[#172554] dark:text-sky-300">
                <Sparkles className="h-4 w-4 text-[#6366F1] dark:text-[#38BDF8]" />
                Verified &amp; Grounded Only
              </div>
              <p className="text-xs leading-relaxed text-[#64748B] dark:text-slate-300">
                Every deadline, requirement, and eligibility answer is retrieved directly
                from indexed official pages. If a field isn&apos;t stated, the guide tells you
                explicitly rather than guessing.
              </p>
              <div className="space-y-1.5 pt-1">
                {suggestions.map((s) => (
                  <button
                    key={s}
                    onClick={() => sendMessage(s)}
                    className="w-full rounded-xl border border-slate-200/90 bg-white px-3.5 py-2.5 text-left text-xs font-medium text-slate-700 transition-all hover:border-[#6366F1]/50 hover:text-[#172554] hover:shadow-soft dark:border-slate-700/80 dark:bg-slate-900 dark:text-slate-200 dark:hover:border-[#38BDF8]/50"
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((m, idx) => (
            <div
              key={idx}
              className={`flex ${m.role === "user" ? "justify-end" : "justify-start"} animate-fade-in`}
            >
              <div
                className={`max-w-[90%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                  m.role === "user"
                    ? "bg-gradient-to-br from-[#101828] to-[#172554] text-white shadow-sm dark:from-[#3B82F6] dark:to-[#6366F1]"
                    : "border border-slate-200/80 bg-[#F8FAFC] text-[#0F172A] dark:border-slate-800 dark:bg-slate-900/70 dark:text-slate-100"
                }`}
              >
                {m.tools && m.tools.length > 0 && (
                  <div className="mb-2 flex flex-wrap gap-1.5">
                    {m.tools.map((t, i) => (
                      <span
                        key={i}
                        className="inline-flex items-center gap-1 rounded-md bg-white px-2 py-0.5 font-mono text-[10px] font-medium text-[#64748B] ring-1 ring-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:ring-slate-700"
                      >
                        <Wrench className="h-3 w-3 text-[#6366F1] dark:text-[#38BDF8]" />
                        {t}
                      </span>
                    ))}
                  </div>
                )}

                <div className="whitespace-pre-wrap break-words">
                  {m.content || (
                    <span className="inline-flex items-center gap-1.5 text-xs text-[#64748B] dark:text-slate-400">
                      <Loader2 className="h-3.5 w-3.5 animate-spin text-[#6366F1]" />
                      Searching official sources...
                    </span>
                  )}
                </div>

                {m.sources && m.sources.length > 0 && (
                  <div className="mt-3 border-t border-slate-200/80 pt-2.5 space-y-1.5 dark:border-slate-800">
                    <div className="text-[10px] font-semibold uppercase tracking-[0.08em] text-[#94A3B8]">
                      Verified Sources
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {m.sources.slice(0, 4).map((src, i) => (
                        <a
                          key={i}
                          href={src.url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 rounded-lg bg-white px-2 py-1 text-[11px] font-medium text-[#3B82F6] ring-1 ring-slate-200 hover:bg-blue-50 dark:bg-slate-800 dark:text-[#38BDF8] dark:ring-slate-700 dark:hover:bg-slate-700"
                        >
                          <span className="max-w-[160px] truncate">{src.title}</span>
                          <ExternalLink className="h-3 w-3 shrink-0" />
                        </a>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          ))}
          <div ref={bottomRef} />
        </div>

        {/* Input */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendMessage(input);
          }}
          className="border-t border-slate-100 p-3.5 dark:border-slate-800 space-y-1.5"
        >
          <div className="flex items-end gap-2 rounded-2xl border border-slate-200 bg-[#F8FAFC] px-3.5 py-2 transition-all focus-within:border-[#6366F1] focus-within:bg-white focus-within:ring-2 focus-within:ring-indigo-500/15 dark:border-slate-800 dark:bg-slate-900 dark:focus-within:border-[#38BDF8]">
            <textarea
              ref={textareaRef}
              rows={1}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && (e.ctrlKey || e.metaKey || e.shiftKey)) {
                  if (e.ctrlKey || e.metaKey) {
                    e.preventDefault();
                    const el = e.currentTarget;
                    const start = el.selectionStart ?? input.length;
                    const end = el.selectionEnd ?? input.length;
                    const next = input.slice(0, start) + "\n" + input.slice(end);
                    setInput(next);
                    requestAnimationFrame(() => {
                      el.selectionStart = el.selectionEnd = start + 1;
                    });
                  }
                  // Shift+Enter inserts a newline natively in textarea
                  return;
                }
                if (e.key === "Enter" && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  sendMessage(input);
                }
              }}
              placeholder={
                scholarship
                  ? `Ask about ${scholarship.title}...`
                  : "Ask about deadlines, GPA, countries, eligibility..."
              }
              className="flex-1 max-h-36 resize-none overflow-y-auto bg-transparent py-1 text-sm leading-5 text-[#0F172A] outline-none placeholder:text-[#94A3B8] scrollbar-thin dark:text-slate-100"
              disabled={loading}
            />
            <button
              type="submit"
              disabled={loading || !input.trim()}
              className="saas-btn-primary h-8 w-8 shrink-0 rounded-xl p-0"
            >
              {loading ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Send className="h-3.5 w-3.5" />
              )}
            </button>
          </div>
          <div className="px-1 text-[10px] text-[#94A3B8]">
            <kbd className="font-mono">Enter</kbd> to send ·{" "}
            <kbd className="font-mono">Ctrl+Enter</kbd> for new line
          </div>
        </form>
      </div>
    </div>
  );
}
