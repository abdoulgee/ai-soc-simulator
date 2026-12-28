import { X } from "lucide-react";
import { useEffect, useRef } from "react";
import { Button } from "@/components/common/Button";
import { type Definition, DefinitionList } from "@/components/common/DefinitionList";
import { ErrorState } from "@/components/common/ErrorState";
import { JsonViewer } from "@/components/common/JsonViewer";
import { useAlert } from "@/features/alerts/queries";
import { SeverityBadge } from "@/features/alerts/SeverityBadge";
import { SOURCES } from "@/features/scenarios/labels";
import type { AlertFilters } from "@/features/alerts/useAlertFilters";
import type { Alert, AlertDetail } from "@/types/api";
import { formatDateTime } from "@/utils/format";

function present(items: (Omit<Definition, "value"> & { value: string | null })[]): Definition[] {
  return items.filter((item): item is Definition => !!item.value);
}

function describeAgent({ name, id }: Alert["agent"]): string | null {
  return name && id ? `${name} (${id})` : (name ?? id);
}

function Details({ alert, onFilter }: { alert: AlertDetail; onFilter: Props["onFilter"] }) {
  const { rule, agent } = alert;
  return (
    <div className="space-y-5 p-4">
      {onFilter && (
        <div className="flex flex-wrap gap-2">
          {rule.id && <Button onClick={() => onFilter({ rule: rule.id ?? "" })}>Same rule</Button>}
          {agent.id && (
            <Button onClick={() => onFilter({ agent: agent.id ?? "" })}>Same agent</Button>
          )}
        </div>
      )}
      <section>
        <h3 className="mb-2 font-medium">Event</h3>
        <div className="rounded border border-line">
          <DefinitionList
            items={present([
              { term: "Time", value: alert.timestamp && formatDateTime(alert.timestamp) },
              { term: alert.origin === "local" ? "Host" : "Agent", value: describeAgent(agent) },
              { term: "Agent IP", value: agent.ip, mono: true },
              { term: "Source IP", value: alert.source_ip, mono: true },
              { term: "Location", value: alert.location, mono: true },
              { term: "Decoder", value: alert.decoder, mono: true },
              { term: "Manager", value: alert.manager },
              { term: "Alert ID", value: alert.alert_id, mono: true },
            ])}
          />
        </div>
      </section>
      <section>
        <h3 className="mb-2 font-medium">Rule</h3>
        <div className="rounded border border-line">
          <DefinitionList
            items={present([
              { term: "Rule ID", value: rule.id, mono: true },
              { term: "Level", value: rule.level === null ? null : String(rule.level), mono: true },
              { term: "Groups", value: rule.groups.join(", ") },
              { term: "ATT&CK technique", value: rule.mitre_techniques.join(", ") },
              { term: "ATT&CK ID", value: rule.mitre_ids.join(", "), mono: true },
              { term: "ATT&CK tactic", value: rule.mitre_tactics.join(", ") },
            ])}
          />
        </div>
      </section>
      {alert.full_log && (
        <section>
          <h3 className="mb-2 font-medium">Original log</h3>
          <pre className="overflow-auto rounded border border-line bg-canvas p-3 font-mono text-xs break-words whitespace-pre-wrap">
            {alert.full_log}
          </pre>
        </section>
      )}
      <section>
        <h3 className="mb-2 font-medium">Raw event</h3>
        <JsonViewer label="Raw event JSON" value={alert.raw} />
      </section>
    </div>
  );
}

interface Props {
  alert: Alert;
  /** The full alert, when it is already known. */
  stored?: AlertDetail;
  onClose: () => void;
  /** Offered only where alerts can be filtered. */
  onFilter?: (changes: Partial<AlertFilters>) => void;
}

export function AlertDetailPanel({ alert, stored, onClose, onFilter }: Props) {
  const detail = useAlert(alert.index, alert.document_id, stored);
  const heading = useRef<HTMLHeadingElement>(null);

  useEffect(() => heading.current?.focus(), []);

  return (
    <section
      aria-labelledby="alert-title"
      onKeyDown={(event) => event.key === "Escape" && onClose()}
      className="rounded border border-line bg-card xl:sticky xl:top-6 xl:max-h-[calc(100dvh-3rem)] xl:overflow-y-auto"
    >
      <header className="flex items-start justify-between gap-3 border-b border-line p-4">
        <div className="space-y-1.5">
          <h2
            id="alert-title"
            ref={heading}
            tabIndex={-1}
            className="text-base font-semibold outline-none"
          >
            {alert.rule.description ?? "No description"}
          </h2>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
            <SeverityBadge severity={alert.severity} level={alert.rule.level} />
            <span className="text-muted">{SOURCES[alert.origin]} telemetry</span>
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close alert details"
          className="rounded p-1 text-muted hover:bg-elevated hover:text-ink"
        >
          <X aria-hidden className="size-4" />
        </button>
      </header>
      {detail.isError ? (
        <div className="p-4">
          <ErrorState
            title="Alert could not be loaded"
            error={detail.error}
            onRetry={() => void detail.refetch()}
            isRetrying={detail.isFetching}
          />
        </div>
      ) : detail.isPending ? (
        <p role="status" className="p-4 text-muted">
          Loading alert…
        </p>
      ) : (
        <Details alert={detail.data} onFilter={onFilter} />
      )}
    </section>
  );
}
