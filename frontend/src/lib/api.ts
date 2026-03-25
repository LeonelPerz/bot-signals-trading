import type {
  PaginatedResponse,
  Signal,
  SummaryStats,
  DailyStats,
  AssetStats,
  Trade,
  PendingOp,
  BalanceInfo,
  GroupStats,
  AuthStatus,
} from "../types";

const BASE = import.meta.env.VITE_API_URL ?? "";

async function get<T>(path: string, params?: Record<string, string>): Promise<T> {
  const url = new URL(`${BASE}${path}`, window.location.origin);
  if (params) {
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, v);
    });
  }
  const res = await fetch(url.toString());
  if (!res.ok) throw new Error(`API ${res.status}: ${res.statusText}`);
  return res.json();
}

export interface SignalFilters {
  page?: number;
  per_page?: number;
  date_from?: string;
  date_to?: string;
  asset?: string;
  direction?: string;
  status?: string;
}

export function fetchSignals(f: SignalFilters = {}) {
  const p: Record<string, string> = {};
  if (f.page) p.page = String(f.page);
  if (f.per_page) p.per_page = String(f.per_page);
  if (f.date_from) p.date_from = f.date_from;
  if (f.date_to) p.date_to = f.date_to;
  if (f.asset) p.asset = f.asset;
  if (f.direction) p.direction = f.direction;
  if (f.status) p.status = f.status;
  return get<PaginatedResponse<Signal>>("/api/signals", p);
}

export function fetchSignalDetail(id: number) {
  return get<Signal>(`/api/signals/${id}`);
}

export interface TradeFilters {
  page?: number;
  per_page?: number;
  date_from?: string;
  date_to?: string;
  asset?: string;
  win?: boolean;
  demo?: boolean;
}

export function fetchTrades(f: TradeFilters = {}) {
  const p: Record<string, string> = {};
  if (f.page) p.page = String(f.page);
  if (f.per_page) p.per_page = String(f.per_page);
  if (f.date_from) p.date_from = f.date_from;
  if (f.date_to) p.date_to = f.date_to;
  if (f.asset) p.asset = f.asset;
  if (f.win !== undefined) p.win = String(f.win);
  if (f.demo !== undefined) p.demo = String(f.demo);
  return get<PaginatedResponse<Trade>>("/api/trades", p);
}

export interface StatsFilters {
  date_from?: string;
  date_to?: string;
  asset?: string;
}

export function fetchSummaryStats(f: StatsFilters = {}) {
  const p: Record<string, string> = {};
  if (f.date_from) p.date_from = f.date_from;
  if (f.date_to) p.date_to = f.date_to;
  if (f.asset) p.asset = f.asset;
  return get<SummaryStats>("/api/stats/summary", p);
}

export function fetchDailyStats(f: Omit<StatsFilters, "asset"> = {}) {
  const p: Record<string, string> = {};
  if (f.date_from) p.date_from = f.date_from;
  if (f.date_to) p.date_to = f.date_to;
  return get<DailyStats[]>("/api/stats/daily", p);
}

export function fetchAssetStats(f: Omit<StatsFilters, "asset"> = {}) {
  const p: Record<string, string> = {};
  if (f.date_from) p.date_from = f.date_from;
  if (f.date_to) p.date_to = f.date_to;
  return get<AssetStats[]>("/api/stats/assets", p);
}

export function fetchGroupStats(f: Omit<StatsFilters, "asset"> = {}) {
  const p: Record<string, string> = {};
  if (f.date_from) p.date_from = f.date_from;
  if (f.date_to) p.date_to = f.date_to;
  return get<GroupStats[]>("/api/stats/groups", p);
}

export function fetchPendingOps() {
  return get<PendingOp[]>("/api/live/pending");
}

export function fetchBalance() {
  return get<BalanceInfo | null>("/api/live/balance");
}

export function fetchAuthStatus() {
  return get<AuthStatus>("/api/auth/status");
}

export async function submitPin(
  code: string,
): Promise<{ success: boolean; error?: string }> {
  const res = await fetch(`${BASE}/api/auth/pin`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ code }),
  });
  return res.json();
}
