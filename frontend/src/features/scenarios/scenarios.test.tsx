import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test } from "vitest";
import { backend, makeScenario, NOT_CONFIGURED, PASSED, renderApp } from "@/test/render-app";

const SYNTHETIC = makeScenario({
  id: "account",
  name: "Account test scenario",
  category: "privilege_escalation",
  difficulty: "intermediate",
  estimated_minutes: 45,
  telemetry_mode: "synthetic",
  risk_level: "none",
  requires_wazuh: false,
  setup: [],
  required_wazuh_sources: [],
  allowed_action_ids: [],
  maximum_actions: 0,
  expected_evidence: [{ source: "synthetic", description: "Login records." }],
});

beforeEach(() => {
  backend.scenarios = [makeScenario(), SYNTHETIC];
});

const names = () =>
  screen.queryAllByRole("link", { name: /test scenario$/ }).map((link) => link.textContent);

test("lists scenarios and opens one", async () => {
  renderApp("/scenarios");
  const link = await screen.findByRole("link", { name: "SSH test scenario" });
  expect(names()).toHaveLength(2);
  const item = within(link.closest("li") as HTMLElement);
  for (const text of ["Beginner", "About 20 minutes", "Wazuh telemetry", "Read alerts", "Low"]) {
    expect(item.getByText(text)).toBeVisible();
  }
  await userEvent.click(link);
  expect(await screen.findByRole("heading", { level: 1, name: "SSH test scenario" })).toBeVisible();
});

test.each([
  ["Difficulty", "beginner", "SSH test scenario"],
  ["Category", "privilege_escalation", "Account test scenario"],
  ["Telemetry", "synthetic", "Account test scenario"],
  ["Duration", "30", "SSH test scenario"],
])("filters by %s", async (label, value, expected) => {
  renderApp("/scenarios");
  await userEvent.selectOptions(await screen.findByLabelText(label), value);
  expect(names()).toEqual([expected]);
  expect(screen.getByText("1 of 2 scenarios")).toBeVisible();
});

test("combined filters without a match can be cleared", async () => {
  renderApp("/scenarios?difficulty=beginner&telemetry=synthetic");
  expect(await screen.findByText("No scenarios match these filters.")).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Clear filters" }));
  expect(names()).toHaveLength(2);
});

test("files with mistakes are reported", async () => {
  backend.rejectedScenarios = [
    { file: "broken.yaml", problems: [{ location: "name", message: "Field required" }] },
  ];
  renderApp("/scenarios");
  expect(await screen.findByText("broken.yaml")).toBeVisible();
  expect(screen.getByText("name: Field required")).toBeVisible();
  expect(names()).toHaveLength(2);
});

test("a native scenario shows its safety limits and the Wazuh status", async () => {
  backend.checks = { manager: PASSED, indexer: NOT_CONFIGURED };
  renderApp("/scenarios/ssh");
  const safety = within(await screen.findByRole("region", { name: "Safety" }));
  expect(safety.getByText("12 actions, 10 minutes")).toBeVisible();
  expect(safety.getByText("linux.test_action")).toBeVisible();
  expect(safety.getByText("Uses invented account names.")).toBeVisible();
  const requirements = within(screen.getByRole("region", { name: "Requirements" }));
  expect(await requirements.findByText("Check passed")).toBeVisible();
  expect(requirements.getByText("Not configured")).toBeVisible();
  expect(requirements.getByText("The SSH server is running.")).toBeVisible();
});

test("a synthetic scenario is labelled and needs no Wazuh", async () => {
  renderApp("/scenarios/account");
  expect(await screen.findByText("(Synthetic telemetry)")).toBeVisible();
  expect(screen.getByText("None. This exercise works without Wazuh.")).toBeVisible();
  expect(screen.queryByText("Permitted actions")).not.toBeInTheDocument();
});

test("starting is not offered before it works", async () => {
  renderApp("/scenarios/ssh");
  expect(await screen.findByText("This exercise cannot be started yet.")).toBeVisible();
  expect(screen.queryByRole("button", { name: /start/i })).not.toBeInTheDocument();
});

test("an unknown scenario is explained", async () => {
  renderApp("/scenarios/nope");
  expect(await screen.findByRole("heading", { name: "Scenario not found" })).toBeVisible();
});
