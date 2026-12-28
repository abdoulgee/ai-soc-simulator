import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { api } from "@/services/api-client";

export function useAlerts(query: URLSearchParams, enabled: boolean) {
  return useQuery({
    queryKey: ["alerts", "list", query.toString()],
    queryFn: ({ signal }) => api.alerts(query, signal),
    placeholderData: keepPreviousData,
    enabled,
    // The time range is fixed until the user refreshes, so the result does not go stale.
    staleTime: Infinity,
  });
}

export function useAlert(index: string, documentId: string) {
  return useQuery({
    queryKey: ["alerts", "detail", index, documentId],
    queryFn: ({ signal }) => api.alert(index, documentId, signal),
    staleTime: Infinity,
  });
}
