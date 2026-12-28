import type { PerformanceLevel, ScoreCategory } from "@/types/api";

export const LEVELS: Record<PerformanceLevel, string> = {
  excellent: "Excellent",
  good: "Good",
  developing: "Developing",
  beginning: "Beginning",
};

export const SCORE_CATEGORIES: Record<ScoreCategory, string> = {
  threat_identification: "Threat identification",
  evidence_collection: "Evidence collection",
  event_correlation: "Event correlation",
  attack_technique: "Attack techniques",
  impact_assessment: "Impact assessment",
  completeness: "Completeness",
  response: "Response",
  report_quality: "Report",
};
