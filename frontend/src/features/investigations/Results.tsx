import { Link } from "react-router";
import { ErrorState } from "@/components/common/ErrorState";
import { Panel } from "@/components/common/Panel";
import { StatusIndicator } from "@/components/common/StatusIndicator";
import { AiExplanation } from "@/features/ai/AiExplanation";
import { useEvaluation } from "@/features/investigations/queries";
import type { Evaluation, Finding, PerformanceLevel, ScoreCategory } from "@/types/api";
import { formatDateTime } from "@/utils/format";

const LEVELS: Record<PerformanceLevel, string> = {
  excellent: "Excellent",
  good: "Good",
  developing: "Developing",
  beginning: "Beginning",
};

const CATEGORIES: Record<ScoreCategory, string> = {
  threat_identification: "Threat identification",
  evidence_collection: "Evidence collection",
  event_correlation: "Event correlation",
  attack_technique: "Attack techniques",
  impact_assessment: "Impact assessment",
  completeness: "Completeness",
  response: "Response",
  report_quality: "Report",
};

const points = (count: number) => `${count} ${count === 1 ? "point" : "points"}`;

function Score({ result, submittedAt }: { result: Evaluation; submittedAt: string }) {
  const lost = result.penalties.reduce((sum, penalty) => sum + penalty.points, 0);
  return (
    <Panel title="Score">
      <div className="space-y-3 p-4">
        <p className="text-2xl font-semibold">{result.score} of 100</p>
        <p>
          Level: <span className="font-medium">{LEVELS[result.level]}</span>
          {result.level_is_limited &&
            ". A critical finding was not correct, which limits the level."}
        </p>
        <p className="text-muted">
          Submitted {formatDateTime(submittedAt)}. Your work can no longer be changed.
        </p>
        <details>
          <summary className="cursor-pointer">How the score was calculated</summary>
          <div className="mt-2 max-w-prose space-y-2 text-muted">
            <p>
              Correct findings earned {points(result.findings_points)}.{" "}
              {lost > 0
                ? `Harmful choices cost ${points(lost)}. The score cannot fall below 0.`
                : "There were no penalties."}
            </p>
            <p>
              Fixed rules in the scenario decide every point, and no AI is involved. A question
              earns its points only when exactly the right options are selected. Evidence earns them
              when enough matching records are marked. A written answer is checked only for its
              length.
            </p>
            <p>
              Excellent begins at 90, good at 75 and developing at 50. The level is at most
              developing when a critical finding is not correct.
            </p>
          </div>
        </details>
      </div>
    </Panel>
  );
}

function Categories({ categories }: Pick<Evaluation, "categories">) {
  return (
    <Panel title="Points by category">
      <table className="w-full text-left">
        <thead className="sr-only">
          <tr>
            <th scope="col">Category</th>
            <th scope="col">Share</th>
            <th scope="col">Points</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {categories.map((item) => (
            <tr key={item.category}>
              <th scope="row" className="px-4 py-2 font-normal">
                {CATEGORIES[item.category]}
              </th>
              <td aria-hidden className="w-2/5 py-2">
                <div className="h-1.5 rounded bg-elevated">
                  <div
                    className="h-full rounded bg-accent"
                    style={{ width: `${(item.points / item.possible) * 100}%` }}
                  />
                </div>
              </td>
              <td className="px-4 py-2 text-right whitespace-nowrap">
                {item.points} of {item.possible}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Panel>
  );
}

const OUTCOMES = {
  incorrect: { tone: "critical", label: "Incorrect", title: "Incorrect conclusions" },
  missed: { tone: "warning", label: "Missed", title: "Missed findings" },
  correct: { tone: "success", label: "Correct", title: "Correct findings" },
} as const;

function FindingItem({ finding }: { finding: Finding }) {
  return (
    <li className="space-y-1.5 px-4 py-3">
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1">
        <p className="max-w-prose font-medium">{finding.question}</p>
        <p className="flex gap-3 whitespace-nowrap">
          {finding.importance === "critical" && <span className="text-muted">Critical</span>}
          <StatusIndicator {...OUTCOMES[finding.outcome]} />
          <span>
            {finding.points} of {finding.possible}
          </span>
        </p>
      </div>
      <dl className="grid gap-x-4 gap-y-1 sm:grid-cols-[7rem_1fr]">
        <dt className="text-muted">Your work</dt>
        <dd>{finding.given.join("; ") || "Nothing"}</dd>
        {finding.outcome !== "correct" && (
          <>
            <dt className="text-muted">Expected</dt>
            <dd>{finding.expected.join("; ")}</dd>
          </>
        )}
      </dl>
      {finding.note && <p>{finding.note}</p>}
      <p className="max-w-prose text-muted">{finding.explanation}</p>
    </li>
  );
}

function Findings({ result }: { result: Evaluation }) {
  return (["incorrect", "missed", "correct"] as const).map((outcome) => {
    const findings = result.findings.filter((finding) => finding.outcome === outcome);
    const penalties = outcome === "incorrect" ? result.penalties : [];
    if (findings.length + penalties.length === 0) return null;
    return (
      <Panel key={outcome} title={OUTCOMES[outcome].title}>
        <ul className="divide-y divide-line">
          {findings.map((finding) => (
            <FindingItem key={finding.id} finding={finding} />
          ))}
          {penalties.map((penalty) => (
            <li key={`${penalty.question} ${penalty.answer}`} className="space-y-1.5 px-4 py-3">
              <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1">
                <p className="max-w-prose font-medium">{penalty.answer}</p>
                <p className="flex gap-3 whitespace-nowrap">
                  <StatusIndicator tone="critical" label="Penalty" />
                  <span>−{penalty.points}</span>
                </p>
              </div>
              <p className="max-w-prose text-muted">{penalty.reason}</p>
            </li>
          ))}
        </ul>
      </Panel>
    );
  });
}

function Coverage({ result }: { result: Evaluation }) {
  const others = result.other_marked_records;
  return (
    <Panel title="Evidence coverage">
      <ul className="divide-y divide-line">
        {result.coverage.map((item) => {
          const unmarked = item.records.filter((record) => !record.is_marked);
          return (
            <li key={item.description} className="px-4 py-3">
              <p>{item.description}</p>
              <p className="text-muted">
                {item.records.length === 0
                  ? "This exercise contained no matching record."
                  : `${item.records.length - unmarked.length} of ${item.records.length} marked`}
              </p>
              {unmarked.length > 0 && (
                <details className="mt-1">
                  <summary className="cursor-pointer">Records you did not mark</summary>
                  <ul className="mt-1 space-y-1">
                    {unmarked.map((record) => (
                      <li key={`${record.source} ${record.id}`}>
                        <span className="font-mono text-[13px]">{formatDateTime(record.time)}</span>{" "}
                        {record.label}{" "}
                        <span className="text-muted">
                          {record.source === "synthetic" ? `Synthetic, ${record.id}` : "Wazuh"}
                        </span>
                      </li>
                    ))}
                  </ul>
                </details>
              )}
            </li>
          );
        })}
      </ul>
      {others > 0 && (
        <p className="border-t border-line px-4 py-3 text-muted">
          You also marked {others} {others === 1 ? "record" : "records"} outside the expected
          evidence. This does not change the score, but a short, precise selection is easier to
          follow.
        </p>
      )}
    </Panel>
  );
}

interface Props {
  exerciseId: string;
  submittedAt: string;
}

export function Results({ exerciseId, submittedAt }: Props) {
  const evaluation = useEvaluation(exerciseId);
  const result = evaluation.data;
  if (!result) {
    return evaluation.isError ? (
      <ErrorState
        title="Your results could not be loaded"
        error={evaluation.error}
        onRetry={() => void evaluation.refetch()}
        isRetrying={evaluation.isFetching}
      />
    ) : (
      <p role="status" className="text-muted">
        Loading your results…
      </p>
    );
  }
  return (
    <div className="space-y-6">
      <div className="grid items-start gap-6 xl:grid-cols-2">
        <Score result={result} submittedAt={submittedAt} />
        <Categories categories={result.categories} />
      </div>
      <Panel title="What really happened">
        <p className="max-w-prose p-4">{result.summary}</p>
      </Panel>
      <Findings result={result} />
      <Coverage result={result} />
      {result.recommendations.length > 0 && (
        <Panel title="What to practise next">
          <ul className="divide-y divide-line">
            {result.recommendations.map((item) => (
              <li key={item.category} className="px-4 py-3">
                <p className="font-medium">{CATEGORIES[item.category]}</p>
                <p className="max-w-prose text-muted">{item.text}</p>
              </li>
            ))}
          </ul>
        </Panel>
      )}
      <AiExplanation exerciseId={exerciseId} findings={result.findings} />
      <p className="flex flex-wrap gap-x-5">
        <Link to="?view=evidence" className="underline underline-offset-2">
          Review your evidence
        </Link>
        <Link to="?view=findings" className="underline underline-offset-2">
          Review your answers
        </Link>
      </p>
    </div>
  );
}
