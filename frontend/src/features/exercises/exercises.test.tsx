import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test } from "vitest";
import {
  backend,
  lastRequest,
  makeAlert,
  makeExercise,
  makeExerciseAlerts,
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
  telemetry_sources: [],
  requires_wazuh: false,
  permitted_actions: [],
  maximum_actions: 0,
});

beforeEach(() => {
  backend.scenarios = [makeScenario(), SYNTHETIC];
  backend.checks = { manager: PASSED, indexer: PASSED };
  backend.endpoint = { id: "001", name: "test-host" };
});

/** The history on the scenario page also says "Running" for a moment. */
async function expectRunningExercise() {
  expect(await screen.findByRole("button", { name: "Pause" })).toBeVisible();
  expect(screen.getByText("Running")).toBeVisible();
}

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
  await expectRunningExercise();
  expect(lastRequest("POST", "/exercises")?.body).toEqual({
    scenario_id: "ssh",
    approval_mode: "manual",
    planned_by: "scenario",
    telemetry_source: "wazuh",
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
  await expectRunningExercise();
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
      telemetry_source: null,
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

test("a Wazuh exercise needs the agent of this computer", async () => {
  backend.endpoint = null;
  renderApp("/scenarios/ssh");
  expect(await screen.findByText(/Choose the Wazuh agent of this computer/)).toBeVisible();
  expect(screen.getByRole("button", { name: "Start exercise" })).toBeDisabled();
});

const RELATED = {
  id: 12,
  alert: makeAlert(1, "medium", 10),
  confidence: "low" as const,
  reasons: ["same_endpoint" as const, "rule_fits" as const],
};

test("related alerts explain the match and open without asking Wazuh", async () => {
  backend.exercises = [makeExercise()];
  backend.exerciseAlerts = makeExerciseAlerts({ items: [RELATED] });
  renderApp("/exercises/ex-1");
  await click("Test alert 1");
  const reasons = within(screen.getByRole("region", { name: /Low match/ }));
  expect(reasons.getByText("Its rule fits this scenario.")).toBeVisible();
  expect(reasons.queryByText(/names an account/)).not.toBeInTheDocument();
  expect(screen.getByText(/raw-1/)).toBeVisible();
  expect(screen.queryByRole("button", { name: "Same rule" })).not.toBeInTheDocument();
  expect(backend.requests.some(({ path }) => path.startsWith("/wazuh/alerts"))).toBe(false);
});

test("a failed search keeps the alerts found earlier", async () => {
  backend.exercises = [makeExercise()];
  backend.exerciseAlerts = makeExerciseAlerts({ items: [RELATED], is_complete: false });
  backend.overrides["POST /exercises/ex-1/alerts/refresh"] = {
    status: 502,
    body: { error: { code: "timeout", message: "Too slow.", request_id: null, details: [] } },
  };
  renderApp("/exercises/ex-1");
  expect(await screen.findByText("The last search failed.")).toBeVisible();
  expect(screen.getByRole("button", { name: "Test alert 1" })).toBeVisible();
  expect(screen.getByText(/too many alerts/)).toBeVisible();
});

test("a finished search is repeated only on request", async () => {
  backend.exercises = [makeExercise({ status: "completed" })];
  backend.exerciseAlerts = makeExerciseAlerts({
    is_open: false,
    checked_at: "2026-01-01T00:11:00Z",
  });
  renderApp("/exercises/ex-1");
  expect(await screen.findByText("No related alerts were found.")).toBeVisible();
  expect(lastRequest("POST", "/exercises/ex-1/alerts/refresh")).toBeUndefined();
  await click("Search again");
  await waitFor(() => expect(lastRequest("POST", "/exercises/ex-1/alerts/refresh")).toBeDefined());
});

test("local telemetry is the default and needs no Wazuh", async () => {
  backend.scenarios = [makeScenario({ telemetry_sources: ["local", "wazuh"] })];
  backend.checks = { manager: NOT_CONFIGURED, indexer: NOT_CONFIGURED };
  renderApp("/scenarios/ssh");
  const start = await screen.findByRole("button", { name: "Start exercise" });
  expect(screen.getByLabelText(/Local telemetry/)).toBeChecked();
  await userEvent.click(screen.getByLabelText(/Wazuh telemetry/));
  expect(await screen.findByText(/Both Wazuh connections must pass/)).toBeVisible();
  expect(start).toBeDisabled();

  await userEvent.click(screen.getByLabelText(/Local telemetry/));
  await userEvent.click(start);
  await click("Allow and start");
  await expectRunningExercise();
  expect(lastRequest("POST", "/exercises")?.body).toMatchObject({ telemetry_source: "local" });
});

const LOCAL = {
  id: 3,
  alert: {
    ...makeAlert(1, "medium", 0),
    origin: "local" as const,
    index: "local",
    rule: {
      ...makeAlert(1, "medium", 0).rule,
      id: "local-file-modified",
      level: null,
      description: "File content changed.",
    },
    agent: { id: null, name: "my-laptop", ip: null },
    location: "/data/training-files/a.txt",
  },
  confidence: "high" as const,
  reasons: ["same_endpoint" as const, "names_activity" as const],
};

test("local alerts are never presented as Wazuh alerts", async () => {
  backend.exercises = [makeExercise({ telemetry_source: "local" })];
  backend.exerciseAlerts = makeExerciseAlerts({
    origin: "local",
    agent_id: null,
    agent_name: null,
    is_complete: false,
    items: [LOCAL],
  });
  renderApp("/exercises/ex-1");
  expect(await screen.findByText(/They do not come from Wazuh/)).toBeVisible();
  const panel = within(screen.getByRole("region", { name: "Local alerts" }));
  expect(panel.getByText("/data/training-files/a.txt")).toBeVisible();
  expect(panel.getByText(/could not watch the whole time/)).toBeVisible();
  expect(screen.queryByRole("button", { name: "Search again" })).not.toBeInTheDocument();

  await click("File content changed.");
  expect(screen.getByText("It was detected on this computer.")).toBeVisible();
  expect(screen.getByText("my-laptop")).toBeVisible();
  // Once in the overview of the exercise and once in the open alert.
  expect(screen.getAllByText("Local telemetry")).toHaveLength(2);
  expect(screen.queryByText("Wazuh telemetry")).not.toBeInTheDocument();

  await userEvent.click(screen.getByRole("checkbox", { name: /File content changed/ }));
  expect(await screen.findByText("(Local)")).toBeVisible();
  expect(lastRequest("POST", "/exercises/ex-1/alerts/refresh")).toBeUndefined();
});
