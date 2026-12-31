"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  ArrowUpDown,
  ArrowUpRight,
  Bookmark,
  Bot,
  Calendar,
  CheckCircle2,
  Clock,
  Download,
  ExternalLink,
  Filter,
  Globe,
  GraduationCap,
  LayoutGrid,
  List,
  Radar,
  RefreshCw,
  Search,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  Wallet,
} from "lucide-react";
import {
  fetchScholarships,
  getExportCsvUrl,
  removeSaved,
  upsertSaved,
} from "@/lib/api";
import { countryLabel, formatDeadline } from "@/lib/countries";
import type { Scholarship, ScholarshipListResponse } from "@/lib/types";
import { AuthorityBadge, EligibilityBadge, FundingBadge } from "@/components/Badges";
import { DashboardCharts } from "@/components/DashboardCharts";
import { DetailDrawer } from "@/components/DetailDrawer";
import { useAppUI } from "@/components/Providers";
import { ChartSkeleton, KpiSkeleton, TableRowsSkeleton } from "@/components/Skeleton";
import { SelectMenu } from "@/components/SelectMenu";

function greetingLabel() {
  const hr = new Date().getHours();
  if (hr < 12) return "Good morning";
  if (hr < 18) return "Good afternoon";
  return "Good evening";
}

export default function ExplorerPage() {
  const { openChat, toast } = useAppUI();

  const [data, setData] = useState<ScholarshipListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [viewMode, setViewMode] = useState<"table" | "grid">("table");

  // Filters
  const [search, setSearch] = useState("");
  const [country, setCountry] = useState("");
  const [degree, setDegree] = useState("");
  const [funding, setFunding] = useState("");
  const [deadlineWindow, setDeadlineWindow] = useState("");
  const [applicableOnly, setApplicableOnly] = useState(false);
  const [includeClosed, setIncludeClosed] = useState(false);
  const [sort, setSort] = useState("deadline");

  // Detail Drawer
  const [selected, setSelected] = useState<Scholarship | null>(null);

  // Listen to header quick-search events
  useEffect(() => {
    function onQuickSearch(e: Event) {
      const custom = e as CustomEvent<string>;
      setSearch(custom.detail || "");
    }
    if (typeof window !== "undefined") {
      const sp = new URLSearchParams(window.location.search);
      const qInit = sp.get("q");
      if (qInit) setSearch(qInit);
      window.addEventListener("scholar:search", onQuickSearch);
      return () => window.removeEventListener("scholar:search", onQuickSearch);
    }
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await fetchScholarships({
        q: search,
        countries: country,
        degrees: degree,
        funding,
        deadline_window: deadlineWindow,
        applicable_only: applicableOnly,
        include_closed: includeClosed,
        sort,
      });
      setData(res);
      setSelected((prev) =>
        prev ? res.items.find((x) => x.id === prev.id) || prev : null
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load scholarships.");
    } finally {
      setLoading(false);
    }
  }, [search, country, degree, funding, deadlineWindow, applicableOnly, includeClosed, sort]);

  useEffect(() => {
    const t = setTimeout(load, 180);
    return () => clearTimeout(t);
  }, [load]);

  async function toggleSave(e: React.MouseEvent, s: Scholarship) {
    e.stopPropagation();
    try {
      if (s.saved_stage) {
        await removeSaved(s.id);
        toast(`Removed "${s.title}" from Saved`, "info");
      } else {
        await upsertSaved(s.id, "interested");
        toast(`Saved "${s.title}" to your tracker`, "success");
      }
      load();
    } catch {
      toast("Could not update bookmark. Check backend status.", "error");
    }
  }

  function clearFilters() {
    setSearch("");
    setCountry("");
    setDegree("");
    setFunding("");
    setDeadlineWindow("");
    setApplicableOnly(false);
    setIncludeClosed(false);
  }

  const hasActiveFilters = Boolean(
    search || country || degree || funding || deadlineWindow || applicableOnly || includeClosed
  );

  const counts = data?.counts || {
    total: 0,
    eligible: 0,
    check_details: 0,
    not_eligible: 0,
    full_funding: 0,
  };

  const fullFundingPct = counts.total > 0 ? Math.round((counts.full_funding / counts.total) * 100) : 0;
  const eligiblePct = counts.total > 0 ? Math.round((counts.eligible / counts.total) * 100) : 0;
  const checkPct = counts.total > 0 ? Math.round((counts.check_details / counts.total) * 100) : 0;

  // Derive closing-soon highlights from real fetched rows
  const closingSoon = useMemo(() => {
    return (data?.items || [])
      .filter((s) => s.days_left != null && s.days_left >= 0 && s.days_left <= 60)
      .sort((a, b) => (a.days_left ?? 999) - (b.days_left ?? 999))
      .slice(0, 4);
  }, [data]);

  const activeTotal = data?.items.length ?? 0;

  return (
    <div className="space-y-6">
      {/* Welcome & Quick Actions Header */}
      <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-1.5 rounded-full bg-gradient-to-r from-[#3B82F6]/10 to-[#6366F1]/10 px-2.5 py-0.5 text-[11px] font-medium text-[#172554] dark:text-sky-300">
            <TrendingUp className="h-3 w-3 text-[#3B82F6] dark:text-[#38BDF8]" />
            Global Scholarship Intelligence
          </div>
          <h1 className="font-display text-2xl sm:text-[26px] font-semibold tracking-tight text-[#0F172A] dark:text-white">
            {greetingLabel()}, here&apos;s your scholarship landscape
          </h1>
          <p className="text-sm text-[#64748B] dark:text-slate-400">
            Verified programs, real-time eligibility checks, and direct official application links.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Link href="/crawler" className="saas-btn-secondary px-3 py-2 text-xs">
            <Radar className="h-3.5 w-3.5 text-[#3B82F6]" />
            Crawler Ops
          </Link>
          <button
            type="button"
            onClick={() => {
              toast("Downloading filtered CSV export", "info");
              window.open(getExportCsvUrl(applicableOnly), "_blank", "noopener,noreferrer");
            }}
            className="saas-btn-secondary px-3 py-2 text-xs"
          >
            <Download className="h-3.5 w-3.5" />
            Export CSV
          </button>
          <button
            onClick={load}
            className="saas-btn-secondary px-3 py-2 text-xs"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin text-[#6366F1]" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      {/* KPI Strip */}
      {loading && !data ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <KpiSkeleton />
          <KpiSkeleton />
          <KpiSkeleton />
          <KpiSkeleton />
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[
            {
              label: "Matching Programs",
              value: counts.total,
              sub: `${data?.available_countries.length || 0} host regions indexed`,
              bar: 100,
              icon: Globe,
              iconBg: "bg-slate-100 text-[#172554] dark:bg-slate-800 dark:text-sky-300",
              barColor: "from-[#172554] to-[#3B82F6]",
            },
            {
              label: "Fully Funded",
              value: counts.full_funding,
              sub: `${fullFundingPct}% of filtered results`,
              bar: fullFundingPct,
              icon: Sparkles,
              iconBg: "bg-indigo-500/10 text-[#6366F1] dark:text-indigo-300",
              barColor: "from-[#3B82F6] to-[#6366F1]",
            },
            {
              label: "Eligible Now",
              value: counts.eligible,
              sub: `${eligiblePct}% match your profile`,
              bar: eligiblePct,
              icon: CheckCircle2,
              iconBg: "bg-emerald-500/10 text-emerald-600 dark:text-emerald-300",
              barColor: "from-emerald-500 to-teal-400",
            },
            {
              label: "Needs Verification",
              value: counts.check_details,
              sub: `${checkPct}% missing a profile or page field`,
              bar: checkPct,
              icon: ShieldCheck,
              iconBg: "bg-sky-500/10 text-sky-600 dark:text-[#38BDF8]",
              barColor: "from-[#38BDF8] to-[#3B82F6]",
            },
          ].map((kpi) => {
            const Icon = kpi.icon;
            return (
              <div key={kpi.label} className="saas-card-interactive p-5 flex flex-col gap-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-[#64748B] dark:text-slate-400">
                    {kpi.label}
                  </span>
                  <div className={`flex h-8 w-8 items-center justify-center rounded-xl ${kpi.iconBg}`}>
                    <Icon className="h-4 w-4" />
                  </div>
                </div>
                <div className="flex items-baseline gap-2">
                  <span className="font-mono text-[28px] font-semibold leading-none tracking-tight text-[#0F172A] dark:text-white tabular-nums">
                    {kpi.value}
                  </span>
                </div>
                <div className="space-y-1.5">
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                    <div
                      className={`h-full rounded-full bg-gradient-to-r ${kpi.barColor} transition-all duration-500`}
                      style={{ width: `${Math.max(kpi.value > 0 ? 6 : 0, kpi.bar)}%` }}
                    />
                  </div>
                  <div className="text-[11px] text-[#94A3B8]">{kpi.sub}</div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Interactive Data Visualizations */}
      {loading && !data ? (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <ChartSkeleton />
          <ChartSkeleton />
          <ChartSkeleton />
        </div>
      ) : (
        data &&
        data.items.length > 0 && (
          <DashboardCharts
            items={data.items}
            onSelectCountry={(code) => {
              setCountry((prev) => (prev === code ? "" : code));
              toast(
                country === code
                  ? "Cleared country filter"
                  : `Filtered Explorer to ${countryLabel(code)}`,
                "info"
              );
            }}
          />
        )
      )}

      {/* Upcoming Deadlines Spotlight Strip (only when real closing-soon items exist) */}
      {closingSoon.length > 0 && (
        <div className="saas-card p-4 sm:p-5">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <Clock className="h-4 w-4 text-[#3B82F6] dark:text-[#38BDF8]" />
              <h2 className="text-sm font-semibold text-[#0F172A] dark:text-white">
                Closing Soon
              </h2>
              <span className="rounded-full bg-slate-100 px-2 py-0.5 font-mono text-[10px] font-medium text-[#64748B] dark:bg-slate-800 dark:text-slate-400">
                Next 60 days
              </span>
            </div>
            <button
              onClick={() => setDeadlineWindow("30d")}
              className="text-xs font-medium text-[#3B82F6] hover:text-[#6366F1] inline-flex items-center gap-0.5"
            >
              View 30d window
              <ArrowUpRight className="h-3.5 w-3.5" />
            </button>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            {closingSoon.map((s) => (
              <button
                key={s.id}
                onClick={() => setSelected(s)}
                className="group text-left rounded-xl border border-slate-200/80 bg-[#F8FAFC] p-3.5 transition-all duration-150 hover:border-indigo-300 hover:bg-white hover:shadow-soft dark:border-slate-800 dark:bg-slate-900/50 dark:hover:border-indigo-500/40 dark:hover:bg-slate-900"
              >
                <div className="flex items-center justify-between gap-2 mb-1.5">
                  <span className="text-[10px] font-medium text-[#64748B] truncate">
                    {s.host_countries.slice(0, 1).map(countryLabel).join("") || "Global"}
                  </span>
                  <span
                    className={`font-mono text-[10px] font-semibold px-1.5 py-0.5 rounded-md ${
                      (s.days_left ?? 99) <= 14
                        ? "bg-rose-500/10 text-rose-600 dark:text-rose-300"
                        : "bg-blue-500/10 text-[#3B82F6] dark:text-[#38BDF8]"
                    }`}
                  >
                    {s.days_left}d left
                  </span>
                </div>
                <div className="text-xs font-semibold text-[#0F172A] dark:text-slate-100 line-clamp-2 group-hover:text-[#6366F1] transition-colors">
                  {s.title}
                </div>
                <div className="mt-2 text-[11px] text-[#94A3B8]">
                  {formatDeadline(s.deadline_date, s.deadline_type)}
                </div>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Filter Toolbar */}
      <div className="saas-card relative z-20 p-4 space-y-3">
        <div className="flex flex-col md:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3.5 top-2.5 h-4 w-4 text-[#94A3B8]" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search program, provider, country, or field of study..."
              className="saas-input w-full pl-10 pr-3"
            />
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => setApplicableOnly((v) => !v)}
              className={`inline-flex shrink-0 items-center justify-center gap-2 rounded-xl px-4 py-2 text-xs sm:text-sm font-medium transition-all duration-150 ${
                applicableOnly
                  ? "bg-gradient-to-r from-[#3B82F6] to-[#6366F1] text-white shadow-glow"
                  : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
              }`}
            >
              <Sparkles className="h-4 w-4" />
              Applicable to Me
            </button>

            <div className="inline-flex rounded-xl border border-slate-200 bg-slate-50 p-0.5 dark:border-slate-800 dark:bg-slate-900">
              <button
                onClick={() => setViewMode("table")}
                aria-label="Table view"
                className={`rounded-lg p-1.5 transition-colors ${
                  viewMode === "table"
                    ? "bg-white text-[#0F172A] shadow-xs dark:bg-slate-800 dark:text-white"
                    : "text-[#94A3B8] hover:text-slate-700 dark:hover:text-slate-200"
                }`}
              >
                <List className="h-4 w-4" />
              </button>
              <button
                onClick={() => setViewMode("grid")}
                aria-label="Card grid view"
                className={`rounded-lg p-1.5 transition-colors ${
                  viewMode === "grid"
                    ? "bg-white text-[#0F172A] shadow-xs dark:bg-slate-800 dark:text-white"
                    : "text-[#94A3B8] hover:text-slate-700 dark:hover:text-slate-200"
                }`}
              >
                <LayoutGrid className="h-4 w-4" />
              </button>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 pt-0.5">
          <span className="inline-flex items-center gap-1 text-[11px] font-medium text-[#94A3B8] mr-1">
            <Filter className="h-3.5 w-3.5" />
            Filters
          </span>

          <SelectMenu
            value={country}
            onChange={setCountry}
            icon={<Globe className="h-3.5 w-3.5" />}
            highlightActive
            searchable
            options={[
              { value: "", label: "All Countries" },
              ...(data?.available_countries || []).map((c) => ({
                value: c,
                label: countryLabel(c),
                hint: c,
              })),
            ]}
          />

          <SelectMenu
            value={degree}
            onChange={setDegree}
            icon={<GraduationCap className="h-3.5 w-3.5" />}
            highlightActive
            options={[
              { value: "", label: "All Degrees" },
              { value: "undergraduate", label: "Undergraduate" },
              { value: "masters", label: "Master's" },
              { value: "phd", label: "PhD" },
              { value: "postdoc", label: "Postdoc" },
              { value: "short_course", label: "Short Course" },
            ]}
          />

          <SelectMenu
            value={funding}
            onChange={setFunding}
            icon={<Wallet className="h-3.5 w-3.5" />}
            highlightActive
            options={[
              { value: "", label: "Any Funding" },
              { value: "full", label: "Full Funding" },
              { value: "tuition_only", label: "Tuition Only" },
              { value: "partial", label: "Partial" },
              { value: "stipend_only", label: "Stipend" },
            ]}
          />

          <SelectMenu
            value={deadlineWindow}
            onChange={setDeadlineWindow}
            icon={<Calendar className="h-3.5 w-3.5" />}
            highlightActive
            options={[
              { value: "", label: "Any Deadline" },
              { value: "14d", label: "Closing in 14 days", hint: "≤14d" },
              { value: "30d", label: "Closing in 30 days", hint: "≤30d" },
              { value: "90d", label: "Closing in 90 days", hint: "≤90d" },
              { value: "open", label: "Open now" },
              { value: "rolling", label: "Rolling" },
            ]}
          />

          <SelectMenu
            value={sort}
            onChange={setSort}
            icon={<ArrowUpDown className="h-3.5 w-3.5" />}
            options={[
              { value: "deadline", label: "Sort: Soonest Deadline" },
              { value: "confidence", label: "Sort: Highest Confidence" },
              { value: "updated", label: "Sort: Recently Verified" },
              { value: "title", label: "Sort: Title A–Z" },
            ]}
          />

          {hasActiveFilters && (
            <button
              onClick={clearFilters}
              className="rounded-lg px-2 py-1 text-xs font-medium text-[#6366F1] hover:bg-indigo-50 dark:hover:bg-indigo-500/10"
            >
              Reset
            </button>
          )}

          <label className="ml-auto inline-flex items-center gap-1.5 text-xs text-[#64748B] dark:text-slate-400 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={includeClosed}
              onChange={(e) => setIncludeClosed(e.target.checked)}
              className="rounded border-slate-300 text-[#6366F1] focus:ring-indigo-500 dark:border-slate-700 dark:bg-slate-900"
            />
            Include closed
          </label>
        </div>
      </div>

      {error && (
        <div className="rounded-2xl border border-rose-200 bg-rose-50 px-5 py-4 text-sm text-rose-700 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-300">
          {error} — Ensure Docker services (`docker compose up -d`) are running on port 8000.
        </div>
      )}

      {/* Results: Table View */}
      {viewMode === "table" ? (
        <div className="saas-card overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3.5 dark:border-slate-800/80">
            <span className="text-xs font-semibold text-[#0F172A] dark:text-slate-100">
              Scholarships Directory
            </span>
            <span className="font-mono text-[11px] text-[#94A3B8]">
              {activeTotal} result{activeTotal === 1 ? "" : "s"}
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-100 text-left text-sm dark:divide-slate-800/80">
              <thead className="bg-[#F8FAFC] text-[10px] font-semibold uppercase tracking-[0.08em] text-[#94A3B8] dark:bg-slate-900/60">
                <tr>
                  <th className="px-5 py-3">Program</th>
                  <th className="px-4 py-3">Country</th>
                  <th className="px-4 py-3">Funding &amp; Degree</th>
                  <th className="px-4 py-3">Deadline</th>
                  <th className="px-4 py-3">Eligibility</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {loading && !data ? (
                  <TableRowsSkeleton rows={6} />
                ) : !data || data.items.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-5 py-16 text-center">
                      <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-100 text-[#94A3B8] mb-3 dark:bg-slate-800">
                        <Globe className="h-5 w-5" />
                      </div>
                      <p className="text-sm font-medium text-[#0F172A] dark:text-white">
                        No matching scholarships found
                      </p>
                      <p className="mt-1 text-xs text-[#64748B] max-w-sm mx-auto">
                        Try clearing filters, or head to{" "}
                        <Link href="/crawler" className="text-[#3B82F6] hover:underline">
                          Crawler Ops
                        </Link>{" "}
                        to sync seeds and trigger SearXNG discovery.
                      </p>
                    </td>
                  </tr>
                ) : (
                  data.items.map((s) => (
                    <tr
                      key={s.id}
                      onClick={() => setSelected(s)}
                      className="group cursor-pointer transition-colors hover:bg-[#F8FAFC] dark:hover:bg-slate-800/40"
                    >
                      <td className="px-5 py-4 max-w-sm">
                        <div className="font-medium text-[#0F172A] dark:text-slate-100 line-clamp-1 group-hover:text-[#3B82F6] dark:group-hover:text-[#38BDF8] transition-colors">
                          {s.title}
                        </div>
                        <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-xs text-[#64748B] dark:text-slate-400">
                          <span className="truncate max-w-[180px]">{s.provider}</span>
                          <AuthorityBadge tier={s.authority_tier} />
                        </div>
                      </td>

                      <td className="px-4 py-4 whitespace-nowrap text-xs text-slate-700 dark:text-slate-300">
                        <span className="inline-flex items-center gap-1.5">
                          <Globe className="h-3.5 w-3.5 text-[#94A3B8]" />
                          {Array.from(new Set(s.host_countries || []))
                            .slice(0, 2)
                            .map(countryLabel)
                            .join(", ") || "Global"}
                        </span>
                      </td>

                      <td className="px-4 py-4">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <FundingBadge type={s.funding_type} />
                          {Array.from(new Set(s.degree_levels || []))
                            .slice(0, 2)
                            .map((d) => (
                              <span
                                key={d}
                                className="rounded-md bg-slate-100 px-1.5 py-0.5 text-[11px] capitalize text-[#64748B] dark:bg-slate-800 dark:text-slate-300"
                              >
                                {d.replace("_", " ")}
                              </span>
                            ))}
                        </div>
                      </td>

                      <td className="px-4 py-4 whitespace-nowrap">
                        <div className="flex items-center gap-1.5 text-xs font-medium text-[#0F172A] dark:text-slate-200">
                          <Calendar className="h-3.5 w-3.5 text-[#94A3B8]" />
                          {formatDeadline(s.deadline_date, s.deadline_type)}
                        </div>
                        {s.days_left != null && s.days_left >= 0 && (
                          <div
                            className={`mt-0.5 font-mono text-[10px] ${
                              s.days_left <= 14
                                ? "text-rose-600 font-semibold dark:text-rose-400"
                                : "text-[#94A3B8]"
                            }`}
                          >
                            {s.days_left}d remaining
                          </div>
                        )}
                      </td>

                      <td className="px-4 py-4 whitespace-nowrap">
                        <EligibilityBadge
                          status={s.eligibility.overall}
                          summary={s.eligibility.summary}
                        />
                      </td>

                      <td
                        className="px-5 py-4 whitespace-nowrap text-right"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <div className="inline-flex items-center gap-1">
                          <button
                            title="Ask AI about this program"
                            onClick={() => openChat(s)}
                            className="rounded-lg p-1.5 text-[#94A3B8] transition-colors hover:bg-indigo-500/10 hover:text-[#6366F1] dark:hover:text-[#38BDF8]"
                          >
                            <Bot className="h-4 w-4" />
                          </button>
                          <button
                            title={s.saved_stage ? "Remove bookmark" : "Save scholarship"}
                            onClick={(e) => toggleSave(e, s)}
                            className={`rounded-lg p-1.5 transition-colors hover:bg-slate-100 dark:hover:bg-slate-800 ${
                              s.saved_stage ? "text-[#6366F1] dark:text-[#38BDF8]" : "text-[#94A3B8]"
                            }`}
                          >
                            <Bookmark
                              className={`h-4 w-4 ${s.saved_stage ? "fill-current" : ""}`}
                            />
                          </button>
                          <a
                            href={s.application_url || s.official_url}
                            target="_blank"
                            rel="noreferrer"
                            className="ml-1 inline-flex items-center gap-1 rounded-lg bg-[#101828] px-2.5 py-1.5 text-xs font-medium text-white transition-all hover:bg-[#6366F1] dark:bg-slate-100 dark:text-[#0B1120] dark:hover:bg-[#38BDF8]"
                          >
                            Apply
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        /* Card Grid View */
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {(data?.items || []).map((s) => (
            <div
              key={s.id}
              onClick={() => setSelected(s)}
              className="saas-card-interactive group cursor-pointer p-5 flex flex-col gap-3"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="flex flex-wrap items-center gap-1.5">
                  <AuthorityBadge tier={s.authority_tier} />
                  <FundingBadge type={s.funding_type} />
                </div>
                <button
                  onClick={(e) => toggleSave(e, s)}
                  className={`rounded-lg p-1 hover:bg-slate-100 dark:hover:bg-slate-800 ${
                    s.saved_stage ? "text-[#6366F1] dark:text-[#38BDF8]" : "text-[#94A3B8]"
                  }`}
                >
                  <Bookmark className={`h-4 w-4 ${s.saved_stage ? "fill-current" : ""}`} />
                </button>
              </div>

              <div className="space-y-1">
                <h3 className="text-[15px] font-semibold text-[#0F172A] dark:text-white line-clamp-2 group-hover:text-[#3B82F6] transition-colors">
                  {s.title}
                </h3>
                <p className="text-xs text-[#64748B] truncate">{s.provider}</p>
              </div>

              {s.summary && (
                <p className="text-xs leading-relaxed text-[#64748B] dark:text-slate-400 line-clamp-2">
                  {s.summary}
                </p>
              )}

              <div className="flex flex-wrap items-center gap-2 pt-1 text-xs text-[#64748B]">
                <span className="inline-flex items-center gap-1">
                  <Globe className="h-3.5 w-3.5 text-[#94A3B8]" />
                  {Array.from(new Set(s.host_countries || []))
                    .slice(0, 2)
                    .map(countryLabel)
                    .join(", ") || "Global"}
                </span>
                <span className="text-slate-300 dark:text-slate-700">•</span>
                <span className="inline-flex items-center gap-1">
                  <Calendar className="h-3.5 w-3.5 text-[#94A3B8]" />
                  {formatDeadline(s.deadline_date, s.deadline_type)}
                </span>
              </div>

              <div className="mt-auto pt-3 border-t border-slate-100 dark:border-slate-800 flex items-center justify-between gap-2">
                <EligibilityBadge status={s.eligibility.overall} summary={s.eligibility.summary} />
                <div
                  className="flex items-center gap-1.5"
                  onClick={(e) => e.stopPropagation()}
                >
                  <button
                    onClick={() => openChat(s)}
                    className="rounded-lg p-1.5 text-[#94A3B8] hover:bg-indigo-500/10 hover:text-[#6366F1]"
                    title="Ask AI"
                  >
                    <Bot className="h-4 w-4" />
                  </button>
                  <a
                    href={s.application_url || s.official_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 rounded-lg bg-[#101828] px-2.5 py-1.5 text-xs font-medium text-white hover:bg-[#6366F1] dark:bg-slate-100 dark:text-[#0B1120] dark:hover:bg-[#38BDF8]"
                  >
                    Apply
                    <ExternalLink className="h-3 w-3" />
                  </a>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      <DetailDrawer
        scholarship={selected}
        onClose={() => setSelected(null)}
        onAskAI={(s) => openChat(s)}
        onMutated={load}
      />
    </div>
  );
}
