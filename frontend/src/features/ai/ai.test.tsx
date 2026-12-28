import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import {
  backend,
  lastRequest,
  makeAiProvider,
  makeCoaching,
  makeEvaluation,
  makeExercise,
  makeInvestigation,
  makeScenario,
  NO_REPLY,
  PASSED,
  renderApp,
} from "@/test/render-app";

const click = async (name: string) => userEvent.click(await screen.findByRole("button", { name }));

test("a local model is saved without a key, then checked", async () => {
  renderApp("/ai-providers");
  await userEvent.type(await screen.findByLabelText("Model"), "llama");
  expect(screen.getByLabelText("API key (if the server needs one)")).not.toBeRequired();
  await click("Save and check");
  expect(await screen.findByText("Check passed")).toBeVisible();
  expect(lastRequest("PUT", "/ai/provider")?.body).toEqual({
    kind: "openai_compatible",
    base_url: "http://127.0.0.1:11434/v1",
    model: "llama",
  });
});

test("Claude needs a key, and the saved key is never shown", async () => {
  renderApp("/ai-providers");
  await userEvent.selectOptions(await screen.findByLabelText("Type"), "anthropic");
  expect(screen.queryByLabelText("Address")).not.toBeInTheDocument();
  expect(screen.getByLabelText("Model")).toHaveValue("claude-opus-5-6");
  const key = screen.getByLabelText("API key");
  expect(key).toBeRequired();
  expect(key).toHaveAttribute("type", "password");
  await userEvent.type(key, "test-key");
  await click("Save and check");
  await screen.findByText("Check passed");
  expect(lastRequest("PUT", "/ai/provider")?.body).toEqual({
    kind: "anthropic",
    model: "claude-opus-5-6",
    api_key: "test-key",
  });
  expect(key).toHaveValue("");
  expect(key).not.toBeRequired();
});

test("opening the page does not contact the provider", async () => {
  backend.ai = makeAiProvider();
  renderApp("/ai-providers");
  await screen.findByText("Check passed");
  expect(lastRequest("GET", "/ai/provider/models")).toBeUndefined();
});

test("AI can be turned off and removed", async () => {
  backend.ai = makeAiProvider();
  renderApp("/ai-providers");
  await click("Turn off");
  expect(await screen.findByText(/AI is turned off/)).toBeVisible();
  await click("Remove");
  const dialog = within(await screen.findByRole("dialog"));
  await userEvent.click(dialog.getByRole("button", { name: "Remove" }));
  await waitFor(() => expect(backend.ai).toBeNull());
  expect(await screen.findByLabelText("Model")).toHaveValue("");
});

function openScenario() {
  backend.scenarios = [makeScenario({ supports_ai_planning: true })];
  backend.checks = { manager: PASSED, indexer: PASSED };
  backend.endpoint = { id: "001", name: "test-host" };
  renderApp("/scenarios/ssh");
}

test("without a provider only the fixed plan can be chosen", async () => {
  openScenario();
  expect(await screen.findByText(/AI is optional and not set up/)).toBeVisible();
  expect(screen.getByRole("radio", { name: /Variation written by AI/ })).toBeDisabled();
  await click("Start exercise");
  await click("Allow and start");
  await screen.findByRole("button", { name: "Pause" });
  expect(lastRequest("POST", "/exercises")?.body).toMatchObject({ planned_by: "scenario" });
});

test("an AI plan is requested when it was chosen", async () => {
  backend.ai = makeAiProvider();
  openScenario();
  const option = await screen.findByRole("radio", { name: /Variation written by AI/ });
  await waitFor(() => expect(option).toBeEnabled());
  await userEvent.click(option);
  await click("Start exercise");
  await click("Allow and start");
  await screen.findByRole("button", { name: "Pause" });
  expect(lastRequest("POST", "/exercises")?.body).toMatchObject({ planned_by: "ai" });
});

test("waiting for the plan can be cancelled, which discards the exercise", async () => {
  backend.ai = makeAiProvider();
  backend.overrides["POST /exercises/ex-1/start"] = NO_REPLY;
  openScenario();
  const option = await screen.findByRole("radio", { name: /Variation written by AI/ });
  await waitFor(() => expect(option).toBeEnabled());
  await userEvent.click(option);
  await click("Start exercise");
  await click("Allow and start");
  expect(await screen.findByText(/nothing runs until the plan has been checked/)).toBeVisible();
  await click("Cancel");
  await waitFor(() => expect(lastRequest("POST", "/exercises/ex-1/stop")).toBeDefined());
  await waitFor(() => expect(screen.getByRole("button", { name: "Start exercise" })).toBeEnabled());
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});

test("the plan is labelled as written by AI", async () => {
  backend.exercises = [makeExercise({ planned_by: "ai", plan_summary: "I varied the names." })];
  renderApp("/exercises/ex-1");
  const summary = await screen.findByText("I varied the names.");
  expect(summary).not.toBeVisible();
  await userEvent.click(screen.getByText(/Simulation actions/));
  expect(summary).toBeVisible();
  expect(screen.getByText(/An AI model planned these actions/)).toBeVisible();
});

const FINDING = {
  id: "cause",
  category: "threat_identification",
  importance: "required",
  outcome: "missed",
  points: 0,
  possible: 50,
  question: "What was the cause?",
  given: [],
  expected: ["An attack"],
  note: null,
  explanation: "The records show it.",
} as const;

function openResults() {
  backend.exercises = [
    makeExercise({ status: "completed", investigation_status: "submitted", score: 50 }),
  ];
  backend.investigation = makeInvestigation({
    status: "submitted",
    submitted_at: "2026-01-01T01:00:00Z",
  });
  backend.evaluation = makeEvaluation({
    score: 50,
    findings: [{ ...FINDING, given: [], expected: [...FINDING.expected] }],
  });
  renderApp("/exercises/ex-1");
}

const panel = async () =>
  within(await screen.findByRole("region", { name: "AI explanation (optional)" }));

test("an explanation is written only on request and labelled as AI", async () => {
  backend.ai = makeAiProvider();
  backend.newCoaching = makeCoaching({
    findings: [{ finding_id: "cause", explanation: "Compare the times." }],
    concepts: ["Brute force"],
  });
  openResults();
  const ai = await panel();
  expect(await ai.findByText(/test-model on this computer/)).toBeVisible();
  expect(lastRequest("POST", "/exercises/ex-1/coaching")).toBeUndefined();
  await userEvent.click(ai.getByRole("button", { name: "Explain my results" }));
  expect(await ai.findByText("Compare the times.")).toBeVisible();
  expect(ai.getByText("What was the cause?")).toBeVisible();
  expect(ai.getByText(/It can contain mistakes/)).toBeVisible();
  expect(screen.getByText("50 of 100")).toBeVisible();
});

test("a failed explanation leaves the results in place", async () => {
  backend.ai = makeAiProvider();
  backend.overrides["POST /exercises/ex-1/coaching"] = {
    status: 502,
    body: {
      error: { code: "timeout", message: "The model took too long.", request_id: "r", details: [] },
    },
  };
  openResults();
  await click("Explain my results");
  expect(await screen.findByText(/The model took too long/)).toBeVisible();
  expect(screen.getByText("50 of 100")).toBeVisible();
});

test("results are complete without AI", async () => {
  openResults();
  expect(await (await panel()).findByText(/Your results are complete without it/)).toBeVisible();
  expect(screen.queryByRole("button", { name: "Explain my results" })).not.toBeInTheDocument();
});
