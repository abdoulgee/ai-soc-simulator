import { Link } from "react-router";
import { ErrorState } from "@/components/common/ErrorState";
import { PageHeader } from "@/components/common/PageHeader";
import { ExerciseTable } from "@/features/exercises/ExerciseTable";
import { useExercises } from "@/features/exercises/queries";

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
          <div className="rounded border border-line bg-card">
            <ExerciseTable exercises={exercises.data} />
          </div>
        )}
      </div>
    </>
  );
}
