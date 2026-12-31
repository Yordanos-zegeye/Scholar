"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Bookmark, Bot, Calendar, ExternalLink, Globe, Trash2 } from "lucide-react";
import { fetchSaved, removeSaved, upsertSaved } from "@/lib/api";
import { countryLabel, formatDeadline } from "@/lib/countries";
import type { Scholarship } from "@/lib/types";
import { EligibilityBadge, FundingBadge } from "@/components/Badges";
import { useAppUI } from "@/components/Providers";
import { SelectMenu } from "@/components/SelectMenu";

const STAGES = ["interested", "preparing", "applied", "archived"];

export default function SavedPage() {
  const { openChat, toast } = useAppUI();
  const [items, setItems] = useState<Scholarship[]>([]);
  const [loading, setLoading] = useState(true);
  const [stageFilter, setStageFilter] = useState("all");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetchSaved();
      setItems(res.items || []);
    } catch {
      toast("Failed to load saved scholarships", "error");
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    load();
  }, [load]);

  async function updateStage(id: string, stage: string, notes: string) {
    try {
      await upsertSaved(id, stage, notes);
      toast(`Moved to "${stage}"`, "success");
      load();
    } catch {
      toast("Failed to update stage", "error");
    }
  }

  async function handleRemove(id: string, title: string) {
    try {
      await removeSaved(id);
      toast(`Removed "${title}"`, "info");
      load();
    } catch {
      toast("Failed to remove bookmark", "error");
    }
  }

  const visible =
    stageFilter === "all"
      ? items
      : items.filter((i) => (i.saved_stage || "interested") === stageFilter);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="inline-flex items-center gap-1.5 rounded-full bg-indigo-500/10 px-2.5 py-0.5 text-[11px] font-medium text-[#6366F1] dark:text-indigo-300 mb-1.5">
            <Bookmark className="h-3 w-3" />
            Application Pipeline
          </div>
          <h1 className="font-display text-2xl font-semibold tracking-tight text-[#0F172A] dark:text-white">
            Saved Applications
          </h1>
          <p className="mt-1 text-sm text-[#64748B] dark:text-slate-400">
            Track bookmarked scholarships from research through submission.
          </p>
        </div>

        <div className="flex flex-wrap gap-1.5 rounded-xl border border-slate-200 bg-white p-1 dark:border-slate-800 dark:bg-slate-900">
          {["all", ...STAGES].map((st) => {
            const active = stageFilter === st;
            const count =
              st === "all"
                ? items.length
                : items.filter((x) => (x.saved_stage || "interested") === st).length;
            return (
              <button
                key={st}
                onClick={() => setStageFilter(st)}
                className={`rounded-lg px-2.5 py-1 text-xs font-medium capitalize transition-colors ${
                  active
                    ? "bg-[#101828] text-white dark:bg-gradient-to-r dark:from-[#3B82F6] dark:to-[#6366F1]"
                    : "text-[#64748B] hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-800"
                }`}
              >
                {st} <span className="font-mono opacity-70 ml-0.5">{count}</span>
              </button>
            );
          })}
        </div>
      </div>

      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="saas-card p-5 space-y-3">
              <div className="skeleton-shimmer h-5 w-2/3" />
              <div className="skeleton-shimmer h-3 w-1/2" />
              <div className="skeleton-shimmer h-8 w-full rounded-xl" />
            </div>
          ))}
        </div>
      ) : visible.length === 0 ? (
        <div className="saas-card p-14 text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-100 text-[#94A3B8] mb-3 dark:bg-slate-800">
            <Bookmark className="h-5 w-5" />
          </div>
          <p className="text-sm font-medium text-[#0F172A] dark:text-white">
            No saved scholarships in this stage
          </p>
          <p className="mt-1 text-xs text-[#64748B]">
            Bookmark programs from{" "}
            <Link href="/" className="text-[#3B82F6] hover:underline">
              Explorer
            </Link>{" "}
            to track them here.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {visible.map((s) => (
            <div key={s.id} className="saas-card-interactive p-5 flex flex-col gap-3.5">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <h3 className="font-display text-[15px] font-semibold text-[#0F172A] dark:text-white line-clamp-1">
                    {s.title}
                  </h3>
                  <p className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-[#64748B]">
                    <span>{s.provider}</span>
                    <span>•</span>
                    <span className="inline-flex items-center gap-1">
                      <Globe className="h-3 w-3 text-[#94A3B8]" />
                      {Array.from(new Set(s.host_countries || [])).map(countryLabel).join(", ")}
                    </span>
                  </p>
                </div>
                <button
                  onClick={() => handleRemove(s.id, s.title)}
                  className="rounded-lg p-1.5 text-[#94A3B8] hover:bg-rose-500/10 hover:text-rose-600"
                  title="Remove"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <FundingBadge type={s.funding_type} />
                <EligibilityBadge status={s.eligibility.overall} summary={s.eligibility.summary} />
                <span className="inline-flex items-center gap-1 text-xs text-[#64748B]">
                  <Calendar className="h-3.5 w-3.5 text-[#94A3B8]" />
                  {formatDeadline(s.deadline_date, s.deadline_type)}
                </span>
              </div>

              <div className="mt-auto flex items-center justify-between gap-2 pt-3 border-t border-slate-100 dark:border-slate-800">
                <SelectMenu
                  value={s.saved_stage || "interested"}
                  onChange={(val) => updateStage(s.id, val, s.saved_notes || "")}
                  options={STAGES.map((st) => ({
                    value: st,
                    label: st.charAt(0).toUpperCase() + st.slice(1),
                  }))}
                />
                <div className="flex items-center gap-1.5">
                  <button
                    onClick={() => openChat(s)}
                    className="saas-btn-secondary px-2.5 py-1.5 text-xs"
                  >
                    <Bot className="h-3.5 w-3.5 text-[#6366F1]" />
                    Ask AI
                  </button>
                  <a
                    href={s.application_url || s.official_url}
                    target="_blank"
                    rel="noreferrer"
                    className="saas-btn-primary px-3 py-1.5 text-xs"
                  >
                    Apply
                    <ExternalLink className="h-3.5 w-3.5" />
                  </a>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
