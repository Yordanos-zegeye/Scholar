"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";
import type { Scholarship } from "@/lib/types";

type Theme = "light" | "dark";
type ToastTone = "success" | "info" | "error";

interface ToastItem {
  id: number;
  message: string;
  tone: ToastTone;
}

interface AppUIContextValue {
  theme: Theme;
  toggleTheme: () => void;
  toast: (message: string, tone?: ToastTone) => void;
  openChat: (scholarship?: Scholarship | null) => void;
  closeChat: () => void;
  chatOpen: boolean;
  chatScholarship: Scholarship | null;
}

const AppUIContext = createContext<AppUIContextValue | null>(null);

export function AppProviders({ children }: { children: React.ReactNode }) {
  const [theme, setTheme] = useState<Theme>("light");
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const [chatOpen, setChatOpen] = useState(false);
  const [chatScholarship, setChatScholarship] = useState<Scholarship | null>(null);

  useEffect(() => {
    const stored = typeof window !== "undefined" ? localStorage.getItem("scholar-theme") : null;
    if (stored === "dark" || (!stored && window.matchMedia?.("(prefers-color-scheme: dark)").matches)) {
      setTheme("dark");
      document.documentElement.classList.add("dark");
    } else {
      setTheme("light");
      document.documentElement.classList.remove("dark");
    }
  }, []);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => {
      const next: Theme = prev === "dark" ? "light" : "dark";
      document.documentElement.classList.toggle("dark", next === "dark");
      try {
        localStorage.setItem("scholar-theme", next);
      } catch {
        // ignore storage errors
      }
      return next;
    });
  }, []);

  const toast = useCallback((message: string, tone: ToastTone = "info") => {
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setToasts((prev) => [...prev.slice(-3), { id, message, tone }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3600);
  }, []);

  const dismissToast = useCallback((id: number) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const openChat = useCallback((scholarship: Scholarship | null = null) => {
    setChatScholarship(scholarship);
    setChatOpen(true);
  }, []);

  const closeChat = useCallback(() => {
    setChatOpen(false);
  }, []);

  return (
    <AppUIContext.Provider
      value={{ theme, toggleTheme, toast, openChat, closeChat, chatOpen, chatScholarship }}
    >
      {children}

      {/* Toast stack */}
      <div
        aria-live="polite"
        className="pointer-events-none fixed bottom-5 right-5 z-[60] flex flex-col gap-2.5 max-w-sm w-full px-4 sm:px-0"
      >
        {toasts.map((t) => (
          <div
            key={t.id}
            className="pointer-events-auto animate-fade-in flex items-start gap-2.5 rounded-xl border border-slate-200/90 bg-white/95 px-3.5 py-3 text-sm shadow-cardHover backdrop-blur dark:border-slate-700 dark:bg-slate-900/95"
          >
            {t.tone === "success" ? (
              <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5 text-emerald-500" />
            ) : t.tone === "error" ? (
              <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-rose-500" />
            ) : (
              <Info className="h-4 w-4 shrink-0 mt-0.5 text-[#3B82F6]" />
            )}
            <span className="flex-1 text-slate-800 dark:text-slate-100 leading-snug">
              {t.message}
            </span>
            <button
              onClick={() => dismissToast(t.id)}
              className="rounded p-0.5 text-slate-400 hover:text-slate-700 dark:hover:text-slate-200"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        ))}
      </div>
    </AppUIContext.Provider>
  );
}

export function useAppUI() {
  const ctx = useContext(AppUIContext);
  if (!ctx) {
    throw new Error("useAppUI must be used inside AppProviders");
  }
  return ctx;
}
