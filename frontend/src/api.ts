export const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export type State = "up" | "down" | "unknown" | "paused";
export type Monitor = {
  id: number; name: string; url: string; interval_seconds: number; timeout_seconds: number; keyword: string | null;
  active: boolean; state: State; last_checked_at: string | null;
  uptime_24h: number | null; uptime_7d: number | null; avg_response_ms_24h: number | null; sparkline: (number | null)[];
};
export type CheckRow = { checked_at: string; ok: boolean; status_code: number | null; response_ms: number | null; error: string | null };
export type Incident = {
  id: number; monitor_id: number; monitor_name: string; cause: string;
  started_at: string; resolved_at: string | null; duration_seconds: number;
};
export type MonitorDetail = Monitor & { checks: CheckRow[]; incidents: Incident[] };
export type Summary = { total: number; up: number; down: number; paused: number; queued_jobs: number };
export type NewMonitor = { name: string; url: string; interval_seconds: number; keyword: string | null };

const request = async <T>(path: string, init?: RequestInit): Promise<T> => {
  const response = await fetch(`${API_URL}/api${path}`, { headers: { "Content-Type": "application/json" }, ...init });
  const body = response.status === 204 ? {} : await response.json().catch(() => ({}));
  if (!response.ok) {
    const fields = body.errors ? Object.values(body.errors).join(" ") : "";
    throw new Error(fields || body.detail || "Request failed.");
  }
  return body as T;
};

export const api = {
  monitors: () => request<Monitor[]>("/monitors"),
  monitor: (id: number) => request<MonitorDetail>(`/monitors/${id}`),
  summary: () => request<Summary>("/summary"),
  incidents: () => request<Incident[]>("/incidents"),
  create: (data: NewMonitor) => request<Monitor>("/monitors", { method: "POST", body: JSON.stringify(data) }),
  update: (id: number, data: Partial<Monitor>) => request<Monitor>(`/monitors/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  remove: (id: number) => request<void>(`/monitors/${id}`, { method: "DELETE" }),
  checkNow: (id: number) => request<{ job_id: string }>(`/monitors/${id}/check`, { method: "POST" }),
};

export const ago = (iso: string | null) => {
  if (!iso) return "never";
  const s = Math.round((Date.now() - new Date(`${iso}Z`).getTime()) / 1000);
  if (s < 60) return `${Math.max(s, 0)}s ago`;
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  return `${Math.floor(s / 3600)}h ago`;
};

export const duration = (seconds: number) =>
  seconds < 60 ? `${seconds}s` : seconds < 3600 ? `${Math.floor(seconds / 60)}m` : `${Math.floor(seconds / 3600)}h ${Math.floor((seconds % 3600) / 60)}m`;
