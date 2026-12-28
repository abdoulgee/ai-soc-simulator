import { useQuery } from "@tanstack/react-query";
import { api } from "@/services/api-client";

export function useReports() {
  return useQuery({ queryKey: ["reports"], queryFn: ({ signal }) => api.reports(signal) });
}

export function useReport(id: string) {
  return useQuery({ queryKey: ["reports", id], queryFn: ({ signal }) => api.report(id, signal) });
}
