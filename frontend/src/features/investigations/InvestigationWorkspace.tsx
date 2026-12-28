import { useState } from "react";
import { Link, useSearchParams } from "react-router";
import { Button } from "@/components/common/Button";
import { ErrorState } from "@/components/common/ErrorState";
import type { EvidenceMarks } from "@/features/exercises/EvidenceCheckbox";
import { RelatedAlerts } from "@/features/exercises/RelatedAlerts";
import { SyntheticRecords } from "@/features/exercises/SyntheticRecords";
import type { DraftSnapshot } from "@/features/investigations/draft-saver";
import { Findings, isAnswered } from "@/features/investigations/Findings";
import { MarkedEvidence } from "@/features/investigations/MarkedEvidence";
import { EMPTY_EDITOR, type NoteEditor, Notes } from "@/features/investigations/Notes";
import { useDraft, useInvestigation } from "@/features/investigations/queries";
import { Results } from "@/features/investigations/Results";
import { Submission } from "@/features/investigations/Submission";
import { ApiError } from "@/services/api-client";
import type { ExerciseDetail, Investigation } from "@/types/api";

function Telemetry({ exercise, marks }: { exercise: ExerciseDetail; marks?: EvidenceMarks }) {
  return (
    <>
      {exercise.synthetic_records.length > 0 && (
        <SyntheticRecords records={exercise.synthetic_records} marks={marks} />
      )}
      {exercise.telemetry_source && (
        <RelatedAlerts exerciseId={exercise.id} source={exercise.telemetry_source} marks={marks} />
      )}
    </>
  );
}

interface SaveStatusProps extends Omit<DraftSnapshot, "work"> {
  onRetry: () => void;
  onReload: () => void;
}

function SaveStatus({ state, error, onRetry, onReload }: SaveStatusProps) {
  if (state !== "failed") {
    return (
      <p role="status" className="text-muted">
        {state === "saved" ? "All changes saved" : "Saving…"}
      </p>
    );
  }
  // Trying again cannot help when the saved version has moved on.
  const isOutdated =
    error instanceof ApiError && ["revision_conflict", "already_submitted"].includes(error.code);
  return (
    <div role="alert" className="flex flex-wrap items-center gap-3">
      <p>
        <span className="font-medium text-critical">Not saved.</span> {error?.message}
        {isOutdated && " Copy any new text first, because reloading replaces it."}
      </p>
      <Button onClick={isOutdated ? onReload : onRetry}>
        {isOutdated ? "Load the saved version" : "Try again"}
      </Button>
    </div>
  );
}

type View = "results" | "evidence" | "notes" | "findings" | "submit";

const OPEN_VIEWS: View[] = ["evidence", "notes", "findings", "submit"];
const SUBMITTED_VIEWS: View[] = ["results", "evidence", "notes", "findings"];

interface LoadedProps {
  exercise: ExerciseDetail;
  initial: Investigation;
  /** Loads the saved version. Calls `discard` only when that worked. */
  onReload: (discard: () => void) => void;
}

function Loaded({ exercise, initial, onReload }: LoadedProps) {
  const { saver, work, state, error } = useDraft(exercise.id, initial);
  const [editor, setEditor] = useState<NoteEditor>(EMPTY_EDITOR);
  const [params] = useSearchParams();
  const isLocked = initial.status === "submitted";
  const views = isLocked ? SUBMITTED_VIEWS : OPEN_VIEWS;
  const requested = params.get("view") as View;
  const view = views.includes(requested) ? requested : views[0];

  const marks: EvidenceMarks = {
    isLocked,
    isMarked: (source, id) =>
      work.evidence.some((link) => link.source === source && link.id === id),
    toggle: (source, id) =>
      saver.change(({ evidence }) => {
        const others = evidence.filter((link) => link.source !== source || link.id !== id);
        const wasMarked = others.length < evidence.length;
        return { evidence: wasMarked ? others : [...evidence, { source, id, comment: "" }] };
      }),
  };
  const answered = initial.tasks.filter((task) => isAnswered(work.answers[task.id])).length;
  const labels: Record<View, string> = {
    results: "Results",
    evidence: `Evidence (${work.evidence.length})`,
    notes: `Notes (${work.notes.length})`,
    findings: `Findings (${answered} of ${initial.tasks.length})`,
    submit: "Submit",
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-b border-line">
        <nav aria-label="Investigation" className="flex flex-wrap gap-x-5">
          {views.map((item) => (
            <Link
              key={item}
              to={{ search: `?view=${item}` }}
              replace
              preventScrollReset
              aria-current={view === item ? "page" : undefined}
              className="-mb-px border-b-2 border-transparent py-2 text-muted hover:text-ink aria-[current]:border-accent aria-[current]:font-medium aria-[current]:text-ink"
            >
              {labels[item]}
            </Link>
          ))}
        </nav>
        {!isLocked && (
          <SaveStatus
            state={state}
            error={error}
            onRetry={() => void saver.flush().catch(() => undefined)}
            onReload={() => onReload(saver.discard)}
          />
        )}
      </div>

      {view === "results" && initial.submitted_at && (
        <Results exerciseId={exercise.id} submittedAt={initial.submitted_at} />
      )}
      {view === "evidence" && (
        <>
          <Telemetry exercise={exercise} marks={marks} />
          <MarkedEvidence
            evidence={work.evidence}
            records={exercise.synthetic_records}
            exerciseId={exercise.id}
            hasAlerts={exercise.telemetry_source !== null}
            marks={marks}
            onComment={({ source, id }, comment) =>
              saver.change(({ evidence }) => ({
                evidence: evidence.map((link) =>
                  link.source === source && link.id === id ? { ...link, comment } : link,
                ),
              }))
            }
          />
        </>
      )}
      {view === "notes" && (
        <Notes
          notes={work.notes}
          editor={editor}
          isLocked={isLocked}
          onEditor={setEditor}
          onChange={(update) => saver.change(({ notes }) => ({ notes: update(notes) }))}
        />
      )}
      {view === "findings" && (
        <Findings
          tasks={initial.tasks}
          work={work}
          isLocked={isLocked}
          onAnswer={(taskId, answer) =>
            saver.change(({ answers }) => ({ answers: { ...answers, [taskId]: answer } }))
          }
          onAffectedSystems={(value) => saver.change(() => ({ affected_systems: value }))}
        />
      )}
      {view === "submit" && (
        <Submission
          exerciseId={exercise.id}
          status={exercise.status}
          tasks={initial.tasks}
          work={work}
          saver={saver}
        />
      )}
    </div>
  );
}

export function InvestigationWorkspace({ exercise }: { exercise: ExerciseDetail }) {
  const investigation = useInvestigation(exercise.id);
  const [reloads, setReloads] = useState(0);

  async function reload(discard: () => void) {
    const { isSuccess } = await investigation.refetch();
    if (!isSuccess) return;
    discard();
    setReloads((count) => count + 1);
  }

  // An older copy could have an outdated revision, so wait for the current one.
  if (investigation.data && investigation.isFetchedAfterMount) {
    const { status } = investigation.data;
    return (
      <Loaded
        // A new key starts again from the loaded data.
        key={`${status === "submitted" ? "submitted" : "draft"}-${reloads}`}
        exercise={exercise}
        initial={investigation.data}
        onReload={(discard) => void reload(discard)}
      />
    );
  }
  if (!investigation.isError) {
    return (
      <p role="status" className="text-muted">
        Loading your investigation…
      </p>
    );
  }
  // The records stay readable when the investigation is unavailable.
  return (
    <>
      <ErrorState
        title="Your investigation could not be loaded"
        error={investigation.error}
        onRetry={() => void investigation.refetch()}
        isRetrying={investigation.isFetching}
      />
      <Telemetry exercise={exercise} />
    </>
  );
}
