import { useBalance } from "../hooks/useLive";
import clsx from "clsx";

function timeAgo(iso: string): string {
  const diff = Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 1000));
  if (diff < 60) return `hace ${diff}s`;
  if (diff < 3600) return `hace ${Math.floor(diff / 60)}m`;
  return `hace ${Math.floor(diff / 3600)}h`;
}

export default function BalanceDisplay() {
  const { data } = useBalance();

  if (!data) return null;

  return (
    <div className="inline-flex items-center gap-2 rounded-lg border border-gray-800 bg-gray-900 px-3 py-1.5">
      <span className="text-sm font-semibold text-white">
        ${data.balance.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
      </span>
      <span
        className={clsx(
          "rounded px-1.5 py-0.5 text-[10px] font-bold uppercase leading-none",
          data.demo
            ? "bg-yellow-500/20 text-yellow-400"
            : "bg-emerald-500/20 text-emerald-400",
        )}
      >
        {data.demo ? "DEMO" : "REAL"}
      </span>
      <span className="text-[11px] text-gray-500">{timeAgo(data.captured_at)}</span>
    </div>
  );
}
