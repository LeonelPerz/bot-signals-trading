import { useNavigate } from "react-router-dom";
import clsx from "clsx";
import type { Signal } from "../types";
import StatusBadge from "./StatusBadge";

interface SignalsTableProps {
  signals: Signal[];
  total: number;
  page: number;
  perPage: number;
  onPageChange: (page: number) => void;
  loading: boolean;
}

function resultBadge(signal: Signal) {
  if (signal.status !== "executed") return null;
  if (!signal.result) {
    if (signal.trades_count > 0) {
      return (
        <span className="rounded-full px-2 py-0.5 text-xs font-medium bg-gray-500/20 text-gray-400">
          PENDING
        </span>
      );
    }
    return null;
  }
  const won = signal.result === "WIN";
  return (
    <span
      className={clsx(
        "rounded-full px-2 py-0.5 text-xs font-medium",
        won ? "bg-emerald-500/20 text-emerald-400" : "bg-red-500/20 text-red-400",
      )}
    >
      {signal.result}
    </span>
  );
}

function profitDisplay(signal: Signal) {
  if (signal.total_profit == null) return null;
  return (
    <span className={clsx("font-medium", signal.total_profit >= 0 ? "text-emerald-400" : "text-red-400")}>
      ${signal.total_profit.toFixed(2)}
    </span>
  );
}

export default function SignalsTable({
  signals,
  total,
  page,
  perPage,
  onPageChange,
  loading,
}: SignalsTableProps) {
  const navigate = useNavigate();
  const totalPages = Math.max(1, Math.ceil(total / perPage));

  return (
    <div className="relative overflow-x-auto rounded-xl border border-gray-800">
      {loading && (
        <div className="absolute inset-0 z-10 flex items-center justify-center bg-gray-950/60 text-sm text-gray-400">
          Cargando...
        </div>
      )}

      <table className="w-full text-left text-sm">
        <thead className="border-b border-gray-800 bg-gray-900/60 text-xs uppercase text-gray-500">
          <tr>
            <th className="px-4 py-3">Fecha</th>
            <th className="px-4 py-3">Grupo</th>
            <th className="px-4 py-3">Asset</th>
            <th className="px-4 py-3">Dir.</th>
            <th className="px-4 py-3">Confianza</th>
            <th className="px-4 py-3">Estado</th>
            <th className="px-4 py-3">Resultado</th>
            <th className="px-4 py-3">Profit</th>
            <th className="px-4 py-3">Balance</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-800/50">
          {signals.map((s) => (
            <tr
              key={s.id}
              onClick={() => navigate(`/signals/${s.id}`)}
              className="cursor-pointer transition-colors hover:bg-gray-800/40"
            >
              <td className="whitespace-nowrap px-4 py-3 text-gray-300">
                {new Date(s.created_at).toLocaleString("es", {
                  day: "2-digit",
                  month: "2-digit",
                  year: "2-digit",
                  hour: "2-digit",
                  minute: "2-digit",
                })}
              </td>
              <td className="px-4 py-3 text-gray-400 text-xs max-w-[120px] truncate" title={s.chat_name ?? String(s.source_chat_id)}>
                {s.chat_name ?? "—"}
              </td>
              <td className="px-4 py-3 font-medium text-white">{s.asset}</td>
              <td className="px-4 py-3">
                <span className={s.direction === "call" ? "text-emerald-400" : "text-red-400"}>
                  {s.direction.toUpperCase()}
                </span>
              </td>
              <td className="px-4 py-3 text-gray-300">{(s.confidence * 100).toFixed(0)}%</td>
              <td className="px-4 py-3">
                <StatusBadge status={s.status} />
              </td>
              <td className="px-4 py-3">{resultBadge(s)}</td>
              <td className="px-4 py-3">{profitDisplay(s)}</td>
              <td className="px-4 py-3 text-gray-300">
                {s.balance_after != null ? `$${s.balance_after.toFixed(2)}` : "—"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      <div className="flex items-center justify-between border-t border-gray-800 px-4 py-3">
        <button
          onClick={() => onPageChange(page - 1)}
          disabled={page <= 1}
          className="rounded-lg bg-gray-800 px-3 py-1.5 text-xs font-medium text-gray-300 transition-colors hover:bg-gray-700 disabled:opacity-40 disabled:hover:bg-gray-800"
        >
          Previous
        </button>
        <span className="text-xs text-gray-500">
          Page {page} of {totalPages}
        </span>
        <button
          onClick={() => onPageChange(page + 1)}
          disabled={page >= totalPages}
          className="rounded-lg bg-gray-800 px-3 py-1.5 text-xs font-medium text-gray-300 transition-colors hover:bg-gray-700 disabled:opacity-40 disabled:hover:bg-gray-800"
        >
          Next
        </button>
      </div>
    </div>
  );
}
