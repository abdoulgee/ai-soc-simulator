import { Link } from "react-router";
import { Button } from "@/components/common/Button";
import { Panel } from "@/components/common/Panel";
import { useAiSettings, useCoaching, useCreateCoaching } from "@/features/ai/queries";
import type { AiProvider, Coaching, Finding } from "@/types/api";
import { formatDateTime } from "@/utils/format";

export function Explanation({ coaching, findings }: { coaching: Coaching; findings: Finding[] }) {
  const questions = new Map(findings.map((finding) => [finding.id, finding.question]));
  return (
    <div className="max-w-prose space-y-4">
      <p className="text-muted">
        Written by the AI model <span className="font-mono text-[13px]">{coaching.model}</span> on{" "}
        {formatDateTime(coaching.created_at)}. It can contain mistakes. If it disagrees with the
        results above, the results are right.
      </p>
      <p className="whitespace-pre-line">{coaching.overview}</p>
      {coaching.findings.length > 0 && (
        <ul className="space-y-3">
          {coaching.findings.map((item) => (
            <li key={item.finding_id}>
              <p className="font-medium">{questions.get(item.finding_id)}</p>
              <p className="whitespace-pre-line">{item.explanation}</p>
            </li>
          ))}
        </ul>
      )}
      {coaching.report_feedback && (
        <div>
          <h3 className="font-medium">Your report</h3>
          <p className="whitespace-pre-line">{coaching.report_feedback}</p>
        </div>
      )}
      {coaching.concepts.length > 0 && (
        <div>
          <h3 className="font-medium">Topics to study</h3>
          <ul className="list-disc space-y-1 pl-5">
            {coaching.concepts.map((concept) => (
              <li key={concept}>{concept}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function describeSending(provider: AiProvider): string {
  const target = provider.is_local
    ? `the model ${provider.model} on this computer`
    : `${provider.kind === "anthropic" ? "Anthropic" : provider.base_url} (${provider.model})`;
  return `This sends the scenario, your answers with their results, and your written report to ${target}. Your notes and the log records are not sent. Your score does not change.`;
}

interface Props {
  exerciseId: string;
  findings: Finding[];
}

export function AiExplanation({ exerciseId, findings }: Props) {
  const coaching = useCoaching(exerciseId);
  const settings = useAiSettings();
  const create = useCreateCoaching(exerciseId);
  const provider = settings.data?.provider;
  const failure = create.error ?? coaching.error ?? settings.error;

  return (
    <Panel title="AI explanation (optional)">
      <div className="space-y-4 p-4">
        {coaching.data && <Explanation coaching={coaching.data} findings={findings} />}
        {provider?.enabled ? (
          <>
            <p className="max-w-prose text-muted">{describeSending(provider)}</p>
            <Button disabled={create.isPending} onClick={() => create.mutate()}>
              {create.isPending
                ? "Writing…"
                : coaching.data
                  ? "Write a new explanation"
                  : "Explain my results"}
            </Button>
          </>
        ) : (
          settings.data && (
            <p className="text-muted">
              {provider ? "AI is turned off." : "No AI provider is set up."} Your results are
              complete without it.{" "}
              <Link to="/ai-providers" className="text-ink underline underline-offset-2">
                Open AI Providers
              </Link>
            </p>
          )
        )}
        {create.isPending && (
          <p role="status" className="text-muted">
            The AI model is writing. This can take a few minutes.
          </p>
        )}
        {failure && !create.isPending && (
          <p role="alert">
            <span className="font-medium text-critical">Error:</span> {failure.message}
          </p>
        )}
      </div>
    </Panel>
  );
}
