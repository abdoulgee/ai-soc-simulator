import { type FormEvent, useId } from "react";
import { Button } from "@/components/common/Button";
import { CONTROL_CLASS, Field } from "@/components/common/Field";
import { Panel } from "@/components/common/Panel";
import type { Note } from "@/types/api";
import { formatDateTime } from "@/utils/format";

const KINDS: Record<Note["kind"], { label: string; hint: string }> = {
  observation: { label: "Observation", hint: "Something the records show." },
  hypothesis: { label: "Hypothesis", hint: "An explanation you still have to test." },
};

/** The note being written or edited. Kept by the parent, so changing the view does not lose it. */
export interface NoteEditor {
  id: string | null;
  kind: Note["kind"];
  text: string;
}
export const EMPTY_EDITOR: NoteEditor = { id: null, kind: "observation", text: "" };

interface Props {
  notes: Note[];
  editor: NoteEditor;
  isLocked: boolean;
  onEditor: (editor: NoteEditor) => void;
  onChange: (update: (notes: Note[]) => Note[]) => void;
}

export function Notes({ notes, editor, isLocked, onEditor, onChange }: Props) {
  const id = useId();

  function submit(event: FormEvent) {
    event.preventDefault();
    const { kind } = editor;
    const text = editor.text.trim();
    if (!text) return;
    if (editor.id) {
      onChange((all) => all.map((n) => (n.id === editor.id ? { ...n, kind, text } : n)));
    } else {
      const note = { id: crypto.randomUUID(), kind, text, created_at: new Date().toISOString() };
      onChange((all) => [...all, note]);
    }
    onEditor({ ...EMPTY_EDITOR, kind });
  }

  function remove(note: Note) {
    onChange((all) => all.filter((item) => item.id !== note.id));
    if (editor.id === note.id) onEditor(EMPTY_EDITOR);
  }

  return (
    <div className="space-y-6">
      {!isLocked && (
        <Panel title={editor.id ? "Edit note" : "New note"}>
          <form onSubmit={submit} className="space-y-3 p-4">
            <Field id={`${id}-kind`} label="Kind" hint={KINDS[editor.kind].hint}>
              {(props) => (
                <select
                  {...props}
                  value={editor.kind}
                  onChange={(event) =>
                    onEditor({ ...editor, kind: event.target.value as Note["kind"] })
                  }
                  className={`${CONTROL_CLASS} max-w-60`}
                >
                  {Object.entries(KINDS).map(([value, { label }]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            <Field id={`${id}-text`} label="Note">
              {(props) => (
                <textarea
                  {...props}
                  rows={4}
                  maxLength={4_000}
                  value={editor.text}
                  onChange={(event) => onEditor({ ...editor, text: event.target.value })}
                  className={CONTROL_CLASS}
                />
              )}
            </Field>
            <div className="flex gap-2">
              <Button
                type="submit"
                disabled={!editor.text.trim() || (!editor.id && notes.length >= 100)}
              >
                {editor.id ? "Save note" : "Add note"}
              </Button>
              {editor.id && <Button onClick={() => onEditor(EMPTY_EDITOR)}>Cancel</Button>}
            </div>
          </form>
        </Panel>
      )}
      <Panel title={`Notes (${notes.length})`}>
        {notes.length === 0 ? (
          <p className="p-4 text-muted">No notes yet.</p>
        ) : (
          <ul className="divide-y divide-line">
            {notes.map((note) => (
              <li key={note.id} className="space-y-1 px-4 py-3">
                <div className="flex flex-wrap items-baseline justify-between gap-x-4">
                  <p className="font-medium">{KINDS[note.kind].label}</p>
                  <p className="font-mono text-[13px] text-muted">
                    {formatDateTime(note.created_at)}
                  </p>
                </div>
                <p className="max-w-prose break-words whitespace-pre-wrap">{note.text}</p>
                {!isLocked && (
                  <div className="flex gap-2 pt-1">
                    <Button
                      onClick={() => onEditor({ id: note.id, kind: note.kind, text: note.text })}
                    >
                      Edit
                    </Button>
                    <Button onClick={() => remove(note)}>Delete</Button>
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </Panel>
    </div>
  );
}
