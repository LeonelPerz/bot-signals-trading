import clsx from "clsx";
import type { Trade } from "../types";

interface TradesTableProps {
  trades: Trade[];
}

function levelLabel(level: number) {
  return level === 0 ? "Original" : `MG ${level}`;
}

function winLabel(win: boolean | null) {
  if (win === null) return <span className="text-gray-500">—</span>;
  return (
    <span className={clsx("font-medium", win ? "text-emerald-400" : "text-red-400")}>
      {win ? "WIN" : "LOSS"}
    </span>
  );
}

export default function TradesTable({ trades }: TradesTableProps) {
  return (
    <div className="overflow-x-auto rounded-xl border border-gray-800">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-gray-800 bg-gray-900/60 text-xs uppercase text-gray-500">
          <tr>
            <th className="px-4 py-3">Nivel</th>
            <th className="px-4 py-3">Monto</th>
            <th className="px-4 py-3">Resultado</th>
            <th className="px-4 py-3">Profit</th>
            <th className="px-4 py-3">Order ID</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-800/50">
          {trades.map((t) => (
            <tr key={t.id} className="transition-colors hover:bg-gray-800/40">
              <td className="px-4 py-3 text-gray-300">{levelLabel(t.level)}</td>
              <td className="px-4 py-3 text-white">${t.amount.toFixed(2)}</td>
              <td className="px-4 py-3">{winLabel(t.win)}</td>
              <td className="px-4 py-3">
                {t.profit !== null ? (
                  <span className={clsx("font-medium", t.profit >= 0 ? "text-emerald-400" : "text-red-400")}>
                    ${t.profit.toFixed(2)}
                  </span>
                ) : (
                  <span className="text-gray-500">—</span>
                )}
              </td>
              <td className="px-4 py-3 font-mono text-xs text-gray-500">
                {t.order_id ?? "—"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
