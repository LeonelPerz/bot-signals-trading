import { useState, useEffect } from "react";
import { usePendingOps } from "../hooks/useLive";
import type { PendingOp } from "../types";
import { Clock, TrendingUp, TrendingDown, Loader2, Timer } from "lucide-react";
import clsx from "clsx";

const statusConfig: Record<string, { label: string; color: string }> = {
  waiting: { label: "Esperando", color: "text-yellow-400 bg-yellow-500/20" },
  executing: { label: "Ejecutando", color: "text-blue-400 bg-blue-500/20" },
};

function getStatusDisplay(status: string) {
  if (statusConfig[status]) return statusConfig[status];
  const mgMatch = status.match(/^martingale_(\d+)$/);
  if (mgMatch) {
    return {
      label: `Martingale ${mgMatch[1]}`,
      color: "text-orange-400 bg-orange-500/20",
    };
  }
  return { label: status, color: "text-gray-400 bg-gray-500/20" };
}

function formatTime(iso: string | null) {
  if (!iso) return null;
  const d = new Date(iso);
  return d.toLocaleTimeString("es", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

function pad(n: number) {
  return String(Math.floor(n)).padStart(2, "0");
}

function formatDuration(totalSeconds: number) {
  const m = Math.floor(totalSeconds / 60);
  const s = totalSeconds % 60;
  return `${m}:${pad(s)}`;
}

function useNow(intervalMs = 1000) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), intervalMs);
    return () => clearInterval(id);
  }, [intervalMs]);
  return now;
}

function OpTimer({ op, now }: { op: PendingOp; now: number }) {
  const isWaiting = op.status === "waiting";
  const isExecuting = op.status === "executing" || op.status.startsWith("martingale");

  if (isWaiting && op.open_time_utc) {
    const openMs = new Date(op.open_time_utc).getTime();
    const remainSecs = Math.max(0, Math.ceil((openMs - now) / 1000));
    return (
      <div className="flex items-center gap-2 text-yellow-400">
        <Clock size={14} />
        <span className="font-mono text-sm">
          Abre en {formatDuration(remainSecs)}
        </span>
      </div>
    );
  }

  if (isExecuting) {
    const startMs = op.open_time_utc
      ? new Date(op.open_time_utc).getTime()
      : new Date(op.updated_at).getTime();
    const elapsedSecs = Math.max(0, Math.floor((now - startMs) / 1000));
    const totalSecs = op.expiry_seconds;
    const remainSecs = Math.max(0, totalSecs - elapsedSecs);
    const pct = Math.min(100, (elapsedSecs / totalSecs) * 100);

    return (
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 text-blue-400">
            <Timer size={14} />
            <span className="font-mono text-sm font-bold">
              {formatDuration(elapsedSecs)}/{formatDuration(totalSecs)}
            </span>
          </div>
          <span className="text-xs text-gray-500">
            {remainSecs > 0 ? `${formatDuration(remainSecs)} restante` : "Finalizando..."}
          </span>
        </div>
        <div className="h-2 w-full rounded-full bg-gray-800 overflow-hidden">
          <div
            className={clsx(
              "h-full rounded-full transition-all duration-1000 ease-linear",
              pct >= 90 ? "bg-red-500" : pct >= 70 ? "bg-yellow-500" : "bg-blue-500",
            )}
            style={{ width: `${pct}%` }}
          />
        </div>
      </div>
    );
  }

  return null;
}

function OpCard({ op, now }: { op: PendingOp; now: number }) {
  const isCall = op.direction === "call";
  const { label: statusLabel, color: statusColor } = getStatusDisplay(op.status);
  const isExecuting = op.status === "executing" || op.status.startsWith("martingale");

  return (
    <div className="rounded-xl border border-gray-800 bg-gray-900 p-5 flex flex-col gap-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          {isCall ? (
            <TrendingUp size={16} className="text-emerald-400" />
          ) : (
            <TrendingDown size={16} className="text-red-400" />
          )}
          <span className="font-semibold text-white">{op.asset}</span>
          <span
            className={clsx(
              "rounded-full px-2 py-0.5 text-xs font-bold uppercase",
              isCall
                ? "bg-emerald-500/20 text-emerald-400"
                : "bg-red-500/20 text-red-400",
            )}
          >
            {op.direction}
          </span>
        </div>
        {isExecuting && (
          <Loader2 size={16} className="text-blue-400 animate-spin" />
        )}
      </div>

      {op.chat_name && (
        <p className="text-xs text-gray-500 truncate">{op.chat_name}</p>
      )}

      <div className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-sm">
        <div className="text-gray-400">Monto</div>
        <div className="text-right font-medium text-white">
          ${op.amount.toFixed(2)}
        </div>

        <div className="text-gray-400">Nivel</div>
        <div className="text-right font-medium text-white">
          MG {op.current_level}/{op.max_level}
        </div>

        {op.open_time_utc && (
          <>
            <div className="text-gray-400">Apertura</div>
            <div className="text-right text-gray-300 flex items-center justify-end gap-1">
              <Clock size={12} />
              {formatTime(op.open_time_utc)}
            </div>
          </>
        )}
      </div>

      <OpTimer op={op} now={now} />

      <div className="flex items-center justify-between">
        <span
          className={clsx(
            "inline-block rounded-full px-2.5 py-0.5 text-xs font-medium",
            statusColor,
          )}
        >
          {statusLabel}
        </span>
        <span className="text-[11px] text-gray-600">
          {formatTime(op.started_at)}
        </span>
      </div>
    </div>
  );
}

export default function LiveOps() {
  const { data: ops } = usePendingOps();
  const now = useNow();

  if (!ops || ops.length === 0) return <></>;

  return (
    <section className="space-y-4">
      <h2 className="text-sm font-medium text-gray-400 flex items-center gap-2">
        <span className="relative flex h-2 w-2">
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-75" />
          <span className="relative inline-flex h-2 w-2 rounded-full bg-emerald-500" />
        </span>
        Operaciones en curso
      </h2>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {ops.map((op) => (
          <OpCard key={op.id} op={op} now={now} />
        ))}
      </div>
    </section>
  );
}
