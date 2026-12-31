"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  CheckCircle2,
  Globe,
  KeyRound,
  Lock,
  Play,
  Plus,
  Radar,
  RefreshCw,
  Search,
  AlertTriangle,
} from "lucide-react";
import {
  fetchCrawlerStatus,
  getAdminToken,
  setAdminToken,
  submitCrawlUrl,
  syncSeeds,
  triggerDiscovery,
} from "@/lib/api";
import type { CrawlerStatus } from "@/lib/types";
import { useAppUI } from "@/components/Providers";

const STATUS_BADGES: Record<string, string> = {
  done: "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
  skipped_unchanged: "bg-slate-500/10 text-slate-600 dark:text-slate-300",
  skipped_not_scholarship: "bg-slate-500/10 text-slate-500 dark:text-slate-400",
  running: "bg-indigo-500/10 text-[#6366F1] dark:text-indigo-300",
  pending: "bg-sky-500/10 text-sky-700 dark:text-[#38BDF8]",
  failed: "bg-rose-500/10 text-rose-700 dark:text-rose-300",
  blocked_manual_review: "bg-amber-500/10 text-amber-700 dark:text-amber-300",
};

export default function CrawlerOpsPage() {
  const { toast } = useAppUI();
  const [status, setStatus] = useState<CrawlerStatus | null>(null);
  const [urlInput, setUrlInput] = useState("");
  const [countryHint, setCountryHint] = useState("");
  const [runNow, setRunNow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [adminKeyInput, setAdminKeyInput] = useState("");
  const [hasAdminKey, setHasAdminKey] = useState(false);

  useEffect(() => {
    const saved = getAdminToken();
    setAdminKeyInput(saved);
    setHasAdminKey(Boolean(saved));
  }, []);

  const load = useCallback(async () => {
    try {
      setStatus(await fetchCrawlerStatus());
    } catch {
      // silent during polling
    }
  }, []);

  useEffect(() => {
    load();
    const id = setInterval(load, 6000);
    return () => clearInterval(id);
  }, [load]);

  async function handleSyncSeeds() {
    setBusy(true);
    try {
      const res = await syncSeeds();
      toast(`Synced official seeds — queued ${res.enqueued} new job(s)`, "success");
      load();
    } catch (e) {
      toast(e instanceof Error ? e.message : "Seed sync failed", "error");
    } finally {
      setBusy(false);
    }
  }

  async function handleDiscover() {
    setBusy(true);
    try {
      const res = await triggerDiscovery(8, 12);
      toast(
        `SearXNG ran ${res.queries_run} queries and queued ${res.enqueued} URL(s)`,
        res.errors?.length ? "info" : "success"
      );
      load();
    } catch (e) {
      toast(e instanceof Error ? e.message : "Discovery failed", "error");
    } finally {
      setBusy(false);
    }
  }

  async function handleSubmitUrl(e: React.FormEvent) {
    e.preventDefault();
    if (!urlInput.trim()) return;
    setBusy(true);
    try {
      const res = await submitCrawlUrl({
        url: urlInput.trim(),
        country_hint: countryHint.trim().toUpperCase(),
        run_immediately: runNow,
      });
      toast(`Submitted URL (${String(res.mode || "queued")})`, "success");
      setUrlInput("");
      load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Submit failed", "error");
    } finally {
      setBusy(false);
    }
  }

  const qc = status?.queue_counts || {};
  const failedTotal = (qc.failed ?? 0) + (qc.blocked_manual_review ?? 0);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div>
          <div className="inline-flex items-center gap-1.5 rounded-full bg-blue-500/10 px-2.5 py-0.5 text-[11px] font-medium text-[#172554] dark:text-sky-300 mb-1.5">
            <Radar className="h-3 w-3 text-[#3B82F6] dark:text-[#38BDF8]" />
            Discovery Engine
          </div>
          <h1 className="font-display text-2xl font-semibold tracking-tight text-[#0F172A] dark:text-white">
            Crawler Operations
          </h1>
          <p className="mt-1 text-sm text-[#64748B] dark:text-slate-400">
            Manage official seeds, run rotating SearXNG discovery, and monitor crawl jobs in real time.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button onClick={handleSyncSeeds} disabled={busy} className="saas-btn-secondary text-xs">
            <Globe className="h-3.5 w-3.5 text-[#3B82F6]" />
            Sync Official Seeds
          </button>
          <button onClick={handleDiscover} disabled={busy} className="saas-btn-primary text-xs">
            <Search className="h-3.5 w-3.5" />
            Run SearXNG Discovery
          </button>
          <button onClick={load} className="saas-btn-secondary px-3 text-xs">
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>
      </div>

      {/* Optional Admin Token Unlock (only shown when server sets ADMIN_TOKEN) */}
      {status?.admin_protected && (
        <div className="saas-card p-4 flex flex-col sm:flex-row sm:items-center gap-3">
          <div className="flex items-center gap-2 text-xs font-medium text-[#0F172A] dark:text-slate-200 shrink-0">
            <Lock className={`h-4 w-4 ${hasAdminKey ? "text-emerald-500" : "text-amber-500"}`} />
            {hasAdminKey ? "Admin Token Saved" : "Admin Mode Locked"}
          </div>
          <input
            type="password"
            value={adminKeyInput}
            onChange={(e) => setAdminKeyInput(e.target.value)}
            placeholder="Paste ADMIN_TOKEN to run crawls"
            className="saas-input flex-1 text-xs font-mono"
          />
          <button
            type="button"
            onClick={() => {
              setAdminToken(adminKeyInput);
              setHasAdminKey(Boolean(adminKeyInput.trim()));
              toast(
                adminKeyInput.trim() ? "Admin token saved in this browser" : "Admin token cleared",
                "info"
              );
            }}
            className="saas-btn-secondary text-xs px-3 py-2"
          >
            <KeyRound className="h-3.5 w-3.5" />
            {adminKeyInput.trim() ? "Save Token" : "Clear"}
          </button>
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-3.5">
        {[
          { label: "Scholarships Indexed", value: status?.total_scholarships ?? 0, icon: CheckCircle2, tone: "text-emerald-600 dark:text-emerald-400" },
          { label: "Official Seeds", value: status?.total_seeds ?? 0, icon: Globe, tone: "text-[#3B82F6] dark:text-[#38BDF8]" },
          { label: "Pending Queue", value: qc.pending ?? 0, icon: Activity, tone: "text-[#6366F1] dark:text-indigo-400" },
          { label: "Completed Jobs", value: qc.done ?? 0, icon: CheckCircle2, tone: "text-slate-700 dark:text-slate-200" },
          { label: "Blocked / Failed", value: failedTotal, icon: AlertTriangle, tone: "text-amber-600 dark:text-amber-400" },
        ].map((item) => {
          const Icon = item.icon;
          return (
            <div key={item.label} className="saas-card p-4 space-y-2">
              <div className="flex items-center justify-between text-xs text-[#64748B] dark:text-slate-400">
                <span className="truncate">{item.label}</span>
                <Icon className={`h-3.5 w-3.5 shrink-0 ${item.tone}`} />
              </div>
              <div className="font-mono text-2xl font-semibold text-[#0F172A] dark:text-white tabular-nums">
                {item.value}
              </div>
            </div>
          );
        })}
      </div>

      {/* Manual URL Ingestion */}
      <form onSubmit={handleSubmitUrl} className="saas-card p-5 space-y-3">
        <h2 className="text-sm font-semibold text-[#0F172A] dark:text-white flex items-center gap-2">
          <Plus className="h-4 w-4 text-[#6366F1]" />
          Submit Scholarship URL
        </h2>
        <div className="flex flex-col sm:flex-row gap-2.5">
          <input
            value={urlInput}
            onChange={(e) => setUrlInput(e.target.value)}
            placeholder="https://example.edu/scholarships/international-fellowship"
            className="saas-input flex-1 font-mono text-xs"
          />
          <input
            value={countryHint}
            onChange={(e) => setCountryHint(e.target.value)}
            placeholder="Country ISO (opt)"
            className="saas-input w-full sm:w-40 text-xs"
          />
          <button
            type="submit"
            disabled={busy || !urlInput.trim()}
            className="saas-btn-primary text-xs px-4"
          >
            <Play className="h-3.5 w-3.5" />
            Ingest
          </button>
        </div>
        <label className="inline-flex items-center gap-2 text-xs text-[#64748B] dark:text-slate-400 cursor-pointer select-none">
          <input
            type="checkbox"
            checked={runNow}
            onChange={(e) => setRunNow(e.target.checked)}
            className="rounded border-slate-300 text-[#6366F1] dark:border-slate-700 dark:bg-slate-900"
          />
          Run immediately in this request (instead of background worker queue)
        </label>
      </form>

      {/* Jobs Table */}
      <div className="saas-card overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3.5 dark:border-slate-800/80">
          <span className="text-xs font-semibold text-[#0F172A] dark:text-white">
            Recent Crawl Jobs
          </span>
          <span className="font-mono text-[11px] text-[#94A3B8]">
            Auto-refreshes every 6s
          </span>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-100 text-left text-xs dark:divide-slate-800/80">
            <thead className="bg-[#F8FAFC] text-[10px] font-semibold uppercase tracking-[0.08em] text-[#94A3B8] dark:bg-slate-900/60">
              <tr>
                <th className="px-5 py-3">URL</th>
                <th className="px-4 py-3">Source</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-5 py-3">Notes / Error</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
              {(status?.recent_jobs || []).length === 0 ? (
                <tr>
                  <td colSpan={4} className="px-5 py-10 text-center text-[#64748B]">
                    No crawl jobs yet. Click <strong>Sync Official Seeds</strong> to begin.
                  </td>
                </tr>
              ) : (
                status!.recent_jobs.map((j) => (
                  <tr
                    key={j.id}
                    className="hover:bg-[#F8FAFC] dark:hover:bg-slate-800/40 transition-colors"
                  >
                    <td className="px-5 py-3 max-w-md truncate font-mono text-[11px] text-slate-700 dark:text-slate-300">
                      <a
                        href={j.url}
                        target="_blank"
                        rel="noreferrer"
                        className="hover:text-[#3B82F6] hover:underline"
                      >
                        {j.url}
                      </a>
                    </td>
                    <td className="px-4 py-3 capitalize text-[#64748B] dark:text-slate-400">
                      {j.source}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[10px] font-medium ${
                          STATUS_BADGES[j.status] || "bg-slate-100 text-slate-600"
                        }`}
                      >
                        {j.status.replaceAll("_", " ")}
                      </span>
                    </td>
                    <td className="px-5 py-3 max-w-sm truncate text-[#64748B] dark:text-slate-400">
                      {j.error_message || "—"}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
