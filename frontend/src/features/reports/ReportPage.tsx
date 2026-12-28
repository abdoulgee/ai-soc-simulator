import { Link, useParams } from "react-router";
import { Button } from "@/components/common/Button";
import { type Definition, DefinitionList } from "@/components/common/DefinitionList";
import { ErrorState } from "@/components/common/ErrorState";
import { PageHeader } from "@/components/common/PageHeader";
import { Panel } from "@/components/common/Panel";
import { Explanation } from "@/features/ai/AiExplanation";
import { ActionHistory } from "@/features/exercises/ActionHistory";
import { EvaluationDetails } from "@/features/investigations/EvaluationDetails";
import { useReport } from "@/features/reports/queries";
import { CATEGORIES, DIFFICULTIES, TELEMETRY_MODES } from "@/features/scenarios/labels";
import { api, ApiError } from "@/services/api-client";
import type { Report } from "@/types/api";
import { formatDateTime, formatDuration } from "@/utils/format";

function details(report: Report): Definition[] {
  const time = (value: string | null) => (value ? formatDateTime(value) : "–");
  return [
    { term: "Category", value: CATEGORIES[report.category] },
    { term: "Difficulty", value: DIFFICULTIES[report.difficulty] },
    { term: "Evidence comes from", value: TELEMETRY_MODES[report.telemetry_mode].label },
    ...(report.agent_name ? [{ term: "Wazuh agent", value: report.agent_name }] : []),
    { term: "Exercise started", value: time(report.started_at), mono: true },
    { term: "Simulation ended", value: time(report.simulation_ended_at), mono: true },
    { term: "Findings submitted", value: time(report.submitted_at), mono: true },
    { term: "Duration", value: formatDuration(report.duration_seconds * 1000), mono: true },
    {
      term: "Versions",
      value: `Scenario ${report.scenario_version}, scoring rules ${report.rules_version}`,
    },
  ];
}

function Work({ report }: { report: Report }) {
  return (
    <>
      <Panel title={`Evidence you marked (${report.evidence.length})`}>
        {report.evidence.length === 0 ? (
          <p className="p-4 text-muted">None.</p>
        ) : (
          <ol className="divide-y divide-line">
            {report.evidence.map((item) => (
              <li key={`${item.source}/${item.id}`} className="px-4 py-3">
                <div className="flex flex-wrap items-baseline justify-between gap-x-4">
                  <p>
                    {item.label}{" "}
                    <span className="text-muted">
                      ({item.source === "wazuh" ? "Wazuh" : "Synthetic"})
                    </span>
                  </p>
                  {item.time && (
                    <p className="font-mono text-[13px] text-muted">{formatDateTime(item.time)}</p>
                  )}
                </div>
                {item.comment && <p className="text-muted">{item.comment}</p>}
              </li>
            ))}
          </ol>
        )}
      </Panel>
      <Panel title="Your answers">
        <dl className="divide-y divide-line">
          {[
            ...report.answers,
            { question: "Affected systems", answer: report.affected_systems.split("\n") },
          ].map(({ question, answer }) => (
            <div key={question} className="space-y-1 px-4 py-3">
              <dt className="font-medium">{question}</dt>
              <dd className="max-w-prose break-words whitespace-pre-line">
                {answer.join("\n") || "No answer"}
              </dd>
            </div>
          ))}
        </dl>
      </Panel>
      {report.notes.length > 0 && (
        <Panel title="Your notes">
          <ul className="divide-y divide-line">
            {report.notes.map((note) => (
              <li key={note.id} className="space-y-1 px-4 py-3">
                <p className="text-muted">
                  {note.kind === "hypothesis" ? "Hypothesis" : "Observation"},{" "}
                  {formatDateTime(note.created_at)}
                </p>
                <p className="max-w-prose break-words whitespace-pre-line">{note.text}</p>
              </li>
            ))}
          </ul>
        </Panel>
      )}
      {report.actions.length > 0 && (
        <Panel title="What the simulation did">
          <p className="border-b border-line px-4 py-3 text-muted">
            Recorded by this application, not by Wazuh.
            {report.planned_by === "ai" && " An AI model planned these actions."}
          </p>
          <ActionHistory actions={report.actions} />
        </Panel>
      )}
      {report.ai_explanation && (
        <Panel title="AI explanation">
          <div className="p-4">
            <Explanation coaching={report.ai_explanation} findings={report.evaluation.findings} />
          </div>
        </Panel>
      )}
    </>
  );
}

const LINK_BUTTON =
  "rounded border border-line bg-elevated px-3 py-1.5 font-medium hover:border-muted";

function Actions({ id }: { id: string }) {
  return (
    <div className="flex flex-wrap items-center gap-2 print:hidden">
      <Link to={`/exercises/${id}`} className="mr-2 underline underline-offset-2">
        Open the investigation
      </Link>
      <a href={api.reportFile(id, "markdown")} download className={LINK_BUTTON}>
        Download as Markdown
      </a>
      <a href={api.reportFile(id, "json")} download className={LINK_BUTTON}>
        Download as JSON
      </a>
      <Button onClick={() => window.print()}>Print or save as PDF</Button>
    </div>
  );
}

export function ReportPage() {
  const { id = "" } = useParams();
  const report = useReport(id);
  const { data, error } = report;
  const code = error instanceof ApiError ? error.code : null;
  return (
    <>
      <PageHeader
        title={data ? `Report: ${data.scenario_name}` : "Report"}
        description={data?.scenario_description}
      >
        {data ? (
          <Actions id={id} />
        ) : (
          <Link to="/reports" className="underline underline-offset-2">
            All reports
          </Link>
        )}
      </PageHeader>
      <div className="max-w-6xl space-y-6 p-6">
        {data ? (
          <>
            <Panel title="Exercise">
              <DefinitionList items={details(data)} />
            </Panel>
            <EvaluationDetails result={data.evaluation} submittedAt={data.submitted_at} />
            <Work report={data} />
            <p className="text-muted">
              For training only. This is not a report of a real incident. The file contains your
              notes and answers, so read it before you share it.
            </p>
          </>
        ) : code === "not_found" ? (
          <p>This report does not exist.</p>
        ) : code === "not_submitted" ? (
          <p>
            There is no report yet.{" "}
            <Link to={`/exercises/${id}`} className="underline underline-offset-2">
              Submit your findings first
            </Link>
            .
          </p>
        ) : error ? (
          <ErrorState
            title="Report could not be loaded"
            error={error}
            onRetry={() => void report.refetch()}
            isRetrying={report.isFetching}
          />
        ) : (
          <p role="status" className="text-muted">
            Loading report…
          </p>
        )}
      </div>
    </>
  );
}
