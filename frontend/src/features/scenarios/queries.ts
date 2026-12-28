import { useQuery } from "@tanstack/react-query";
import { api } from "@/services/api-client";

// Scenarios are loaded when the backend starts, so they do not change while it runs.

export function useScenarios() {
  return useQuery({
    queryKey: ["scenarios"],
    queryFn: ({ signal }) => api.scenarios(signal),
  });
}

export function useScenario(id: string) {
  return useQuery({
    queryKey: ["scenarios", id],
    queryFn: ({ signal }) => api.scenario(id, signal),
  });
}
