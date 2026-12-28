import { useRef, useState } from "react";
import { Link } from "react-router";
import { Button } from "@/components/common/Button";
import { ConfirmDialog } from "@/components/common/ConfirmDialog";
import { Panel } from "@/components/common/Panel";
import { useStartExercise } from "@/features/exercises/queries";
import { useEndpoint } from "@/features/integrations/queries";
import { useSystemStatus } from "@/features/system/queries";
import type { ApprovalMode, PlannedBy, ScenarioDetail, TelemetrySource } from "@/types/api";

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

const PLANS: { value: PlannedBy; label: string; hint: string }[] = [
  {
    value: "scenario",
    label: "Fixed plan",
    hint: "The same steps every time.",
  },
  {
    value: "ai",
    label: "Variation written by AI",
    hint: "An AI model chooses details and timing within the limits of this scenario. It receives the scenario description, not your data.",
  },
];

const SOURCES: { value: TelemetrySource; label: string; hint: string }[] = [
  {
    value: "local",
    label: "Local telemetry",
    hint: "This application watches for the activity while the exercise runs. Wazuh is not needed.",
  },
  {
    value: "wazuh",
    label: "Wazuh telemetry",
    hint: "Your own Wazuh detects the activity. It must be connected and set up.",
  },
];

interface OptionsProps<T extends string> {
  legend: string;
  name: string;
  options: { value: T; label: string; hint: string }[];
  value: T;
  disabled?: T;
  onChange: (value: T) => void;
}

function Options<T extends string>({
  legend,
  name,
  options,
  value: chosen,
  disabled,
  onChange,
}: OptionsProps<T>) {
  return (
    <fieldset className="space-y-3">
      <legend className="mb-2 text-muted">{legend}</legend>
      {options.map(({ value, label, hint }) => (
        <label key={value} className="flex items-start gap-2.5">
          <input
            type="radio"
            name={name}
            value={value}
            checked={chosen === value}
            disabled={value === disabled}
            onChange={() => onChange(value)}
            className="mt-1 accent-current"
          />
          <span>
            {label}
            <span className="block text-muted">{hint}</span>
          </span>
        </label>
      ))}
    </fieldset>
  );
}

export function StartExercise({ scenario }: { scenario: ScenarioDetail }) {
  const [mode, setMode] = useState<ApprovalMode>("automatic");
  const [source, setSource] = useState<TelemetrySource | undefined>(scenario.telemetry_sources[0]);
  const [chosenPlan, setChosenPlan] = useState<PlannedBy>("scenario");
  const waiting = useRef<AbortController>(null);
  const [isConfirming, setIsConfirming] = useState(false);
  const start = useStartExercise(scenario.id);
  const integrations = useSystemStatus().info.data?.integrations;

  const runsActions = scenario.maximum_actions > 0;
  const usesWazuh = source === "wazuh";
  const aiState = integrations?.ai_provider.state;
  const canUseAi = aiState !== undefined && !["not_configured", "disabled"].includes(aiState);
  const plannedBy = canUseAi ? chosenPlan : "scenario";
  const isPlanning = start.isPending && start.variables.plannedBy === "ai";

  function begin(confirmed: boolean) {
    waiting.current = new AbortController();
    start.mutate({ mode, plannedBy, source, confirmed, signal: waiting.current.signal });
  }

  const wazuhIsReady =
    integrations?.wazuh_manager.state === "check_passed" &&
    integrations.wazuh_indexer.state === "check_passed";
  const endpoint = useEndpoint().data?.chosen;
  let blocker: string | null = null;
  if (usesWazuh && !wazuhIsReady) {
    blocker = "Both Wazuh connections must pass their check first. See Requirements below.";
  } else if (usesWazuh && !endpoint) {
    blocker = "Choose the Wazuh agent of this computer first.";
  }

  return (
    <Panel title="Start">
      <div className="space-y-4 p-4">
        {runsActions && (
          <Options
            legend="Actions on this computer"
            name="approval-mode"
            options={MODES}
            value={mode}
            onChange={setMode}
          />
        )}
        {source && scenario.telemetry_sources.length > 1 && (
          <Options
            legend="Alerts come from"
            name="telemetry-source"
            options={SOURCES}
            value={source}
            onChange={setSource}
          />
        )}
        {scenario.supports_ai_planning && (
          <Options
            legend="Plan"
            name="planned-by"
            options={PLANS}
            value={plannedBy}
            disabled={canUseAi ? undefined : "ai"}
            onChange={setChosenPlan}
          />
        )}
        {scenario.supports_ai_planning && aiState && !canUseAi && (
          <p className="text-muted">
            {aiState === "disabled" ? "AI is turned off." : "AI is optional and not set up."}{" "}
            <Link to="/ai-providers" className="text-ink underline underline-offset-2">
              Open AI Providers
            </Link>
          </p>
        )}
        {source === "local" && scenario.local_setup.length > 0 && (
          <p className="text-muted">Local telemetry has requirements. See Requirements below.</p>
        )}
        {blocker && (
          <p className="text-muted">
            {blocker}{" "}
            <Link to="/integrations" className="text-ink underline underline-offset-2">
              Open Integrations
            </Link>
          </p>
        )}
        {usesWazuh && endpoint && (
          <p className="text-muted">
            Monitored by the Wazuh agent <span className="text-ink">{endpoint.name}</span>.
          </p>
        )}
        {start.isError && start.error.name !== "AbortError" && (
          <p role="alert" className="text-critical">
            The exercise was not started. {start.error.message}
          </p>
        )}
        <Button
          disabled={blocker !== null || start.isPending}
          onClick={() => (runsActions ? setIsConfirming(true) : begin(false))}
        >
          {start.isPending ? "Starting…" : "Start exercise"}
        </Button>
        {isPlanning && (
          <div className="space-y-2">
            <p role="status" className="text-muted">
              Waiting for the AI model’s plan. This can take a few minutes, and nothing runs until
              the plan has been checked.
            </p>
            <Button onClick={() => waiting.current?.abort()}>Cancel</Button>
          </div>
        )}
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
            begin(true);
          }}
        />
      )}
    </Panel>
  );
}
