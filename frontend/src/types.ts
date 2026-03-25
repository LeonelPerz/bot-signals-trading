export interface Signal {
  id: number;
  session_id: number | null;
  source_chat_id: number;
  chat_name: string | null;
  asset: string;
  direction: "call" | "put";
  expiry_seconds: number;
  confidence: number;
  comment: string | null;
  entry_time: string | null;
  utc_offset: number | null;
  max_martingale: number;
  status: SignalStatus;
  created_at: string;
  raw_text?: string;
  trades?: Trade[];
  result: string | null;
  total_profit: number | null;
  trades_count: number;
  balance_after: number | null;
}

export type SignalStatus =
  | "detected"
  | "discarded_confidence"
  | "expired"
  | "invalid"
  | "balance_insufficient"
  | "executed";

export interface Trade {
  id: number;
  signal_id: number;
  amount: number;
  demo: boolean;
  simulated: boolean;
  level: number;
  success: boolean;
  win: boolean | null;
  profit: number | null;
  order_id: string | null;
  error: string | null;
  executed_at: string;
}

export interface PaginatedResponse<T> {
  data: T[];
  total: number;
  page: number;
  per_page: number;
  total_pages: number;
}

export interface SummaryStats {
  total_signals: number;
  total_executed: number;
  total_trades: number;
  wins: number;
  losses: number;
  win_rate: number;
  total_invested: number;
  total_profit: number;
  roi: number;
  avg_profit_per_trade: number;
  best_streak: number;
  worst_streak: number;
  signals_by_status: Record<string, number>;
}

export interface DailyStats {
  date: string;
  signals: number;
  trades: number;
  wins: number;
  losses: number;
  win_rate: number;
  profit: number;
  invested: number;
  roi: number;
}

export interface AssetStats {
  asset: string;
  total_trades: number;
  wins: number;
  losses: number;
  win_rate: number;
  total_profit: number;
  total_invested: number;
  roi: number;
}

export interface PendingOp {
  id: number;
  signal_id: number | null;
  asset: string;
  direction: "call" | "put";
  expiry_seconds: number;
  amount: number;
  demo: boolean;
  chat_name: string | null;
  status: string;
  current_level: number;
  max_level: number;
  open_time_utc: string | null;
  started_at: string;
  updated_at: string;
}

export interface BalanceInfo {
  balance: number;
  demo: boolean;
  captured_at: string;
}

export interface GroupStats {
  group_name: string;
  source_chat_id: number;
  total_trades: number;
  wins: number;
  losses: number;
  win_rate: number;
  total_profit: number;
  total_invested: number;
  roi: number;
}

export type DatePreset = "today" | "week" | "month" | "all";

export interface AuthStatus {
  status: "idle" | "waiting_for_pin" | "submitted" | "expired";
  message: string | null;
  requested_at: string | null;
}
