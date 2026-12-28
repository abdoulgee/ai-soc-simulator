import type { Difficulty, RiskLevel, ScenarioCategory, TelemetryMode } from "@/types/api";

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

export const TELEMETRY_MODES: Record<TelemetryMode, { label: string; description: string }> = {
  native: {
    label: "Wazuh telemetry",
    description: "Harmless activity on your computer, detected by your own Wazuh.",
  },
  synthetic: {
    label: "Synthetic telemetry",
    description: "Invented training records. Wazuh is not needed.",
  },
  mixed: {
    label: "Wazuh and synthetic telemetry",
    description: "Alerts from your own Wazuh, plus separately labelled invented records.",
  },
};

export const RISK_LEVELS: Record<RiskLevel, string> = {
  none: "None",
  low: "Low",
  medium: "Medium",
};
