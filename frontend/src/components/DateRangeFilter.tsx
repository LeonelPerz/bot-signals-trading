import { useDateRange } from "../hooks/useDateRange";
import type { DatePreset } from "../types";
import clsx from "clsx";

const presets: { value: DatePreset; label: string }[] = [
  { value: "today", label: "Hoy" },
  { value: "week", label: "Semana" },
  { value: "month", label: "Mes" },
  { value: "all", label: "Todo" },
];

export default function DateRangeFilter() {
  const { preset, setPreset } = useDateRange();

  return (
    <div className="flex gap-1">
      {presets.map((p) => (
        <button
          key={p.value}
          onClick={() => setPreset(p.value)}
          className={clsx(
            "rounded-full px-3 py-1 text-xs font-medium transition-colors",
            preset === p.value
              ? "bg-indigo-600 text-white"
              : "bg-gray-800 text-gray-400 hover:bg-gray-700 hover:text-white",
          )}
        >
          {p.label}
        </button>
      ))}
    </div>
  );
}
