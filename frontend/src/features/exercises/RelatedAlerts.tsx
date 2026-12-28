import { useState } from "react";
import { Link } from "react-router";
import { Button } from "@/components/common/Button";
import { ErrorState } from "@/components/common/ErrorState";
import { Panel } from "@/components/common/Panel";
import { AlertDetailPanel } from "@/features/alerts/AlertDetailPanel";
import { SeverityBadge } from "@/features/alerts/SeverityBadge";
import { EvidenceCheckbox, type EvidenceMarks } from "@/features/exercises/EvidenceCheckbox";
import { CONFIDENCES, REASONS } from "@/features/exercises/labels";
import { useExerciseAlerts, useSearchAlertsAgain } from "@/features/exercises/queries";
import type { ExerciseAlerts, RelatedAlert, TelemetrySource } from "@/types/api";
import { formatDateTime } from "@/utils/format";

const keyOf = ({ alert }: RelatedAlert) => `${alert.index}/${alert.document_id}`;

const TITLES: Record<TelemetrySource, string> = {
  local: "Local alerts",
  wazuh: "Related Wazuh alerts",
};

interface TableProps {
  source: TelemetrySource;
  items: RelatedAlert[];
  selected: string | undefined;
  onSelect: (key: string) => void;
  marks?: EvidenceMarks;
}

function AlertRows({ source, items, selected, onSelect, marks }: TableProps) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left">
        <caption className="sr-only">{TITLES[source]}</caption>
        <thead className="border-b border-line text-muted">
          <tr>
            {marks && (
              <th scope="col" className="px-4 py-2 font-normal">
                Evidence
              </th>
            )}
            {["Severity", "Time", "Rule", "Description", "Match"].map((label) => (
              <th key={label} scope="col" className="px-4 py-2 font-normal">
                {label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {items.map((item) => {
            const { alert, confidence } = item;
            const isSelected = keyOf(item) === selected;
            return (
              <tr
                key={keyOf(item)}
                onClick={() => onSelect(keyOf(item))}
                className={`cursor-pointer hover:bg-elevated ${isSelected ? "bg-elevated" : ""}`}
              >
                {marks && (
                  <td className="px-4 py-2" onClick={(event) => event.stopPropagation()}>
                    <EvidenceCheckbox
                      marks={marks}
                      source={source}
                      id={String(item.id)}
                      label={`${alert.rule.description ?? "Alert"}, ${alert.timestamp ? formatDateTime(alert.timestamp) : "unknown time"}`}
                    />
                  </td>
                )}
                <td className="px-4 py-2">
                  <SeverityBadge severity={alert.severity} level={alert.rule.level} />
                </td>
                <td className="px-4 py-2 font-mono text-[13px] whitespace-nowrap">
                  {alert.timestamp ? formatDateTime(alert.timestamp) : "Unknown"}
                </td>
                <td className="px-4 py-2 font-mono text-[13px] whitespace-nowrap">
                  {alert.rule.id ?? "–"}
                </td>
                <td className="w-full min-w-56 px-4 py-2">
                  {/* The button makes the row reachable by keyboard. */}
                  <button type="button" aria-expanded={isSelected} className="text-left">
                    {alert.rule.description ?? "No description"}
                  </button>
                  {source === "local" && (alert.full_log ?? alert.location) && (
                    <span className="mt-1 block font-mono text-xs wrap-anywhere text-muted">
                      {alert.full_log ?? alert.location}
                    </span>
                  )}
                </td>
                <td className="px-4 py-2">{CONFIDENCES[confidence]}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function Empty({ alerts }: { alerts: ExerciseAlerts }) {
  if (alerts.origin === "local") {
    return (
      <p className="p-4">
        {alerts.is_open
          ? "No alerts yet. New ones appear here while the exercise runs."
          : "Nothing was detected while the exercise ran."}
      </p>
    );
  }
  return (
    <div className="space-y-1 p-4">
      <p>{alerts.is_open ? "No related alerts yet." : "No related alerts were found."}</p>
      <p className="text-muted">
        {alerts.is_open
          ? "Wazuh can need a few minutes. This page keeps searching while it is open."
          : "Check that the agent is active and collects the logs that the scenario needs."}
      </p>
    </div>
  );
}

interface Props {
  exerciseId: string;
  source: TelemetrySource;
  marks?: EvidenceMarks;
}

export function RelatedAlerts({ exerciseId, source, marks }: Props) {
  const search = useExerciseAlerts(exerciseId);
  const again = useSearchAlertsAgain(exerciseId);
  const [selected, setSelected] = useState<string>();

  if (!search.data) {
    return (
      <Panel title={TITLES[source]}>
        <div className="p-4">
          {search.isError ? (
            <ErrorState
              title="Related alerts could not be loaded"
              error={search.error}
              onRetry={() => void search.refetch()}
              isRetrying={search.isFetching}
            />
          ) : (
            <p role="status" className="text-muted">
              Loading alerts…
            </p>
          )}
        </div>
      </Panel>
    );
  }

  const { alerts } = search.data;
  const isLocal = source === "local";
  const error = again.error ?? search.data.error ?? search.error;
  const open = alerts.items.find((item) => keyOf(item) === selected);
  return (
    <div className="space-y-4">
      <Panel title={TITLES[source]}>
        {isLocal ? (
          <p className="border-b border-line px-4 py-3 text-muted">
            Real activity on this computer, detected by this application. They do not come from
            Wazuh.
          </p>
        ) : (
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-4 py-3">
            <p className="text-muted">
              From agent {alerts.agent_name ?? alerts.agent_id}.{" "}
              {alerts.checked_at
                ? `Last searched ${formatDateTime(alerts.checked_at)}.`
                : "Not searched yet."}
            </p>
            <div className="flex flex-wrap items-center gap-3">
              <Link to="/soc" className="underline underline-offset-2">
                All alerts
              </Link>
              <Button onClick={() => again.mutate()} disabled={again.isPending}>
                {again.isPending ? "Searching…" : "Search again"}
              </Button>
            </div>
          </div>
        )}
        {error && (
          <p role="alert" className="border-b border-line px-4 py-3">
            <span className="font-medium text-critical">The last search failed.</span>{" "}
            {error.message}
          </p>
        )}
        {!alerts.is_complete && (
          <p className="border-b border-line px-4 py-3">
            {isLocal
              ? "This application could not watch the whole time. Some alerts may be missing."
              : "This computer produced too many alerts to check them all. Later ones may be missing."}
          </p>
        )}
        {alerts.items.length > 0 ? (
          <AlertRows
            source={source}
            items={alerts.items}
            selected={selected}
            marks={marks}
            onSelect={(key) => setSelected(key === selected ? undefined : key)}
          />
        ) : (
          <Empty alerts={alerts} />
        )}
      </Panel>
      {open && (
        <>
          <Panel title={`Why this alert is related: ${CONFIDENCES[open.confidence]} match`}>
            <ul className="list-disc space-y-1 p-4 pl-9 marker:text-muted">
              {open.reasons.map((reason) => (
                <li key={reason}>
                  {isLocal && reason === "same_endpoint"
                    ? "It was detected on this computer."
                    : REASONS[reason]}
                </li>
              ))}
            </ul>
          </Panel>
          <AlertDetailPanel
            key={selected}
            alert={open.alert}
            stored={open.alert}
            onClose={() => setSelected(undefined)}
          />
        </>
      )}
    </div>
  );
}
