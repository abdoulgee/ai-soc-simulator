import { useState } from "react";
import { Link } from "react-router";
import { Button } from "@/components/common/Button";
import { ErrorState } from "@/components/common/ErrorState";
import { PageHeader } from "@/components/common/PageHeader";
import { StatusIndicator } from "@/components/common/StatusIndicator";
import { AlertDetailPanel } from "@/features/alerts/AlertDetailPanel";
import { AlertFilterBar } from "@/features/alerts/AlertFilterBar";
import { AlertTable } from "@/features/alerts/AlertTable";
import { useAlerts } from "@/features/alerts/queries";
import { SEVERITY_STYLES } from "@/features/alerts/SeverityBadge";
import {
  type AlertFilters,
  PAGE_SIZE,
  SEVERITIES,
  toQuery,
  useAlertFilters,
} from "@/features/alerts/useAlertFilters";
import { useSystemStatus } from "@/features/system/queries";
import type { Alert, AlertPage } from "@/types/api";
import { formatDateTime } from "@/utils/format";

// The backend cannot page further than this.
const MAX_REACHABLE = 10_000;

interface SeverityFilterProps {
  counts: AlertPage["severity_counts"];
  selected: AlertFilters["severity"];
  onSelect: (severity: AlertFilters["severity"]) => void;
}

/** Shows how alerts are distributed and filters by severity. */
function SeverityFilter({ counts, selected, onSelect }: SeverityFilterProps) {
  return (
    <div role="group" aria-label="Filter by severity" className="flex flex-wrap gap-2">
      {SEVERITIES.map((severity) => (
        <button
          key={severity}
          type="button"
          aria-pressed={selected === severity}
          onClick={() => onSelect(selected === severity ? "" : severity)}
          className="flex items-center gap-2 rounded border border-line bg-card px-3 py-1.5 hover:border-muted aria-pressed:border-accent aria-pressed:bg-elevated"
        >
          <span aria-hidden className={`h-3.5 w-1 rounded-sm ${SEVERITY_STYLES[severity].bar}`} />
          {SEVERITY_STYLES[severity].label}
          <span className="font-mono">{counts[severity].toLocaleString()}</span>
        </button>
      ))}
    </div>
  );
}

interface PaginationProps {
  data: AlertPage;
  page: number;
  onPage: (page: number) => void;
}

function Pagination({ data, page, onPage }: PaginationProps) {
  const total = `${data.total.toLocaleString()}${data.total_is_exact ? "" : "+"}`;
  const last = Math.min(data.offset + data.items.length, data.total);
  const hasNext = page * PAGE_SIZE < Math.min(data.total, MAX_REACHABLE);
  return (
    <nav aria-label="Alert pages" className="flex flex-wrap items-center justify-between gap-3">
      <p className="text-muted">
        {data.offset + 1}–{last} of {total}
        {!data.total_is_exact && ". Narrow the search to reach older alerts."}
      </p>
      <div className="flex gap-2">
        <Button onClick={() => onPage(page - 1)} disabled={page === 1}>
          Previous
        </Button>
        <Button onClick={() => onPage(page + 1)} disabled={!hasNext}>
          Next
        </Button>
      </div>
    </nav>
  );
}

export function AlertsPage() {
  const { info, wazuhIndexer } = useSystemStatus();
  const { filters, update } = useAlertFilters();
  // One fixed end time per refresh keeps pages stable while new alerts arrive.
  const [asOf, setAsOf] = useState(() => Date.now());
  const [selected, setSelected] = useState<Alert>();

  const indexer = info.data?.integrations.wazuh_indexer.state;
  const isConfigured = indexer !== undefined && indexer !== "not_configured";
  const alerts = useAlerts(toQuery(filters, asOf), isConfigured);
  const { data } = alerts;

  function change(changes: Partial<AlertFilters>) {
    setSelected(undefined);
    update(changes);
  }

  function refresh() {
    setSelected(undefined);
    setAsOf(Date.now());
    if (filters.page !== 1) update({ page: 1 });
  }

  return (
    <>
      <PageHeader title="SOC Dashboard" description="Alerts from your Wazuh Indexer">
        <div className="flex flex-wrap items-center gap-4">
          <span className="inline-flex items-center gap-2">
            <span className="text-muted">Wazuh Indexer</span>
            <StatusIndicator {...wazuhIndexer} />
          </span>
          {isConfigured && (
            <>
              <span className="text-muted">As of {formatDateTime(new Date(asOf).toISOString())}</span>
              <Button onClick={refresh} disabled={alerts.isFetching}>
                {alerts.isFetching ? "Loading…" : "Refresh"}
              </Button>
            </>
          )}
        </div>
      </PageHeader>

      <div className="p-6">
        {info.isError ? (
          <ErrorState
            title="Connection status could not be loaded"
            error={info.error}
            onRetry={() => void info.refetch()}
            isRetrying={info.isFetching}
          />
        ) : info.isPending ? (
          <p role="status" className="text-muted">
            Loading…
          </p>
        ) : !isConfigured ? (
          <div className="max-w-xl">
            <p className="font-medium">No Wazuh Indexer is connected.</p>
            <p className="mt-1 text-muted">
              Alerts are read from your own Wazuh installation.{" "}
              <Link to="/integrations" className="text-ink underline underline-offset-2">
                Connect the Wazuh Indexer
              </Link>{" "}
              to see them here.
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            <AlertFilterBar
              // Rebuild the inputs when filters change from outside the form.
              key={`${filters.text}|${filters.agent}|${filters.rule}`}
              filters={filters}
              onChange={change}
            />
            {alerts.isError ? (
              <ErrorState
                title="Alerts could not be loaded"
                error={alerts.error}
                onRetry={() => void alerts.refetch()}
                isRetrying={alerts.isFetching}
              />
            ) : !data ? (
              <p role="status" className="text-muted">
                Loading alerts…
              </p>
            ) : (
              <>
                <SeverityFilter
                  counts={data.severity_counts}
                  selected={filters.severity}
                  onSelect={(severity) => change({ severity })}
                />
                {data.items.length === 0 ? (
                  <div className="rounded border border-line bg-card p-6">
                    <p className="font-medium">No alerts match this search.</p>
                    <p className="mt-1 text-muted">
                      Try a longer time range or fewer filters. If you expect alerts, check that
                      your Wazuh agent is active.
                    </p>
                  </div>
                ) : (
                  <div
                    className={
                      selected
                        ? "grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_28rem]"
                        : undefined
                    }
                  >
                    <div
                      aria-busy={alerts.isPlaceholderData}
                      className={`min-w-0 space-y-3 ${alerts.isPlaceholderData ? "opacity-60" : ""}`}
                    >
                      <AlertTable
                        alerts={data.items}
                        filters={filters}
                        onSort={change}
                        selectedId={selected?.document_id}
                        onSelect={setSelected}
                      />
                      <Pagination
                        data={data}
                        page={filters.page}
                        onPage={(page) => change({ page })}
                      />
                    </div>
                    {selected && (
                      // Above the table on small screens, beside it on large ones.
                      <div className="max-xl:order-first">
                        <AlertDetailPanel
                          key={selected.document_id}
                          alert={selected}
                          onClose={() => setSelected(undefined)}
                          onFilter={change}
                        />
                      </div>
                    )}
                  </div>
                )}
              </>
            )}
          </div>
        )}
      </div>
    </>
  );
}
