import { useState } from "react";
import { Link, useSearchParams } from "react-router";
import { Button } from "@/components/common/Button";
import { ErrorState } from "@/components/common/ErrorState";
import { CONTROL_CLASS, Field, TextField } from "@/components/common/Field";
import { PageHeader } from "@/components/common/PageHeader";
import { useExercises } from "@/features/exercises/queries";
import { LEVELS } from "@/features/investigations/labels";
import { Performance } from "@/features/reports/Performance";
import { useReports } from "@/features/reports/queries";
import { TELEMETRY_MODES } from "@/features/scenarios/labels";
import type { ReportSummary } from "@/types/api";
import { formatDateTime, formatDuration } from "@/utils/format";

const PAGE = 50;
const CELL = "px-4 py-2.5";

function ReportList({ reports }: { reports: ReportSummary[] }) {
  const [text, setText] = useState("");
  const [level, setLevel] = useState("");
  const [limit, setLimit] = useState(PAGE);
  const wanted = text.trim().toLowerCase();
  const visible = reports.filter(
    (report) =>
      report.scenario_name.toLowerCase().includes(wanted) && (!level || report.level === level),
  );
  return (
    <div className="space-y-4">
      <div role="group" aria-label="Filter reports" className="flex flex-wrap items-end gap-3">
        <TextField
          id="report-search"
          label="Scenario"
          type="search"
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
        <Field id="report-level" label="Level">
          {(props) => (
            <select
              {...props}
              value={level}
              onChange={(event) => setLevel(event.target.value)}
              className={CONTROL_CLASS}
            >
              <option value="">Any</option>
              {Object.entries(LEVELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          )}
        </Field>
        <p role="status" className="ml-auto py-1.5 text-muted">
          {visible.length} of {reports.length} reports
        </p>
      </div>
      {visible.length === 0 ? (
        <p className="rounded border border-line bg-card p-6">No reports match these filters.</p>
      ) : (
        <div className="overflow-x-auto rounded border border-line bg-card">
          <table className="w-full text-left">
            <caption className="sr-only">Reports, newest first</caption>
            <thead className="border-b border-line text-muted">
              <tr>
                {["Scenario", "Submitted", "Duration", "Score", "Level", "Evidence"].map(
                  (label) => (
                    <th key={label} scope="col" className="px-4 py-2 font-normal">
                      {label}
                    </th>
                  ),
                )}
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {visible.slice(0, limit).map((report) => (
                <tr key={report.exercise_id}>
                  <th scope="row" className={`${CELL} font-medium`}>
                    <Link
                      to={`/reports/${report.exercise_id}`}
                      className="underline underline-offset-2"
                    >
                      {report.scenario_name}
                    </Link>
                  </th>
                  <td className={`${CELL} font-mono text-[13px] whitespace-nowrap`}>
                    {formatDateTime(report.submitted_at)}
                  </td>
                  <td className={`${CELL} font-mono text-[13px]`}>
                    {formatDuration(report.duration_seconds * 1000)}
                  </td>
                  <td className={`${CELL} whitespace-nowrap`}>{report.score} of 100</td>
                  <td className={CELL}>{LEVELS[report.level]}</td>
                  <td className={CELL}>{TELEMETRY_MODES[report.telemetry_mode].label}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {visible.length > limit && <Button onClick={() => setLimit(limit + PAGE)}>Show more</Button>}
    </div>
  );
}

/** A report needs a submission, so finished exercises without one are easy to miss. */
function Unsubmitted() {
  const open = useExercises().data?.filter(
    (exercise) => exercise.status === "completed" && exercise.investigation_status !== "submitted",
  );
  if (!open?.length) return null;
  return (
    <p className="text-muted">
      {open.length === 1
        ? "One finished exercise has no report yet, because its findings were not submitted."
        : `${open.length} finished exercises have no report yet, because their findings were not submitted.`}{" "}
      <Link to="/investigations" className="text-ink underline underline-offset-2">
        Open Investigations
      </Link>
    </p>
  );
}

export function ReportsPage() {
  const reports = useReports();
  const [params] = useSearchParams();
  const isPerformance = params.get("view") === "performance";
  const { data } = reports;
  return (
    <>
      <PageHeader title="Reports" description="Results of the investigations you submitted" />
      <div className="max-w-6xl space-y-6 p-6">
        {reports.isError ? (
          <ErrorState
            title="Reports could not be loaded"
            error={reports.error}
            onRetry={() => void reports.refetch()}
            isRetrying={reports.isFetching}
          />
        ) : !data ? (
          <p role="status" className="text-muted">
            Loading reports…
          </p>
        ) : (
          <>
            {data.length === 0 ? (
              <p className="text-muted">
                No reports yet. You get one when you submit the findings of an investigation.
              </p>
            ) : (
              <>
                <nav aria-label="Reports" className="flex gap-x-5 border-b border-line">
                  {[
                    { label: "All reports", search: "", isCurrent: !isPerformance },
                    { label: "Performance", search: "?view=performance", isCurrent: isPerformance },
                  ].map(({ label, search, isCurrent }) => (
                    <Link
                      key={label}
                      to={{ search }}
                      aria-current={isCurrent ? "page" : undefined}
                      className="-mb-px border-b-2 border-transparent py-2 text-muted hover:text-ink aria-[current]:border-accent aria-[current]:font-medium aria-[current]:text-ink"
                    >
                      {label}
                    </Link>
                  ))}
                </nav>
                {isPerformance ? <Performance reports={data} /> : <ReportList reports={data} />}
              </>
            )}
            {!isPerformance && <Unsubmitted />}
          </>
        )}
      </div>
    </>
  );
}
