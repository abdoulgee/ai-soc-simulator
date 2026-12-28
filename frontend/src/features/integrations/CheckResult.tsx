import { StatusIndicator } from "@/components/common/StatusIndicator";
import { CHECK_VIEWS } from "@/features/system/queries";
import type { ConnectionCheck } from "@/types/api";
import { formatDateTime } from "@/utils/format";

export function CheckResult({ check }: { check: ConnectionCheck }) {
  return (
    <div role="status" className="space-y-0.5">
      <StatusIndicator {...CHECK_VIEWS[check.state]} />
      {check.message && <p>{check.message}</p>}
      {check.checked_at && (
        <p className="text-[13px] text-muted">
          Checked {formatDateTime(check.checked_at)}.
          {check.state === "check_failed" &&
            check.last_success_at &&
            ` Last worked ${formatDateTime(check.last_success_at)}.`}
        </p>
      )}
    </div>
  );
}
