import { Button } from "@/components/common/Button";
import { TextField } from "@/components/common/Field";
import { Panel } from "@/components/common/Panel";
import type { EvidenceMarks } from "@/features/exercises/EvidenceCheckbox";
import { useExerciseAlerts } from "@/features/exercises/queries";
import type { EvidenceLink, ExerciseDetail } from "@/types/api";
import { formatDateTime } from "@/utils/format";

interface Record {
  title: string;
  time: string | null;
  source: string;
}

interface Props {
  evidence: EvidenceLink[];
  records: ExerciseDetail["synthetic_records"];
  exerciseId: string;
  usesWazuh: boolean;
  marks: EvidenceMarks;
  onComment: (link: EvidenceLink, comment: string) => void;
}

export function MarkedEvidence(props: Props) {
  return props.usesWazuh ? <WithAlerts {...props} /> : <List {...props} alerts={undefined} />;
}

function WithAlerts(props: Props) {
  return <List {...props} alerts={useExerciseAlerts(props.exerciseId).data?.alerts.items} />;
}

type ListProps = Props & {
  alerts: NonNullable<ReturnType<typeof useExerciseAlerts>["data"]>["alerts"]["items"] | undefined;
};

function List({ evidence, records, alerts, marks, onComment }: ListProps) {
  function find({ source, id }: EvidenceLink): Record {
    if (source === "synthetic") {
      const record = records.find((item) => item.id === id);
      return {
        title: record?.title ?? "Unknown record",
        time: record?.timestamp ?? null,
        source: "Synthetic",
      };
    }
    const alert = alerts?.find((item) => String(item.id) === id)?.alert;
    return {
      title: alert?.rule.description ?? "Wazuh alert",
      time: alert?.timestamp ?? null,
      source: "Wazuh",
    };
  }

  const items = evidence
    .map((link) => ({ link, record: find(link) }))
    .sort((a, b) => (a.record.time ?? "").localeCompare(b.record.time ?? ""));

  return (
    <Panel title={`Your evidence (${evidence.length})`}>
      {items.length === 0 ? (
        <p className="p-4 text-muted">
          Tick the records that prove what happened. Leave out ordinary activity.
        </p>
      ) : (
        <ol className="divide-y divide-line">
          {items.map(({ link, record }) => (
            <li key={`${link.source}/${link.id}`} className="space-y-2 px-4 py-3">
              <div className="flex flex-wrap items-baseline justify-between gap-x-4">
                <p>
                  {record.title} <span className="text-muted">({record.source})</span>
                </p>
                {record.time && (
                  <p className="font-mono text-[13px] text-muted">{formatDateTime(record.time)}</p>
                )}
              </div>
              {marks.isLocked ? (
                link.comment && <p className="text-muted">{link.comment}</p>
              ) : (
                <div className="flex items-end gap-2">
                  <div className="grow">
                    <TextField
                      id={`comment-${link.source}-${link.id}`}
                      label="Why it matters"
                      value={link.comment}
                      maxLength={1_000}
                      onChange={(event) => onComment(link, event.target.value)}
                    />
                  </div>
                  <Button
                    onClick={() => marks.toggle(link.source, link.id)}
                    aria-label={`Remove from evidence: ${record.title}`}
                  >
                    Remove
                  </Button>
                </div>
              )}
            </li>
          ))}
        </ol>
      )}
    </Panel>
  );
}
