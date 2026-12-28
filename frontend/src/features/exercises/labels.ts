import type { StatusView } from "@/features/system/queries";
import type {
  ActionStatus,
  Confidence,
  ExerciseStatus,
  InvestigationStatus,
  MatchReason,
} from "@/types/api";

/** "Completed" is about the simulation only. It says nothing about the investigation. */
export const EXERCISE_VIEWS: Record<ExerciseStatus, StatusView> = {
  ready: { tone: "neutral", label: "Not started" },
  running: { tone: "neutral", label: "Running" },
  paused: { tone: "warning", label: "Paused" },
  stopping: { tone: "warning", label: "Stopping" },
  completed: { tone: "success", label: "Simulation finished" },
  failed: { tone: "critical", label: "Failed" },
  cancelled: { tone: "neutral", label: "Cancelled" },
};

export const ACTION_VIEWS: Record<ActionStatus, StatusView> = {
  proposed: { tone: "neutral", label: "Proposed" },
  awaiting_approval: { tone: "warning", label: "Waiting for approval" },
  approved: { tone: "neutral", label: "Approved" },
  running: { tone: "neutral", label: "Running" },
  completed: { tone: "success", label: "Completed" },
  rejected: { tone: "warning", label: "Rejected" },
  failed: { tone: "critical", label: "Failed" },
  cancelled: { tone: "neutral", label: "Cancelled" },
};

export const INVESTIGATION_VIEWS: Record<InvestigationStatus, StatusView> = {
  none: { tone: "neutral", label: "Not begun" },
  draft: { tone: "warning", label: "In progress" },
  submitted: { tone: "success", label: "Submitted" },
};

export const isActive = (status: ExerciseStatus) =>
  status === "running" || status === "paused" || status === "stopping";

export const CONFIDENCES: Record<Confidence, string> = {
  high: "High",
  medium: "Medium",
  low: "Low",
};

export const REASONS: Record<MatchReason, string> = {
  same_endpoint: "It comes from the agent on this computer.",
  in_time_window: "It falls within the time window of the exercise.",
  names_activity: "It names an account or file that the exercise used.",
  rule_fits: "Its rule fits this scenario.",
};
