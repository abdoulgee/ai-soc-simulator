import { type ReactNode, useEffect, useId, useRef } from "react";
import { Button } from "@/components/common/Button";

interface Props {
  title: string;
  message: ReactNode;
  confirmLabel: string;
  /** Off for a choice that destroys nothing. */
  destructive?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

/** A modal confirmation. The native dialog element traps focus and closes on Escape. */
export function ConfirmDialog({
  title,
  message,
  confirmLabel,
  destructive = true,
  onConfirm,
  onCancel,
}: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const id = useId();

  useEffect(() => {
    const dialog = ref.current;
    dialog?.showModal();
    return () => dialog?.close();
  }, []);

  return (
    <dialog
      ref={ref}
      aria-labelledby={`${id}-title`}
      aria-describedby={`${id}-message`}
      onCancel={(event) => {
        event.preventDefault();
        onCancel();
      }}
      className="m-auto max-w-md rounded border border-line bg-card p-5 text-ink backdrop:bg-black/60"
    >
      <h2 id={`${id}-title`} className="text-base font-semibold">
        {title}
      </h2>
      <div id={`${id}-message`} className="mt-2 text-muted">
        {message}
      </div>
      <div className="mt-5 flex justify-end gap-2">
        <Button autoFocus onClick={onCancel}>
          Cancel
        </Button>
        <Button onClick={onConfirm} danger={destructive}>
          {confirmLabel}
        </Button>
      </div>
    </dialog>
  );
}
