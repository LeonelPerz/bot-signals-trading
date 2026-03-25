import { useQuery } from "@tanstack/react-query";
import {
  fetchSummaryStats,
  fetchDailyStats,
  fetchAssetStats,
  fetchGroupStats,
  type StatsFilters,
} from "../lib/api";
import { useDateRange } from "./useDateRange";

export function useSummaryStats(asset?: string) {
  const { dateFrom, dateTo } = useDateRange();
  const filters: StatsFilters = { date_from: dateFrom, date_to: dateTo, asset };

  return useQuery({
    queryKey: ["stats", "summary", filters],
    queryFn: () => fetchSummaryStats(filters),
  });
}

export function useDailyStats() {
  const { dateFrom, dateTo } = useDateRange();
  const filters = { date_from: dateFrom, date_to: dateTo };

  return useQuery({
    queryKey: ["stats", "daily", filters],
    queryFn: () => fetchDailyStats(filters),
  });
}

export function useAssetStats() {
  const { dateFrom, dateTo } = useDateRange();
  const filters = { date_from: dateFrom, date_to: dateTo };

  return useQuery({
    queryKey: ["stats", "assets", filters],
    queryFn: () => fetchAssetStats(filters),
  });
}

export function useGroupStats() {
  const { dateFrom, dateTo } = useDateRange();
  const filters = { date_from: dateFrom, date_to: dateTo };

  return useQuery({
    queryKey: ["stats", "groups", filters],
    queryFn: () => fetchGroupStats(filters),
  });
}
