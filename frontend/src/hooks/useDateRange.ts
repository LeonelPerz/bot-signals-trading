import { createContext, useContext, useState, useCallback, type ReactNode } from "react";
import { createElement } from "react";
import type { DatePreset } from "../types";

interface DateRangeContextValue {
  dateFrom: string | undefined;
  dateTo: string | undefined;
  preset: DatePreset;
  setPreset: (p: DatePreset) => void;
  setCustomRange: (from: string | undefined, to: string | undefined) => void;
}

const DateRangeContext = createContext<DateRangeContextValue | null>(null);

function computeRange(preset: DatePreset): { dateFrom?: string; dateTo?: string } {
  if (preset === "all") return {};
  const today = new Date().toISOString().slice(0, 10);
  if (preset === "today") return { dateFrom: today, dateTo: today };
  const d = new Date();
  d.setDate(d.getDate() - (preset === "week" ? 7 : 30));
  return { dateFrom: d.toISOString().slice(0, 10), dateTo: today };
}

export function DateRangeProvider({ children }: { children: ReactNode }) {
  const [preset, setPresetState] = useState<DatePreset>("all");
  const [dateFrom, setDateFrom] = useState<string | undefined>();
  const [dateTo, setDateTo] = useState<string | undefined>();

  const setPreset = useCallback((p: DatePreset) => {
    setPresetState(p);
    const r = computeRange(p);
    setDateFrom(r.dateFrom);
    setDateTo(r.dateTo);
  }, []);

  const setCustomRange = useCallback((from: string | undefined, to: string | undefined) => {
    setDateFrom(from);
    setDateTo(to);
  }, []);

  return createElement(
    DateRangeContext.Provider,
    { value: { dateFrom, dateTo, preset, setPreset, setCustomRange } },
    children,
  );
}

export function useDateRange() {
  const ctx = useContext(DateRangeContext);
  if (!ctx) throw new Error("useDateRange must be used within DateRangeProvider");
  return ctx;
}
