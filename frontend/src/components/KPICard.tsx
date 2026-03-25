import { TrendingUp, TrendingDown } from "lucide-react";
import clsx from "clsx";
import type { ReactNode } from "react";

interface KPICardProps {
  label: string;
  value: string | number;
  icon?: ReactNode;
  trend?: "up" | "down" | "neutral";
}

export default function KPICard({ label, value, icon, trend }: KPICardProps) {
  return (
    <div className="rounded-xl border border-gray-800 bg-gray-900 p-5">
      <div className="flex items-start justify-between">
        {icon && <div className="text-gray-600">{icon}</div>}
        {trend && trend !== "neutral" && (
          <div
            className={clsx(
              "flex items-center gap-1 text-xs font-medium",
              trend === "up" ? "text-emerald-400" : "text-red-400",
            )}
          >
            {trend === "up" ? <TrendingUp size={14} /> : <TrendingDown size={14} />}
          </div>
        )}
      </div>
      <p className="mt-3 text-sm text-gray-400">{label}</p>
      <p className="mt-1 text-2xl font-bold text-white">{value}</p>
    </div>
  );
}
