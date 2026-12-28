import type { ReactNode } from "react";
import { Link, useParams } from "react-router";
import { DefinitionList } from "@/components/common/DefinitionList";
import { ErrorState } from "@/components/common/ErrorState";
import { PageHeader } from "@/components/common/PageHeader";
import { Panel } from "@/components/common/Panel";
import { StatusIndicator } from "@/components/common/StatusIndicator";
import { ExerciseTable } from "@/features/exercises/ExerciseTable";
import { useExercises } from "@/features/exercises/queries";
import { StartExercise } from "@/features/exercises/StartExercise";
import {
  CATEGORIES,
  DIFFICULTIES,
  RISK_LEVELS,
  SOURCES,
  telemetryDescription,
  telemetryLabel,
} from "@/features/scenarios/labels";
import { useScenario } from "@/features/scenarios/queries";
import { useSystemStatus } from "@/features/system/queries";
import { ApiError } from "@/services/api-client";
import type { ScenarioDetail } from "@/types/api";

function List({ items }: { items: ReactNode[] }) {
  return (
    <ul className="list-disc space-y-1.5 p-4 pl-9 marker:text-muted">
      {items.map((item, index) => (
        <li key={index}>{item}</li>
      ))}
    </ul>
  );
}

function Requirements({ scenario }: { scenario: ScenarioDetail }) {
  const { wazuhManager, wazuhIndexer } = useSystemStatus();
  const sources = scenario.telemetry_sources;
  if (!sources.includes("wazuh")) {
    return <p className="p-4">None. This exercise works without Wazuh.</p>;
  }
  return (
    <>
      {sources.includes("local") && (
        <div className="border-b border-line">
          {scenario.local_setup.length > 0 ? (
            <>
              <p className="px-4 pt-4 text-muted">With local telemetry:</p>
              <List items={scenario.local_setup} />
            </>
          ) : (
            <p className="p-4">None with local telemetry.</p>
          )}
          <p className="px-4 pb-4">The rest is needed only if you choose Wazuh telemetry.</p>
        </div>
      )}
      <div className="space-y-2 border-b border-line p-4">
        <div className="flex justify-between gap-3">
          Wazuh Manager <StatusIndicator {...wazuhManager} />
        </div>
        <div className="flex justify-between gap-3">
          Wazuh Indexer <StatusIndicator {...wazuhIndexer} />
        </div>
        <Link to="/integrations" className="inline-block underline underline-offset-2">
          Open Integrations
        </Link>
      </div>
      <p className="px-4 pt-4 text-muted">
        Check these yourself. The application cannot confirm them yet.
      </p>
      <List items={[...scenario.setup, ...scenario.required_wazuh_sources]} />
    </>
  );
}

/** Nothing is shown before the first exercise. Errors are reported on the Exercises page. */
function History({ scenarioId }: { scenarioId: string }) {
  const own = useExercises().data?.filter((exercise) => exercise.scenario_id === scenarioId);
  if (!own?.length) return null;
  return (
    <Panel title="Your exercises with this scenario">
      <ExerciseTable exercises={own} />
    </Panel>
  );
}

function Details({ scenario }: { scenario: ScenarioDetail }) {
  const { telemetry_mode: mode, telemetry_sources: detectors } = scenario;
  const runsActions = scenario.maximum_actions > 0;
  return (
    <div className="grid max-w-7xl items-start gap-6 p-6 lg:grid-cols-[minmax(0,1fr)_24rem]">
      <div className="space-y-6">
        <p className="max-w-prose text-base">{scenario.description}</p>
        <Panel title="Learning objectives">
          <List items={scenario.objectives} />
        </Panel>
        <Panel title="Evidence to look for">
          <List
            items={scenario.expected_evidence.map(({ sources, description }) => (
              <>
                {description}{" "}
                <span className="text-muted">
                  ({sources.map((source) => SOURCES[source]).join(" or ")} telemetry)
                </span>
              </>
            ))}
          />
        </Panel>
        <Panel title="Questions you will answer">
          <ol className="list-decimal space-y-1.5 p-4 pl-9 marker:text-muted">
            {scenario.tasks.map((task) => (
              <li key={task.id}>{task.prompt}</li>
            ))}
          </ol>
        </Panel>
        <History scenarioId={scenario.id} />
      </div>

      <div className="space-y-6">
        <StartExercise scenario={scenario} />
        <Panel title="Overview">
          <DefinitionList
            items={[
              { term: "Difficulty", value: DIFFICULTIES[scenario.difficulty] },
              { term: "Category", value: CATEGORIES[scenario.category] },
              { term: "Duration", value: `About ${scenario.estimated_minutes} minutes` },
              {
                term: "Telemetry",
                value: `${telemetryLabel(mode, detectors)}. ${telemetryDescription(mode, detectors)}`,
              },
              { term: "Version", value: String(scenario.version), mono: true },
            ]}
          />
        </Panel>
        <Panel title="Safety">
          <DefinitionList
            items={[
              { term: "Risk", value: RISK_LEVELS[scenario.risk_level] },
              ...(runsActions
                ? [
                    {
                      term: "Limits",
                      value: `${scenario.maximum_actions} actions, ${Math.round(scenario.maximum_duration_seconds / 60)} minutes`,
                    },
                  ]
                : []),
              { term: "Cleanup", value: scenario.cleanup },
            ]}
          />
          {runsActions && (
            <div className="border-t border-line px-4 pt-3">
              <h3 className="text-muted">Permitted actions</h3>
              <ul className="space-y-2 py-2">
                {scenario.permitted_actions.map((action) => (
                  <li key={action.id}>
                    {action.description}
                    <span className="block font-mono text-xs text-muted">{action.id}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
          <div className="border-t border-line">
            <List items={scenario.safety_notes} />
          </div>
        </Panel>
        <Panel title="Requirements">
          <Requirements scenario={scenario} />
        </Panel>
      </div>
    </div>
  );
}

export function ScenarioDetailPage() {
  const { id = "" } = useParams();
  const scenario = useScenario(id);
  const isMissing = scenario.error instanceof ApiError && scenario.error.code === "not_found";

  return (
    <>
      <PageHeader
        title={scenario.data?.name ?? (isMissing ? "Scenario not found" : "Scenario")}
        description={scenario.data?.summary}
      >
        <Link to="/scenarios" className="underline underline-offset-2">
          All scenarios
        </Link>
      </PageHeader>
      {isMissing ? (
        <p className="p-6">This scenario does not exist, or its file contains a mistake.</p>
      ) : scenario.isError ? (
        <div className="max-w-5xl p-6">
          <ErrorState
            title="Scenario could not be loaded"
            error={scenario.error}
            onRetry={() => void scenario.refetch()}
            isRetrying={scenario.isFetching}
          />
        </div>
      ) : scenario.isPending ? (
        <p role="status" className="p-6 text-muted">
          Loading scenario…
        </p>
      ) : (
        <Details scenario={scenario.data} />
      )}
    </>
  );
}
