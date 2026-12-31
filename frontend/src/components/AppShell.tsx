"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import {
  Bell,
  Bookmark,
  Bot,
  ChevronLeft,
  ChevronRight,
  Compass,
  Menu,
  Moon,
  Radar,
  Search,
  Sparkles,
  Sun,
  UserCheck,
  X,
} from "lucide-react";
import { fetchHealth, fetchProfile } from "@/lib/api";
import type { UserProfile } from "@/lib/types";
import { ChatDrawer } from "./ChatDrawer";
import { useAppUI } from "./Providers";

const WORKSPACE_NAV = [
  { href: "/", label: "Explorer", icon: Compass, subtitle: "Global scholarship intelligence" },
  { href: "/saved", label: "Saved", icon: Bookmark, subtitle: "Application pipeline tracker" },
  { href: "/profile", label: "My Profile", icon: UserCheck, subtitle: "Eligibility criteria & scores" },
];

const ENGINE_NAV = [
  { href: "/crawler", label: "Crawler Ops", icon: Radar, subtitle: "Seeds, SearXNG & job queue" },
];

type HealthState = {
  ok: boolean;
  llm_provider?: string;
  database?: { ok: boolean; error?: string };
  ollama?: { ok: boolean; extract_model?: string; embed_model?: string };
  gemini?: { configured: boolean; chat_model?: string };
} | null;

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { theme, toggleTheme, openChat, closeChat, chatOpen, chatScholarship } = useAppUI();

  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [avatarOpen, setAvatarOpen] = useState(false);
  const [quickQuery, setQuickQuery] = useState("");
  const [health, setHealth] = useState<HealthState>(null);
  const [profile, setProfile] = useState<UserProfile | null>(null);

  const notifRef = useRef<HTMLDivElement>(null);
  const avatarRef = useRef<HTMLDivElement>(null);
  const searchInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    fetchHealth()
      .then((h) => setHealth(h as HealthState))
      .catch(() => setHealth({ ok: false }));
    fetchProfile()
      .then(setProfile)
      .catch(() => null);
  }, [pathname]);

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  useEffect(() => {
    function handleOutside(e: MouseEvent) {
      if (notifRef.current && !notifRef.current.contains(e.target as Node)) setNotifOpen(false);
      if (avatarRef.current && !avatarRef.current.contains(e.target as Node)) setAvatarOpen(false);
    }
    function handleKey(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        searchInputRef.current?.focus();
      }
    }
    document.addEventListener("mousedown", handleOutside);
    document.addEventListener("keydown", handleKey);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      document.removeEventListener("keydown", handleKey);
    };
  }, []);

  const allNav = [...WORKSPACE_NAV, ...ENGINE_NAV];
  const currentNav = allNav.find((n) => n.href === pathname) || WORKSPACE_NAV[0];

  const displayName = (profile?.display_name || "").trim();
  const natCode = profile?.nationalities?.[0] || "";
  const avatarInitials = displayName
    ? displayName
        .split(/\s+/)
        .map((p) => p[0])
        .join("")
        .slice(0, 2)
        .toUpperCase()
    : natCode
    ? natCode.slice(0, 2).toUpperCase()
    : "SC";
  const profileLabel = displayName
    ? displayName
    : natCode
    ? `${profile!.nationalities.join(", ")} Applicant`
    : "Configure Profile";
  const profileSub = profile?.target_degrees?.length
    ? profile.target_degrees.map((d) => d.replace("_", " ")).join(", ")
    : "Set target degree";

  function handleQuickSearch(e: React.FormEvent) {
    e.preventDefault();
    const q = quickQuery.trim();
    if (pathname !== "/") {
      router.push(q ? `/?q=${encodeURIComponent(q)}` : "/");
    } else if (typeof window !== "undefined") {
      window.dispatchEvent(new CustomEvent("scholar:search", { detail: q }));
    }
  }

  function renderNavGroup(title: string, items: typeof WORKSPACE_NAV, isMobile = false) {
    return (
      <div className="space-y-1">
        {(!collapsed || isMobile) && (
          <div className="px-3 pb-1 text-[10px] font-semibold uppercase tracking-[0.12em] text-[#94A3B8] dark:text-slate-500">
            {title}
          </div>
        )}
        {items.map((item) => {
          const active = pathname === item.href;
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              title={collapsed && !isMobile ? item.label : undefined}
              className={`group relative flex items-center gap-2.5 rounded-xl px-3 py-2 text-[13px] font-medium transition-all duration-150 ${
                active
                  ? "bg-gradient-to-r from-[#3B82F6]/12 to-[#6366F1]/10 text-[#172554] dark:from-[#3B82F6]/20 dark:to-[#6366F1]/15 dark:text-white"
                  : "text-[#64748B] hover:bg-slate-100/80 hover:text-[#0F172A] dark:text-slate-400 dark:hover:bg-slate-800/60 dark:hover:text-slate-100"
              } ${collapsed && !isMobile ? "justify-center px-0" : ""}`}
            >
              {active && (
                <span className="absolute left-0 top-1.5 bottom-1.5 w-[3px] rounded-full bg-gradient-to-b from-[#3B82F6] to-[#6366F1]" />
              )}
              <Icon
                className={`h-4 w-4 shrink-0 transition-transform duration-150 group-hover:scale-105 ${
                  active
                    ? "text-[#3B82F6] dark:text-[#38BDF8]"
                    : "text-[#94A3B8] group-hover:text-[#475569] dark:text-slate-500 dark:group-hover:text-slate-300"
                }`}
              />
              {(!collapsed || isMobile) && <span className="truncate">{item.label}</span>}
            </Link>
          );
        })}
      </div>
    );
  }

  return (
    <div className="min-h-screen flex bg-[#F8FAFC] text-[#0F172A] dark:bg-[#0B1120] dark:text-slate-100">
      {/* Desktop Sidebar */}
      <aside
        className={`hidden lg:flex flex-col shrink-0 border-r border-slate-200/80 bg-white/95 backdrop-blur transition-all duration-200 ease-out dark:border-slate-800/80 dark:bg-[#0F172A]/95 ${
          collapsed ? "w-[76px]" : "w-[248px]"
        } sticky top-0 h-screen z-30`}
      >
        {/* Brand */}
        <div
          className={`flex h-16 items-center border-b border-slate-100 dark:border-slate-800/80 ${
            collapsed ? "justify-center px-2" : "justify-between px-5"
          }`}
        >
          <Link href="/" className="inline-flex items-baseline min-w-0 group select-none">
            <span className="font-wordmark text-[24px] font-bold leading-none tracking-[-0.055em] text-[#0F172A] transition-opacity duration-150 group-hover:opacity-80 dark:text-white">
              {collapsed ? "s" : "scholar"}
            </span>
            <span className="font-wordmark text-[28px] font-bold leading-none bg-gradient-to-tr from-[#3B82F6] via-[#6366F1] to-[#38BDF8] bg-clip-text text-transparent">
              .
            </span>
          </Link>
          {!collapsed && (
            <button
              onClick={() => setCollapsed(true)}
              aria-label="Collapse sidebar"
              className="rounded-lg p-1.5 text-[#94A3B8] hover:bg-slate-100 hover:text-slate-700 transition-colors dark:hover:bg-slate-800 dark:hover:text-slate-200"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
          )}
        </div>

        {/* Navigation Groups */}
        <div className="flex-1 overflow-y-auto px-3 py-5 space-y-6 scrollbar-thin">
          {renderNavGroup("Workspace", WORKSPACE_NAV)}
          {renderNavGroup("Engine", ENGINE_NAV)}

          <div className="space-y-1">
            {!collapsed && (
              <div className="px-3 pb-1 text-[10px] font-semibold uppercase tracking-[0.12em] text-[#94A3B8] dark:text-slate-500">
                Assistant
              </div>
            )}
            <button
              onClick={() => openChat(null)}
              title={collapsed ? "Ask AI Guide" : undefined}
              className={`group flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-[13px] font-medium text-[#64748B] transition-all duration-150 hover:bg-gradient-to-r hover:from-[#3B82F6]/10 hover:to-[#6366F1]/10 hover:text-[#172554] dark:text-slate-400 dark:hover:text-white ${
                collapsed ? "justify-center px-0" : ""
              }`}
            >
              <Sparkles className="h-4 w-4 shrink-0 text-[#6366F1] dark:text-[#38BDF8]" />
              {!collapsed && <span>AI Guide</span>}
            </button>
          </div>
        </div>

        {/* Bottom Status & Profile */}
        <div className="border-t border-slate-100 p-3 space-y-2 dark:border-slate-800/80">
          {collapsed && (
            <button
              onClick={() => setCollapsed(false)}
              aria-label="Expand sidebar"
              className="flex w-full items-center justify-center rounded-xl py-2 text-[#94A3B8] hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          )}

          <Link
            href="/profile"
            className={`flex items-center gap-2.5 rounded-xl p-2 transition-colors hover:bg-slate-100/80 dark:hover:bg-slate-800/60 ${
              collapsed ? "justify-center" : ""
            }`}
          >
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-[#3B82F6] to-[#6366F1] text-[11px] font-semibold text-white">
              {avatarInitials}
            </div>
            {!collapsed && (
              <div className="min-w-0 leading-tight">
                <div className="text-xs font-medium text-[#0F172A] dark:text-slate-100 truncate">
                  {profileLabel}
                </div>
                <div className="text-[11px] text-[#94A3B8] capitalize truncate">
                  {profileSub}
                </div>
              </div>
            )}
          </Link>

          <button
            onClick={toggleTheme}
            className={`flex w-full items-center gap-2 rounded-xl px-2.5 py-1.5 text-xs font-medium text-[#64748B] hover:bg-slate-100/80 hover:text-[#0F172A] transition-colors dark:text-slate-400 dark:hover:bg-slate-800/60 dark:hover:text-slate-100 ${
              collapsed ? "justify-center" : ""
            }`}
          >
            {theme === "dark" ? (
              <Sun className="h-3.5 w-3.5 text-[#38BDF8]" />
            ) : (
              <Moon className="h-3.5 w-3.5" />
            )}
            {!collapsed && <span>{theme === "dark" ? "Light mode" : "Dark mode"}</span>}
          </button>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-[#0B1120]/50 backdrop-blur-xs"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 flex w-72 max-w-[82vw] flex-col bg-white shadow-2xl dark:bg-[#0F172A] animate-slide-in-right">
            <div className="flex h-16 items-center justify-between border-b border-slate-100 px-5 dark:border-slate-800">
              <Link href="/" className="inline-flex items-baseline select-none">
                <span className="font-wordmark text-[24px] font-bold leading-none tracking-[-0.055em] text-[#0F172A] dark:text-white">
                  scholar
                </span>
                <span className="font-wordmark text-[28px] font-bold leading-none bg-gradient-to-tr from-[#3B82F6] via-[#6366F1] to-[#38BDF8] bg-clip-text text-transparent">
                  .
                </span>
              </Link>
              <button
                onClick={() => setMobileOpen(false)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto px-3 py-5 space-y-6">
              {renderNavGroup("Workspace", WORKSPACE_NAV, true)}
              {renderNavGroup("Engine", ENGINE_NAV, true)}
            </div>
            <div className="border-t border-slate-100 p-3 dark:border-slate-800">
              <button
                onClick={toggleTheme}
                className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-xs font-medium text-[#64748B] hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
              >
                {theme === "dark" ? <Sun className="h-4 w-4 text-[#38BDF8]" /> : <Moon className="h-4 w-4" />}
                {theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
              </button>
            </div>
          </aside>
        </div>
      )}

      {/* Main Content Column */}
      <div className="flex-1 min-w-0 flex flex-col">
        {/* Top Bar */}
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-4 border-b border-slate-200/80 bg-white/80 px-4 sm:px-6 lg:px-8 backdrop-blur-md dark:border-slate-800/80 dark:bg-[#0B1120]/80">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setMobileOpen(true)}
              aria-label="Open menu"
              className="lg:hidden rounded-lg p-2 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <Menu className="h-5 w-5" />
            </button>

            <div className="min-w-0">
              <div className="flex items-center gap-1.5 text-[11px] font-medium text-[#94A3B8]">
                <span className="font-wordmark font-semibold tracking-tight text-[#64748B] dark:text-slate-400">
                  scholar<span className="text-[#6366F1] dark:text-[#38BDF8]">.</span>
                </span>
                <span>/</span>
                <span className="text-[#0F172A] dark:text-slate-200 truncate">
                  {currentNav.label}
                </span>
              </div>
              <div className="hidden sm:block text-xs text-[#64748B] dark:text-slate-400 truncate">
                {currentNav.subtitle}
              </div>
            </div>
          </div>

          {/* Global Quick Search */}
          <form onSubmit={handleQuickSearch} className="hidden md:flex flex-1 max-w-sm">
            <div className="relative w-full">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-[#94A3B8]" />
              <input
                ref={searchInputRef}
                value={quickQuery}
                onChange={(e) => setQuickQuery(e.target.value)}
                placeholder="Search programs, countries..."
                className="w-full rounded-xl border border-slate-200/90 bg-slate-50/80 pl-9 pr-14 py-1.5 text-xs text-[#0F172A] placeholder:text-[#94A3B8] transition-all hover:border-slate-300 focus:bg-white focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/15 dark:border-slate-800 dark:bg-slate-900/70 dark:text-slate-100 dark:focus:bg-slate-900"
              />
              <kbd className="pointer-events-none absolute right-2.5 top-1.5 rounded-md border border-slate-200 bg-white px-1.5 py-0.5 font-mono text-[10px] text-[#94A3B8] dark:border-slate-700 dark:bg-slate-800">
                ⌘K
              </kbd>
            </div>
          </form>

          {/* Right Controls */}
          <div className="flex items-center gap-2">
            {/* System Status / Notifications Popover */}
            <div className="relative" ref={notifRef}>
              <button
                onClick={() => setNotifOpen((v) => !v)}
                aria-label="System status & notifications"
                className="relative flex h-9 w-9 items-center justify-center rounded-xl border border-slate-200/80 bg-white text-[#64748B] transition-colors hover:bg-slate-50 hover:text-[#0F172A] dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800"
              >
                <Bell className="h-4 w-4" />
                {health && (
                  <span
                    className={`absolute right-2 top-2 h-1.5 w-1.5 rounded-full ${
                      health.ok ? "bg-emerald-500" : "bg-amber-500"
                    }`}
                  />
                )}
              </button>

              {notifOpen && (
                <div className="animate-scale-in absolute right-0 mt-2 w-72 rounded-2xl border border-slate-200/90 bg-white p-4 shadow-cardHover dark:border-slate-800 dark:bg-[#0F172A] z-40">
                  <div className="flex items-center justify-between mb-3">
                    <span className="text-xs font-semibold text-[#0F172A] dark:text-white">
                      System Status
                    </span>
                    <span
                      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-medium ${
                        health?.ok
                          ? "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
                          : "bg-amber-500/10 text-amber-700 dark:text-amber-300"
                      }`}
                    >
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${
                          health?.ok ? "bg-emerald-500" : "bg-amber-500"
                        }`}
                      />
                      {health?.ok ? "Operational" : "Check services"}
                    </span>
                  </div>
                  <div className="space-y-2 text-xs">
                    <div className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 dark:bg-slate-800/60">
                      <span className="text-[#64748B] dark:text-slate-400">PostgreSQL + pgvector</span>
                      <span className={`font-mono font-medium ${health?.database?.ok ? "text-emerald-600 dark:text-emerald-400" : "text-rose-600"}`}>
                        {health?.database?.ok ? "OK" : "OFFLINE"}
                      </span>
                    </div>
                    <div className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 dark:bg-slate-800/60">
                      <span className="text-[#64748B] dark:text-slate-400">Ollama Embeddings</span>
                      <span className={`font-mono font-medium ${health?.ollama?.ok ? "text-emerald-600 dark:text-emerald-400" : "text-amber-600"}`}>
                        {health?.ollama?.ok ? "OK" : "CHECK"}
                      </span>
                    </div>
                    <div className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 dark:bg-slate-800/60">
                      <span className="text-[#64748B] dark:text-slate-400">LLM Mode</span>
                      <span className="font-mono font-medium uppercase text-[#3B82F6] dark:text-[#38BDF8]">
                        {health?.llm_provider || "ollama"}
                      </span>
                    </div>
                  </div>
                  <Link
                    href="/crawler"
                    onClick={() => setNotifOpen(false)}
                    className="mt-3 block rounded-xl bg-slate-100 py-1.5 text-center text-xs font-medium text-[#0F172A] hover:bg-slate-200/70 transition-colors dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
                  >
                    Open Crawler Ops
                  </Link>
                </div>
              )}
            </div>

            <button
              onClick={() => openChat(null)}
              className="saas-btn-primary px-3.5 py-2 text-xs sm:text-sm"
            >
              <Bot className="h-4 w-4" />
              <span className="hidden sm:inline">Ask AI Guide</span>
            </button>

            {/* Avatar menu */}
            <div className="relative" ref={avatarRef}>
              <button
                onClick={() => setAvatarOpen((v) => !v)}
                aria-label="Profile menu"
                className="flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-[#172554] to-[#6366F1] text-xs font-semibold text-white ring-2 ring-white transition-transform hover:scale-105 dark:ring-slate-800"
              >
                {avatarInitials}
              </button>
              {avatarOpen && (
                <div className="animate-scale-in absolute right-0 mt-2 w-56 rounded-2xl border border-slate-200/90 bg-white p-2 shadow-cardHover dark:border-slate-800 dark:bg-[#0F172A] z-40">
                  <div className="px-3 py-2 border-b border-slate-100 dark:border-slate-800 mb-1">
                    <div className="text-xs font-semibold text-[#0F172A] dark:text-white truncate">
                      {profileLabel}
                    </div>
                    <div className="text-[11px] text-[#94A3B8] capitalize truncate">
                      {profileSub}
                    </div>
                  </div>
                  <Link
                    href="/profile"
                    onClick={() => setAvatarOpen(false)}
                    className="block rounded-lg px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800"
                  >
                    Eligibility Profile
                  </Link>
                  <Link
                    href="/saved"
                    onClick={() => setAvatarOpen(false)}
                    className="block rounded-lg px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800"
                  >
                    Saved Tracker
                  </Link>
                  <Link
                    href="/crawler"
                    onClick={() => setAvatarOpen(false)}
                    className="block rounded-lg px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800"
                  >
                    Crawler Operations
                  </Link>
                  <button
                    onClick={() => {
                      toggleTheme();
                      setAvatarOpen(false);
                    }}
                    className="mt-1 w-full rounded-lg border-t border-slate-100 px-3 pt-2 pb-1.5 text-left text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-800 dark:text-slate-200 dark:hover:bg-slate-800"
                  >
                    {theme === "dark" ? "Light theme" : "Dark theme"}
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 sm:px-6 lg:px-8 animate-fade-in">
          {children}
        </main>
      </div>

      <ChatDrawer
        open={chatOpen}
        onClose={closeChat}
        scholarship={chatScholarship}
      />
    </div>
  );
}
