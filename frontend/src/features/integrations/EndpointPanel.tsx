import { type FormEvent, useState } from "react";
import { Button } from "@/components/common/Button";
import { ErrorState } from "@/components/common/ErrorState";
import { CONTROL_CLASS, Field } from "@/components/common/Field";
import { Panel } from "@/components/common/Panel";
import { useAgents, useChooseEndpoint, useEndpoint } from "@/features/integrations/queries";
import type { Agent, Endpoint } from "@/types/api";

function describe({ id, name, status, has_local_name: isLocal }: Agent): string {
  return `${name} (${id}, ${status.replaceAll("_", " ")})${isLocal ? " – same name as this computer" : ""}`;
}

function Form({ agents, chosen }: { agents: Agent[]; chosen: Endpoint["chosen"] }) {
  // The matching name is only a suggestion. Nothing is saved until the user confirms it.
  const suggested = agents.find((agent) => agent.has_local_name)?.id ?? "";
  const [selected, setSelected] = useState(chosen?.id ?? suggested);
  const choose = useChooseEndpoint();

  function submit(event: FormEvent) {
    event.preventDefault();
    choose.mutate(selected);
  }

  return (
    <form onSubmit={submit} className="space-y-3">
      <Field
        id="endpoint"
        label="Wazuh agent"
        hint="Exercises look for alerts from this agent only."
        error={choose.error?.message}
      >
        {(props) => (
          <select
            {...props}
            value={selected}
            onChange={(event) => setSelected(event.target.value)}
            className={CONTROL_CLASS}
          >
            <option value="">Choose an agent</option>
            {agents.map((agent) => (
              <option key={agent.id} value={agent.id}>
                {describe(agent)}
              </option>
            ))}
          </select>
        )}
      </Field>
      <div className="flex flex-wrap items-center gap-3">
        <Button type="submit" disabled={!selected || selected === chosen?.id || choose.isPending}>
          {choose.isPending ? "Saving…" : "This is my computer"}
        </Button>
        <p role="status" className="text-muted">
          {chosen ? `Chosen: ${chosen.name}` : "No agent is chosen yet."}
        </p>
      </div>
    </form>
  );
}

export function EndpointPanel() {
  const agents = useAgents(true);
  const endpoint = useEndpoint();
  const failed = agents.isError ? agents : endpoint.isError ? endpoint : null;
  return (
    <Panel title="This computer">
      <div className="max-w-xl space-y-3 p-4">
        <p className="text-muted">
          Some exercises act on this computer. Choose the Wazuh agent that is installed here, so
          their alerts can be found.
        </p>
        {failed ? (
          <ErrorState
            title="Agents could not be loaded"
            error={failed.error}
            onRetry={() => void failed.refetch()}
            isRetrying={failed.isFetching}
          />
        ) : agents.data && endpoint.data ? (
          <Form agents={agents.data} chosen={endpoint.data.chosen} />
        ) : (
          <p role="status" className="text-muted">
            Loading agents…
          </p>
        )}
      </div>
    </Panel>
  );
}
