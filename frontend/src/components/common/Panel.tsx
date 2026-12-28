import { type ReactNode, useId } from "react";

export function Panel({ title, children }: { title: string; children: ReactNode }) {
  const id = useId();
  return (
    <section aria-labelledby={id} className="rounded border border-line bg-card">
      <h2 id={id} className="border-b border-line px-4 py-2.5 font-medium">
        {title}
      </h2>
      {children}
    </section>
  );
}
