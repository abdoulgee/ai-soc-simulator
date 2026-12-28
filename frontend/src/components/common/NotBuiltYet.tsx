import { PageHeader } from "@/components/common/PageHeader";

interface Props {
  title: string;
  purpose: string;
  phase: number;
}

/** Shown for sections on the roadmap. States the gap plainly instead of showing sample data. */
export function NotBuiltYet({ title, purpose, phase }: Props) {
  return (
    <>
      <PageHeader title={title} />
      <div className="max-w-xl p-6">
        <p className="font-medium">This section is not available yet.</p>
        <p className="mt-1 text-muted">{purpose}</p>
        <p className="mt-1 text-muted">It is planned for phase {phase} of the roadmap.</p>
      </div>
    </>
  );
}
