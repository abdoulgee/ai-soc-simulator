import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { api, ApiError } from "@/services/api-client";
import {
  backend,
  makeAlert,
  makeExercise,
  NOT_CONFIGURED,
  PASSED,
  renderApp,
} from "@/test/render-app";
import type { ExerciseDetail } from "@/types/api";

const click = async (name: string) =>
  userEvent.click(await screen.findByRole("button", { name }));

test("a stop that fails says so and can be repeated", async () => {
  backend.exercises = [makeExercise()];
  backend.overrides["POST /exercises/ex-1/stop"] = {
    status: 503,
    body: {
      error: { code: "database_error", message: "Disk is full.", request_id: "r", details: [] },
    },
  };
  renderApp("/exercises/ex-1");
  await click("Stop");
  await click("Stop exercise");
  expect(await screen.findByText("Disk is full.")).toBeVisible();
  expect(screen.queryByText("Cancelled")).not.toBeInTheDocument();

  backend.overrides = {};
  await click("Stop");
  await click("Stop exercise");
  expect(await screen.findByText("Cancelled")).toBeVisible();
});

test("a page that crashes leaves the navigation usable", async () => {
  vi.spyOn(console, "error").mockImplementation(() => {});
  backend.exercises = [{ id: "ex-1", status: "running" } as ExerciseDetail];
  renderApp("/exercises/ex-1");
  expect(await screen.findByText("This page stopped working")).toBeVisible();
  await userEvent.click(screen.getByRole("link", { name: "Settings" }));
  expect(await screen.findByRole("heading", { level: 1, name: "Settings" })).toBeVisible();
  vi.restoreAllMocks();
});

test("markup inside an alert is shown as text", async () => {
  const markup = '<img src=x onerror="alert(1)">';
  const alert = makeAlert(1, "high", 12);
  alert.rule.description = markup;
  backend.alerts = [alert];
  backend.checks = { manager: NOT_CONFIGURED, indexer: PASSED };
  renderApp("/soc");
  expect(await screen.findByText(markup)).toBeVisible();
  expect(document.querySelector('img[src="x"]')).toBeNull();
});

test("a backend that never answers becomes a timeout", async () => {
  const aborted = AbortSignal.abort(new DOMException("too late", "TimeoutError"));
  vi.spyOn(AbortSignal, "timeout").mockReturnValue(aborted);
  vi.stubGlobal("fetch", async (_: string, init: RequestInit) => {
    init.signal?.throwIfAborted();
  });
  const error: unknown = await api.health().catch((reason: unknown) => reason);
  expect(error).toBeInstanceOf(ApiError);
  expect(error).toMatchObject({ code: "timeout" });
  vi.restoreAllMocks();
});
