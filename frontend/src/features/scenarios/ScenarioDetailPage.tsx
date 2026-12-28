import type { ReactNode } from "react";
import { Link, useParams } from "react-router";
import { DefinitionList } from "@/components/common/DefinitionList";
import { ErrorState } from "@/components/common/ErrorState";
import { PageHeader } from "@/components/common/PageHeader";
import { Panel } from "@/components/common/Panel";
import { StatusIndicator } from "@/components/common/StatusIndicator";
import {
  CATEGORIES,
  DIFFICULTIES,
  RISK_LEVELS,
  TELEMETRY_MODES,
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
  if (!scenario.requires_wazuh) {
    return <p className="p-4">None. This exercise works without Wazuh.</p>;
  }
  return (
    <>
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

function Details({ scenario }: { scenario: ScenarioDetail }) {
  const mode = TELEMETRY_MODES[scenario.telemetry_mode];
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
            items={scenario.expected_evidence.map(({ source, description }) => (
              <>
                {description}{" "}
                <span className="text-muted">
                  ({source === "wazuh" ? "Wazuh telemetry" : "Synthetic telemetry"})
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
      </div>

      <div className="space-y-6">
        <div className="rounded border border-line bg-card p-4">
          <p className="font-medium">This exercise cannot be started yet.</p>
          <p className="mt-1 text-muted">
            Running exercises is planned for phase 4 of the roadmap.
          </p>
        </div>
        <Panel title="Overview">
          <DefinitionList
            items={[
              { term: "Difficulty", value: DIFFICULTIES[scenario.difficulty] },
              { term: "Category", value: CATEGORIES[scenario.category] },
              { term: "Duration", value: `About ${scenario.estimated_minutes} minutes` },
              { term: "Telemetry", value: `${mode.label}. ${mode.description}` },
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
                    {
                      term: "Permitted actions",
                      value: scenario.allowed_action_ids.join(", "),
                      mono: true,
                    },
                  ]
                : []),
              { term: "Cleanup", value: scenario.cleanup },
            ]}
          />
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
