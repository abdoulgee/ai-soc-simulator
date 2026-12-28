import { QueryClient } from "@tanstack/react-query";

export function createQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        // Status must be reported promptly; polling and Retry buttons handle recovery.
        retry: false,
        // The backend is local, so it is reachable even when the browser is offline.
        networkMode: "always",
      },
    },
  });
}
