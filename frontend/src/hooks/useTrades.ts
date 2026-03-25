import { useQuery } from "@tanstack/react-query";
import { fetchTrades, type TradeFilters } from "../lib/api";
import { useDateRange } from "./useDateRange";

export function useTrades(filters: Partial<TradeFilters> = {}) {
  const { dateFrom, dateTo } = useDateRange();
  const merged: TradeFilters = { date_from: dateFrom, date_to: dateTo, ...filters };

  return useQuery({
    queryKey: ["trades", merged],
    queryFn: () => fetchTrades(merged),
  });
}
