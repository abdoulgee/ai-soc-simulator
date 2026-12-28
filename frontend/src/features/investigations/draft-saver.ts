import type { Investigation, InvestigationInput, InvestigationWork } from "@/types/api";

export type SaveState = "saved" | "waiting" | "saving" | "failed";

export interface DraftSnapshot {
  work: InvestigationWork;
  state: SaveState;
  error: Error | null;
}

type Save = (input: InvestigationInput) => Promise<Investigation>;

const DELAY_MS = 800;

/**
 * Keeps the analyst's work and saves it shortly after each change. Requests never overlap, and
 * changes made during a request are sent right after it, so nothing is lost or overwritten.
 */
export class DraftSaver {
  revision: number;
  private snapshot: DraftSnapshot;
  private readonly listeners = new Set<() => void>();
  private timer: ReturnType<typeof setTimeout> | undefined;
  private running: Promise<void> | null = null;
  private isDirty = false;

  constructor(
    initial: Investigation,
    private readonly save: Save,
  ) {
    const { answers, evidence, notes, affected_systems } = initial;
    this.revision = initial.revision;
    this.snapshot = {
      work: { answers, evidence, notes, affected_systems },
      state: "saved",
      error: null,
    };
  }

  subscribe = (listener: () => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  getSnapshot = () => this.snapshot;

  change = (update: (work: InvestigationWork) => Partial<InvestigationWork>) => {
    const { work } = this.snapshot;
    this.isDirty = true;
    this.set({ work: { ...work, ...update(work) }, state: "waiting" });
    clearTimeout(this.timer);
    // A failure is shown through the snapshot.
    this.timer = setTimeout(() => void this.flush().catch(() => undefined), DELAY_MS);
  };

  /** Save everything now. Rejects when that is not possible. */
  flush = async (): Promise<void> => {
    clearTimeout(this.timer);
    while (this.running || this.isDirty) {
      this.running ??= this.send().finally(() => {
        this.running = null;
      });
      await this.running;
    }
  };

  /** Forget unsaved changes, because the saved version replaces them. */
  discard = () => {
    clearTimeout(this.timer);
    this.isDirty = false;
  };

  private async send() {
    const { work } = this.snapshot;
    this.isDirty = false;
    this.set({ state: "saving", error: null });
    try {
      const saved = await this.save({
        ...work,
        notes: work.notes.map(({ id, kind, text }) => ({ id, kind, text })),
        revision: this.revision,
      });
      this.revision = saved.revision;
      this.set({ state: this.isDirty ? "waiting" : "saved" });
    } catch (error) {
      this.isDirty = true;
      this.set({ state: "failed", error: error as Error });
      throw error;
    }
  }

  private set(changes: Partial<DraftSnapshot>) {
    this.snapshot = { ...this.snapshot, ...changes };
    for (const listener of this.listeners) listener();
  }
}
