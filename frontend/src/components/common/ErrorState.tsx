import { CircleX } from "lucide-react";
import { Button } from "@/components/common/Button";
import { ApiError } from "@/services/api-client";

interface Props {
  title: string;
  error: Error;
  onRetry: () => void;
  isRetrying: boolean;
}

export function ErrorState({ title, error, onRetry, isRetrying }: Props) {
  const requestId = error instanceof ApiError ? error.requestId : null;
  return (
    <div
      role="alert"
      className="flex flex-wrap items-center gap-3 rounded border border-critical/50 bg-card px-4 py-3"
    >
      <CircleX aria-hidden className="size-5 shrink-0 text-critical" />
      <div className="min-w-0 grow">
        <p className="font-medium">{title}</p>
        <p className="text-muted">{error.message}</p>
        {requestId && (
          <p className="mt-1 font-mono text-xs break-all text-muted">Request ID: {requestId}</p>
        )}
      </div>
      <Button onClick={onRetry} disabled={isRetrying}>
        {isRetrying ? "Retrying…" : "Retry"}
      </Button>
    </div>
  );
}
