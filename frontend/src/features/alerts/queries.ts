import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { api } from "@/services/api-client";
import type { AlertDetail } from "@/types/api";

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

/** `stored` is a copy that an exercise kept. It is shown without asking Wazuh again. */
export function useAlert(index: string, documentId: string, stored?: AlertDetail) {
  return useQuery({
    queryKey: ["alerts", "detail", index, documentId],
    queryFn: ({ signal }) => api.alert(index, documentId, signal),
    initialData: stored,
    staleTime: Infinity,
  });
}
