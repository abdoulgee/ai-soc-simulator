import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router";
import { isActive } from "@/features/exercises/labels";
import { api } from "@/services/api-client";
import type {
  ApprovalMode,
  ExerciseAlerts,
  ExerciseCommand,
  ExerciseDetail,
  PlannedBy,
  TelemetrySource,
} from "@/types/api";

const LIST = ["exercises"];

export function useExercises() {
  return useQuery({
    queryKey: LIST,
    queryFn: ({ signal }) => api.exercises(signal),
    refetchInterval: ({ state }) =>
      state.data?.some((exercise) => isActive(exercise.status)) ? 3_000 : false,
  });
}

export function useExercise(id: string) {
  return useQuery({
    queryKey: [...LIST, id],
    queryFn: ({ signal }) => api.exercise(id, signal),
    refetchInterval: ({ state }) => (state.data && isActive(state.data.status) ? 1_000 : false),
  });
}

interface AlertSearch {
  alerts: ExerciseAlerts;
  /** Set when Wazuh could not be searched. The alerts found earlier are still valid. */
  error: Error | null;
}

/** Stored alerts, plus a new search in Wazuh while more alerts can still arrive. */
export function useExerciseAlerts(id: string) {
  return useQuery({
    queryKey: [...LIST, id, "alerts"],
    queryFn: async ({ signal }): Promise<AlertSearch> => {
      const alerts = await api.exerciseAlerts(id, signal);
      if (alerts.origin === "local") return { alerts, error: null };
      const { checked_at: checked, window_end: end } = alerts;
      const isFinal = checked !== null && Date.parse(checked) >= Date.parse(end);
      if (isFinal) return { alerts, error: null };
      try {
        return { alerts: await api.refreshExerciseAlerts(id, signal), error: null };
      } catch (error) {
        signal.throwIfAborted();
        return { alerts, error: error instanceof Error ? error : new Error(String(error)) };
      }
    },
    refetchInterval: ({ state }) => {
      const alerts = state.data?.alerts;
      if (!alerts?.is_open) return false;
      return alerts.origin === "local" ? 2_000 : 15_000;
    },
  });
}

export function useSearchAlertsAgain(id: string) {
  const client = useQueryClient();
  const queryKey = [...LIST, id, "alerts"];
  return useMutation({
    mutationFn: async () => {
      await client.cancelQueries({ queryKey });
      return api.refreshExerciseAlerts(id);
    },
    onSuccess: (alerts) => client.setQueryData<AlertSearch>(queryKey, { alerts, error: null }),
  });
}

function useStoreExercise() {
  const client = useQueryClient();
  return async (exercise: ExerciseDetail) => {
    const queryKey = [...LIST, exercise.id];
    // A poll that began before the change would bring the old state back.
    await client.cancelQueries({ queryKey, exact: true });
    client.setQueryData(queryKey, exercise);
    void client.invalidateQueries({ queryKey: LIST, exact: true });
  };
}

interface StartInput {
  mode: ApprovalMode;
  plannedBy: PlannedBy;
  source?: TelemetrySource;
  confirmed: boolean;
  /** Gives up waiting for the AI plan, which discards the exercise. */
  signal?: AbortSignal;
}

export function useStartExercise(scenarioId: string) {
  const store = useStoreExercise();
  const navigate = useNavigate();
  return useMutation({
    mutationFn: async ({ mode, plannedBy, source, confirmed, signal }: StartInput) => {
      const { id } = await api.createExercise(scenarioId, mode, plannedBy, source);
      try {
        return await api.startExercise(id, confirmed, plannedBy, signal);
      } catch (error) {
        // Also stops it if it did start but the reply was lost.
        await api.controlExercise(id, "stop").catch(() => undefined);
        throw error;
      }
    },
    onSuccess: async (exercise) => {
      await store(exercise);
      await navigate(`/exercises/${exercise.id}`);
    },
  });
}

export function useControlExercise(id: string) {
  const client = useQueryClient();
  const store = useStoreExercise();
  return useMutation({
    mutationFn: (command: ExerciseCommand) => api.controlExercise(id, command),
    onSuccess: store,
    onError: () => client.invalidateQueries({ queryKey: [...LIST, id] }),
  });
}

export function useDecideAction(id: string) {
  const client = useQueryClient();
  const store = useStoreExercise();
  return useMutation({
    mutationFn: (input: { actionId: number; decision: "approve" | "reject" }) =>
      api.decideAction(id, input.actionId, input.decision),
    onSuccess: store,
    onError: () => client.invalidateQueries({ queryKey: [...LIST, id] }),
  });
}
