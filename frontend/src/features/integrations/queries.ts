import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/services/api-client";
import type { ConnectionInput, ConnectionKind } from "@/types/api";

export function useConnections() {
  return useQuery({
    queryKey: ["connections"],
    queryFn: ({ signal }) => api.connections(signal),
  });
}

/** Connection changes affect the status shown everywhere, and which alerts can be read. */
function useRefreshConnections() {
  const queryClient = useQueryClient();
  return () => {
    void queryClient.invalidateQueries({ queryKey: ["alerts"] });
    return Promise.all([
      queryClient.invalidateQueries({ queryKey: ["connections"] }),
      queryClient.invalidateQueries({ queryKey: ["system-info"] }),
    ]);
  };
}

export function useSaveConnection(kind: ConnectionKind) {
  return useMutation({
    mutationFn: (input: ConnectionInput) => api.saveConnection(kind, input),
    onSuccess: useRefreshConnections(),
  });
}

export function useTestConnection(kind: ConnectionKind) {
  return useMutation({
    mutationFn: () => api.testConnection(kind),
    onSettled: useRefreshConnections(),
  });
}

export function useDeleteConnection(kind: ConnectionKind) {
  return useMutation({
    mutationFn: () => api.deleteConnection(kind),
    onSuccess: useRefreshConnections(),
  });
}
