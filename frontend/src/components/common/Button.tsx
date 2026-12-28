import type { ComponentProps } from "react";

interface Props extends ComponentProps<"button"> {
  /** For actions that stop or delete something. */
  danger?: boolean;
}

export function Button({ className = "", danger = false, ...props }: Props) {
  const border = danger
    ? "border-critical text-critical hover:bg-critical/10"
    : "border-line hover:border-muted";
  return (
    <button
      type="button"
      className={`rounded border bg-elevated px-3 py-1.5 font-medium disabled:cursor-not-allowed disabled:opacity-60 ${border} ${className}`}
      {...props}
    />
  );
}
