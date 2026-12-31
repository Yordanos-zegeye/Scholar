"use client";

import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Check, ChevronDown, Search } from "lucide-react";

export interface SelectOption {
  value: string;
  label: string;
  hint?: string;
}

export function SelectMenu({
  value,
  onChange,
  options,
  placeholder,
  icon,
  searchable,
  align = "left",
  className = "",
  highlightActive = false,
}: {
  value: string;
  onChange: (nextValue: string) => void;
  options: SelectOption[];
  placeholder?: string;
  icon?: React.ReactNode;
  searchable?: boolean;
  align?: "left" | "right";
  className?: string;
  highlightActive?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [openUp, setOpenUp] = useState(false);
  const [alignRight, setAlignRight] = useState(align === "right");
  const [listMaxH, setListMaxH] = useState(224);

  const containerRef = useRef<HTMLDivElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);

  const showSearch = searchable ?? options.length > 8;

  useEffect(() => {
    function handleOutside(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    function handleKey(e: KeyboardEvent) {
      if (e.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", handleOutside);
    document.addEventListener("keydown", handleKey);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      document.removeEventListener("keydown", handleKey);
    };
  }, []);

  useLayoutEffect(() => {
    if (!open || !containerRef.current) return;
    const rect = containerRef.current.getBoundingClientRect();
    const spaceBelow = window.innerHeight - rect.bottom - 16;
    const spaceAbove = rect.top - 16;
    const shouldFlip = spaceBelow < 240 && spaceAbove > spaceBelow;
    setOpenUp(shouldFlip);

    const available = shouldFlip ? spaceAbove : spaceBelow;
    const searchChrome = showSearch ? 56 : 16;
    setListMaxH(Math.max(120, Math.min(232, Math.floor(available - searchChrome))));

    const popWidth = showSearch ? 260 : 220;
    const wouldOverflowRight = rect.left + popWidth > window.innerWidth - 12;
    setAlignRight(align === "right" || wouldOverflowRight);
  }, [open, showSearch, align]);

  useEffect(() => {
    if (open && showSearch) {
      setTimeout(() => searchRef.current?.focus(), 20);
    } else if (!open) {
      setQuery("");
    }
  }, [open, showSearch]);

  const selected = options.find((o) => o.value === value);
  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return options;
    return options.filter(
      (o) =>
        o.label.toLowerCase().includes(q) ||
        o.value.toLowerCase().includes(q) ||
        (o.hint || "").toLowerCase().includes(q)
    );
  }, [options, query]);

  const isFiltered = highlightActive && value !== "";

  return (
    <div
      ref={containerRef}
      className={`relative inline-block max-w-full ${open ? "z-50" : "z-auto"} ${className}`}
    >
      <button
        type="button"
        aria-haspopup="listbox"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className={`group inline-flex w-full max-w-[220px] items-center justify-between gap-2 rounded-xl border px-3 py-1.5 text-xs font-medium transition-all duration-150 ${
          open
            ? "border-[#6366F1]/60 bg-white text-[#0F172A] ring-2 ring-indigo-500/15 dark:border-[#38BDF8]/50 dark:bg-slate-900 dark:text-white"
            : isFiltered
            ? "border-[#6366F1]/35 bg-gradient-to-r from-[#3B82F6]/[0.08] to-[#6366F1]/[0.08] text-[#172554] hover:border-[#6366F1]/55 dark:border-indigo-400/35 dark:from-[#3B82F6]/15 dark:to-[#6366F1]/15 dark:text-sky-200"
            : "border-slate-200/90 bg-white text-slate-700 shadow-[0_1px_2px_rgba(15,23,42,0.03)] hover:border-slate-300 hover:bg-slate-50/70 dark:border-slate-800 dark:bg-slate-900/70 dark:text-slate-200 dark:hover:border-slate-700 dark:hover:bg-slate-800/80"
        }`}
      >
        <span className="inline-flex items-center gap-1.5 min-w-0 truncate">
          {icon && (
            <span
              className={`shrink-0 transition-colors ${
                isFiltered || open
                  ? "text-[#6366F1] dark:text-[#38BDF8]"
                  : "text-[#94A3B8] group-hover:text-slate-500"
              }`}
            >
              {icon}
            </span>
          )}
          <span className="truncate">{selected?.label || placeholder || "Select..."}</span>
        </span>
        <ChevronDown
          className={`h-3.5 w-3.5 shrink-0 text-[#94A3B8] transition-transform duration-200 ${
            open ? "rotate-180 text-[#6366F1] dark:text-[#38BDF8]" : ""
          }`}
        />
      </button>

      {open && (
        <div
          role="listbox"
          className={`animate-scale-in absolute z-50 overflow-hidden rounded-2xl border border-slate-200/90 bg-white/98 p-1.5 shadow-[0_12px_36px_-10px_rgba(15,23,42,0.18),0_2px_6px_rgba(15,23,42,0.06)] backdrop-blur-xl dark:border-slate-700/80 dark:bg-[#0F172A]/98 dark:shadow-[0_16px_40px_-10px_rgba(0,0,0,0.55)] ${
            showSearch
              ? "w-[260px] max-w-[calc(100vw-2rem)]"
              : "w-[220px] max-w-[calc(100vw-2rem)]"
          } ${openUp ? "bottom-full mb-2" : "top-full mt-2"} ${
            alignRight ? "right-0" : "left-0"
          }`}
        >
          {showSearch && (
            <div className="relative mb-1.5 px-0.5 pt-0.5">
              <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-[#94A3B8]" />
              <input
                ref={searchRef}
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search..."
                className="w-full rounded-xl border border-slate-200/80 bg-[#F8FAFC] pl-8 pr-2.5 py-1.5 text-xs text-[#0F172A] placeholder:text-[#94A3B8] outline-none focus:border-[#6366F1]/60 focus:bg-white dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
              />
            </div>
          )}

          <div
            style={{ maxHeight: `${listMaxH}px` }}
            className="overflow-y-auto overflow-x-hidden scrollbar-thin space-y-0.5 pr-0.5"
          >
            {filtered.length === 0 ? (
              <div className="px-3 py-4 text-center text-xs text-[#94A3B8]">
                No matches
              </div>
            ) : (
              filtered.map((opt) => {
                const active = opt.value === value;
                const showHint = opt.hint && opt.hint.toUpperCase() !== opt.label.toUpperCase();
                return (
                  <button
                    type="button"
                    key={opt.value}
                    role="option"
                    aria-selected={active}
                    onClick={() => {
                      onChange(opt.value);
                      setOpen(false);
                    }}
                    className={`flex w-full min-w-0 items-center justify-between gap-2 rounded-xl px-2.5 py-2 text-left text-xs transition-all duration-100 ${
                      active
                        ? "bg-gradient-to-r from-[#3B82F6]/12 to-[#6366F1]/12 font-semibold text-[#172554] dark:from-[#3B82F6]/20 dark:to-[#6366F1]/20 dark:text-white"
                        : "font-medium text-slate-700 hover:bg-slate-100/90 hover:text-[#0F172A] dark:text-slate-300 dark:hover:bg-slate-800/70 dark:hover:text-white"
                    }`}
                  >
                    <span className="min-w-0 flex-1 truncate">{opt.label}</span>
                    <span className="inline-flex items-center gap-1.5 shrink-0">
                      {showHint && (
                        <span className="max-w-[52px] truncate rounded bg-slate-100 px-1 py-0.5 font-mono text-[10px] text-[#64748B] dark:bg-slate-800 dark:text-slate-400">
                          {opt.hint}
                        </span>
                      )}
                      {active && (
                        <Check className="h-3.5 w-3.5 text-[#6366F1] dark:text-[#38BDF8]" />
                      )}
                    </span>
                  </button>
                );
              })
            )}
          </div>
        </div>
      )}
    </div>
  );
}
