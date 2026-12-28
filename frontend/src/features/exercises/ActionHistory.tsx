import { StatusIndicator } from "@/components/common/StatusIndicator";
import { ACTION_VIEWS } from "@/features/exercises/labels";
import type { SimulationAction } from "@/types/api";
import { formatDateTime } from "@/utils/format";

export function describeParameters(action: Pick<SimulationAction, "parameters">): string {
  return Object.entries(action.parameters)
    .map(([name, value]) => `${name}: ${String(value)}`)
    .join(", ");
}

type Item = Omit<SimulationAction, "id" | "proposed_at" | "ended_at"> & { proposed_at?: string };

export function ActionHistory({ actions }: { actions: Item[] }) {
  if (actions.length === 0) return <p className="p-4 text-muted">No action has run yet.</p>;
  return (
    <ol className="divide-y divide-line">
      {actions.map((action) => {
        const time = action.started_at ?? action.proposed_at;
        return (
          <li
            key={action.sequence}
            className="grid gap-x-4 gap-y-1 px-4 py-2.5 sm:grid-cols-[1fr_auto]"
          >
            <div className="min-w-0">
              <p>
                {action.sequence}. {action.description}
              </p>
              <p className="font-mono text-xs break-all text-muted">
                {action.action_id} {describeParameters(action)}
              </p>
              {action.message && <p className="mt-1 text-muted">{action.message}</p>}
            </div>
            <div className="sm:text-right">
              <StatusIndicator {...ACTION_VIEWS[action.status]} />
              {time && <p className="font-mono text-xs text-muted">{formatDateTime(time)}</p>}
            </div>
          </li>
        );
      })}
    </ol>
  );
}
