import { QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { vi } from "vitest";
import { createQueryClient } from "@/app/query-client";
import { routes } from "@/app/router";
import type {
  Agent,
  AiProvider,
  AiProviderInput,
  AlertDetail,
  Coaching,
  Connection,
  ConnectionCheck,
  ConnectionInput,
  ConnectionKind,
  Endpoint,
  Evaluation,
  ExerciseAlerts,
  ExerciseDetail,
  Health,
  Investigation,
  InvestigationInput,
  Report,
  ReportSummary,
  ScenarioDetail,
  ScenarioList,
  Severity,
} from "@/types/api";

export const HEALTH: Health = {
  status: "ok",
  version: "0.1.0",
  checked_at: "2026-01-01T00:00:00Z",
  database: {
    status: "ok",
    message: "Reachable, schema up to date.",
    schema_revision: "0002",
    expected_revision: "0002",
  },
};

const EMPTY = {
  checked_at: null,
  last_success_at: null,
  error_code: null,
  message: null,
  version: null,
};
export const NOT_CONFIGURED: ConnectionCheck = { ...EMPTY, state: "not_configured" };
export const NOT_CHECKED: ConnectionCheck = { ...EMPTY, state: "not_checked" };
export const PASSED: ConnectionCheck = {
  ...EMPTY,
  state: "check_passed",
  checked_at: "2026-01-01T00:00:00Z",
  last_success_at: "2026-01-01T00:00:00Z",
  message: "Connected to Wazuh 4.14.12.",
  version: "4.14.12",
};

export function makeAlert(number: number, severity: Severity, level: number): AlertDetail {
  return {
    origin: "wazuh",
    index: "wazuh-alerts-4.x-2026.01.01",
    document_id: `doc-${number}`,
    alert_id: `1.${number}`,
    timestamp: "2026-01-01T00:00:00Z",
    severity,
    rule: {
      id: String(5700 + number),
      level,
      description: `Test alert ${number}`,
      groups: ["sshd"],
      mitre_ids: ["T1110"],
      mitre_tactics: ["Credential Access"],
      mitre_techniques: ["Brute Force"],
    },
    agent: { id: "001", name: "test-host", ip: null },
    manager: null,
    decoder: null,
    location: null,
    source_ip: null,
    full_log: null,
    raw: { marker: `raw-${number}` },
  };
}

export function makeScenario(changes: Partial<ScenarioDetail> = {}): ScenarioDetail {
  return {
    id: "ssh",
    version: 1,
    name: "SSH test scenario",
    summary: "A summary.",
    category: "authentication",
    difficulty: "beginner",
    estimated_minutes: 20,
    telemetry_mode: "native",
    risk_level: "low",
    objectives: ["Read alerts"],
    telemetry_sources: ["wazuh"],
    requires_wazuh: true,
    description: "A description.",
    setup: ["The SSH server is running."],
    local_setup: [],
    required_wazuh_sources: ["SSH log entries"],
    permitted_actions: [{ id: "linux.test_action", description: "Does a harmless test." }],
    maximum_duration_seconds: 600,
    maximum_actions: 12,
    supports_ai_planning: false,
    safety_notes: ["Uses invented account names."],
    cleanup: "Nothing to clean up.",
    expected_evidence: [{ sources: ["wazuh"], description: "Login alerts." }],
    tasks: [{ id: "a", type: "text", prompt: "What happened?", options: [] }],
    ...changes,
  };
}

export function makeExercise(changes: Partial<ExerciseDetail> = {}): ExerciseDetail {
  return {
    id: "ex-1",
    scenario_id: "ssh",
    scenario_name: "SSH test scenario",
    status: "running",
    created_at: "2026-01-01T00:00:00Z",
    started_at: "2026-01-01T00:00:00Z",
    ended_at: null,
    end_message: null,
    investigation_status: "none",
    score: null,
    description: "A description.",
    telemetry_mode: "native",
    telemetry_source: "wazuh",
    approval_mode: "automatic",
    planned_by: "scenario",
    plan_summary: null,
    planned_actions: 3,
    actions: [],
    synthetic_records: [],
    ...changes,
  };
}

export function makeExerciseAlerts(changes: Partial<ExerciseAlerts> = {}): ExerciseAlerts {
  return {
    origin: "wazuh",
    agent_id: "001",
    agent_name: "test-host",
    window_start: "2026-01-01T00:00:00Z",
    window_end: "2026-01-01T00:10:00Z",
    is_open: true,
    checked_at: "2026-01-01T00:00:30Z",
    is_complete: true,
    items: [],
    ...changes,
  };
}

export function makeInvestigation(changes: Partial<Investigation> = {}): Investigation {
  return {
    status: "none",
    revision: 0,
    answers: {},
    evidence: [],
    notes: [],
    affected_systems: "",
    updated_at: null,
    submitted_at: null,
    tasks: [
      {
        id: "cause",
        type: "single_choice",
        prompt: "What was the cause?",
        options: [
          { id: "attack", label: "An attack" },
          { id: "mistake", label: "A mistake" },
        ],
      },
      { id: "report", type: "text", prompt: "Describe it.", options: [] },
    ],
    can_submit: false,
    ...changes,
  };
}

export function makeEvaluation(changes: Partial<Evaluation> = {}): Evaluation {
  return {
    rules_version: 1,
    score: 100,
    level: "excellent",
    level_is_limited: false,
    findings_points: 100,
    summary: "Somebody guessed a password.",
    categories: [{ category: "threat_identification", points: 100, possible: 100 }],
    findings: [],
    penalties: [],
    coverage: [],
    other_marked_records: 0,
    recommendations: [],
    evaluated_at: "2026-01-01T01:00:00Z",
    ...changes,
  };
}

export function makeReport(changes: Partial<Report> = {}): Report {
  const evaluation = changes.evaluation ?? makeEvaluation();
  return {
    exercise_id: "ex-1",
    scenario_id: "ssh",
    scenario_name: "SSH test scenario",
    scenario_version: 1,
    category: "authentication",
    difficulty: "beginner",
    telemetry_mode: "synthetic",
    telemetry_source: null,
    started_at: "2026-01-01T00:00:00Z",
    submitted_at: "2026-01-01T00:20:05Z",
    duration_seconds: 1205,
    score: evaluation.score,
    level: evaluation.level,
    rules_version: 1,
    categories: evaluation.categories,
    scenario_description: "A description.",
    simulation_ended_at: "2026-01-01T00:01:00Z",
    approval_mode: "automatic",
    planned_by: "scenario",
    plan_summary: null,
    agent_name: null,
    evaluation,
    answers: [],
    affected_systems: "",
    evidence: [],
    notes: [],
    actions: [],
    ai_explanation: null,
    ...changes,
  };
}

export function makeAiProvider(changes: Partial<AiProvider> = {}): AiProvider {
  return {
    kind: "openai_compatible",
    base_url: "http://127.0.0.1:11434/v1",
    model: "test-model",
    has_api_key: false,
    enabled: true,
    is_local: true,
    check: { ...PASSED, message: "The model test-model is available.", version: null },
    ...changes,
  };
}

export function makeCoaching(changes: Partial<Coaching> = {}): Coaching {
  return {
    origin: "ai",
    model: "test-model",
    created_at: "2026-01-01T02:00:00Z",
    overview: "A good start.",
    findings: [],
    report_feedback: "",
    concepts: [],
    ...changes,
  };
}

interface Reply {
  status: number;
  body: unknown;
}

/** The request waits until it is aborted. */
export const NO_REPLY: Reply = { status: 0, body: null };

const NOT_FOUND: Reply = {
  status: 404,
  body: {
    error: {
      code: "not_found",
      message: "Missing.",
      request_id: "r",
      details: [],
    },
  },
};

/** An in-memory backend. Tests change it before or during rendering. */
export const backend = {
  up: true,
  health: HEALTH,
  connections: {} as Partial<Record<ConnectionKind, Connection>>,
  checks: { manager: NOT_CONFIGURED, indexer: NOT_CONFIGURED },
  testResult: PASSED,
  alerts: [] as AlertDetail[],
  scenarios: [] as ScenarioDetail[],
  rejectedScenarios: [] as ScenarioList["rejected"],
  exercises: [] as ExerciseDetail[],
  exerciseAlerts: makeExerciseAlerts(),
  investigation: makeInvestigation(),
  evaluation: makeEvaluation(),
  agents: [] as Agent[],
  endpoint: null as Endpoint["chosen"],
  /** Newest first. */
  reports: [] as Report[],
  ai: null as AiProvider | null,
  coaching: null as Coaching | null,
  newCoaching: makeCoaching(),
  /** Replies that replace the normal one, by "METHOD /path" prefix. */
  overrides: {} as Record<string, Reply>,
  requests: [] as {
    method: string;
    path: string;
    query: URLSearchParams;
    body: unknown;
  }[],
};

export function resetBackend() {
  Object.assign(backend, {
    up: true,
    health: HEALTH,
    connections: {},
    checks: { manager: NOT_CONFIGURED, indexer: NOT_CONFIGURED },
    testResult: PASSED,
    alerts: [],
    scenarios: [],
    rejectedScenarios: [],
    exercises: [],
    exerciseAlerts: makeExerciseAlerts(),
    investigation: makeInvestigation(),
    evaluation: makeEvaluation(),
    agents: [],
    endpoint: null,
    reports: [],
    ai: null,
    coaching: null,
    newCoaching: makeCoaching(),
    overrides: {},
    requests: [],
  });
}

export const lastRequest = (method: string, path: string) =>
  backend.requests.findLast((request) => request.method === method && request.path === path);

function handleInvestigation(method: string, command: string, body: unknown): Reply {
  const current = backend.investigation;
  if (method === "PUT") {
    const input = body as InvestigationInput;
    if (input.revision !== current.revision) {
      const error = { code: "revision_conflict", message: "Changed elsewhere.", request_id: null };
      return { status: 409, body: { error: { ...error, details: [] } } };
    }
    const notes = input.notes.map((note) => ({ ...note, created_at: "2026-01-01T00:00:00Z" }));
    const revision = current.revision + 1;
    backend.investigation = { ...current, ...input, notes, revision, status: "draft" };
  } else if (command.endsWith("/submit")) {
    const submitted_at = "2026-01-01T01:00:00Z";
    backend.investigation = { ...current, status: "submitted", submitted_at };
  }
  return { status: 200, body: backend.investigation };
}

function handleAi(method: string, path: string, body: unknown): Reply {
  if (method === "GET" && path === "/ai/provider") {
    return { status: 200, body: { provider: backend.ai, secret_storage: "keyring" } };
  }
  if (method === "PUT" && path === "/ai/provider") {
    const { api_key: key, base_url = null, ...input } = body as AiProviderInput;
    backend.ai = makeAiProvider({
      ...input,
      base_url,
      has_api_key: key !== undefined || (backend.ai?.has_api_key ?? false),
      is_local: base_url !== null,
      check: NOT_CHECKED,
    });
    return { status: 200, body: backend.ai };
  }
  if (!backend.ai) return NOT_FOUND;
  if (method === "DELETE") {
    backend.ai = null;
    return { status: 204, body: null };
  }
  if (path.endsWith("/enabled")) {
    backend.ai = { ...backend.ai, ...(body as { enabled: boolean }) };
    return { status: 200, body: backend.ai };
  }
  if (path.endsWith("/models")) return { status: 200, body: { models: ["model-a", "model-b"] } };
  backend.ai = { ...backend.ai, check: backend.testResult };
  return { status: 200, body: backend.testResult };
}

function handle(method: string, path: string, query: URLSearchParams, body: unknown): Reply {
  const ok = (value: unknown): Reply => ({ status: 200, body: value });
  const override = Object.entries(backend.overrides).find(([key]) =>
    `${method} ${path}`.startsWith(key),
  );
  if (override) return override[1];
  if (path === "/health") return ok(backend.health);
  if (path === "/system/info") {
    return ok({
      name: "AI SOC Simulator",
      version: "0.1.0",
      started_at: "2026-01-01T00:00:00Z",
      python_version: "3.13.0",
      platform: "Linux",
      sqlite_version: "3.50.0",
      listen_address: "127.0.0.1:8420",
      data_dir: "/data",
      database_path: "/data/socsim.db",
      integrations: {
        wazuh_manager: backend.checks.manager,
        wazuh_indexer: backend.checks.indexer,
        ai_provider:
          backend.ai?.enabled === false
            ? { ...EMPTY, state: "disabled" }
            : (backend.ai?.check ?? NOT_CONFIGURED),
      },
    });
  }
  if (path.startsWith("/ai/")) return handleAi(method, path, body);
  if (path === "/wazuh/connections") {
    const { manager = null, indexer = null } = backend.connections;
    return ok({ manager, indexer, secret_storage: "keyring" });
  }
  const [, kind, isTest] = /^\/wazuh\/connections\/(\w+)(\/test)?$/.exec(path) ?? [];
  if (kind === "manager" || kind === "indexer") {
    const update = (check: ConnectionCheck) => {
      backend.checks = { ...backend.checks, [kind]: check };
      const saved = backend.connections[kind];
      if (saved)
        backend.connections = {
          ...backend.connections,
          [kind]: { ...saved, check },
        };
    };
    if (isTest) {
      update(backend.testResult);
      return ok(backend.testResult);
    }
    if (method === "DELETE") {
      update(NOT_CONFIGURED);
      backend.connections = { ...backend.connections, [kind]: undefined };
      return { status: 204, body: null };
    }
    const input = body as ConnectionInput;
    const connection: Connection = {
      host: input.host,
      port: input.port,
      username: input.username,
      tls_mode: input.tls_mode,
      kind,
      has_password: true,
      certificate_fingerprint: input.certificate_pem ? "AA:BB" : null,
      check: NOT_CHECKED,
    };
    backend.connections = { ...backend.connections, [kind]: connection };
    update(NOT_CHECKED);
    return ok(connection);
  }
  if (path === "/wazuh/agents") return ok(backend.agents);
  if (path === "/wazuh/endpoint") {
    if (method === "PUT") {
      const { agent_id: id } = body as { agent_id: string };
      const agent = backend.agents.find((item) => item.id === id);
      if (!agent) return NOT_FOUND;
      backend.endpoint = { id, name: agent.name };
    }
    return ok({ chosen: backend.endpoint });
  }
  if (path === "/wazuh/alerts") {
    const severity = query.get("severity");
    const items = backend.alerts.filter((a) => !severity || a.severity === severity);
    const offset = Number(query.get("offset"));
    const limit = Number(query.get("limit"));
    const count = (s: Severity) => backend.alerts.filter((a) => a.severity === s).length;
    return ok({
      items: items.slice(offset, offset + limit),
      offset,
      limit,
      total: items.length,
      total_is_exact: true,
      severity_counts: {
        low: count("low"),
        medium: count("medium"),
        high: count("high"),
        critical: count("critical"),
      },
    });
  }
  if (path === "/exercises") {
    if (method === "GET") return ok(backend.exercises);
    const input = body as {
      scenario_id: string;
      approval_mode: ExerciseDetail["approval_mode"];
      planned_by: ExerciseDetail["planned_by"];
    };
    const exercise = makeExercise({
      ...input,
      status: "ready",
      started_at: null,
    });
    backend.exercises = [exercise, ...backend.exercises];
    return { status: 201, body: exercise };
  }
  const [, exerciseId, command] = /^\/exercises\/([^/]+)(?:\/(.+))?$/.exec(path) ?? [];
  if (exerciseId) {
    const exercise = backend.exercises.find((item) => item.id === exerciseId);
    if (!exercise) return NOT_FOUND;
    if (!command) return ok(exercise);
    if (command.startsWith("investigation")) return handleInvestigation(method, command, body);
    if (command === "evaluation") return ok(backend.evaluation);
    if (command === "coaching") {
      if (method === "POST") backend.coaching = backend.newCoaching;
      return ok(backend.coaching);
    }
    if (command.startsWith("alerts")) return ok(backend.exerciseAlerts);
    const changes: Record<string, Partial<ExerciseDetail>> = {
      start: { status: "running", started_at: "2026-01-01T00:00:00Z" },
      pause: { status: "paused" },
      resume: { status: "running" },
      stop: {
        status: "cancelled",
        ended_at: "2026-01-01T00:01:05Z",
        end_message: "Stopped.",
      },
    };
    const changed = { ...exercise, ...changes[command] };
    backend.exercises = backend.exercises.map((item) => (item === exercise ? changed : item));
    return ok(changed);
  }
  if (path === "/reports") return ok(backend.reports satisfies ReportSummary[]);
  if (path.startsWith("/reports/")) {
    const report = backend.reports.find((item) => path === `/reports/${item.exercise_id}`);
    return report ? ok(report) : NOT_FOUND;
  }
  if (path === "/scenarios") {
    return ok({
      items: backend.scenarios,
      rejected: backend.rejectedScenarios,
    });
  }
  if (path.startsWith("/scenarios/")) {
    const scenario = backend.scenarios.find((item) => path === `/scenarios/${item.id}`);
    if (scenario) return ok(scenario);
    return NOT_FOUND;
  }
  const alert = backend.alerts.find((a) => path.endsWith(`/${a.document_id}`));
  if (alert) return ok(alert);
  throw new Error(`Unexpected request: ${method} ${path}`);
}

export function renderApp(path = "/") {
  vi.stubGlobal("fetch", async (url: string, init: RequestInit = {}) => {
    if (!backend.up) throw new TypeError("fetch failed");
    const { pathname, searchParams } = new URL(url, "http://localhost");
    const method = init.method ?? "GET";
    const route = pathname.replace("/api/v1", "");
    const body = typeof init.body === "string" ? JSON.parse(init.body) : undefined;
    backend.requests.push({ method, path: route, query: searchParams, body });
    const reply = handle(method, route, searchParams, body);
    if (reply === NO_REPLY) {
      return new Promise<Response>((_, reject) => {
        init.signal?.addEventListener("abort", () => reject(init.signal?.reason as Error));
      });
    }
    return reply.status === 204
      ? new Response(null, { status: 204 })
      : Response.json(reply.body, { status: reply.status });
  });
  const queryClient = createQueryClient();
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={createMemoryRouter(routes, { initialEntries: [path] })} />
    </QueryClientProvider>,
  );
  return queryClient;
}
