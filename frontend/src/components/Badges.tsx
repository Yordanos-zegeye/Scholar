import type { EligibilityOverall } from "@/lib/types";
import { formatAuthority, formatFunding } from "@/lib/countries";
import {
  AlertCircle,
  CheckCircle2,
  ShieldCheck,
  XCircle,
} from "lucide-react";

export function EligibilityBadge({
  status,
  summary,
}: {
  status: EligibilityOverall;
  summary?: string;
}) {
  if (status === "eligible") {
    return (
      <span
        title={summary}
        className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/10 px-2.5 py-0.5 text-[11px] font-medium text-emerald-700 ring-1 ring-inset ring-emerald-500/20 dark:text-emerald-300 dark:ring-emerald-400/25"
      >
        <CheckCircle2 className="h-3 w-3 shrink-0" />
        Eligible
      </span>
    );
  }
  if (status === "not_eligible") {
    return (
      <span
        title={summary}
        className="inline-flex items-center gap-1.5 rounded-full bg-rose-500/10 px-2.5 py-0.5 text-[11px] font-medium text-rose-700 ring-1 ring-inset ring-rose-500/20 dark:text-rose-300 dark:ring-rose-400/25"
      >
        <XCircle className="h-3 w-3 shrink-0" />
        Not Eligible
      </span>
    );
  }
  return (
    <span
      title={summary}
      className="inline-flex items-center gap-1.5 rounded-full bg-sky-500/10 px-2.5 py-0.5 text-[11px] font-medium text-sky-700 ring-1 ring-inset ring-sky-500/20 dark:text-sky-300 dark:ring-sky-400/25"
    >
      <AlertCircle className="h-3 w-3 shrink-0" />
      Check Details
    </span>
  );
}

export function FundingBadge({ type }: { type: string }) {
  const styles: Record<string, string> = {
    full: "bg-indigo-500/10 text-indigo-700 ring-indigo-500/20 dark:text-indigo-300 dark:ring-indigo-400/25",
    tuition_only: "bg-blue-500/10 text-blue-700 ring-blue-500/20 dark:text-blue-300 dark:ring-blue-400/25",
    partial: "bg-slate-500/10 text-slate-700 ring-slate-500/20 dark:text-slate-300 dark:ring-slate-600/40",
    stipend_only: "bg-cyan-500/10 text-cyan-700 ring-cyan-500/20 dark:text-cyan-300 dark:ring-cyan-400/25",
    unknown: "bg-slate-500/5 text-slate-500 ring-slate-400/20 dark:text-slate-400 dark:ring-slate-700",
  };
  return (
    <span
      className={`inline-flex items-center rounded-md px-2 py-0.5 text-[11px] font-medium ring-1 ring-inset ${
        styles[type] || styles.unknown
      }`}
    >
      {formatFunding(type)}
    </span>
  );
}

export function AuthorityBadge({ tier }: { tier: string }) {
  const isOfficial = tier === "official_gov" || tier === "university";
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[10px] font-medium ${
        isOfficial
          ? "bg-blue-500/10 text-[#172554] dark:bg-blue-500/15 dark:text-sky-300"
          : "bg-slate-100 text-[#64748B] dark:bg-slate-800 dark:text-slate-400"
      }`}
    >
      {isOfficial && <ShieldCheck className="h-2.5 w-2.5 text-[#3B82F6] dark:text-[#38BDF8]" />}
      {formatAuthority(tier)}
    </span>
  );
}
