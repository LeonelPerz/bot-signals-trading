import { useQuery } from "@tanstack/react-query";
import { fetchPendingOps, fetchBalance } from "../lib/api";

export function usePendingOps() {
  return useQuery({
    queryKey: ["live", "pending"],
    queryFn: fetchPendingOps,
    refetchInterval: 3000,
  });
}

export function useBalance() {
  return useQuery({
    queryKey: ["live", "balance"],
    queryFn: fetchBalance,
    refetchInterval: 5000,
  });
}
