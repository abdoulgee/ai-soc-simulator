import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { NAV_ITEMS } from "@/components/navigation/nav-items";
import { backend, HEALTH, NOT_CONFIGURED, PASSED, renderApp } from "@/test/render-app";

const row = (name: string) => screen.getByRole("row", { name: new RegExp(`^${name}`) });

test("overview shows the status reported by the backend", async () => {
  renderApp();
  expect(await within(row("Backend")).findByText("Connected")).toBeVisible();
  expect(within(row("Database")).getByText("Ready")).toBeVisible();
  expect(await within(row("Wazuh Manager")).findByText("Not configured")).toBeVisible();
  expect(screen.getByText("v0.1.0")).toBeVisible();
});

test("a database problem is shown as degraded, not connected", async () => {
  backend.health = {
    ...HEALTH,
    status: "degraded",
    database: { ...HEALTH.database, status: "error", message: "Schema mismatch." },
  };
  renderApp();
  expect(await within(row("Backend")).findByText("Degraded")).toBeVisible();
  expect(within(row("Database")).getByText("Schema mismatch.")).toBeVisible();
});

test("losing the backend replaces old status, and Retry recovers", async () => {
  const queryClient = renderApp();
  await within(row("Backend")).findByText("Connected");

  backend.up = false;
  await queryClient.refetchQueries();
  expect(await screen.findByRole("alert")).toHaveTextContent("Backend unreachable");
  expect(within(row("Backend")).getByText("Unreachable")).toBeVisible();
  expect(within(row("Database")).getByText("Unknown")).toBeVisible();
  expect(within(row("Wazuh Manager")).getByText("Unknown")).toBeVisible();
  expect(screen.queryByText("v0.1.0")).not.toBeInTheDocument();

  backend.up = true;
  await userEvent.click(screen.getByRole("button", { name: "Retry" }));
  expect(await within(row("Backend")).findByText("Connected")).toBeVisible();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});

test("every sidebar link opens its own page", async () => {
  renderApp();
  const nav = screen.getByRole("navigation", { name: "Main" });
  for (const { label } of NAV_ITEMS) {
    await userEvent.click(within(nav).getByRole("link", { name: label }));
    expect(await screen.findByRole("heading", { level: 1, name: label })).toBeVisible();
    expect(within(nav).getByRole("link", { name: label })).toHaveAttribute("aria-current", "page");
  }
});

test("compact mode keeps accessible names and is remembered", async () => {
  renderApp();
  await userEvent.click(screen.getByRole("button", { name: "Collapse sidebar" }));
  expect(screen.getByRole("link", { name: "Scenarios" })).toHaveTextContent("");
  expect(await screen.findByText("Backend: Connected")).toBeInTheDocument();
  expect(localStorage.getItem("socsim.sidebar.compact")).toBe("true");
});

test("settings shows runtime values", async () => {
  renderApp("/settings");
  expect(await screen.findByText("/data/socsim.db")).toBeVisible();
});

test("settings reports a backend failure", async () => {
  backend.up = false;
  renderApp("/settings");
  expect(await screen.findByRole("alert")).toHaveTextContent("Settings could not be loaded");
});

test("unknown addresses show a not-found page", () => {
  renderApp("/nope");
  expect(screen.getByRole("heading", { name: "Page not found" })).toBeVisible();
});

test("narrow windows always use the compact sidebar", () => {
  const wide = window.matchMedia;
  window.matchMedia = (query) => ({ ...wide(query), matches: true });
  renderApp();
  expect(screen.getByRole("link", { name: "Scenarios" })).toHaveTextContent("");
  expect(screen.queryByRole("button", { name: /sidebar/ })).not.toBeInTheDocument();
});

test("overview shows the last Wazuh check, and links to setup when needed", async () => {
  backend.checks = { manager: PASSED, indexer: NOT_CONFIGURED };
  renderApp();
  expect(await within(row("Wazuh Manager")).findByText("Check passed")).toBeVisible();
  expect(within(row("Wazuh Manager")).getByText(/Connected to Wazuh 4\.14\.12\./)).toBeVisible();
  await userEvent.click(screen.getByRole("link", { name: "Open Integrations" }));
  expect(await screen.findByRole("heading", { level: 1, name: "Integrations" })).toBeVisible();
});
