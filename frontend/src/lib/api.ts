import type {
  CrawlerStatus,
  Scholarship,
  ScholarshipListResponse,
  UserProfile,
} from "./types";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

const USER_ID_KEY = "scholar-user-id";
const ADMIN_TOKEN_KEY = "scholar-admin-token";

function generateUuid(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    const v = c === "x" ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

/** Stable anonymous browser identity (Auth Choice 2). Swappable to JWT/OAuth later. */
export function getBrowserUserId(): string {
  if (typeof window === "undefined") return "";
  try {
    let uid = localStorage.getItem(USER_ID_KEY);
    if (!uid || !/^[0-9a-f-]{36}$/i.test(uid)) {
      uid = generateUuid();
      localStorage.setItem(USER_ID_KEY, uid);
    }
    return uid;
  } catch {
    return "";
  }
}

export function getAdminToken(): string {
  if (typeof window === "undefined") return "";
  try {
    return localStorage.getItem(ADMIN_TOKEN_KEY) || "";
  } catch {
    return "";
  }
}

export function setAdminToken(token: string): void {
  if (typeof window === "undefined") return;
  try {
    if (token.trim()) localStorage.setItem(ADMIN_TOKEN_KEY, token.trim());
    else localStorage.removeItem(ADMIN_TOKEN_KEY);
  } catch {
    // ignore storage errors
  }
}

export function getAuthHeaders(): Record<string, string> {
  const headers: Record<string, string> = {};
  const uid = getBrowserUserId();
  if (uid) headers["X-User-Id"] = uid;
  const adminToken = getAdminToken();
  if (adminToken) headers["X-Admin-Token"] = adminToken;
  return headers;
}

export function getExportCsvUrl(applicableOnly: boolean): string {
  const qs = new URLSearchParams();
  if (applicableOnly) qs.set("applicable_only", "true");
  const uid = getBrowserUserId();
  if (uid) qs.set("user_id", uid);
  return `${API_BASE}/api/scholarships/export.csv?${qs.toString()}`;
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...getAuthHeaders(),
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(`API ${res.status}: ${body || res.statusText}`);
  }
  return res.json();
}

export function fetchScholarships(params: Record<string, string | boolean | undefined>) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== "" && v !== false) {
      qs.set(k, String(v));
    }
  });
  return apiFetch<ScholarshipListResponse>(`/api/scholarships?${qs.toString()}`);
}

export function fetchScholarship(id: string) {
  return apiFetch<Scholarship>(`/api/scholarships/${id}`);
}

export function fetchProfile() {
  return apiFetch<UserProfile>("/api/profile");
}

export function saveProfile(profile: UserProfile) {
  return apiFetch<UserProfile>("/api/profile", {
    method: "PUT",
    body: JSON.stringify(profile),
  });
}

export function fetchSaved() {
  return apiFetch<{ items: Scholarship[] }>("/api/saved");
}

export function upsertSaved(scholarshipId: string, stage: string, notes = "") {
  return apiFetch<{ ok: boolean }>("/api/saved", {
    method: "PUT",
    body: JSON.stringify({ scholarship_id: scholarshipId, stage, notes }),
  });
}

export function removeSaved(scholarshipId: string) {
  return apiFetch<{ ok: boolean }>(`/api/saved/${scholarshipId}`, {
    method: "DELETE",
  });
}

export function fetchCrawlerStatus() {
  return apiFetch<CrawlerStatus>("/api/crawler/status");
}

export function syncSeeds() {
  return apiFetch<{ ok: boolean; enqueued: number }>("/api/crawler/sync-seeds", {
    method: "POST",
  });
}

export function triggerDiscovery(maxQueries = 8, resultsPerQuery = 12) {
  return apiFetch<{
    ok: boolean;
    queries_run: number;
    enqueued: number;
    errors: string[];
  }>("/api/crawler/discover", {
    method: "POST",
    body: JSON.stringify({
      max_queries: maxQueries,
      results_per_query: resultsPerQuery,
    }),
  });
}

export function submitCrawlUrl(payload: {
  url: string;
  country_hint?: string;
  run_immediately?: boolean;
  force?: boolean;
}) {
  return apiFetch<Record<string, unknown>>("/api/crawler/submit", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchHealth() {
  return apiFetch<{
    ok: boolean;
    llm_provider?: string;
    database: { ok: boolean; error?: string };
    ollama: { ok: boolean; models?: string[]; extract_model?: string; embed_model?: string };
    gemini?: { configured: boolean; chat_model?: string };
  }>("/api/health");
}
