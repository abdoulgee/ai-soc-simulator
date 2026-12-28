import type { EvidenceSource } from "@/types/api";

export interface EvidenceMarks {
  isMarked: (source: EvidenceSource, id: string) => boolean;
  toggle: (source: EvidenceSource, id: string) => void;
  isLocked: boolean;
}

interface Props {
  marks: EvidenceMarks;
  source: EvidenceSource;
  id: string;
  label: string;
}

export function EvidenceCheckbox({ marks, source, id, label }: Props) {
  return (
    <input
      type="checkbox"
      aria-label={`Mark as evidence: ${label}`}
      checked={marks.isMarked(source, id)}
      disabled={marks.isLocked}
      onChange={() => marks.toggle(source, id)}
      className="size-4 align-middle accent-accent"
    />
  );
}
