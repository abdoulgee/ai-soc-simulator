import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test } from "vitest";
import {
  backend,
  lastRequest,
  makeAlert,
  makeEvaluation,
  makeExercise,
  makeExerciseAlerts,
  makeInvestigation,
  renderApp,
} from "@/test/render-app";
import type { InvestigationInput } from "@/types/api";

const PATH = "/exercises/ex-1/investigation";
const RECORDS = ["syn-01", "syn-02"].map((id) => ({
  origin: "synthetic" as const,
  id,
  timestamp: "2026-01-01T00:00:00Z",
  severity: "low" as const,
  title: `Record ${id}`,
  host: "training-host",
  log: "log line",
}));

beforeEach(() => {
  backend.exercises = [
    makeExercise({
      status: "completed",
      telemetry_mode: "synthetic",
      planned_actions: 0,
      synthetic_records: RECORDS,
    }),
  ];
});

const open = async (name: RegExp) => userEvent.click(await screen.findByRole("link", { name }));
const saved = () => lastRequest("PUT", PATH)?.body as InvestigationInput | undefined;
const waitUntilSaved = () =>
  waitFor(() => expect(screen.getByText("All changes saved")).toBeVisible(), { timeout: 3_000 });

test("marks evidence with a comment and saves it automatically", async () => {
  renderApp("/exercises/ex-1");
  await userEvent.click(await screen.findByLabelText(/Mark as evidence: Record syn-02/));
  await userEvent.type(screen.getByLabelText("Why it matters"), "Odd time");
  expect(screen.getByRole("link", { name: "Evidence (1)" })).toBeVisible();
  await waitUntilSaved();
  expect(saved()?.evidence).toEqual([{ source: "synthetic", id: "syn-02", comment: "Odd time" }]);
  await userEvent.click(screen.getByRole("button", { name: /Remove from evidence/ }));
  expect(screen.getByLabelText(/Mark as evidence: Record syn-02/)).not.toBeChecked();
});

test("marks a Wazuh alert as evidence without opening it", async () => {
  backend.exercises = [makeExercise({ status: "completed" })];
  backend.exerciseAlerts = makeExerciseAlerts({
    items: [{ id: 12, alert: makeAlert(1, "low", 5), confidence: "high", reasons: [] }],
  });
  renderApp("/exercises/ex-1");
  await userEvent.click(await screen.findByLabelText(/Mark as evidence: Test alert 1/));
  expect(screen.queryByText("Raw event")).not.toBeInTheDocument();
  await waitUntilSaved();
  expect(saved()?.evidence).toEqual([{ source: "wazuh", id: "12", comment: "" }]);
});

test("adds, edits and deletes notes, and keeps an unfinished one", async () => {
  renderApp("/exercises/ex-1?view=notes");
  await userEvent.selectOptions(await screen.findByLabelText("Kind"), "hypothesis");
  await userEvent.type(screen.getByLabelText("Note"), "Guessed password");
  await open(/^Findings/);
  await open(/^Notes/);
  expect(screen.getByLabelText("Note")).toHaveValue("Guessed password");
  await userEvent.click(screen.getByRole("button", { name: "Add note" }));
  await open(/^Submit/);
  expect(screen.getByText("0 records, 1 note")).toBeVisible();
  await open(/^Notes/);
  await userEvent.click(screen.getByRole("button", { name: "Edit" }));
  await userEvent.type(screen.getByLabelText("Note"), "!");
  await userEvent.click(screen.getByRole("button", { name: "Save note" }));
  await waitUntilSaved();
  expect(saved()?.notes).toMatchObject([{ kind: "hypothesis", text: "Guessed password!" }]);
  expect(saved()?.notes[0]).not.toHaveProperty("created_at");
  await userEvent.click(screen.getByRole("button", { name: "Delete" }));
  expect(screen.getByText("No notes yet.")).toBeVisible();
});

test("answers questions, then submits what is on the screen", async () => {
  renderApp("/exercises/ex-1?view=findings");
  await userEvent.click(await screen.findByLabelText("An attack"));
  await open(/^Submit/);
  expect(screen.getByText("An attack")).toBeVisible();
  expect(screen.getByText("1 of 2 questions are not answered.")).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Submit investigation" }));
  expect(lastRequest("POST", `${PATH}/submit`)).toBeUndefined();
  await userEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Submit" }));
  expect(await screen.findByText(/Your work can no longer be changed/)).toBeVisible();
  expect(screen.getByText("100 of 100", { selector: "p" })).toBeVisible();
  // The last change was saved first, and exactly that revision was submitted.
  expect(saved()?.answers).toEqual({ cause: ["attack"] });
  expect(lastRequest("POST", `${PATH}/submit`)?.body).toEqual({ revision: 1 });
  await open(/^Findings/);
  expect(screen.getByLabelText("An attack")).toBeDisabled();
  await open(/^Notes/);
  expect(screen.queryByRole("button", { name: "Add note" })).not.toBeInTheDocument();
});

test.each([
  ["running", /after the simulation has finished/],
  ["cancelled", /cannot be submitted/],
] as const)("a %s exercise cannot be submitted", async (status, reason) => {
  backend.exercises = [makeExercise({ status })];
  renderApp("/exercises/ex-1?view=submit");
  expect(await screen.findByText(reason)).toBeVisible();
  expect(screen.getByRole("button", { name: "Submit investigation" })).toBeDisabled();
});

test("changes from another window are not overwritten", async () => {
  renderApp("/exercises/ex-1?view=findings");
  await screen.findByLabelText("An attack");
  backend.investigation = makeInvestigation({ revision: 3, answers: { cause: ["mistake"] } });
  await userEvent.click(screen.getByLabelText("An attack"));
  const alert = await screen.findByRole("alert", {}, { timeout: 3_000 });
  expect(alert).toHaveTextContent("Not saved. Changed elsewhere.");
  await userEvent.click(within(alert).getByRole("button", { name: "Load the saved version" }));
  await waitFor(() => expect(screen.getByLabelText("A mistake")).toBeChecked());
  expect(backend.investigation.revision).toBe(3);
});

test("leaving the page saves the last change, and coming back shows it", async () => {
  renderApp("/exercises/ex-1?view=findings");
  await userEvent.click(await screen.findByLabelText("An attack"));
  await userEvent.click(screen.getByRole("link", { name: "Investigations" }));
  await waitFor(() => expect(saved()?.answers).toEqual({ cause: ["attack"] }));
  await userEvent.click(await screen.findByRole("link", { name: "SSH test scenario" }));
  await open(/^Findings \(1 of 2\)/);
  expect(screen.getByLabelText("An attack")).toBeChecked();
});

test("records stay readable when the investigation cannot be loaded", async () => {
  backend.overrides[`GET ${PATH}`] = {
    status: 500,
    body: { error: { code: "internal_error", message: "Broken.", request_id: null, details: [] } },
  };
  renderApp("/exercises/ex-1");
  expect(await screen.findByText("Your investigation could not be loaded")).toBeVisible();
  expect(screen.getByText("Record syn-01")).toBeVisible();
  expect(screen.queryByLabelText(/Mark as evidence/)).not.toBeInTheDocument();
});

test("lists only started exercises", async () => {
  backend.exercises = [
    makeExercise({ investigation_status: "submitted", score: 85 }),
    makeExercise({ id: "ex-2", scenario_name: "Unused", status: "ready", started_at: null }),
  ];
  renderApp("/investigations");
  expect(await screen.findByText("Submitted")).toBeVisible();
  expect(screen.getByText("85 of 100")).toBeVisible();
  expect(screen.queryByText("Unused")).not.toBeInTheDocument();
});

const submitted = () =>
  makeInvestigation({ status: "submitted", revision: 1, submitted_at: "2026-01-01T01:00:00Z" });

test("a submitted investigation opens with its results", async () => {
  backend.investigation = submitted();
  const finding = {
    category: "threat_identification" as const,
    importance: "critical" as const,
    note: null,
    explanation: "Because of the log.",
  };
  backend.evaluation = makeEvaluation({
    score: 45,
    level: "beginning",
    level_is_limited: true,
    findings_points: 50,
    findings: [
      {
        ...finding,
        id: "a",
        outcome: "incorrect",
        points: 0,
        possible: 50,
        question: "What was the cause?",
        given: ["A mistake"],
        expected: ["An attack"],
      },
      {
        ...finding,
        id: "b",
        outcome: "correct",
        points: 50,
        possible: 50,
        question: "Login records",
        given: ["2 matching records marked"],
        expected: ["At least 1 matching record marked"],
      },
    ],
    penalties: [{ question: "Respond", answer: "Delete the logs", points: 5, reason: "Harmful." }],
    coverage: [
      {
        description: "Login records",
        records: ["syn-01", "syn-02"].map((id) => ({
          source: "synthetic",
          id,
          label: `Record ${id}`,
          time: "2026-01-01T00:00:00Z",
          is_marked: id === "syn-01",
        })),
      },
    ],
    other_marked_records: 1,
    recommendations: [
      { category: "threat_identification", lost_points: 50, text: "Test your first idea." },
    ],
  });
  renderApp("/exercises/ex-1");
  expect(await screen.findByText("45 of 100")).toBeVisible();
  expect(screen.getByText(/A critical finding was not correct/)).toBeVisible();
  expect(screen.getByText("Somebody guessed a password.")).toBeVisible();
  const wrong = screen.getByRole("region", { name: "Incorrect conclusions" });
  for (const text of ["A mistake", "An attack", "Delete the logs", "−5"]) {
    expect(within(wrong).getByText(text)).toBeVisible();
  }
  expect(screen.getByRole("region", { name: "Correct findings" })).toBeVisible();
  expect(screen.queryByRole("region", { name: "Missed findings" })).not.toBeInTheDocument();
  expect(screen.getByText("1 of 2 marked")).toBeVisible();
  expect(screen.getByText("Record syn-02")).toBeInTheDocument();
  expect(screen.getByText("Test your first idea.")).toBeVisible();
  await open(/Review your answers/);
  expect(screen.getByLabelText("An attack")).toBeDisabled();
});

test("results are not requested or offered before submission", async () => {
  renderApp("/exercises/ex-1?view=results");
  await screen.findByLabelText(/Mark as evidence: Record syn-01/);
  expect(screen.queryByRole("link", { name: "Results" })).not.toBeInTheDocument();
  expect(lastRequest("GET", "/exercises/ex-1/evaluation")).toBeUndefined();
});

test("the work stays readable when the results cannot be loaded", async () => {
  backend.investigation = submitted();
  backend.overrides["GET /exercises/ex-1/evaluation"] = {
    status: 500,
    body: { error: { code: "internal_error", message: "Broken.", request_id: null, details: [] } },
  };
  renderApp("/exercises/ex-1");
  expect(
    await screen.findByText("Your results could not be loaded", {}, { timeout: 5_000 }),
  ).toBeVisible();
  await open(/^Evidence/);
  expect(screen.getByText("Record syn-01")).toBeVisible();
});
