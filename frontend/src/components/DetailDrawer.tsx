"use client";

import { useState } from "react";
import {
  AlertCircle,
  Bookmark,
  Bot,
  Calendar,
  CheckCircle2,
  ExternalLink,
  FileText,
  Globe,
  RefreshCw,
  ShieldCheck,
  X,
  XCircle,
} from "lucide-react";
import { removeSaved, submitCrawlUrl, upsertSaved } from "@/lib/api";
import { countryLabel, formatDeadline } from "@/lib/countries";
import type { Scholarship } from "@/lib/types";
import { AuthorityBadge, EligibilityBadge, FundingBadge } from "./Badges";
import { useAppUI } from "./Providers";

export function DetailDrawer({
  scholarship,
  onClose,
  onAskAI,
  onMutated,
}: {
  scholarship: Scholarship | null;
  onClose: () => void;
  onAskAI: (s: Scholarship) => void;
  onMutated: () => void;
}) {
  const { toast } = useAppUI();
  const [refreshing, setRefreshing] = useState(false);
  const [saving, setSaving] = useState(false);

  if (!scholarship) return null;

  async function handleToggleSave() {
    if (!scholarship) return;
    setSaving(true);
    try {
      if (scholarship.saved_stage) {
        await removeSaved(scholarship.id);
        toast("Removed from Saved tracker", "info");
      } else {
        await upsertSaved(scholarship.id, "interested");
        toast("Saved to your tracker", "success");
      }
      onMutated();
    } catch {
      toast("Failed to update bookmark", "error");
    } finally {
      setSaving(false);
    }
  }

  async function handleRecheck() {
    if (!scholarship) return;
    setRefreshing(true);
    try {
      await submitCrawlUrl({ url: scholarship.official_url, force: true });
      toast("Queued for live re-crawl", "success");
    } catch (e) {
      toast(e instanceof Error ? e.message : "Failed to queue re-crawl", "error");
    } finally {
      setRefreshing(false);
    }
  }

  const reqs = scholarship.requirements || {};
  const fd = scholarship.funding_details || {};
  const verifiedDate = scholarship.last_verified_at
    ? new Date(scholarship.last_verified_at).toLocaleDateString("en-US", {
        month: "short",
        day: "numeric",
        year: "numeric",
      })
    : "Never";

  return (
    <div className="fixed inset-0 z-40 flex justify-end">
      <div
        className="fixed inset-0 bg-[#0B1120]/40 backdrop-blur-[2px]"
        onClick={onClose}
      />
      <div className="relative z-10 animate-slide-in-right flex h-full w-full max-w-2xl flex-col border-l border-slate-200/80 bg-white shadow-drawer dark:border-slate-800 dark:bg-[#0F172A]">
        {/* Header */}
        <div className="border-b border-slate-100 px-6 py-5 dark:border-slate-800">
          <div className="flex items-start justify-between gap-4">
            <div className="space-y-2.5">
              <div className="flex flex-wrap items-center gap-2">
                <AuthorityBadge tier={scholarship.authority_tier} />
                <FundingBadge type={scholarship.funding_type} />
                <EligibilityBadge
                  status={scholarship.eligibility.overall}
                  summary={scholarship.eligibility.summary}
                />
              </div>
              <h2 className="font-display text-xl font-semibold tracking-tight text-[#0F172A] dark:text-white leading-snug">
                {scholarship.title}
              </h2>
              <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-[#64748B] dark:text-slate-400">
                <span>{scholarship.provider}</span>
                <span className="inline-flex items-center gap-1">
                  <Globe className="h-3.5 w-3.5 text-[#94A3B8]" />
                  {Array.from(new Set(scholarship.host_countries || []))
                    .map(countryLabel)
                    .join(", ") || "Global"}
                </span>
                <span className="inline-flex items-center gap-1">
                  <Calendar className="h-3.5 w-3.5 text-[#94A3B8]" />
                  {formatDeadline(scholarship.deadline_date, scholarship.deadline_type)}
                </span>
              </div>
            </div>
            <button
              onClick={onClose}
              aria-label="Close details"
              className="rounded-lg p-1.5 text-[#94A3B8] hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200"
            >
              <X className="h-5 w-5" />
            </button>
          </div>

          <div className="mt-4 flex flex-wrap items-center gap-2">
            <a
              href={scholarship.application_url || scholarship.official_url}
              target="_blank"
              rel="noreferrer"
              className="saas-btn-primary px-4 py-2 text-xs sm:text-sm"
            >
              Apply on Official Site
              <ExternalLink className="h-4 w-4" />
            </a>
            <button
              onClick={() => onAskAI(scholarship)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#101828] px-3.5 py-2 text-xs sm:text-sm font-medium text-white hover:bg-[#172554] transition-colors dark:bg-slate-100 dark:text-[#0B1120] dark:hover:bg-white"
            >
              <Bot className="h-4 w-4" />
              Ask AI Guide
            </button>
            <button
              onClick={handleToggleSave}
              disabled={saving}
              className={`saas-btn-secondary px-3.5 py-2 text-xs sm:text-sm ${
                scholarship.saved_stage
                  ? "border-indigo-300 bg-indigo-50 text-[#6366F1] dark:border-indigo-500/40 dark:bg-indigo-500/15 dark:text-indigo-300"
                  : ""
              }`}
            >
              <Bookmark
                className={`h-4 w-4 ${scholarship.saved_stage ? "fill-current" : ""}`}
              />
              {scholarship.saved_stage ? "Saved" : "Save"}
            </button>
          </div>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto px-6 py-5 space-y-6 scrollbar-thin">
          {scholarship.summary && (
            <section>
              <h3 className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[#94A3B8] mb-2">
                Overview
              </h3>
              <p className="text-sm leading-relaxed text-slate-700 dark:text-slate-300">
                {scholarship.summary}
              </p>
            </section>
          )}

          {/* Eligibility Check */}
          <section className="rounded-2xl border border-slate-200/80 bg-[#F8FAFC] p-4 dark:border-slate-800 dark:bg-slate-900/50">
            <h3 className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[#94A3B8] mb-3">
              Eligibility Check (Your Profile)
            </h3>
            <div className="space-y-2.5">
              {scholarship.eligibility.checks.map((c, i) => (
                <div key={i} className="flex items-start gap-2.5 text-sm">
                  {c.status === "pass" ? (
                    <CheckCircle2 className="h-4 w-4 mt-0.5 shrink-0 text-emerald-500" />
                  ) : c.status === "fail" ? (
                    <XCircle className="h-4 w-4 mt-0.5 shrink-0 text-rose-500" />
                  ) : (
                    <AlertCircle className="h-4 w-4 mt-0.5 shrink-0 text-[#38BDF8]" />
                  )}
                  <div>
                    <span className="font-medium capitalize text-[#0F172A] dark:text-slate-100">
                      {c.rule.replace("_", " ")}:
                    </span>{" "}
                    <span className="text-[#64748B] dark:text-slate-400">{c.detail}</span>
                  </div>
                </div>
              ))}
            </div>
          </section>

          {/* Funding & Requirements Grid */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <section className="rounded-2xl border border-slate-200/80 p-4 space-y-2 dark:border-slate-800">
              <h3 className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[#94A3B8]">
                Funding Coverage
              </h3>
              <p className="text-sm text-slate-700 dark:text-slate-300">
                {fd.summary || "Check official source for full financial details."}
              </p>
              <ul className="text-xs text-[#64748B] dark:text-slate-400 space-y-1.5 pt-1">
                {fd.covers_tuition != null && (
                  <li>Tuition: <span className="font-medium text-[#0F172A] dark:text-slate-200">{fd.covers_tuition ? "Covered" : "Not covered"}</span></li>
                )}
                {fd.covers_living_stipend != null && (
                  <li>
                    Living Stipend:{" "}
                    <span className="font-medium text-[#0F172A] dark:text-slate-200">
                      {fd.covers_living_stipend
                        ? fd.stipend_amount_text || "Covered"
                        : "Not covered"}
                    </span>
                  </li>
                )}
                {fd.covers_travel != null && (
                  <li>Travel / Flights: <span className="font-medium text-[#0F172A] dark:text-slate-200">{fd.covers_travel ? "Covered" : "Not covered"}</span></li>
                )}
                {fd.covers_insurance != null && (
                  <li>Health Insurance: <span className="font-medium text-[#0F172A] dark:text-slate-200">{fd.covers_insurance ? "Covered" : "Not covered"}</span></li>
                )}
              </ul>
            </section>

            <section className="rounded-2xl border border-slate-200/80 p-4 space-y-2 dark:border-slate-800">
              <h3 className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[#94A3B8]">
                Key Requirements
              </h3>
              <ul className="text-xs text-[#64748B] dark:text-slate-400 space-y-1.5">
                <li>
                  <span className="font-medium text-[#0F172A] dark:text-slate-200">Degrees:</span>{" "}
                  <span className="capitalize">
                    {Array.from(new Set(scholarship.degree_levels || [])).join(", ") || "Not specified"}
                  </span>
                </li>
                <li>
                  <span className="font-medium text-[#0F172A] dark:text-slate-200">GPA:</span>{" "}
                  {reqs.min_gpa_text ||
                    (reqs.min_gpa_4scale != null
                      ? `${reqs.min_gpa_4scale} / 4.0`
                      : "Not specified")}
                </li>
                {reqs.max_age != null && (
                  <li>
                    <span className="font-medium text-[#0F172A] dark:text-slate-200">Max Age:</span>{" "}
                    <span className="font-mono">{reqs.max_age}</span>
                  </li>
                )}
                {reqs.min_work_experience_years != null && (
                  <li>
                    <span className="font-medium text-[#0F172A] dark:text-slate-200">Work Experience:</span>{" "}
                    <span className="font-mono">{reqs.min_work_experience_years}+</span> years
                  </li>
                )}
                {(reqs.english_min?.ielts ||
                  reqs.english_min?.toefl_ibt ||
                  reqs.english_min?.duolingo) && (
                  <li>
                    <span className="font-medium text-[#0F172A] dark:text-slate-200">English:</span>{" "}
                    <span className="font-mono">
                      {[
                        reqs.english_min.ielts ? `IELTS ${reqs.english_min.ielts}` : null,
                        reqs.english_min.toefl_ibt
                          ? `TOEFL iBT ${reqs.english_min.toefl_ibt}`
                          : null,
                        reqs.english_min.duolingo
                          ? `Duolingo ${reqs.english_min.duolingo}`
                          : null,
                      ]
                        .filter(Boolean)
                        .join(" / ")}
                    </span>
                  </li>
                )}
              </ul>
            </section>
          </div>

          {reqs.required_documents && reqs.required_documents.length > 0 && (
            <section>
              <h3 className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[#94A3B8] mb-2.5 flex items-center gap-1.5">
                <FileText className="h-3.5 w-3.5" />
                Required Documents Checklist
              </h3>
              <ul className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {reqs.required_documents.map((doc, i) => (
                  <li
                    key={i}
                    className="flex items-start gap-2.5 rounded-xl border border-slate-200/80 bg-[#F8FAFC] px-3 py-2.5 text-xs text-slate-700 dark:border-slate-800 dark:bg-slate-900/50 dark:text-slate-300"
                  >
                    <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-gradient-to-r from-[#3B82F6] to-[#6366F1]" />
                    {doc}
                  </li>
                ))}
              </ul>
            </section>
          )}

          {/* Evidence Quotes */}
          <section className="space-y-2.5">
            <h3 className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[#94A3B8] flex items-center gap-1.5">
              <ShieldCheck className="h-3.5 w-3.5 text-[#3B82F6]" />
              Source Verification Quotes{" "}
              <span className="font-mono text-[#0F172A] dark:text-white">
                ({Math.round((scholarship.confidence_score || 0) * 100)}%)
              </span>
            </h3>
            <div className="space-y-2">
              {Object.entries(scholarship.field_evidence || {}).map(([field, ev]) =>
                ev?.quote ? (
                  <div
                    key={field}
                    className="rounded-xl border border-slate-200/80 bg-[#F8FAFC] px-3.5 py-2.5 text-xs dark:border-slate-800 dark:bg-slate-900/50"
                  >
                    <div className="flex items-center justify-between mb-1">
                      <span className="font-semibold capitalize text-[#0F172A] dark:text-slate-200">
                        {field.replace("_", " ")}
                      </span>
                      <span
                        className={`text-[10px] font-medium px-2 py-0.5 rounded-full ${
                          ev.verified_in_source
                            ? "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
                            : "bg-amber-500/10 text-amber-700 dark:text-amber-300"
                        }`}
                      >
                        {ev.verified_in_source ? "Verified in source" : "Needs review"}
                      </span>
                    </div>
                    <p className="italic text-[#64748B] dark:text-slate-400">
                      &ldquo;{ev.quote}&rdquo;
                    </p>
                  </div>
                ) : null
              )}
            </div>
          </section>

          {/* Freshness footer */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200/80 bg-[#F8FAFC] px-4 py-3 text-xs text-[#64748B] dark:border-slate-800 dark:bg-slate-900/50 dark:text-slate-400">
            <div className="min-w-0">
              <div className="truncate">
                Official source:{" "}
                <a
                  href={scholarship.official_url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-[#3B82F6] hover:underline break-all"
                >
                  {scholarship.official_url}
                </a>
              </div>
              <div className="font-mono text-[11px] text-[#94A3B8] mt-0.5">
                Last verified: {verifiedDate}
              </div>
            </div>
            <button
              onClick={handleRecheck}
              disabled={refreshing}
              className="saas-btn-secondary px-3 py-1.5 text-xs"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? "animate-spin text-[#6366F1]" : ""}`} />
              Re-check Now
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
