import type { ReportSummary, ScoreCategory } from "@/types/api";

/** How many of the latest reports count as "recent". */
export const RECENT = 5;

export interface CategoryPerformance {
  category: ScoreCategory;
  /** Share of the possible points in percent. */
  overall: number;
  /** Null when none of the recent reports had this category. */
  recent: number | null;
}

function shares(reports: ReportSummary[]): Map<ScoreCategory, number> {
  const sums = new Map<ScoreCategory, { points: number; possible: number }>();
  for (const { category, points, possible } of reports.flatMap((report) => report.categories)) {
    const sum = sums.get(category) ?? { points: 0, possible: 0 };
    sums.set(category, { points: sum.points + points, possible: sum.possible + possible });
  }
  return new Map(
    [...sums].map(([category, sum]) => [category, Math.round((sum.points / sum.possible) * 100)]),
  );
}

/** Weakest category first. `reports` are ordered from the newest to the oldest. */
export function byCategory(reports: ReportSummary[]): CategoryPerformance[] {
  const recent = shares(reports.slice(0, RECENT));
  return [...shares(reports)]
    .map(([category, overall]) => ({ category, overall, recent: recent.get(category) ?? null }))
    .sort((a, b) => a.overall - b.overall);
}

export interface ScenarioPerformance {
  id: string;
  name: string;
  attempts: number;
  first: number;
  latest: number;
  best: number;
}

export function byScenario(reports: ReportSummary[]): ScenarioPerformance[] {
  const scenarios = new Map<string, ScenarioPerformance>();
  for (const { scenario_id: id, scenario_name: name, score } of reports) {
    const known = scenarios.get(id);
    if (!known) {
      scenarios.set(id, { id, name, attempts: 1, first: score, latest: score, best: score });
    } else {
      // Each further report is older.
      known.attempts += 1;
      known.first = score;
      known.best = Math.max(known.best, score);
    }
  }
  return [...scenarios.values()];
}
