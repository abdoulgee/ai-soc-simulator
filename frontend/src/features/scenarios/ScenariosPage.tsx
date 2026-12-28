import { Link, useSearchParams } from "react-router";
import { Button } from "@/components/common/Button";
import { ErrorState } from "@/components/common/ErrorState";
import { CONTROL_CLASS, Field } from "@/components/common/Field";
import { PageHeader } from "@/components/common/PageHeader";
import { CATEGORIES, DIFFICULTIES, RISK_LEVELS, telemetryLabel } from "@/features/scenarios/labels";
import { useScenarios } from "@/features/scenarios/queries";
import type { ScenarioList, ScenarioSummary } from "@/types/api";

const DURATIONS: Record<string, string> = {
  "20": "Up to 20 minutes",
  "30": "Up to 30 minutes",
  "60": "Up to 1 hour",
};

const FILTERS: { name: string; label: string; options: Record<string, string> }[] = [
  { name: "difficulty", label: "Difficulty", options: DIFFICULTIES },
  { name: "category", label: "Category", options: CATEGORIES },
  {
    name: "telemetry",
    label: "Telemetry",
    options: {
      local: "Local telemetry",
      wazuh: "Wazuh telemetry",
      synthetic: "Synthetic telemetry",
    },
  },
  { name: "duration", label: "Duration", options: DURATIONS },
];

function hasTelemetry(scenario: ScenarioSummary, wanted: string): boolean {
  if (wanted === "synthetic") return scenario.telemetry_mode !== "native";
  return scenario.telemetry_sources.some((source) => source === wanted);
}

function matches(scenario: ScenarioSummary, filters: URLSearchParams): boolean {
  const wanted = (name: string, value: string) => !filters.get(name) || filters.get(name) === value;
  const duration = filters.get("duration");
  const telemetry = filters.get("telemetry");
  return (
    wanted("difficulty", scenario.difficulty) &&
    wanted("category", scenario.category) &&
    (!telemetry || hasTelemetry(scenario, telemetry)) &&
    (!duration || scenario.estimated_minutes <= Number(duration))
  );
}

function ScenarioRow({ scenario }: { scenario: ScenarioSummary }) {
  const facts = [
    ["Category", CATEGORIES[scenario.category]],
    ["Duration", `About ${scenario.estimated_minutes} minutes`],
    ["Telemetry", telemetryLabel(scenario.telemetry_mode, scenario.telemetry_sources)],
    ["Needs Wazuh", scenario.requires_wazuh ? "Yes" : "No"],
    ["Risk", RISK_LEVELS[scenario.risk_level]],
  ];
  return (
    <li className="relative grid gap-x-8 gap-y-4 p-4 hover:bg-elevated lg:grid-cols-[minmax(0,1fr)_18rem]">
      <div>
        <div className="flex flex-wrap items-baseline gap-x-3">
          <h2 className="text-base font-semibold">
            {/* The link covers the whole row. */}
            <Link to={`/scenarios/${scenario.id}`} className="after:absolute after:inset-0">
              {scenario.name}
            </Link>
          </h2>
          <span className="text-muted">{DIFFICULTIES[scenario.difficulty]}</span>
        </div>
        <p className="mt-1">{scenario.summary}</p>
        <h3 className="mt-3 text-muted">You will learn to</h3>
        <ul className="mt-1 list-disc space-y-0.5 pl-5 marker:text-muted">
          {scenario.objectives.map((objective) => (
            <li key={objective}>{objective}</li>
          ))}
        </ul>
      </div>
      <dl className="grid content-start gap-x-4 gap-y-1 self-start [grid-template-columns:auto_1fr]">
        {facts.map(([term, value]) => (
          <div key={term} className="contents">
            <dt className="text-muted">{term}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
    </li>
  );
}

function RejectedFiles({ rejected }: { rejected: ScenarioList["rejected"] }) {
  return (
    <section
      aria-labelledby="rejected-title"
      className="rounded border border-warning/50 bg-card px-4 py-3"
    >
      <h2 id="rejected-title" className="font-medium">
        Some scenario files contain mistakes and were left out
      </h2>
      <ul className="mt-2 space-y-2">
        {rejected.map(({ file, problems }) => (
          <li key={file}>
            <span className="font-mono text-[13px]">{file}</span>
            <ul className="list-disc pl-5 text-muted">
              {problems.map(({ location, message }) => (
                <li key={location + message}>{location ? `${location}: ${message}` : message}</li>
              ))}
            </ul>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function ScenariosPage() {
  const scenarios = useScenarios();
  const [filters, setFilters] = useSearchParams();
  const visible = scenarios.data?.items.filter((scenario) => matches(scenario, filters)) ?? [];

  function setFilter(name: string, value: string) {
    setFilters((current) => {
      const next = new URLSearchParams(current);
      if (value) next.set(name, value);
      else next.delete(name);
      return next;
    });
  }

  return (
    <>
      <PageHeader title="Scenarios" description="Choose a training exercise" />
      <div className="max-w-6xl space-y-4 p-6">
        {scenarios.isError ? (
          <ErrorState
            title="Scenarios could not be loaded"
            error={scenarios.error}
            onRetry={() => void scenarios.refetch()}
            isRetrying={scenarios.isFetching}
          />
        ) : scenarios.isPending ? (
          <p role="status" className="text-muted">
            Loading scenarios…
          </p>
        ) : (
          <>
            {scenarios.data.rejected.length > 0 && (
              <RejectedFiles rejected={scenarios.data.rejected} />
            )}
            <div
              role="group"
              aria-label="Filter scenarios"
              className="flex flex-wrap items-end gap-3"
            >
              {FILTERS.map(({ name, label, options }) => (
                <Field key={name} id={`filter-${name}`} label={label}>
                  {(props) => (
                    <select
                      {...props}
                      value={filters.get(name) ?? ""}
                      onChange={(event) => setFilter(name, event.target.value)}
                      className={CONTROL_CLASS}
                    >
                      <option value="">Any</option>
                      {Object.entries(options).map(([value, text]) => (
                        <option key={value} value={value}>
                          {text}
                        </option>
                      ))}
                    </select>
                  )}
                </Field>
              ))}
              {filters.size > 0 && (
                <Button onClick={() => setFilters(new URLSearchParams())}>Clear filters</Button>
              )}
              <p role="status" className="ml-auto py-1.5 text-muted">
                {visible.length} of {scenarios.data.items.length} scenarios
              </p>
            </div>
            {visible.length === 0 ? (
              <p className="rounded border border-line bg-card p-6">
                No scenarios match these filters.
              </p>
            ) : (
              <ul className="divide-y divide-line rounded border border-line bg-card">
                {visible.map((scenario) => (
                  <ScenarioRow key={scenario.id} scenario={scenario} />
                ))}
              </ul>
            )}
          </>
        )}
      </div>
    </>
  );
}
