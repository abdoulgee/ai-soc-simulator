import { Panel } from "@/components/common/Panel";
import { SeverityBadge } from "@/features/alerts/SeverityBadge";
import { EvidenceCheckbox, type EvidenceMarks } from "@/features/exercises/EvidenceCheckbox";
import type { SyntheticRecord } from "@/types/api";
import { formatDateTime } from "@/utils/format";

interface Props {
  records: SyntheticRecord[];
  marks?: EvidenceMarks;
}

/** Kept apart from Wazuh alerts on purpose. Every row says that it is synthetic. */
export function SyntheticRecords({ records, marks }: Props) {
  return (
    <Panel title="Synthetic telemetry">
      <p className="border-b border-line px-4 py-3 text-muted">
        Invented for this exercise. None of these events happened on a real computer, and none of
        them come from Wazuh.
      </p>
      <div className="overflow-x-auto">
        <table className="w-full text-left">
          <caption className="sr-only">Synthetic records</caption>
          <thead className="border-b border-line text-muted">
            <tr>
              {marks && (
                <th scope="col" className="px-4 py-2 font-normal">
                  Evidence
                </th>
              )}
              {["Severity", "Time", "Event", "Host", "Source"].map((label) => (
                <th key={label} scope="col" className="px-4 py-2 font-normal">
                  {label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {records.map((record) => (
              <tr key={record.id} className="align-top">
                {marks && (
                  <td className="px-4 py-2">
                    <EvidenceCheckbox
                      marks={marks}
                      source="synthetic"
                      id={record.id}
                      label={`${record.title}, ${formatDateTime(record.timestamp)}`}
                    />
                  </td>
                )}
                <td className="px-4 py-2">
                  <SeverityBadge severity={record.severity} />
                </td>
                <td className="px-4 py-2 font-mono text-[13px] whitespace-nowrap">
                  {formatDateTime(record.timestamp)}
                </td>
                <td className="w-full min-w-72 px-4 py-2">
                  {record.title}
                  <code className="mt-1 block font-mono text-xs wrap-anywhere text-muted">
                    {record.log}
                  </code>
                </td>
                <td className="px-4 py-2 whitespace-nowrap">{record.host}</td>
                <td className="px-4 py-2 text-muted">Synthetic</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}
