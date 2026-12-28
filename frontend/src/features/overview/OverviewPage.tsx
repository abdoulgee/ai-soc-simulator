import { ErrorState } from "@/components/common/ErrorState";
import { PageHeader } from "@/components/common/PageHeader";
import { Panel } from "@/components/common/Panel";
import { StatusIndicator } from "@/components/common/StatusIndicator";
import { type StatusView, useSystemStatus } from "@/features/system/queries";
import { formatDateTime } from "@/utils/format";

interface Row {
  name: string;
  status: StatusView;
  detail: string;
}

export function OverviewPage() {
  const status = useSystemStatus();
  const { health } = status;
  const current = health.isError ? undefined : health.data;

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
      detail: "Connection setup is planned for phase 2.",
    },
    {
      name: "Wazuh Indexer",
      status: status.wazuhIndexer,
      detail: "Connection setup is planned for phase 2.",
    },
    {
      name: "AI provider",
      status: status.aiProvider,
      detail: "Optional. Planned for phase 8.",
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
      </div>
    </>
  );
}
