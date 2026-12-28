import { useSearchParams } from "react-router";
import type { Severity } from "@/types/api";

export const PAGE_SIZE = 50;

export const TIME_RANGES = {
  "1h": { label: "Last hour", ms: 3_600_000 },
  "24h": { label: "Last 24 hours", ms: 86_400_000 },
  "7d": { label: "Last 7 days", ms: 604_800_000 },
  "30d": { label: "Last 30 days", ms: 2_592_000_000 },
} as const;
export type TimeRange = keyof typeof TIME_RANGES;

export const SEVERITIES: Severity[] = ["critical", "high", "medium", "low"];

export interface AlertFilters {
  range: TimeRange;
  severity: Severity | "";
  text: string;
  agent: string;
  rule: string;
  sort: "timestamp" | "level";
  order: "asc" | "desc";
  page: number;
}

/** Filters live in the address, so a view survives reloads and the Back button. */
export function useAlertFilters() {
  const [params, setParams] = useSearchParams();
  const range = params.get("range") ?? "";
  const severity = params.get("severity") ?? "";
  const page = Number(params.get("page"));

  const filters: AlertFilters = {
    range: range in TIME_RANGES ? (range as TimeRange) : "24h",
    severity: SEVERITIES.includes(severity as Severity) ? (severity as Severity) : "",
    text: params.get("text") ?? "",
    agent: params.get("agent") ?? "",
    rule: params.get("rule") ?? "",
    sort: params.get("sort") === "level" ? "level" : "timestamp",
    order: params.get("order") === "asc" ? "asc" : "desc",
    page: Number.isInteger(page) && page > 0 ? page : 1,
  };

  /** Any change other than turning the page starts again at page 1. */
  function update(changes: Partial<AlertFilters>) {
    setParams((current) => {
      const next = new URLSearchParams(current);
      if (!("page" in changes)) next.delete("page");
      for (const [name, value] of Object.entries(changes)) {
        if (value === "" || value === 1) next.delete(name);
        else next.set(name, String(value));
      }
      return next;
    });
  }

  return { filters, update };
}

export function toQuery(filters: AlertFilters, asOf: number): URLSearchParams {
  const query = new URLSearchParams({
    start: new Date(asOf - TIME_RANGES[filters.range].ms).toISOString(),
    end: new Date(asOf).toISOString(),
    sort: filters.sort,
    order: filters.order,
    offset: String((filters.page - 1) * PAGE_SIZE),
    limit: String(PAGE_SIZE),
  });
  if (filters.severity) query.set("severity", filters.severity);
  if (filters.text) query.set("text", filters.text);
  if (filters.agent) query.set("agent", filters.agent);
  if (filters.rule) query.set("rule_id", filters.rule);
  return query;
}
