import { useQuery } from "@tanstack/react-query";
import type { StatusTone } from "@/components/common/StatusIndicator";
import { api } from "@/services/api-client";
import type { SystemInfo } from "@/types/api";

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

type CheckState = SystemInfo["integrations"]["ai_provider"]["state"];

/** Describes the most recent check. It is a past result, so it never claims "Connected". */
export const CHECK_VIEWS: Record<CheckState, StatusView> = {
  not_configured: { tone: "neutral", label: "Not configured" },
  disabled: { tone: "neutral", label: "Turned off" },
  not_checked: { tone: "neutral", label: "Not checked" },
  check_passed: { tone: "success", label: "Check passed" },
  check_failed: { tone: "critical", label: "Check failed" },
};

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

  const integrations = info.data?.integrations;
  const integration = (state?: CheckState): StatusView => {
    if (health.isError || info.isError) return UNKNOWN;
    return state ? CHECK_VIEWS[state] : CHECKING;
  };

  return {
    health,
    info,
    backend,
    database,
    wazuhManager: integration(integrations?.wazuh_manager.state),
    wazuhIndexer: integration(integrations?.wazuh_indexer.state),
    aiProvider: integration(integrations?.ai_provider.state),
  };
}
