import type {
  Difficulty,
  EvidenceSource,
  RiskLevel,
  ScenarioCategory,
  TelemetryMode,
  TelemetrySource,
} from "@/types/api";

export const DIFFICULTIES: Record<Difficulty, string> = {
  beginner: "Beginner",
  intermediate: "Intermediate",
  advanced: "Advanced",
};

export const CATEGORIES: Record<ScenarioCategory, string> = {
  authentication: "Authentication",
  privilege_escalation: "Privilege escalation",
  file_integrity: "File integrity",
  process: "Process execution",
  network: "Network activity",
};

export const SOURCES: Record<EvidenceSource, string> = {
  local: "Local",
  wazuh: "Wazuh",
  synthetic: "Synthetic",
};

const DETECTORS: Record<TelemetrySource, string> = {
  local: "this application",
  wazuh: "your own Wazuh",
};

/** `detectors` are the possible ones of a scenario, or the one that an exercise used. */
export function telemetryLabel(mode: TelemetryMode, detectors: TelemetrySource[]): string {
  const names = detectors.map((source) => SOURCES[source]).join(" or ");
  if (mode === "synthetic") return "Synthetic telemetry";
  return mode === "mixed" ? `${names} and synthetic telemetry` : `${names} telemetry`;
}

export function exerciseTelemetry(exercise: {
  telemetry_mode: TelemetryMode;
  telemetry_source: TelemetrySource | null;
}): string {
  const { telemetry_mode: mode, telemetry_source: source } = exercise;
  return telemetryLabel(mode, source ? [source] : []);
}

export function telemetryDescription(mode: TelemetryMode, detectors: TelemetrySource[]): string {
  if (mode === "synthetic") return "Invented training records. Wazuh is not needed.";
  const names = detectors.map((source) => DETECTORS[source]).join(" or ");
  return (
    `Harmless activity on your computer, detected by ${names}.` +
    (mode === "mixed" ? " Invented records are added and labelled separately." : "")
  );
}

export const RISK_LEVELS: Record<RiskLevel, string> = {
  none: "None",
  low: "Low",
  medium: "Medium",
};
