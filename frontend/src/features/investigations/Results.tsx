import { Link } from "react-router";
import { ErrorState } from "@/components/common/ErrorState";
import { AiExplanation } from "@/features/ai/AiExplanation";
import { EvaluationDetails } from "@/features/investigations/EvaluationDetails";
import { useEvaluation } from "@/features/investigations/queries";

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
      <EvaluationDetails result={result} submittedAt={submittedAt} />
      <AiExplanation exerciseId={exerciseId} findings={result.findings} />
      <p className="flex flex-wrap gap-x-5">
        <Link to={`/reports/${exerciseId}`} className="underline underline-offset-2">
          Open the report
        </Link>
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
