import { Link } from "react-router";
import { ErrorState } from "@/components/common/ErrorState";
import { PageHeader } from "@/components/common/PageHeader";
import { Panel } from "@/components/common/Panel";
import { StatusIndicator } from "@/components/common/StatusIndicator";
import { RecentExercises } from "@/features/exercises/RecentExercises";
import { type StatusView, useSystemStatus } from "@/features/system/queries";
import type { ConnectionCheck, SystemInfo } from "@/types/api";
import { formatDateTime } from "@/utils/format";

function describe(check: ConnectionCheck | undefined): string {
  if (!check) return "Reported by the backend.";
  if (check.state === "not_configured") return "Connect it under Integrations.";
  if (check.state === "not_checked" || !check.checked_at) return "Saved, but not checked yet.";
  return `${check.message ?? ""} Checked ${formatDateTime(check.checked_at)}.`;
}

function describeAi(check: SystemInfo["integrations"]["ai_provider"] | undefined): string {
  if (check?.state === "disabled") return "Optional. Turn it on under AI Providers.";
  if (check?.state === "not_configured") return "Optional. Everything else works without it.";
  return describe(check as ConnectionCheck | undefined);
}

interface Row {
  name: string;
  status: StatusView;
  detail: string;
}

export function OverviewPage() {
  const status = useSystemStatus();
  const { health } = status;
  const current = health.isError ? undefined : health.data;

  const integrations =
    health.isError || status.info.isError ? undefined : status.info.data?.integrations;
  const needsWazuh =
    integrations?.wazuh_manager.state === "not_configured" ||
    integrations?.wazuh_indexer.state === "not_configured";

  const rows: Row[] = [
    {
      name: "Backend",
      status: status.backend,
      detail: "Local service that stores your data on this computer.",
    },
    {
      name: "Database",
      status: status.database,
      detail: current?.database.message ?? "Reported by the backend.",
    },
    {
      name: "Wazuh Manager",
      status: status.wazuhManager,
      detail: describe(integrations?.wazuh_manager),
    },
    {
      name: "Wazuh Indexer",
      status: status.wazuhIndexer,
      detail: describe(integrations?.wazuh_indexer),
    },
    {
      name: "AI provider",
      status: status.aiProvider,
      detail: describeAi(integrations?.ai_provider),
    },
  ];

  return (
    <>
      <PageHeader title="Overview" description="Status of your training environment">
        {current && (
          <p className="text-muted">
            Last checked{" "}
            <time dateTime={current.checked_at} className="font-mono text-[13px]">
              {formatDateTime(current.checked_at)}
            </time>
          </p>
        )}
      </PageHeader>
      <div className="max-w-5xl space-y-6 p-6">
        {health.isError && (
          <ErrorState
            title="Backend unreachable"
            error={health.error}
            onRetry={() => void health.refetch()}
            isRetrying={health.isFetching}
          />
        )}
        {needsWazuh && (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded border border-line bg-card px-4 py-3">
            <div>
              <p className="font-medium">Wazuh is optional</p>
              <p className="text-muted">
                Exercises work without it. Only the SOC Dashboard needs it. You install and manage a
                Wazuh 4.x server yourself.
              </p>
            </div>
            <Link
              to="/integrations"
              className="rounded border border-line bg-elevated px-3 py-1.5 font-medium hover:border-muted"
            >
              Open Integrations
            </Link>
          </div>
        )}
        <Panel title="System status">
          <table className="w-full text-left">
            <thead className="text-muted">
              <tr className="border-b border-line">
                <th scope="col" className="px-4 py-2 font-normal">
                  Component
                </th>
                <th scope="col" className="px-4 py-2 font-normal">
                  Status
                </th>
                <th scope="col" className="px-4 py-2 font-normal max-sm:hidden">
                  Details
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {rows.map((row) => (
                <tr key={row.name}>
                  <th scope="row" className="px-4 py-2.5 font-medium">
                    {row.name}
                  </th>
                  <td className="px-4 py-2.5">
                    <StatusIndicator {...row.status} />
                  </td>
                  <td className="px-4 py-2.5 text-muted max-sm:hidden">{row.detail}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>
        <RecentExercises />
      </div>
    </>
  );
}
