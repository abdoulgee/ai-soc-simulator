import { useState } from "react";
import { Link } from "react-router";
import { ErrorState } from "@/components/common/ErrorState";
import { CONTROL_CLASS, Field, TextField } from "@/components/common/Field";
import { PageHeader } from "@/components/common/PageHeader";
import { ExerciseTable } from "@/features/exercises/ExerciseTable";
import { EXERCISE_VIEWS } from "@/features/exercises/labels";
import { useExercises } from "@/features/exercises/queries";
import type { ExerciseSummary } from "@/types/api";

function History({ exercises }: { exercises: ExerciseSummary[] }) {
  const [text, setText] = useState("");
  const [status, setStatus] = useState("");
  const wanted = text.trim().toLowerCase();
  const visible = exercises.filter(
    (exercise) =>
      exercise.scenario_name.toLowerCase().includes(wanted) &&
      (!status || exercise.status === status),
  );
  return (
    <div className="space-y-4">
      <div role="group" aria-label="Filter exercises" className="flex flex-wrap items-end gap-3">
        <TextField
          id="exercise-search"
          label="Scenario"
          type="search"
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
        <Field id="exercise-status" label="Simulation">
          {(props) => (
            <select
              {...props}
              value={status}
              onChange={(event) => setStatus(event.target.value)}
              className={CONTROL_CLASS}
            >
              <option value="">Any</option>
              {Object.entries(EXERCISE_VIEWS).map(([value, { label }]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          )}
        </Field>
        <p role="status" className="ml-auto py-1.5 text-muted">
          {visible.length} of {exercises.length} exercises
        </p>
      </div>
      {visible.length === 0 ? (
        <p className="rounded border border-line bg-card p-6">No exercises match these filters.</p>
      ) : (
        <div className="rounded border border-line bg-card">
          <ExerciseTable exercises={visible} />
        </div>
      )}
    </div>
  );
}

export function ExercisesPage() {
  const exercises = useExercises();
  return (
    <>
      <PageHeader title="Exercises" description="Your running and past exercises">
        <Link to="/scenarios" className="underline underline-offset-2">
          Choose a scenario
        </Link>
      </PageHeader>
      <div className="max-w-6xl p-6">
        {exercises.isError ? (
          <ErrorState
            title="Exercises could not be loaded"
            error={exercises.error}
            onRetry={() => void exercises.refetch()}
            isRetrying={exercises.isFetching}
          />
        ) : exercises.isPending ? (
          <p role="status" className="text-muted">
            Loading exercises…
          </p>
        ) : exercises.data.length === 0 ? (
          <p className="text-muted">No exercises yet. Start one from a scenario.</p>
        ) : (
          <History exercises={exercises.data} />
        )}
      </div>
    </>
  );
}
