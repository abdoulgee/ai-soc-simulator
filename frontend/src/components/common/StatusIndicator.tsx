import { CircleCheck, CircleDashed, CircleX, TriangleAlert } from "lucide-react";

export type StatusTone = "success" | "warning" | "critical" | "neutral";

const TONES = {
  success: { icon: CircleCheck, className: "text-success" },
  warning: { icon: TriangleAlert, className: "text-warning" },
  critical: { icon: CircleX, className: "text-critical" },
  neutral: { icon: CircleDashed, className: "text-muted" },
};

/** Status is always shown by icon shape and text, never by colour alone. */
export function StatusIndicator({ tone, label }: { tone: StatusTone; label: string }) {
  const { icon: Icon, className } = TONES[tone];
  return (
    <span className="inline-flex items-center gap-1.5 align-bottom whitespace-nowrap">
      <Icon aria-hidden className={`size-4 shrink-0 ${className}`} />
      {label}
    </span>
  );
}
