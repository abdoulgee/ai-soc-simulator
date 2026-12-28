import type { Severity } from "@/types/api";

export const SEVERITY_STYLES: Record<Severity, { label: string; bar: string }> = {
  critical: { label: "Critical", bar: "bg-critical" },
  high: { label: "High", bar: "bg-warning" },
  medium: { label: "Medium", bar: "bg-accent" },
  low: { label: "Low", bar: "bg-muted" },
};

interface Props {
  severity: Severity | null;
  level?: number | null;
}

export function SeverityBadge({ severity, level }: Props) {
  if (!severity) return <span className="text-muted">Unknown</span>;
  const { label, bar } = SEVERITY_STYLES[severity];
  return (
    <span className="inline-flex items-center gap-2 whitespace-nowrap">
      <span aria-hidden className={`h-3.5 w-1 rounded-sm ${bar}`} />
      {label}
      {level != null && (
        <span className="font-mono text-xs text-muted" title={`Rule level ${level}`}>
          {level}
        </span>
      )}
    </span>
  );
}
