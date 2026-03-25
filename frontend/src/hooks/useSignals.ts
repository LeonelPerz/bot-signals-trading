import { useQuery } from "@tanstack/react-query";
import { fetchSignals, fetchSignalDetail, type SignalFilters } from "../lib/api";
import { useDateRange } from "./useDateRange";

export function useSignals(filters: Partial<SignalFilters> = {}) {
  const { dateFrom, dateTo } = useDateRange();
  const merged: SignalFilters = { date_from: dateFrom, date_to: dateTo, ...filters };

  return useQuery({
    queryKey: ["signals", merged],
    queryFn: () => fetchSignals(merged),
  });
}

export function useSignalDetail(id: number) {
  return useQuery({
    queryKey: ["signal", id],
    queryFn: () => fetchSignalDetail(id),
  });
}
