import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/services/api-client";
import type { AiProviderInput } from "@/types/api";

const SETTINGS = ["ai-settings"];

export function useAiSettings() {
  return useQuery({ queryKey: SETTINGS, queryFn: ({ signal }) => api.aiSettings(signal) });
}

/** Asks the provider, so it is enabled only after the user started a check. */
export function useAiModels(enabled: boolean) {
  return useQuery({
    queryKey: [...SETTINGS, "models"],
    queryFn: ({ signal }) => api.aiModels(signal),
    enabled,
    retry: false,
  });
}

function useRefreshSettings() {
  const client = useQueryClient();
  return () =>
    Promise.all([
      client.invalidateQueries({ queryKey: SETTINGS }),
      client.invalidateQueries({ queryKey: ["system-info"] }),
    ]);
}

export function useSaveAiProvider() {
  return useMutation({
    mutationFn: (input: AiProviderInput) => api.saveAiProvider(input),
    onSuccess: useRefreshSettings(),
  });
}

export function useTestAiProvider() {
  return useMutation({ mutationFn: api.testAiProvider, onSettled: useRefreshSettings() });
}

export function useEnableAiProvider() {
  return useMutation({
    mutationFn: (enabled: boolean) => api.enableAiProvider(enabled),
    onSuccess: useRefreshSettings(),
  });
}

export function useDeleteAiProvider() {
  return useMutation({ mutationFn: api.deleteAiProvider, onSuccess: useRefreshSettings() });
}

const coachingKey = (exerciseId: string) => ["exercises", exerciseId, "coaching"];

/** The stored explanation, or null. This never asks the AI provider. */
export function useCoaching(exerciseId: string) {
  return useQuery({
    queryKey: coachingKey(exerciseId),
    queryFn: ({ signal }) => api.coaching(exerciseId, signal),
    staleTime: Infinity,
  });
}

export function useCreateCoaching(exerciseId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationKey: coachingKey(exerciseId),
    mutationFn: () => api.createCoaching(exerciseId),
    onSuccess: (coaching) => {
      client.setQueryData(coachingKey(exerciseId), coaching);
      void client.invalidateQueries({ queryKey: ["reports", exerciseId] });
    },
  });
}
