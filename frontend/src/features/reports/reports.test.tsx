import { act, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { byCategory, byScenario } from "@/features/reports/performance";
import {
  backend,
  makeCoaching,
  makeEvaluation,
  makeExercise,
  makeReport,
  makeScenario,
  renderApp,
} from "@/test/render-app";
import type { ReportSummary } from "@/types/api";

const report = (id: string, score: number, changes: Partial<ReportSummary> = {}) =>
  makeReport({ exercise_id: id, score, ...changes });

test("lists reports, filters them and opens one", async () => {
  backend.reports = [
    report("a", 95, { telemetry_mode: "native", telemetry_source: "local" }),
    report("b", 40, { scenario_name: "File scenario", level: "beginning" }),
  ];
  renderApp("/reports");
  const table = within(await screen.findByRole("table", { name: "Reports, newest first" }));
  expect(table.getByText("95 of 100")).toBeVisible();
  expect(table.getAllByText("20:05")).toHaveLength(2);
  expect(table.getByText("Local telemetry")).toBeVisible();
  expect(table.getByText("Synthetic telemetry")).toBeVisible();

  await userEvent.type(screen.getByLabelText("Scenario"), "file");
  expect(screen.getByText("1 of 2 reports")).toBeVisible();
  await userEvent.selectOptions(screen.getByLabelText("Level"), "excellent");
  expect(screen.getByText("No reports match these filters.")).toBeVisible();
  await userEvent.selectOptions(screen.getByLabelText("Level"), "");
  await userEvent.click(screen.getByRole("link", { name: "File scenario" }));
  expect(await screen.findByRole("heading", { name: "Report: File scenario" })).toBeVisible();
});

test("explains why there is no report", async () => {
  backend.exercises = [makeExercise({ status: "completed", investigation_status: "draft" })];
  renderApp("/reports");
  expect(await screen.findByText(/No reports yet/)).toBeVisible();
  expect(await screen.findByText(/One finished exercise has no report yet/)).toBeVisible();
});

test("a report shows the work, the origin of evidence, and AI text as such", async () => {
  backend.reports = [
    makeReport({
      evaluation: makeEvaluation({ score: 80 }),
      answers: [{ question: "What happened?", answer: ["Line one\nLine two"] }],
      evidence: [
        {
          source: "synthetic",
          id: "s-1",
          label: "A login",
          time: "2026-01-01T00:00:00Z",
          comment: "<b>odd</b>",
        },
        { source: "wazuh", id: "1", label: "An alert", time: null, comment: "" },
      ],
      notes: [
        { id: "n", kind: "hypothesis", text: "Guessed.", created_at: "2026-01-01T00:00:00Z" },
      ],
      actions: [
        {
          sequence: 1,
          action_id: "linux.test_action",
          description: "Does a harmless test.",
          parameters: { name: "x" },
          status: "completed",
          message: null,
          started_at: "2026-01-01T00:00:00Z",
        },
      ],
      ai_explanation: makeCoaching(),
    }),
  ];
  renderApp("/reports/ex-1");
  expect(await screen.findByText("80 of 100")).toBeVisible();
  const evidence = within(screen.getByRole("region", { name: "Evidence you marked (2)" }));
  expect(evidence.getByText("(Synthetic)")).toBeVisible();
  expect(evidence.getByText("(Wazuh)")).toBeVisible();
  expect(evidence.getByText("<b>odd</b>")).toBeVisible();
  expect(screen.getByText(/The simulation’s own record. It is not telemetry/)).toBeVisible();
  expect(screen.getByText(/Written by the AI model/)).toBeVisible();
  expect(screen.getByRole("link", { name: "Download as Markdown" })).toHaveAttribute(
    "href",
    "/api/v1/reports/ex-1/export?format=markdown",
  );
});

test("a report before the submission points to the investigation", async () => {
  backend.overrides["GET /reports/ex-1"] = {
    status: 409,
    body: {
      error: { code: "not_submitted", message: "Not yet.", request_id: "r", details: [] },
    },
  };
  renderApp("/reports/ex-1");
  expect(await screen.findByRole("link", { name: "Submit your findings first" })).toHaveAttribute(
    "href",
    "/exercises/ex-1",
  );
});

test("performance shows each score as a link, in the order of submission", async () => {
  backend.reports = [report("new", 90), report("old", 40)];
  renderApp("/reports?view=performance");
  const scores = within(await screen.findByRole("region", { name: "Scores" }));
  const points = scores.getAllByRole("link");
  expect(points.map((point) => point.getAttribute("href"))).toEqual([
    "/reports/old",
    "/reports/new",
  ]);
  act(() => points[0]?.focus());
  expect(await scores.findByText("40 of 100")).toBeVisible();
});

test("one report is not presented as a trend", async () => {
  backend.reports = [report("a", 90)];
  renderApp("/reports?view=performance");
  expect(await screen.findByText(/The chart appears after the second one/)).toBeVisible();
});

test("performance figures", () => {
  const points = (earned: number) => ({
    categories: [
      { category: "response" as const, points: 10, possible: 10 },
      { category: "completeness" as const, points: earned, possible: 10 },
    ],
  });
  // The newest report comes first.
  const reports = [
    ...[10, 10, 10, 10, 10].map((earned, index) => report(`r${index}`, 90, points(earned))),
    report("first", 30, points(0)),
  ];
  expect(byCategory(reports)).toEqual([
    { category: "completeness", overall: 83, recent: 100 },
    { category: "response", overall: 100, recent: 100 },
  ]);
  expect(byScenario(reports)).toEqual([
    { id: "ssh", name: "SSH test scenario", attempts: 6, first: 30, latest: 90, best: 90 },
  ]);
});

test("the exercise history can be filtered and shows everything on request", async () => {
  backend.exercises = Array.from({ length: 60 }, (_, index) =>
    makeExercise({
      id: `ex-${index}`,
      status: index === 0 ? "cancelled" : "completed",
      scenario_name: `Scenario ${index}`,
    }),
  );
  renderApp("/exercises");
  expect(await screen.findByText("50 of 60 shown")).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Show more" }));
  expect(screen.getAllByRole("row")).toHaveLength(61);
  await userEvent.selectOptions(screen.getByLabelText("Simulation"), "cancelled");
  expect(screen.getByText("1 of 60 exercises")).toBeVisible();
});

test("a scenario lists its own exercises", async () => {
  backend.scenarios = [makeScenario()];
  backend.exercises = [makeExercise(), makeExercise({ id: "ex-2", scenario_id: "other" })];
  renderApp("/scenarios/ssh");
  const history = await screen.findByRole("region", { name: "Your exercises with this scenario" });
  expect(within(history).getAllByRole("row")).toHaveLength(2);
});
