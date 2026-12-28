import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router";
import { isActive } from "@/features/exercises/labels";
import { api } from "@/services/api-client";
import type { ApprovalMode, ExerciseCommand, ExerciseDetail } from "@/types/api";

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

function useStoreExercise() {
  const client = useQueryClient();
  return async (exercise: ExerciseDetail) => {
    const queryKey = [...LIST, exercise.id];
    // A poll that began before the change would bring the old state back.
    await client.cancelQueries({ queryKey });
    client.setQueryData(queryKey, exercise);
    void client.invalidateQueries({ queryKey: LIST, exact: true });
  };
}

export function useStartExercise(scenarioId: string) {
  const store = useStoreExercise();
  const navigate = useNavigate();
  return useMutation({
    mutationFn: async (input: { mode: ApprovalMode; confirmed: boolean }) => {
      const { id } = await api.createExercise(scenarioId, input.mode);
      try {
        return await api.startExercise(id, input.confirmed);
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
