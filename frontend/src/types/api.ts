/** Mirrors backend/app/schemas. Update both sides together. */

export interface ErrorDetail {
  field: string;
  message: string;
}

export interface ErrorBody {
  code: string;
  message: string;
  request_id: string | null;
  details: ErrorDetail[];
}

export interface DatabaseHealth {
  status: "ok" | "error";
  message: string;
  schema_revision: string | null;
  expected_revision: string | null;
}

export interface Health {
  status: "ok" | "degraded";
  version: string;
  checked_at: string;
  database: DatabaseHealth;
}

export type ConnectionKind = "manager" | "indexer";
export type TlsMode = "system" | "custom_ca" | "pinned" | "insecure";

export interface ConnectionCheck {
  state: "not_configured" | "not_checked" | "check_passed" | "check_failed";
  checked_at: string | null;
  last_success_at: string | null;
  error_code: string | null;
  message: string | null;
  version: string | null;
}

export interface Connection {
  kind: ConnectionKind;
  host: string;
  port: number;
  username: string;
  has_password: boolean;
  tls_mode: TlsMode;
  certificate_fingerprint: string | null;
  check: ConnectionCheck;
}

export interface Connections {
  manager: Connection | null;
  indexer: Connection | null;
  secret_storage: "keyring" | "file";
}

export interface ConnectionInput {
  host: string;
  port: number;
  username: string;
  password?: string;
  tls_mode: TlsMode;
  certificate_pem?: string;
}

export type Severity = "low" | "medium" | "high" | "critical";

/** Who detected real activity: this application, or the user's own Wazuh. */
export type TelemetrySource = "local" | "wazuh";

export interface Alert {
  origin: TelemetrySource;
  index: string;
  document_id: string;
  alert_id: string | null;
  timestamp: string | null;
  severity: Severity | null;
  rule: {
    id: string | null;
    level: number | null;
    description: string | null;
    groups: string[];
    mitre_ids: string[];
    mitre_tactics: string[];
    mitre_techniques: string[];
  };
  agent: { id: string | null; name: string | null; ip: string | null };
  manager: string | null;
  decoder: string | null;
  location: string | null;
  source_ip: string | null;
}

export interface AlertDetail extends Alert {
  full_log: string | null;
  raw: Record<string, unknown>;
}

export interface AlertPage {
  items: Alert[];
  offset: number;
  limit: number;
  total: number;
  total_is_exact: boolean;
  severity_counts: Record<Severity, number>;
}

export interface SystemInfo {
  name: string;
  version: string;
  started_at: string;
  python_version: string;
  platform: string;
  sqlite_version: string;
  listen_address: string;
  data_dir: string;
  database_path: string;
  integrations: {
    wazuh_manager: ConnectionCheck;
    wazuh_indexer: ConnectionCheck;
    ai_provider: Omit<ConnectionCheck, "state"> & { state: ConnectionCheck["state"] | "disabled" };
  };
}

export type AiProviderKind = "anthropic" | "openai_compatible";

export interface AiProvider {
  kind: AiProviderKind;
  base_url: string | null;
  model: string;
  has_api_key: boolean;
  enabled: boolean;
  /** Requests stay on this computer. */
  is_local: boolean;
  check: ConnectionCheck;
}

export interface AiSettings {
  provider: AiProvider | null;
  secret_storage: "keyring" | "file";
}

export interface AiProviderInput {
  kind: AiProviderKind;
  base_url?: string;
  model: string;
  api_key?: string;
}

/** AI-written text. It has no influence on the evaluation. */
export interface Coaching {
  origin: "ai";
  model: string;
  created_at: string;
  overview: string;
  findings: { finding_id: string; explanation: string }[];
  report_feedback: string;
  concepts: string[];
}

export type Difficulty = "beginner" | "intermediate" | "advanced";
export type TelemetryMode = "native" | "synthetic" | "mixed";
export type RiskLevel = "none" | "low" | "medium";
export type ScenarioCategory =
  "authentication" | "privilege_escalation" | "file_integrity" | "process" | "network";

export interface ScenarioSummary {
  id: string;
  version: number;
  name: string;
  summary: string;
  category: ScenarioCategory;
  difficulty: Difficulty;
  estimated_minutes: number;
  telemetry_mode: TelemetryMode;
  risk_level: RiskLevel;
  objectives: string[];
  /** Who can detect the activity, the default first. Empty for synthetic scenarios. */
  telemetry_sources: TelemetrySource[];
  requires_wazuh: boolean;
}

export interface ScenarioTask {
  id: string;
  type: "single_choice" | "multiple_choice" | "text";
  prompt: string;
  options: { id: string; label: string }[];
}

export interface ScenarioDetail extends ScenarioSummary {
  description: string;
  /** Only for Wazuh, like the required sources. */
  setup: string[];
  /** Only for local telemetry. */
  local_setup: string[];
  required_wazuh_sources: string[];
  permitted_actions: { id: string; description: string }[];
  maximum_duration_seconds: number;
  maximum_actions: number;
  supports_ai_planning: boolean;
  safety_notes: string[];
  cleanup: string;
  expected_evidence: { sources: EvidenceSource[]; description: string }[];
  tasks: ScenarioTask[];
}

export interface ScenarioList {
  items: ScenarioSummary[];
  rejected: {
    file: string;
    problems: { location: string; message: string }[];
  }[];
}

export type ExerciseStatus =
  "ready" | "running" | "paused" | "stopping" | "completed" | "failed" | "cancelled";
export type ActionStatus =
  | "proposed"
  | "awaiting_approval"
  | "approved"
  | "running"
  | "completed"
  | "rejected"
  | "failed"
  | "cancelled";
export type ApprovalMode = "automatic" | "manual";
/** "ai" means that an AI model varied the plan within the rules of the scenario. */
export type PlannedBy = "scenario" | "ai";
export type ExerciseCommand = "pause" | "resume" | "stop";

export interface ExerciseSummary {
  id: string;
  scenario_id: string;
  scenario_name: string;
  status: ExerciseStatus;
  created_at: string;
  started_at: string | null;
  ended_at: string | null;
  end_message: string | null;
  investigation_status: InvestigationStatus;
  /** Null until the investigation is submitted and scored. */
  score: number | null;
}

export interface SimulationAction {
  id: number;
  sequence: number;
  action_id: string;
  description: string;
  parameters: Record<string, unknown>;
  status: ActionStatus;
  message: string | null;
  proposed_at: string;
  started_at: string | null;
  ended_at: string | null;
}

export interface SyntheticRecord {
  origin: "synthetic";
  id: string;
  timestamp: string;
  severity: Severity;
  title: string;
  host: string;
  log: string;
}

export interface ExerciseDetail extends ExerciseSummary {
  description: string;
  telemetry_mode: TelemetryMode;
  /** Null for synthetic exercises. */
  telemetry_source: TelemetrySource | null;
  approval_mode: ApprovalMode;
  planned_by: PlannedBy;
  /** The AI model's own words. */
  plan_summary: string | null;
  planned_actions: number;
  actions: SimulationAction[];
  synthetic_records: SyntheticRecord[];
}

export interface Agent {
  id: string;
  name: string;
  ip: string | null;
  status: string;
  has_local_name: boolean;
}

export interface Endpoint {
  chosen: { id: string; name: string } | null;
}

export type Confidence = "high" | "medium" | "low";
export type MatchReason = "same_endpoint" | "in_time_window" | "names_activity" | "rule_fits";

export interface RelatedAlert {
  id: number;
  alert: AlertDetail;
  confidence: Confidence;
  reasons: MatchReason[];
}

export interface ExerciseAlerts {
  origin: TelemetrySource;
  /** Only with Wazuh. */
  agent_id: string | null;
  agent_name: string | null;
  window_start: string;
  window_end: string;
  is_open: boolean;
  checked_at: string | null;
  is_complete: boolean;
  items: RelatedAlert[];
}

export type InvestigationStatus = "none" | "draft" | "submitted";
export type EvidenceSource = TelemetrySource | "synthetic";

export interface EvidenceLink {
  source: EvidenceSource;
  id: string;
  comment: string;
}

export interface Note {
  id: string;
  kind: "observation" | "hypothesis";
  text: string;
  created_at: string;
}

/** Option IDs for a choice question, or the text of a written answer. */
export type Answer = string[] | string;

export interface InvestigationWork {
  answers: Record<string, Answer>;
  evidence: EvidenceLink[];
  notes: Note[];
  affected_systems: string;
}

export interface Investigation extends InvestigationWork {
  status: InvestigationStatus;
  revision: number;
  updated_at: string | null;
  submitted_at: string | null;
  tasks: ScenarioTask[];
  can_submit: boolean;
}

export interface InvestigationInput extends Omit<InvestigationWork, "notes"> {
  revision: number;
  notes: Omit<Note, "created_at">[];
}

export type PerformanceLevel = "excellent" | "good" | "developing" | "beginning";
export type ScoreCategory =
  | "threat_identification"
  | "evidence_collection"
  | "event_correlation"
  | "attack_technique"
  | "impact_assessment"
  | "completeness"
  | "response"
  | "report_quality";

export interface Finding {
  id: string;
  category: ScoreCategory;
  importance: "critical" | "required" | "optional";
  outcome: "correct" | "missed" | "incorrect";
  points: number;
  possible: number;
  question: string;
  given: string[];
  expected: string[];
  note: string | null;
  explanation: string;
}

export interface Evaluation {
  rules_version: number;
  score: number;
  level: PerformanceLevel;
  level_is_limited: boolean;
  /** Before penalties. */
  findings_points: number;
  summary: string;
  categories: { category: ScoreCategory; points: number; possible: number }[];
  findings: Finding[];
  penalties: { question: string; answer: string; points: number; reason: string }[];
  coverage: {
    description: string;
    records: {
      source: EvidenceSource;
      id: string;
      label: string;
      time: string;
      is_marked: boolean;
    }[];
  }[];
  other_marked_records: number;
  recommendations: { category: ScoreCategory; lost_points: number; text: string }[];
  evaluated_at: string;
}

export interface ReportSummary {
  exercise_id: string;
  scenario_id: string;
  scenario_name: string;
  scenario_version: number;
  category: ScenarioCategory;
  difficulty: Difficulty;
  telemetry_mode: TelemetryMode;
  telemetry_source: TelemetrySource | null;
  started_at: string;
  submitted_at: string;
  /** From the start of the exercise to the submission. */
  duration_seconds: number;
  score: number;
  level: PerformanceLevel;
  rules_version: number;
  categories: Evaluation["categories"];
}

export interface Report extends ReportSummary {
  scenario_description: string;
  simulation_ended_at: string | null;
  approval_mode: ApprovalMode;
  planned_by: PlannedBy;
  plan_summary: string | null;
  agent_name: string | null;
  evaluation: Evaluation;
  answers: { question: string; answer: string[] }[];
  affected_systems: string;
  evidence: {
    source: EvidenceSource;
    id: string;
    label: string;
    time: string | null;
    comment: string;
  }[];
  notes: Note[];
  actions: Pick<
    SimulationAction,
    "sequence" | "action_id" | "description" | "parameters" | "status" | "message" | "started_at"
  >[];
  ai_explanation: Coaching | null;
}
