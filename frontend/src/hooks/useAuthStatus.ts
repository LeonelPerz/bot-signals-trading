import { useQuery } from "@tanstack/react-query";
import { fetchAuthStatus } from "../lib/api";

export function useAuthStatus() {
  return useQuery({
    queryKey: ["auth", "status"],
    queryFn: fetchAuthStatus,
    refetchInterval: 3000,
  });
}
