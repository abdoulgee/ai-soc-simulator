import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter, RouterProvider } from "react-router";
import { expect, test, vi } from "vitest";
import { createQueryClient } from "@/app/query-client";
import { routes } from "@/app/router";
import { NAV_ITEMS } from "@/components/navigation/nav-items";
import type { Health, SystemInfo } from "@/types/api";

const HEALTH: Health = {
  status: "ok",
  version: "0.1.0",
  checked_at: "2026-01-01T00:00:00Z",
  database: {
    status: "ok",
    message: "Reachable, schema up to date.",
    schema_revision: "0001",
    expected_revision: "0001",
  },
};
const INFO: SystemInfo = {
  name: "AI SOC Simulator",
  version: "0.1.0",
  started_at: "2026-01-01T00:00:00Z",
  python_version: "3.13.0",
  platform: "Linux",
  sqlite_version: "3.50.0",
  listen_address: "127.0.0.1:8420",
  data_dir: "/data",
  database_path: "/data/socsim.db",
  integrations: {
    wazuh_manager: { status: "not_configured" },
    wazuh_indexer: { status: "not_configured" },
    ai_provider: { status: "not_configured" },
  },
};

const backend = { up: true, health: HEALTH };

function renderApp(path = "/", health: Health | "down" = HEALTH) {
  backend.up = health !== "down";
  backend.health = health === "down" ? HEALTH : health;
  vi.stubGlobal("fetch", async (url: string) => {
    if (!backend.up) throw new TypeError("fetch failed");
    return Response.json(url.endsWith("/health") ? backend.health : INFO);
  });
  const queryClient = createQueryClient();
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={createMemoryRouter(routes, { initialEntries: [path] })} />
    </QueryClientProvider>,
  );
  return queryClient;
}

const row = (name: string) => screen.getByRole("row", { name: new RegExp(`^${name}`) });

test("overview shows the status reported by the backend", async () => {
  renderApp();
  expect(await within(row("Backend")).findByText("Connected")).toBeVisible();
  expect(within(row("Database")).getByText("Ready")).toBeVisible();
  expect(await within(row("Wazuh Manager")).findByText("Not configured")).toBeVisible();
  expect(screen.getByText("v0.1.0")).toBeVisible();
});

test("a database problem is shown as degraded, not connected", async () => {
  renderApp("/", {
    ...HEALTH,
    status: "degraded",
    database: { ...HEALTH.database, status: "error", message: "Schema mismatch." },
  });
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
  renderApp("/settings", "down");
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
