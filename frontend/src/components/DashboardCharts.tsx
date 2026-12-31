"use client";

import { useMemo } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { countryLabel } from "@/lib/countries";
import type { Scholarship } from "@/lib/types";
import { useAppUI } from "./Providers";

const COUNTRY_COLORS = ["#3B82F6", "#6366F1", "#38BDF8", "#1E3A8A", "#818CF8", "#0EA5E9"];
const ELIG_COLORS: Record<string, string> = {
  Eligible: "#10B981",
  "Check Details": "#38BDF8",
  "Not Eligible": "#94A3B8",
};

function CustomTooltip({
  active,
  payload,
  label,
}: {
  active?: boolean;
  payload?: Array<{ name?: string; value?: number; color?: string }>;
  label?: string;
}) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-xl border border-slate-200/90 bg-white/95 px-3 py-2 text-xs shadow-cardHover backdrop-blur dark:border-slate-700 dark:bg-slate-900/95">
      {label && (
        <div className="font-medium text-[#0F172A] dark:text-slate-100 mb-1">{label}</div>
      )}
      {payload.map((entry, idx) => (
        <div key={idx} className="flex items-center gap-2 text-[#64748B] dark:text-slate-300">
          <span
            className="h-2 w-2 rounded-full"
            style={{ backgroundColor: entry.color || "#3B82F6" }}
          />
          <span>{entry.name || "Programs"}:</span>
          <span className="font-mono font-semibold text-[#0F172A] dark:text-white">
            {entry.value}
          </span>
        </div>
      ))}
    </div>
  );
}

export function DashboardCharts({
  items,
  onSelectCountry,
}: {
  items: Scholarship[];
  onSelectCountry: (isoCode: string) => void;
}) {
  const { theme } = useAppUI();
  const isDark = theme === "dark";
  const gridColor = isDark ? "#1E293B" : "#F1F5F9";
  const tickColor = isDark ? "#64748B" : "#94A3B8";

  // 1. Deadlines by upcoming month (real data only)
  const deadlineSeries = useMemo(() => {
    const counts = new Map<string, { sortKey: string; label: string; count: number }>();
    for (const s of items) {
      if (!s.deadline_date) continue;
      const dt = new Date(s.deadline_date + "T00:00:00");
      if (Number.isNaN(dt.getTime())) continue;
      const key = `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}`;
      const label = dt.toLocaleDateString("en-US", { month: "short", year: "2-digit" });
      const prev = counts.get(key);
      if (prev) prev.count += 1;
      else counts.set(key, { sortKey: key, label, count: 1 });
    }
    return Array.from(counts.values())
      .sort((a, b) => a.sortKey.localeCompare(b.sortKey))
      .slice(0, 8);
  }, [items]);

  // 2. Top host countries (click to filter!)
  const countrySeries = useMemo(() => {
    const map = new Map<string, number>();
    for (const s of items) {
      for (const code of Array.from(new Set(s.host_countries || []))) {
        const up = code.toUpperCase();
        if (!up) continue;
        map.set(up, (map.get(up) || 0) + 1);
      }
    }
    return Array.from(map.entries())
      .map(([code, count]) => ({ code, name: countryLabel(code), count }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 6);
  }, [items]);

  // 3. Eligibility breakdown donut
  const eligibilitySeries = useMemo(() => {
    const agg = { Eligible: 0, "Check Details": 0, "Not Eligible": 0 };
    for (const s of items) {
      if (s.eligibility.overall === "eligible") agg.Eligible += 1;
      else if (s.eligibility.overall === "not_eligible") agg["Not Eligible"] += 1;
      else agg["Check Details"] += 1;
    }
    return Object.entries(agg)
      .filter(([, value]) => value > 0)
      .map(([name, value]) => ({ name, value, color: ELIG_COLORS[name] }));
  }, [items]);

  if (items.length === 0) return null;

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
      {/* Deadlines Area Chart */}
      <div className="saas-card p-5 lg:col-span-5 flex flex-col">
        <div className="mb-4 flex items-start justify-between">
          <div>
            <h3 className="text-sm font-semibold text-[#0F172A] dark:text-white">
              Deadline Distribution
            </h3>
            <p className="text-xs text-[#64748B] dark:text-slate-400">
              Upcoming fixed deadlines across indexed months
            </p>
          </div>
          <span className="rounded-md bg-blue-500/10 px-2 py-0.5 font-mono text-[10px] font-medium text-[#3B82F6] dark:text-[#38BDF8]">
            {deadlineSeries.reduce((sum, x) => sum + x.count, 0)} dated
          </span>
        </div>
        {deadlineSeries.length === 0 ? (
          <div className="flex-1 flex items-center justify-center text-xs text-[#94A3B8] py-12">
            No fixed deadlines in current filter.
          </div>
        ) : (
          <div className="h-[196px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={deadlineSeries} margin={{ top: 8, right: 8, left: -24, bottom: 0 }}>
                <defs>
                  <linearGradient id="deadlineGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#6366F1" stopOpacity={0.28} />
                    <stop offset="95%" stopColor="#3B82F6" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke={gridColor} vertical={false} />
                <XAxis
                  dataKey="label"
                  axisLine={false}
                  tickLine={false}
                  tick={{ fill: tickColor, fontSize: 11 }}
                />
                <YAxis
                  allowDecimals={false}
                  axisLine={false}
                  tickLine={false}
                  tick={{ fill: tickColor, fontSize: 11 }}
                />
                <Tooltip content={<CustomTooltip />} />
                <Area
                  type="monotone"
                  dataKey="count"
                  name="Deadlines"
                  stroke="#6366F1"
                  strokeWidth={2.2}
                  fill="url(#deadlineGrad)"
                  activeDot={{ r: 5, fill: "#3B82F6", stroke: "#fff", strokeWidth: 2 }}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>

      {/* Top Host Countries Bar Chart */}
      <div className="saas-card p-5 lg:col-span-4 flex flex-col">
        <div className="mb-4 flex items-start justify-between">
          <div>
            <h3 className="text-sm font-semibold text-[#0F172A] dark:text-white">
              Top Host Regions
            </h3>
            <p className="text-xs text-[#64748B] dark:text-slate-400">
              Click a bar to filter Explorer by country
            </p>
          </div>
        </div>
        {countrySeries.length === 0 ? (
          <div className="flex-1 flex items-center justify-center text-xs text-[#94A3B8] py-12">
            No country data yet.
          </div>
        ) : (
          <div className="h-[196px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={countrySeries}
                margin={{ top: 8, right: 8, left: -24, bottom: 0 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke={gridColor} vertical={false} />
                <XAxis
                  dataKey="code"
                  axisLine={false}
                  tickLine={false}
                  tick={{ fill: tickColor, fontSize: 11 }}
                />
                <YAxis
                  allowDecimals={false}
                  axisLine={false}
                  tickLine={false}
                  tick={{ fill: tickColor, fontSize: 11 }}
                />
                <Tooltip content={<CustomTooltip />} cursor={{ fill: isDark ? "#1E293B" : "#F1F5F9" }} />
                <Bar
                  dataKey="count"
                  name="Scholarships"
                  radius={[8, 8, 2, 2]}
                  className="cursor-pointer"
                  onClick={(entry) => {
                    const code = (entry as unknown as { payload?: { code?: string }; code?: string })?.payload?.code
                      ?? (entry as unknown as { code?: string })?.code;
                    if (code) onSelectCountry(String(code));
                  }}
                >
                  {countrySeries.map((entry, idx) => (
                    <Cell key={entry.code} fill={COUNTRY_COLORS[idx % COUNTRY_COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>

      {/* Eligibility Donut Chart */}
      <div className="saas-card p-5 lg:col-span-3 flex flex-col">
        <div className="mb-2">
          <h3 className="text-sm font-semibold text-[#0F172A] dark:text-white">
            Eligibility Mix
          </h3>
          <p className="text-xs text-[#64748B] dark:text-slate-400">
            Matched against your profile
          </p>
        </div>

        <div className="relative h-[150px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={eligibilitySeries}
                dataKey="value"
                nameKey="name"
                innerRadius={46}
                outerRadius={66}
                paddingAngle={3}
                strokeWidth={0}
              >
                {eligibilitySeries.map((entry) => (
                  <Cell key={entry.name} fill={entry.color} />
                ))}
              </Pie>
              <Tooltip content={<CustomTooltip />} />
            </PieChart>
          </ResponsiveContainer>
          <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
            <span className="font-mono text-2xl font-semibold text-[#0F172A] dark:text-white">
              {items.length}
            </span>
            <span className="text-[10px] font-medium uppercase tracking-wider text-[#94A3B8]">
              Programs
            </span>
          </div>
        </div>

        <div className="mt-2 space-y-1.5">
          {eligibilitySeries.map((entry) => (
            <div key={entry.name} className="flex items-center justify-between text-xs">
              <div className="flex items-center gap-2 text-[#64748B] dark:text-slate-400">
                <span
                  className="h-2 w-2 rounded-full"
                  style={{ backgroundColor: entry.color }}
                />
                <span>{entry.name}</span>
              </div>
              <span className="font-mono font-medium text-[#0F172A] dark:text-slate-100">
                {entry.value}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
