import { useQuery } from "@tanstack/react-query";
import type { StatusTone } from "@/components/common/StatusIndicator";
import { api } from "@/services/api-client";

const POLL_INTERVAL_MS = 10_000;

export function useHealth() {
  return useQuery({
    queryKey: ["health"],
    queryFn: ({ signal }) => api.health(signal),
    refetchInterval: POLL_INTERVAL_MS,
  });
}

export function useSystemInfo() {
  return useQuery({
    queryKey: ["system-info"],
    queryFn: ({ signal }) => api.systemInfo(signal),
    refetchInterval: POLL_INTERVAL_MS,
  });
}

export interface StatusView {
  tone: StatusTone;
  label: string;
}

const CHECKING: StatusView = { tone: "neutral", label: "Checking" };
const UNKNOWN: StatusView = { tone: "neutral", label: "Unknown" };

/**
 * Status labels for the whole application. A failed query keeps its last data, so errors
 * are checked first: old data must never be presented as the current state.
 */
export function useSystemStatus() {
  const health = useHealth();
  const info = useSystemInfo();

  let backend: StatusView;
  let database: StatusView;
  if (health.isError) {
    backend = { tone: "critical", label: "Unreachable" };
    database = UNKNOWN;
  } else if (health.isPending) {
    backend = CHECKING;
    database = CHECKING;
  } else {
    backend =
      health.data.status === "ok"
        ? { tone: "success", label: "Connected" }
        : { tone: "warning", label: "Degraded" };
    database =
      health.data.database.status === "ok"
        ? { tone: "success", label: "Ready" }
        : { tone: "critical", label: "Error" };
  }

  let integration: StatusView;
  if (health.isError || info.isError) integration = UNKNOWN;
  else if (info.isPending) integration = CHECKING;
  else integration = { tone: "neutral", label: "Not configured" };

  return {
    health,
    info,
    backend,
    database,
    // No integration can be configured yet, so the three share one state.
    wazuhManager: integration,
    wazuhIndexer: integration,
    aiProvider: integration,
  };
}
