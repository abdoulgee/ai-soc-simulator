export interface Definition {
  term: string;
  value: string;
  mono?: boolean;
}

export function DefinitionList({ items }: { items: Definition[] }) {
  return (
    <dl className="divide-y divide-line">
      {items.map(({ term, value, mono }) => (
        <div key={term} className="grid gap-x-4 px-4 py-2.5 sm:grid-cols-[11rem_1fr]">
          <dt className="text-muted">{term}</dt>
          <dd className={mono ? "font-mono text-[13px] wrap-anywhere" : undefined}>{value}</dd>
        </div>
      ))}
    </dl>
  );
}
