import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, useSyncExternalStore } from "react";
import { DraftSaver } from "@/features/investigations/draft-saver";
import { api } from "@/services/api-client";
import type { Investigation } from "@/types/api";

const keyOf = (exerciseId: string) => ["exercises", exerciseId, "investigation"];

/** Saves that were still running when the page was left. Loading waits for them. */
const lastSaves = new Map<string, Promise<void>>();

export function useInvestigation(exerciseId: string) {
  return useQuery({
    queryKey: keyOf(exerciseId),
    queryFn: async ({ signal }) => {
      await lastSaves.get(exerciseId);
      return api.investigation(exerciseId, signal);
    },
    // The open draft is newer than anything a background refresh could bring.
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });
}

/** Exists only after submission, and never changes. */
export function useEvaluation(exerciseId: string) {
  return useQuery({
    queryKey: ["exercises", exerciseId, "evaluation"],
    queryFn: ({ signal }) => api.evaluation(exerciseId, signal),
    staleTime: Infinity,
  });
}

/** Must be used only with data that was loaded after the page was opened. */
export function useDraft(exerciseId: string, initial: Investigation) {
  const client = useQueryClient();
  const [saver] = useState(
    () =>
      new DraftSaver(initial, async (input) => {
        const saved = await api.saveInvestigation(exerciseId, input);
        if (input.revision === 0) {
          void client.invalidateQueries({ queryKey: ["exercises"], exact: true });
        }
        return saved;
      }),
  );
  const snapshot = useSyncExternalStore(saver.subscribe, saver.getSnapshot);

  // Leaving the page inside the application saves what is left.
  useEffect(
    () => () => {
      const saving = saver.flush().catch(() => undefined);
      lastSaves.set(exerciseId, saving);
      void saving.then(() => {
        if (lastSaves.get(exerciseId) === saving) lastSaves.delete(exerciseId);
      });
    },
    [saver, exerciseId],
  );

  // Closing the tab cannot wait for a request, so the browser asks first.
  const isSaved = snapshot.state === "saved";
  useEffect(() => {
    if (isSaved) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [isSaved]);

  return { saver, ...snapshot };
}

export function useSubmitInvestigation(exerciseId: string, saver: DraftSaver) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      await saver.flush();
      return api.submitInvestigation(exerciseId, saver.revision);
    },
    onSuccess: (submitted) => {
      client.setQueryData(keyOf(exerciseId), submitted);
      void client.invalidateQueries({ queryKey: ["exercises"], exact: true });
      void client.invalidateQueries({ queryKey: ["reports"] });
    },
  });
}
