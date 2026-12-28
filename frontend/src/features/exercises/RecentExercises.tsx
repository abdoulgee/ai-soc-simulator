import { Panel } from "@/components/common/Panel";
import { ExerciseTable } from "@/features/exercises/ExerciseTable";
import { useExercises } from "@/features/exercises/queries";

/** Nothing is shown before the first exercise. Errors are reported on the Exercises page. */
export function RecentExercises() {
  const { data } = useExercises();
  if (!data?.length) return null;
  return (
    <Panel title="Recent exercises">
      <ExerciseTable exercises={data.slice(0, 5)} />
    </Panel>
  );
}
