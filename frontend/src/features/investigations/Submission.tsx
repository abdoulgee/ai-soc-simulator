import { useState } from "react";
import { Button } from "@/components/common/Button";
import { ConfirmDialog } from "@/components/common/ConfirmDialog";
import { Panel } from "@/components/common/Panel";
import type { DraftSaver } from "@/features/investigations/draft-saver";
import { isAnswered } from "@/features/investigations/Findings";
import { useSubmitInvestigation } from "@/features/investigations/queries";
import type { ExerciseStatus, InvestigationWork, ScenarioTask } from "@/types/api";

function describeAnswer(task: ScenarioTask, work: InvestigationWork): string {
  const answer = work.answers[task.id];
  if (!answer || !isAnswered(answer)) return "Not answered";
  if (typeof answer === "string") return answer;
  return task.options
    .filter((option) => answer.includes(option.id))
    .map((option) => option.label)
    .join("; ");
}

/** Null when the findings can be submitted. */
function blockerFor(status: ExerciseStatus): string | null {
  if (status === "completed") return null;
  if (status === "failed" || status === "cancelled") {
    return "The simulation did not finish, so parts of the evidence may be missing. This investigation cannot be submitted. Start the scenario again to complete it.";
  }
  return "You can submit after the simulation has finished.";
}

interface Props {
  exerciseId: string;
  status: ExerciseStatus;
  tasks: ScenarioTask[];
  work: InvestigationWork;
  saver: DraftSaver;
}

const count = (number: number, noun: string) => `${number} ${noun}${number === 1 ? "" : "s"}`;

export function Submission({ exerciseId, status, tasks, work, saver }: Props) {
  const [isConfirming, setIsConfirming] = useState(false);
  const submit = useSubmitInvestigation(exerciseId, saver);
  const open = tasks.filter((task) => !isAnswered(work.answers[task.id])).length;
  const missing = [
    open > 0 && `${open} of ${tasks.length} questions are not answered.`,
    work.evidence.length === 0 && "No record is marked as evidence.",
  ].filter((text): text is string => !!text);
  const blocker = blockerFor(status);

  return (
    <div className="space-y-6">
      <Panel title="Your conclusion">
        <dl className="divide-y divide-line">
          {tasks.map((task) => (
            <div key={task.id} className="px-4 py-3">
              <dt className="text-muted">{task.prompt}</dt>
              <dd className="mt-1 break-words whitespace-pre-wrap">{describeAnswer(task, work)}</dd>
            </div>
          ))}
          <div className="px-4 py-3">
            <dt className="text-muted">Affected systems</dt>
            <dd className="mt-1">{work.affected_systems || "None recorded"}</dd>
          </div>
          <div className="px-4 py-3">
            <dt className="text-muted">Evidence and notes</dt>
            <dd className="mt-1">
              {count(work.evidence.length, "record")}, {count(work.notes.length, "note")}
            </dd>
          </div>
        </dl>
      </Panel>
      <Panel title="Submit">
        <div className="space-y-3 p-4">
          {missing.length > 0 && (
            <ul className="list-disc space-y-1 pl-5 marker:text-muted">
              {missing.map((text) => (
                <li key={text}>{text}</li>
              ))}
            </ul>
          )}
          {blocker && <p className="max-w-prose text-muted">{blocker}</p>}
          {submit.isError && (
            <p role="alert" className="text-critical">
              Not submitted. {submit.error.message}
            </p>
          )}
          <Button
            disabled={blocker !== null || submit.isPending}
            onClick={() => setIsConfirming(true)}
          >
            {submit.isPending ? "Submitting…" : "Submit investigation"}
          </Button>
        </div>
      </Panel>
      {isConfirming && (
        <ConfirmDialog
          title="Submit this investigation?"
          message={
            <>
              {missing.map((text) => (
                <p key={text}>{text}</p>
              ))}
              <p className={missing.length ? "mt-2" : ""}>
                Submitting is final. You cannot change your work afterwards. You then see your score
                and the correct answers.
              </p>
            </>
          }
          confirmLabel="Submit"
          destructive={false}
          onCancel={() => setIsConfirming(false)}
          onConfirm={() => {
            setIsConfirming(false);
            submit.mutate();
          }}
        />
      )}
    </div>
  );
}
