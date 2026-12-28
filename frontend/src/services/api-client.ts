import type {
  Agent,
  AiProvider,
  AiProviderInput,
  AiSettings,
  AlertDetail,
  AlertPage,
  ApprovalMode,
  Coaching,
  Connection,
  ConnectionCheck,
  ConnectionInput,
  ConnectionKind,
  Connections,
  Endpoint,
  ErrorBody,
  ErrorDetail,
  Evaluation,
  ExerciseAlerts,
  ExerciseCommand,
  ExerciseDetail,
  ExerciseSummary,
  Health,
  Investigation,
  InvestigationInput,
  PlannedBy,
  Report,
  ReportSummary,
  ScenarioDetail,
  ScenarioList,
  SystemInfo,
  TelemetrySource,
} from "@/types/api";

const BASE_PATH = "/api/v1";
const TIMEOUT_MS = 10_000;
// The backend waits for Wazuh and reports its own, more precise, timeouts first.
const WAZUH_TIMEOUT_MS = 90_000;
// An AI model can need minutes, and the backend asks a second time after an unusable answer.
const AI_TIMEOUT_MS = 500_000;
// Stopping waits for the current action to end and for the cleanup.
const STOP_TIMEOUT_MS = 30_000;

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
    throw new ApiError(error.message, error.code, response.status, error.request_id, error.details);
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

  agents: (signal?: AbortSignal) =>
    request<Agent[]>("/wazuh/agents", { signal, timeoutMs: WAZUH_TIMEOUT_MS }),
  endpoint: (signal?: AbortSignal) => request<Endpoint>("/wazuh/endpoint", { signal }),
  chooseEndpoint: (agentId: string) =>
    request<Endpoint>("/wazuh/endpoint", {
      method: "PUT",
      body: { agent_id: agentId },
      timeoutMs: WAZUH_TIMEOUT_MS,
    }),

  alerts: (query: URLSearchParams, signal?: AbortSignal) =>
    request<AlertPage>(`/wazuh/alerts?${query}`, { signal, timeoutMs: WAZUH_TIMEOUT_MS }),
  alert: (index: string, documentId: string, signal?: AbortSignal) =>
    request<AlertDetail>(
      `/wazuh/alerts/${encodeURIComponent(index)}/${encodeURIComponent(documentId)}`,
      { signal, timeoutMs: WAZUH_TIMEOUT_MS },
    ),

  aiSettings: (signal?: AbortSignal) => request<AiSettings>("/ai/provider", { signal }),
  saveAiProvider: (body: AiProviderInput) =>
    request<AiProvider>("/ai/provider", { method: "PUT", body }),
  enableAiProvider: (enabled: boolean) =>
    request<AiProvider>("/ai/provider/enabled", { method: "PUT", body: { enabled } }),
  deleteAiProvider: () => request<undefined>("/ai/provider", { method: "DELETE" }),
  testAiProvider: () =>
    request<ConnectionCheck>("/ai/provider/test", { method: "POST", timeoutMs: WAZUH_TIMEOUT_MS }),
  aiModels: (signal?: AbortSignal) =>
    request<{ models: string[] }>("/ai/provider/models", { signal, timeoutMs: WAZUH_TIMEOUT_MS }),

  scenarios: (signal?: AbortSignal) => request<ScenarioList>("/scenarios", { signal }),
  scenario: (id: string, signal?: AbortSignal) =>
    request<ScenarioDetail>(`/scenarios/${encodeURIComponent(id)}`, { signal }),

  exercises: (signal?: AbortSignal) => request<ExerciseSummary[]>("/exercises", { signal }),
  exercise: (id: string, signal?: AbortSignal) =>
    request<ExerciseDetail>(`/exercises/${encodeURIComponent(id)}`, { signal }),
  createExercise: (
    scenarioId: string,
    approvalMode: ApprovalMode,
    plannedBy: PlannedBy,
    source?: TelemetrySource,
  ) =>
    request<ExerciseDetail>("/exercises", {
      method: "POST",
      body: {
        scenario_id: scenarioId,
        approval_mode: approvalMode,
        planned_by: plannedBy,
        telemetry_source: source,
      },
    }),
  startExercise: (
    id: string,
    confirmLocalActivity: boolean,
    plannedBy: PlannedBy,
    signal?: AbortSignal,
  ) =>
    request<ExerciseDetail>(`/exercises/${encodeURIComponent(id)}/start`, {
      method: "POST",
      body: { confirm_local_activity: confirmLocalActivity },
      signal,
      // The backend asks Wazuh first whether the agent is active, and then the AI model.
      timeoutMs: WAZUH_TIMEOUT_MS + (plannedBy === "ai" ? AI_TIMEOUT_MS : 0),
    }),
  controlExercise: (id: string, command: ExerciseCommand) =>
    request<ExerciseDetail>(`/exercises/${encodeURIComponent(id)}/${command}`, {
      method: "POST",
      timeoutMs: STOP_TIMEOUT_MS,
    }),
  exerciseAlerts: (id: string, signal?: AbortSignal) =>
    request<ExerciseAlerts>(`/exercises/${encodeURIComponent(id)}/alerts`, { signal }),
  refreshExerciseAlerts: (id: string, signal?: AbortSignal) =>
    request<ExerciseAlerts>(`/exercises/${encodeURIComponent(id)}/alerts/refresh`, {
      method: "POST",
      signal,
      timeoutMs: WAZUH_TIMEOUT_MS,
    }),
  investigation: (id: string, signal?: AbortSignal) =>
    request<Investigation>(`/exercises/${encodeURIComponent(id)}/investigation`, { signal }),
  saveInvestigation: (id: string, body: InvestigationInput) =>
    request<Investigation>(`/exercises/${encodeURIComponent(id)}/investigation`, {
      method: "PUT",
      body,
    }),
  submitInvestigation: (id: string, revision: number) =>
    request<Investigation>(`/exercises/${encodeURIComponent(id)}/investigation/submit`, {
      method: "POST",
      body: { revision },
    }),
  evaluation: (id: string, signal?: AbortSignal) =>
    request<Evaluation>(`/exercises/${encodeURIComponent(id)}/evaluation`, { signal }),
  reports: (signal?: AbortSignal) => request<ReportSummary[]>("/reports", { signal }),
  report: (id: string, signal?: AbortSignal) =>
    request<Report>(`/reports/${encodeURIComponent(id)}`, { signal }),
  /** For a link: the browser saves the answer as a file. */
  reportFile: (id: string, format: "markdown" | "json") =>
    `${BASE_PATH}/reports/${encodeURIComponent(id)}/export?format=${format}`,
  coaching: (id: string, signal?: AbortSignal) =>
    request<Coaching | null>(`/exercises/${encodeURIComponent(id)}/coaching`, { signal }),
  createCoaching: (id: string) =>
    request<Coaching>(`/exercises/${encodeURIComponent(id)}/coaching`, {
      method: "POST",
      timeoutMs: AI_TIMEOUT_MS,
    }),
  decideAction: (id: string, actionId: number, decision: "approve" | "reject") =>
    request<ExerciseDetail>(
      `/exercises/${encodeURIComponent(id)}/actions/${actionId}/${decision}`,
      { method: "POST" },
    ),
};
