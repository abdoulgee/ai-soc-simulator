import { ArrowDown, ArrowUp } from "lucide-react";
import { SeverityBadge } from "@/features/alerts/SeverityBadge";
import type { AlertFilters } from "@/features/alerts/useAlertFilters";
import type { Alert } from "@/types/api";
import { formatDateTime } from "@/utils/format";

interface Props {
  alerts: Alert[];
  filters: AlertFilters;
  onSort: (changes: Partial<AlertFilters>) => void;
  selectedId: string | undefined;
  onSelect: (alert: Alert) => void;
}

const COLUMN = "px-3 py-2 font-normal whitespace-nowrap";

export function AlertTable({ alerts, filters, onSort, selectedId, onSelect }: Props) {
  function sortHeader(label: string, sort: AlertFilters["sort"]) {
    const isActive = filters.sort === sort;
    const Icon = filters.order === "asc" ? ArrowUp : ArrowDown;
    return (
      <th
        scope="col"
        aria-sort={isActive ? (filters.order === "asc" ? "ascending" : "descending") : "none"}
        className={COLUMN}
      >
        <button
          type="button"
          onClick={() =>
            onSort({ sort, order: isActive && filters.order === "desc" ? "asc" : "desc" })
          }
          className="inline-flex items-center gap-1 hover:text-ink"
        >
          {label}
          <Icon aria-hidden className={`size-3.5 ${isActive ? "" : "invisible"}`} />
        </button>
      </th>
    );
  }

  return (
    <div className="overflow-x-auto rounded border border-line bg-card">
      <table className="w-full text-left">
        <caption className="sr-only">Wazuh alerts</caption>
        <thead className="border-b border-line text-muted">
          <tr>
            {sortHeader("Severity", "level")}
            {sortHeader("Time", "timestamp")}
            <th scope="col" className={COLUMN}>
              Rule
            </th>
            <th scope="col" className={`${COLUMN} w-full`}>
              Description
            </th>
            <th scope="col" className={COLUMN}>
              Agent
            </th>
            <th scope="col" className={COLUMN}>
              Source
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {alerts.map((alert) => {
            const isSelected = alert.document_id === selectedId;
            return (
              <tr
                key={`${alert.index}/${alert.document_id}`}
                onClick={() => onSelect(alert)}
                className={`cursor-pointer hover:bg-elevated ${isSelected ? "bg-elevated" : ""}`}
              >
                <td className="px-3 py-1.5">
                  <SeverityBadge severity={alert.severity} level={alert.rule.level} />
                </td>
                <td className="px-3 py-1.5 font-mono text-[13px] whitespace-nowrap">
                  {alert.timestamp ? formatDateTime(alert.timestamp) : "Unknown"}
                </td>
                <td className="px-3 py-1.5 font-mono text-[13px]">{alert.rule.id ?? "–"}</td>
                <td className="min-w-64 px-3 py-1.5">
                  {/* The button makes the row reachable by keyboard. Its click bubbles to the row. */}
                  <button type="button" aria-expanded={isSelected} className="text-left">
                    {alert.rule.description ?? "No description"}
                  </button>
                </td>
                <td className="px-3 py-1.5 whitespace-nowrap">
                  {alert.agent.name ?? alert.agent.id ?? "–"}
                </td>
                <td className="px-3 py-1.5 whitespace-nowrap text-muted">Wazuh</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
