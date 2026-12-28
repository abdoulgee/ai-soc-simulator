import { Link } from "react-router";
import { StatusIndicator } from "@/components/common/StatusIndicator";
import { EXERCISE_VIEWS, INVESTIGATION_VIEWS } from "@/features/exercises/labels";
import type { ExerciseSummary } from "@/types/api";
import { formatDateTime } from "@/utils/format";

const CELL = "px-4 py-2.5";

export function ExerciseTable({ exercises }: { exercises: ExerciseSummary[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left">
        <caption className="sr-only">Exercises, newest first</caption>
        <thead className="border-b border-line text-muted">
          <tr>
            {["Scenario", "Simulation", "Investigation", "Score", "Started", "Ended"].map(
              (label) => (
                <th key={label} scope="col" className="px-4 py-2 font-normal">
                  {label}
                </th>
              ),
            )}
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {exercises.map((exercise) => (
            <tr key={exercise.id}>
              <th scope="row" className={`${CELL} font-medium`}>
                <Link to={`/exercises/${exercise.id}`} className="underline underline-offset-2">
                  {exercise.scenario_name}
                </Link>
              </th>
              <td className={CELL}>
                <StatusIndicator {...EXERCISE_VIEWS[exercise.status]} />
              </td>
              <td className={CELL}>
                {exercise.started_at ? (
                  <StatusIndicator {...INVESTIGATION_VIEWS[exercise.investigation_status]} />
                ) : (
                  "–"
                )}
              </td>
              <td className={`${CELL} whitespace-nowrap`}>
                {exercise.score === null ? "–" : `${exercise.score} of 100`}
              </td>
              {[exercise.started_at, exercise.ended_at].map((time, index) => (
                <td key={index} className={`${CELL} font-mono text-[13px] whitespace-nowrap`}>
                  {time ? formatDateTime(time) : "–"}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
