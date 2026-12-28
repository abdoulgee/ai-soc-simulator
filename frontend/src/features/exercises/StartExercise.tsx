import { useState } from "react";
import { Link } from "react-router";
import { Button } from "@/components/common/Button";
import { ConfirmDialog } from "@/components/common/ConfirmDialog";
import { Panel } from "@/components/common/Panel";
import { useStartExercise } from "@/features/exercises/queries";
import { useEndpoint } from "@/features/integrations/queries";
import { useSystemStatus } from "@/features/system/queries";
import type { ApprovalMode, ScenarioDetail } from "@/types/api";

const MODES: { value: ApprovalMode; label: string; hint: string }[] = [
  {
    value: "automatic",
    label: "Run without asking",
    hint: "The activity stays hidden, so you can investigate it.",
  },
  {
    value: "manual",
    label: "Ask before each action",
    hint: "You see and approve every action. This reveals part of the answer.",
  },
];

export function StartExercise({ scenario }: { scenario: ScenarioDetail }) {
  const [mode, setMode] = useState<ApprovalMode>("automatic");
  const [isConfirming, setIsConfirming] = useState(false);
  const start = useStartExercise(scenario.id);
  const integrations = useSystemStatus().info.data?.integrations;

  const runsActions = scenario.maximum_actions > 0;
  const wazuhIsReady =
    integrations?.wazuh_manager.state === "check_passed" &&
    integrations.wazuh_indexer.state === "check_passed";
  const endpoint = useEndpoint().data?.chosen;
  let blocker: string | null = null;
  if (scenario.requires_wazuh && !wazuhIsReady) {
    blocker = "Both Wazuh connections must pass their check first. See Requirements below.";
  } else if (scenario.requires_wazuh && !endpoint) {
    blocker = "Choose the Wazuh agent of this computer first.";
  }

  return (
    <Panel title="Start">
      <div className="space-y-4 p-4">
        {runsActions && (
          <fieldset className="space-y-3">
            <legend className="mb-2 text-muted">Actions on this computer</legend>
            {MODES.map(({ value, label, hint }) => (
              <label key={value} className="flex items-start gap-2.5">
                <input
                  type="radio"
                  name="approval-mode"
                  value={value}
                  checked={mode === value}
                  onChange={() => setMode(value)}
                  className="mt-1 accent-current"
                />
                <span>
                  {label}
                  <span className="block text-muted">{hint}</span>
                </span>
              </label>
            ))}
          </fieldset>
        )}
        {blocker && (
          <p className="text-muted">
            {blocker}{" "}
            <Link to="/integrations" className="text-ink underline underline-offset-2">
              Open Integrations
            </Link>
          </p>
        )}
        {scenario.requires_wazuh && endpoint && (
          <p className="text-muted">
            Monitored by the Wazuh agent <span className="text-ink">{endpoint.name}</span>.
          </p>
        )}
        {start.isError && (
          <p role="alert" className="text-critical">
            The exercise was not started. {start.error.message}
          </p>
        )}
        <Button
          disabled={blocker !== null || start.isPending}
          onClick={() =>
            runsActions ? setIsConfirming(true) : start.mutate({ mode, confirmed: false })
          }
        >
          {start.isPending ? "Starting…" : "Start exercise"}
        </Button>
      </div>
      {isConfirming && (
        <ConfirmDialog
          title="Allow activity on this computer?"
          message={
            <>
              <p>
                This exercise runs up to {scenario.maximum_actions} actions on this computer. You
                can stop it at any time.
              </p>
              <ul className="mt-3 list-disc space-y-1.5 pl-5">
                {scenario.permitted_actions.map((action) => (
                  <li key={action.id}>{action.description}</li>
                ))}
                {scenario.safety_notes.map((note) => (
                  <li key={note}>{note}</li>
                ))}
              </ul>
            </>
          }
          confirmLabel="Allow and start"
          destructive={false}
          onCancel={() => setIsConfirming(false)}
          onConfirm={() => {
            setIsConfirming(false);
            start.mutate({ mode, confirmed: true });
          }}
        />
      )}
    </Panel>
  );
}
