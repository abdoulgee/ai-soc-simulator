import { type FormEvent, useState } from "react";
import { Button } from "@/components/common/Button";
import { CONTROL_CLASS, Field, TextField } from "@/components/common/Field";
import {
  type AlertFilters,
  TIME_RANGES,
  type TimeRange,
} from "@/features/alerts/useAlertFilters";

interface Props {
  filters: AlertFilters;
  onChange: (changes: Partial<AlertFilters>) => void;
}

export function AlertFilterBar({ filters, onChange }: Props) {
  const [text, setText] = useState(filters.text);
  const [agent, setAgent] = useState(filters.agent);
  const [rule, setRule] = useState(filters.rule);

  function submit(event: FormEvent) {
    event.preventDefault();
    onChange({ text: text.trim(), agent: agent.trim(), rule: rule.trim() });
  }

  return (
    <form onSubmit={submit} role="search" className="flex flex-wrap items-end gap-3">
      <Field id="filter-range" label="Time range">
        {(props) => (
          <select
            {...props}
            value={filters.range}
            onChange={(event) => onChange({ range: event.target.value as TimeRange })}
            className={CONTROL_CLASS}
          >
            {Object.entries(TIME_RANGES).map(([value, { label }]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        )}
      </Field>
      <TextField
        id="filter-text"
        label="Description contains"
        value={text}
        onChange={(event) => setText(event.target.value)}
        maxLength={200}
        className="w-56"
      />
      <TextField
        id="filter-agent"
        label="Agent name or ID"
        value={agent}
        onChange={(event) => setAgent(event.target.value)}
        maxLength={128}
        className="w-40"
      />
      <TextField
        id="filter-rule"
        label="Rule ID"
        value={rule}
        onChange={(event) => setRule(event.target.value)}
        pattern="\d{1,10}"
        title="Digits only"
        inputMode="numeric"
        className="w-24 font-mono"
      />
      <Button type="submit">Apply</Button>
      {(filters.text || filters.agent || filters.rule || filters.severity) && (
        <Button onClick={() => onChange({ text: "", agent: "", rule: "", severity: "" })}>
          Clear filters
        </Button>
      )}
    </form>
  );
}
