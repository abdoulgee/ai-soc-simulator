import type {
  AlertDetail,
  AlertPage,
  Connection,
  ConnectionCheck,
  ConnectionInput,
  ConnectionKind,
  Connections,
  ErrorBody,
  ErrorDetail,
  Health,
  ScenarioDetail,
  ScenarioList,
  SystemInfo,
} from "@/types/api";

const BASE_PATH = "/api/v1";
const TIMEOUT_MS = 10_000;
// The backend waits for Wazuh and reports its own, more precise, timeouts first.
const WAZUH_TIMEOUT_MS = 90_000;

interface RequestOptions {
  method?: "GET" | "PUT" | "POST" | "DELETE";
  body?: unknown;
  signal?: AbortSignal;
  timeoutMs?: number;
}

export class ApiError extends Error {
  override name = "ApiError";

  constructor(
    message: string,
    readonly code: string,
    readonly status: number | null = null,
    readonly requestId: string | null = null,
    readonly details: ErrorDetail[] = [],
  ) {
    super(message);
  }
}

function readErrorBody(body: unknown): ErrorBody | null {
  if (typeof body !== "object" || body === null || !("error" in body)) return null;
  const error = body.error as Partial<ErrorBody> | null;
  return typeof error?.code === "string" && typeof error.message === "string"
    ? (error as ErrorBody)
    : null;
}

/** Every backend call goes through here, so failures always surface as an ApiError. */
async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = "GET", body: payload, signal, timeoutMs = TIMEOUT_MS } = options;
  const timeout = AbortSignal.timeout(timeoutMs);
  let response: Response;
  let body: unknown;
  try {
    response = await fetch(BASE_PATH + path, {
      method,
      headers: {
        Accept: "application/json",
        ...(payload !== undefined && { "Content-Type": "application/json" }),
      },
      body: payload === undefined ? undefined : JSON.stringify(payload),
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    });
    const text = await response.text();
    try {
      body = JSON.parse(text);
    } catch {
      body = undefined;
    }
  } catch (error) {
    if (signal?.aborted) throw error;
    if (timeout.aborted) {
      throw new ApiError("The backend did not respond in time.", "timeout");
    }
    throw new ApiError("The backend cannot be reached. Check that it is running.", "unreachable");
  }

  if (response.status === 204) return undefined as T;
  if (response.ok && body !== undefined) return body as T;

  const error = readErrorBody(body);
  if (error) {
    throw new ApiError(
      error.message,
      error.code,
      response.status,
      error.request_id,
      error.details,
    );
  }
  // The backend always answers in JSON. Anything else comes from a proxy in front of it.
  if (response.status >= 500) {
    throw new ApiError(
      "The backend cannot be reached. Check that it is running.",
      "unreachable",
      response.status,
    );
  }
  throw new ApiError(
    "The backend sent an unexpected response.",
    "invalid_response",
    response.status,
  );
}

export const api = {
  health: (signal?: AbortSignal) => request<Health>("/health", { signal }),
  systemInfo: (signal?: AbortSignal) => request<SystemInfo>("/system/info", { signal }),

  connections: (signal?: AbortSignal) => request<Connections>("/wazuh/connections", { signal }),
  saveConnection: (kind: ConnectionKind, body: ConnectionInput) =>
    request<Connection>(`/wazuh/connections/${kind}`, { method: "PUT", body }),
  deleteConnection: (kind: ConnectionKind) =>
    request<undefined>(`/wazuh/connections/${kind}`, { method: "DELETE" }),
  testConnection: (kind: ConnectionKind) =>
    request<ConnectionCheck>(`/wazuh/connections/${kind}/test`, {
      method: "POST",
      timeoutMs: WAZUH_TIMEOUT_MS,
    }),

  alerts: (query: URLSearchParams, signal?: AbortSignal) =>
    request<AlertPage>(`/wazuh/alerts?${query}`, { signal, timeoutMs: WAZUH_TIMEOUT_MS }),
  alert: (index: string, documentId: string, signal?: AbortSignal) =>
    request<AlertDetail>(
      `/wazuh/alerts/${encodeURIComponent(index)}/${encodeURIComponent(documentId)}`,
      { signal, timeoutMs: WAZUH_TIMEOUT_MS },
    ),

  scenarios: (signal?: AbortSignal) => request<ScenarioList>("/scenarios", { signal }),
  scenario: (id: string, signal?: AbortSignal) =>
    request<ScenarioDetail>(`/scenarios/${encodeURIComponent(id)}`, { signal }),
};
