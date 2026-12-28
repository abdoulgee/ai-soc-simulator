import { useEffect, useState } from "react";
import { Link, useParams } from "react-router";
import { Button } from "@/components/common/Button";
import { ConfirmDialog } from "@/components/common/ConfirmDialog";
import { DefinitionList } from "@/components/common/DefinitionList";
import { ErrorState } from "@/components/common/ErrorState";
import { PageHeader } from "@/components/common/PageHeader";
import { Panel } from "@/components/common/Panel";
import { StatusIndicator } from "@/components/common/StatusIndicator";
import { ActionHistory, describeParameters } from "@/features/exercises/ActionHistory";
import { EXERCISE_VIEWS, isActive } from "@/features/exercises/labels";
import { useControlExercise, useDecideAction, useExercise } from "@/features/exercises/queries";
import { SyntheticRecords } from "@/features/exercises/SyntheticRecords";
import { TELEMETRY_MODES } from "@/features/scenarios/labels";
import { ApiError } from "@/services/api-client";
import type { ExerciseDetail, SimulationAction } from "@/types/api";
import { formatDateTime, formatDuration } from "@/utils/format";

function useNow(isTicking: boolean): number {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    if (!isTicking) return;
    const timer = setInterval(() => setNow(Date.now()), 1_000);
    return () => clearInterval(timer);
  }, [isTicking]);
  return now;
}

function Controls({ exercise }: { exercise: ExerciseDetail }) {
  const [isStopping, setIsStopping] = useState(false);
  const control = useControlExercise(exercise.id);
  const { status } = exercise;
  if (!isActive(status) && status !== "ready") return null;
  const isPaused = status === "paused";
  return (
    <div className="flex flex-wrap items-center gap-2">
      {control.isError && (
        <p role="alert" className="text-critical">
          {control.error.message}
        </p>
      )}
      {(isPaused || status === "running") && (
        <Button
          disabled={control.isPending}
          onClick={() => control.mutate(isPaused ? "resume" : "pause")}
        >
          {isPaused ? "Resume" : "Pause"}
        </Button>
      )}
      {/* Stop stays available while a pause or resume is still being answered. */}
      <Button
        disabled={control.isPending && control.variables === "stop"}
        onClick={() => (status === "ready" ? control.mutate("stop") : setIsStopping(true))}
        danger
      >
        {control.isPending && control.variables === "stop"
          ? "Stopping…"
          : status === "ready"
            ? "Discard"
            : "Stop"}
      </Button>
      {isStopping && (
        <ConfirmDialog
          title="Stop this exercise?"
          message="The current action is cancelled, nothing else runs, and files created by the exercise are removed. You cannot resume it."
          confirmLabel="Stop exercise"
          onCancel={() => setIsStopping(false)}
          onConfirm={() => {
            setIsStopping(false);
            control.mutate("stop");
          }}
        />
      )}
    </div>
  );
}

function Approval({ exerciseId, action }: { exerciseId: string; action: SimulationAction }) {
  const decide = useDecideAction(exerciseId);
  return (
    <Panel title="Waiting for your approval">
      <div className="space-y-3 p-4">
        <p>{action.description}</p>
        <p className="font-mono text-[13px] break-all text-muted">
          {action.action_id} {describeParameters(action)}
        </p>
        {decide.isError && (
          <p role="alert" className="text-critical">
            {decide.error.message}
          </p>
        )}
        <div className="flex gap-2">
          {(["approve", "reject"] as const).map((decision) => (
            <Button
              key={decision}
              disabled={decide.isPending}
              onClick={() => decide.mutate({ actionId: action.id, decision })}
            >
              {decision === "approve" ? "Approve" : "Reject"}
            </Button>
          ))}
        </div>
        <p className="text-muted">A rejected action is skipped. The exercise then continues.</p>
      </div>
    </Panel>
  );
}

function Workspace({ exercise }: { exercise: ExerciseDetail }) {
  const now = useNow(isActive(exercise.status));
  const { started_at: started, ended_at: ended, actions, planned_actions: planned } = exercise;
  const elapsed = started
    ? formatDuration((ended ? Date.parse(ended) : now) - Date.parse(started))
    : "–";
  const waiting = actions.find((action) => action.status === "awaiting_approval");
  const completed = actions.filter((action) => action.status === "completed").length;
  const usesWazuh = exercise.telemetry_mode !== "synthetic";

  return (
    <div className="grid max-w-7xl items-start gap-6 p-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
      <div className="space-y-6">
        <p className="max-w-prose text-base">{exercise.description}</p>
        {waiting && <Approval key={waiting.id} exerciseId={exercise.id} action={waiting} />}
        {exercise.synthetic_records.length > 0 && (
          <SyntheticRecords records={exercise.synthetic_records} />
        )}
        {usesWazuh && (
          <Panel title="Wazuh telemetry">
            <div className="space-y-2 p-4">
              <p>
                Look for the alerts of this exercise on the SOC Dashboard. Wazuh can need a few
                minutes to report them.
              </p>
              <Link to="/soc" className="inline-block underline underline-offset-2">
                Open SOC Dashboard
              </Link>
            </div>
          </Panel>
        )}
        {planned > 0 && (
          <details className="rounded border border-line bg-card">
            <summary className="cursor-pointer px-4 py-2.5 font-medium">
              Simulation actions{" "}
              <span className="font-normal text-muted">(reveals what happened)</span>
            </summary>
            <div className="border-t border-line">
              <ActionHistory actions={actions} />
            </div>
          </details>
        )}
      </div>
      <Panel title="Simulation">
        <div className="space-y-1 border-b border-line px-4 py-3" role="status">
          <StatusIndicator {...EXERCISE_VIEWS[exercise.status]} />
          {exercise.end_message && <p className="text-muted">{exercise.end_message}</p>}
        </div>
        <DefinitionList
          items={[
            { term: "Elapsed", value: elapsed, mono: true },
            ...(planned > 0
              ? [
                  {
                    term: "Actions",
                    value: `${completed} of ${planned} completed`,
                    mono: true,
                  },
                  {
                    term: "Approval",
                    value:
                      exercise.approval_mode === "manual"
                        ? "Asks before each action"
                        : "Runs without asking",
                  },
                ]
              : []),
            {
              term: "Telemetry",
              value: TELEMETRY_MODES[exercise.telemetry_mode].label,
            },
            {
              term: "Started",
              value: started ? formatDateTime(started) : "–",
              mono: true,
            },
            {
              term: "Ended",
              value: ended ? formatDateTime(ended) : "–",
              mono: true,
            },
          ]}
        />
        <p className="border-t border-line px-4 py-3 text-muted">
          Recording and submitting findings is planned for phase 6. Until then, keep your own notes.
        </p>
      </Panel>
    </div>
  );
}

export function ExercisePage() {
  const { id = "" } = useParams();
  const exercise = useExercise(id);
  const isMissing = exercise.error instanceof ApiError && exercise.error.code === "not_found";
  return (
    <>
      <PageHeader
        title={exercise.data?.scenario_name ?? (isMissing ? "Exercise not found" : "Exercise")}
      >
        {exercise.data ? (
          <Controls exercise={exercise.data} />
        ) : (
          <Link to="/exercises" className="underline underline-offset-2">
            All exercises
          </Link>
        )}
      </PageHeader>
      {exercise.isError && !isMissing && (
        <div className="max-w-5xl px-6 pt-6">
          <ErrorState
            title={
              exercise.data
                ? "The current state is unknown. The last known state is shown."
                : "Exercise could not be loaded"
            }
            error={exercise.error}
            onRetry={() => void exercise.refetch()}
            isRetrying={exercise.isFetching}
          />
        </div>
      )}
      {exercise.data ? (
        <Workspace exercise={exercise.data} />
      ) : exercise.isPending ? (
        <p role="status" className="p-6 text-muted">
          Loading exercise…
        </p>
      ) : (
        isMissing && <p className="p-6">This exercise does not exist.</p>
      )}
    </>
  );
}
