"use client";

import { useEffect, useState } from "react";
import { Globe, GraduationCap, Save, UserCheck } from "lucide-react";
import { fetchProfile, saveProfile } from "@/lib/api";
import type { UserProfile } from "@/lib/types";
import { useAppUI } from "@/components/Providers";

const DEGREES = ["undergraduate", "masters", "phd", "postdoc", "vocational", "short_course"];

export default function ProfilePage() {
  const { toast } = useAppUI();
  const [profile, setProfile] = useState<UserProfile>({
    nationalities: [],
    residence_country: "",
    current_degree: "",
    target_degrees: [],
    fields_of_study: [],
    gpa_4scale: null,
    age: null,
    work_experience_years: null,
    ielts_score: null,
    toefl_ibt_score: null,
    duolingo_score: null,
    preferred_countries: [],
  });
  const [natInput, setNatInput] = useState("");
  const [fieldsInput, setFieldsInput] = useState("");
  const [prefInput, setPrefInput] = useState("");
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    fetchProfile()
      .then((p) => {
        setProfile(p);
        setNatInput((p.nationalities || []).join(", "));
        setFieldsInput((p.fields_of_study || []).join(", "));
        setPrefInput((p.preferred_countries || []).join(", "));
      })
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load profile."))
      .finally(() => setLoading(false));
  }, []);

  function toggleDegree(deg: string) {
    setProfile((prev) => {
      const exists = prev.target_degrees.includes(deg);
      return {
        ...prev,
        target_degrees: exists
          ? prev.target_degrees.filter((x) => x !== deg)
          : [...prev.target_degrees, deg],
      };
    });
  }

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError("");
    try {
      const payload: UserProfile = {
        ...profile,
        nationalities: natInput
          .split(",")
          .map((x) => x.trim().toUpperCase())
          .filter(Boolean),
        fields_of_study: fieldsInput
          .split(",")
          .map((x) => x.trim())
          .filter(Boolean),
        preferred_countries: prefInput
          .split(",")
          .map((x) => x.trim().toUpperCase())
          .filter(Boolean),
      };
      const updated = await saveProfile(payload);
      setProfile(updated);
      toast("Profile saved — eligibility recalculated across Explorer", "success");
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to save profile.";
      setError(msg);
      toast(msg, "error");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <div className="inline-flex items-center gap-1.5 rounded-full bg-blue-500/10 px-2.5 py-0.5 text-[11px] font-medium text-[#172554] dark:text-sky-300 mb-1.5">
          <UserCheck className="h-3 w-3 text-[#3B82F6] dark:text-[#38BDF8]" />
          Personalization
        </div>
        <h1 className="font-display text-2xl font-semibold tracking-tight text-[#0F172A] dark:text-white">
          Eligibility Profile
        </h1>
        <p className="mt-1 text-sm text-[#64748B] dark:text-slate-400">
          Powers the instant <strong>&ldquo;Applicable to Me&rdquo;</strong> filter, chart mix,
          and rule-by-rule checks inside the AI Guide.
        </p>
      </div>

      {error && (
        <div className="rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="saas-card p-6 space-y-4">
          <div className="skeleton-shimmer h-10 w-full rounded-xl" />
          <div className="skeleton-shimmer h-10 w-full rounded-xl" />
          <div className="skeleton-shimmer h-20 w-full rounded-xl" />
        </div>
      ) : (
        <form onSubmit={handleSave} className="space-y-4">
          {/* Identity & Location */}
          <div className="saas-card p-6 space-y-4">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.08em] text-[#94A3B8]">
              <Globe className="h-3.5 w-3.5 text-[#3B82F6]" />
              Citizenship &amp; Residence
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="sm:col-span-2">
                <label className="block text-xs font-medium text-[#0F172A] dark:text-slate-200 mb-1.5">
                  Display Name (optional)
                </label>
                <input
                  value={profile.display_name || ""}
                  onChange={(e) =>
                    setProfile((p) => ({ ...p, display_name: e.target.value }))
                  }
                  placeholder="e.g., Yordanos"
                  className="saas-input w-full"
                />
                <p className="mt-1 text-[11px] text-[#94A3B8]">
                  Stored privately for this browser profile (no signup required).
                </p>
              </div>
              <div>
                <label className="block text-xs font-medium text-[#0F172A] dark:text-slate-200 mb-1.5">
                  Nationality ISO Code(s)
                </label>
                <input
                  value={natInput}
                  onChange={(e) => setNatInput(e.target.value)}
                  placeholder="e.g., ET or ET, US"
                  className="saas-input w-full"
                />
                <p className="mt-1 text-[11px] text-[#94A3B8]">
                  Comma-separated 2-letter ISO codes.
                </p>
              </div>
              <div>
                <label className="block text-xs font-medium text-[#0F172A] dark:text-slate-200 mb-1.5">
                  Country of Residence (ISO)
                </label>
                <input
                  value={profile.residence_country}
                  onChange={(e) =>
                    setProfile((p) => ({
                      ...p,
                      residence_country: e.target.value.toUpperCase(),
                    }))
                  }
                  placeholder="e.g., ET"
                  className="saas-input w-full"
                />
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium text-[#0F172A] dark:text-slate-200 mb-1.5">
                Preferred Host Countries (optional)
              </label>
              <input
                value={prefInput}
                onChange={(e) => setPrefInput(e.target.value)}
                placeholder="e.g., GB, DE, US, JP, CH"
                className="saas-input w-full"
              />
            </div>
          </div>

          {/* Academic & Experience */}
          <div className="saas-card p-6 space-y-5">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.08em] text-[#94A3B8]">
              <GraduationCap className="h-3.5 w-3.5 text-[#6366F1]" />
              Academics, Experience &amp; Tests
            </div>

            <div>
              <label className="block text-xs font-medium text-[#0F172A] dark:text-slate-200 mb-2">
                Target Degree Level(s)
              </label>
              <div className="flex flex-wrap gap-2">
                {DEGREES.map((deg) => {
                  const active = profile.target_degrees.includes(deg);
                  return (
                    <button
                      type="button"
                      key={deg}
                      onClick={() => toggleDegree(deg)}
                      className={`rounded-xl border px-3 py-1.5 text-xs font-medium capitalize transition-all ${
                        active
                          ? "border-transparent bg-gradient-to-r from-[#3B82F6] to-[#6366F1] text-white shadow-sm"
                          : "border-slate-200 bg-white text-[#64748B] hover:border-slate-300 hover:text-[#0F172A] dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300"
                      }`}
                    >
                      {deg.replace("_", " ")}
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#0F172A] dark:text-slate-200 mb-1.5">
                Fields of Study
              </label>
              <input
                value={fieldsInput}
                onChange={(e) => setFieldsInput(e.target.value)}
                placeholder="e.g., Computer Science, Artificial Intelligence, Engineering"
                className="saas-input w-full"
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div>
                <label className="block text-xs font-medium text-[#0F172A] dark:text-slate-200 mb-1.5">
                  GPA (4.0 scale)
                </label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  max="4"
                  value={profile.gpa_4scale ?? ""}
                  onChange={(e) =>
                    setProfile((p) => ({
                      ...p,
                      gpa_4scale: e.target.value === "" ? null : Number(e.target.value),
                    }))
                  }
                  placeholder="3.65"
                  className="saas-input w-full font-mono"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#0F172A] dark:text-slate-200 mb-1.5">
                  Age
                </label>
                <input
                  type="number"
                  min="15"
                  max="90"
                  value={profile.age ?? ""}
                  onChange={(e) =>
                    setProfile((p) => ({
                      ...p,
                      age: e.target.value === "" ? null : Number(e.target.value),
                    }))
                  }
                  placeholder="24"
                  className="saas-input w-full font-mono"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#0F172A] dark:text-slate-200 mb-1.5">
                  Work Experience (yrs)
                </label>
                <input
                  type="number"
                  step="0.5"
                  min="0"
                  value={profile.work_experience_years ?? ""}
                  onChange={(e) =>
                    setProfile((p) => ({
                      ...p,
                      work_experience_years:
                        e.target.value === "" ? null : Number(e.target.value),
                    }))
                  }
                  placeholder="2"
                  className="saas-input w-full font-mono"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div>
                <label className="block text-xs font-medium text-[#0F172A] dark:text-slate-200 mb-1.5">
                  IELTS Score
                </label>
                <input
                  type="number"
                  step="0.5"
                  min="0"
                  max="9"
                  value={profile.ielts_score ?? ""}
                  onChange={(e) =>
                    setProfile((p) => ({
                      ...p,
                      ielts_score: e.target.value === "" ? null : Number(e.target.value),
                    }))
                  }
                  placeholder="7.5"
                  className="saas-input w-full font-mono"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#0F172A] dark:text-slate-200 mb-1.5">
                  TOEFL iBT Score
                </label>
                <input
                  type="number"
                  min="0"
                  max="120"
                  value={profile.toefl_ibt_score ?? ""}
                  onChange={(e) =>
                    setProfile((p) => ({
                      ...p,
                      toefl_ibt_score: e.target.value === "" ? null : Number(e.target.value),
                    }))
                  }
                  placeholder="100"
                  className="saas-input w-full font-mono"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#0F172A] dark:text-slate-200 mb-1.5">
                  Duolingo Score
                </label>
                <input
                  type="number"
                  min="10"
                  max="160"
                  value={profile.duolingo_score ?? ""}
                  onChange={(e) =>
                    setProfile((p) => ({
                      ...p,
                      duolingo_score: e.target.value === "" ? null : Number(e.target.value),
                    }))
                  }
                  placeholder="125"
                  className="saas-input w-full font-mono"
                />
              </div>
            </div>
          </div>

          <div className="flex items-center justify-end gap-3">
            <button type="submit" disabled={saving} className="saas-btn-primary px-5 py-2.5">
              <Save className="h-4 w-4" />
              {saving ? "Saving..." : "Save Profile"}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
