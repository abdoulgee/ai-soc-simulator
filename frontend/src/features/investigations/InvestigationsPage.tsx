import { Link } from "react-router";
import { ErrorState } from "@/components/common/ErrorState";
import { PageHeader } from "@/components/common/PageHeader";
import { ExerciseTable } from "@/features/exercises/ExerciseTable";
import { useExercises } from "@/features/exercises/queries";

export function InvestigationsPage() {
  const exercises = useExercises();
  const started = exercises.data?.filter((exercise) => exercise.started_at !== null);
  return (
    <>
      <PageHeader title="Investigations" description="Open an exercise to continue your work">
        <Link to="/scenarios" className="underline underline-offset-2">
          Choose a scenario
        </Link>
      </PageHeader>
      <div className="max-w-6xl p-6">
        {exercises.isError ? (
          <ErrorState
            title="Investigations could not be loaded"
            error={exercises.error}
            onRetry={() => void exercises.refetch()}
            isRetrying={exercises.isFetching}
          />
        ) : !started ? (
          <p role="status" className="text-muted">
            Loading investigations…
          </p>
        ) : started.length === 0 ? (
          <p className="text-muted">
            Nothing to investigate yet. An investigation begins when you start an exercise.
          </p>
        ) : (
          <div className="rounded border border-line bg-card">
            <ExerciseTable exercises={started} />
          </div>
        )}
      </div>
    </>
  );
}
