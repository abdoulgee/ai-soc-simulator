import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test } from "vitest";
import {
  backend,
  lastRequest,
  makeExercise,
  makeScenario,
  NOT_CONFIGURED,
  PASSED,
  renderApp,
} from "@/test/render-app";
import type { SimulationAction } from "@/types/api";
import { formatDuration } from "@/utils/format";

const ACTION: SimulationAction = {
  id: 7,
  sequence: 1,
  action_id: "linux.test_action",
  description: "Does a harmless test.",
  parameters: { username: "training-a" },
  status: "awaiting_approval",
  message: null,
  proposed_at: "2026-01-01T00:00:00Z",
  started_at: null,
  ended_at: null,
};

const SYNTHETIC = makeScenario({
  id: "account",
  telemetry_mode: "synthetic",
  requires_wazuh: false,
  permitted_actions: [],
  maximum_actions: 0,
});

beforeEach(() => {
  backend.scenarios = [makeScenario(), SYNTHETIC];
  backend.checks = { manager: PASSED, indexer: PASSED };
});

const click = async (name: string) => userEvent.click(await screen.findByRole("button", { name }));

test("local activity starts only after confirmation", async () => {
  renderApp("/scenarios/ssh");
  await userEvent.click(await screen.findByLabelText(/Ask before each action/));
  await waitFor(() => expect(screen.getByRole("button", { name: "Start exercise" })).toBeEnabled());
  await click("Start exercise");
  const dialog = within(screen.getByRole("dialog"));
  expect(dialog.getByText("Does a harmless test.")).toBeVisible();
  expect(dialog.getByText("Uses invented account names.")).toBeVisible();
  expect(lastRequest("POST", "/exercises")).toBeUndefined();

  await userEvent.click(dialog.getByRole("button", { name: "Allow and start" }));
  expect(await screen.findByText("Running")).toBeVisible();
  expect(lastRequest("POST", "/exercises")?.body).toEqual({
    scenario_id: "ssh",
    approval_mode: "manual",
  });
  expect(lastRequest("POST", "/exercises/ex-1/start")?.body).toEqual({
    confirm_local_activity: true,
  });
});

test("cancelling the confirmation starts nothing", async () => {
  renderApp("/scenarios/ssh");
  await waitFor(() => expect(screen.getByRole("button", { name: "Start exercise" })).toBeEnabled());
  await click("Start exercise");
  await click("Cancel");
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  expect(lastRequest("POST", "/exercises")).toBeUndefined();
});

test("a Wazuh exercise is blocked until both checks pass", async () => {
  backend.checks = { manager: PASSED, indexer: NOT_CONFIGURED };
  renderApp("/scenarios/ssh");
  expect(await screen.findByText(/Both Wazuh connections must pass/)).toBeVisible();
  expect(screen.getByRole("button", { name: "Start exercise" })).toBeDisabled();
});

test("a synthetic exercise starts directly", async () => {
  backend.checks = { manager: NOT_CONFIGURED, indexer: NOT_CONFIGURED };
  renderApp("/scenarios/account");
  await click("Start exercise");
  expect(await screen.findByText("Running")).toBeVisible();
  expect(lastRequest("POST", "/exercises/ex-1/start")?.body).toEqual({
    confirm_local_activity: false,
  });
});

test("an exercise that cannot start is discarded and the reason is shown", async () => {
  const error = {
    code: "exercise_active",
    message: "Another one is active.",
    request_id: null,
  };
  backend.overrides["POST /exercises/ex-1/start"] = {
    status: 409,
    body: { error: { ...error, details: [] } },
  };
  renderApp("/scenarios/account");
  await click("Start exercise");
  expect(await screen.findByRole("alert")).toHaveTextContent("Another one is active.");
  expect(lastRequest("POST", "/exercises/ex-1/stop")).toBeDefined();
});

test("pause, resume and stop", async () => {
  backend.exercises = [makeExercise()];
  renderApp("/exercises/ex-1");
  await click("Pause");
  expect(await screen.findByText("Paused")).toBeVisible();
  await click("Resume");
  expect(await screen.findByText("Running")).toBeVisible();
  await click("Stop");
  expect(lastRequest("POST", "/exercises/ex-1/stop")).toBeUndefined();
  await click("Stop exercise");
  expect(await screen.findByText("Cancelled")).toBeVisible();
  expect(screen.getByText("1:05")).toBeVisible();
  for (const name of ["Pause", "Resume", "Stop"]) {
    expect(screen.queryByRole("button", { name })).not.toBeInTheDocument();
  }
});

test("a waiting action can be approved", async () => {
  backend.exercises = [makeExercise({ approval_mode: "manual", actions: [ACTION] })];
  renderApp("/exercises/ex-1");
  const panel = within(await screen.findByRole("region", { name: "Waiting for your approval" }));
  expect(panel.getByText(/username: training-a/)).toBeVisible();
  await userEvent.click(panel.getByRole("button", { name: "Approve" }));
  await waitFor(() =>
    expect(lastRequest("POST", "/exercises/ex-1/actions/7/approve")).toBeDefined(),
  );
});

test("actions stay hidden until the user opens them", async () => {
  const done = {
    ...ACTION,
    status: "completed" as const,
    ended_at: "2026-01-01T00:00:01Z",
  };
  backend.exercises = [makeExercise({ actions: [done] })];
  renderApp("/exercises/ex-1");
  expect(await screen.findByText("1 of 3 completed")).toBeVisible();
  expect(screen.getByText(/username: training-a/)).not.toBeVisible();
  await userEvent.click(screen.getByText("Simulation actions"));
  expect(screen.getByText(/username: training-a/)).toBeVisible();
});

test("every synthetic record is labelled", async () => {
  backend.exercises = [
    makeExercise({
      telemetry_mode: "synthetic",
      planned_actions: 0,
      synthetic_records: ["a", "b"].map((id) => ({
        origin: "synthetic",
        id,
        timestamp: "2026-01-01T00:00:00Z",
        severity: "high",
        title: `Record ${id}`,
        host: "training-host",
        log: "log line",
      })),
    }),
  ];
  renderApp("/exercises/ex-1");
  const panel = within(await screen.findByRole("region", { name: "Synthetic telemetry" }));
  expect(panel.getAllByRole("cell", { name: "Synthetic" })).toHaveLength(2);
  expect(screen.queryByText("Open SOC Dashboard")).not.toBeInTheDocument();
});

test("a lost backend is not shown as the current state", async () => {
  backend.exercises = [makeExercise()];
  renderApp("/exercises/ex-1");
  await screen.findByText("Running");
  backend.up = false;
  expect(await screen.findByText(/current state is unknown/, {}, { timeout: 3000 })).toBeVisible();
});

test("lists exercises on their page and the overview", async () => {
  renderApp("/exercises");
  expect(await screen.findByText(/No exercises yet/)).toBeVisible();
  backend.exercises = [makeExercise({ status: "completed" })];
  await userEvent.click(screen.getByRole("link", { name: "Overview" }));
  const recent = within(await screen.findByRole("region", { name: "Recent exercises" }));
  await userEvent.click(recent.getByRole("link", { name: "SSH test scenario" }));
  expect(await screen.findByText("Simulation finished")).toBeVisible();
});

test("an unknown exercise is explained", async () => {
  renderApp("/exercises/nope");
  expect(await screen.findByRole("heading", { name: "Exercise not found" })).toBeVisible();
});

test("durations", () => {
  expect([0, 65_000, 3_723_000].map(formatDuration)).toEqual(["0:00", "1:05", "1:02:03"]);
});
