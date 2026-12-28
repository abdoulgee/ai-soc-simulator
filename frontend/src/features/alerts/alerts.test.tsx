import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test } from "vitest";
import {
  backend,
  lastRequest,
  makeAlert,
  NOT_CONFIGURED,
  PASSED,
  renderApp,
} from "@/test/render-app";

const query = () => lastRequest("GET", "/wazuh/alerts")?.query;
const rows = () => within(screen.getByRole("table")).getAllByRole("row").slice(1);

beforeEach(() => {
  backend.checks = { manager: NOT_CONFIGURED, indexer: PASSED };
  backend.alerts = [makeAlert(1, "low", 3), makeAlert(2, "high", 12), makeAlert(3, "low", 5)];
});

async function open(path = "/soc") {
  renderApp(path);
  await screen.findByRole("table");
}

test("without a connection it explains what to do and requests nothing", async () => {
  backend.checks = { manager: NOT_CONFIGURED, indexer: NOT_CONFIGURED };
  renderApp("/soc");
  expect(await screen.findByText("No Wazuh Indexer is connected.")).toBeVisible();
  expect(screen.queryByRole("table")).not.toBeInTheDocument();
  expect(query()).toBeUndefined();
});

test("lists alerts with severity as text and their source", async () => {
  await open();
  expect(rows()).toHaveLength(3);
  const second = within(rows()[1] as HTMLElement);
  expect(second.getByText("High")).toBeVisible();
  expect(second.getByText("Test alert 2")).toBeVisible();
  expect(second.getByText("Wazuh")).toBeVisible();
  expect(screen.getByText("1–3 of 3")).toBeVisible();
});

test("severity buttons show counts and filter", async () => {
  await open();
  const high = screen.getByRole("button", { name: /^High\s*1$/ });
  await userEvent.click(high);
  await waitFor(() => expect(rows()).toHaveLength(1));
  expect(query()?.get("severity")).toBe("high");
  expect(screen.getByRole("button", { name: /^Low\s*2$/ })).toBeVisible();
});

test("text filters are sent and can be cleared", async () => {
  await open();
  await userEvent.type(screen.getByLabelText("Description contains"), "ssh");
  await userEvent.type(screen.getByLabelText("Rule ID"), "5710");
  await userEvent.click(screen.getByRole("button", { name: "Apply" }));
  await waitFor(() => expect(query()?.get("text")).toBe("ssh"));
  expect(query()?.get("rule_id")).toBe("5710");

  await userEvent.click(await screen.findByRole("button", { name: "Clear filters" }));
  await waitFor(() => expect(screen.getByLabelText("Description contains")).toHaveValue(""));
  expect(screen.getByLabelText("Rule ID")).toHaveValue("");
  expect(screen.queryByRole("button", { name: "Clear filters" })).not.toBeInTheDocument();
});

test("sorting by severity toggles direction", async () => {
  await open();
  await userEvent.click(screen.getByRole("button", { name: "Severity" }));
  await waitFor(() => expect(query()?.get("sort")).toBe("level"));
  expect(screen.getByRole("columnheader", { name: "Severity" })).toHaveAttribute(
    "aria-sort",
    "descending",
  );
  await userEvent.click(screen.getByRole("button", { name: "Severity" }));
  await waitFor(() => expect(query()?.get("order")).toBe("asc"));
});

test("pages share one time range, and a filter returns to page 1", async () => {
  backend.alerts = Array.from({ length: 120 }, (_, n) => makeAlert(n, "low", 3));
  await open();
  const end = query()?.get("end");
  await userEvent.click(screen.getByRole("button", { name: "Next" }));
  expect(await screen.findByText("51–100 of 120")).toBeVisible();
  expect(query()?.get("end")).toBe(end);

  await userEvent.selectOptions(screen.getByLabelText("Time range"), "7d");
  expect(await screen.findByText("1–50 of 120")).toBeVisible();
  expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
});

test("filters are read from the address", async () => {
  await open("/soc?severity=high&range=7d&text=root&page=junk");
  expect(rows()).toHaveLength(1);
  expect(screen.getByLabelText("Time range")).toHaveValue("7d");
  expect(query()?.get("offset")).toBe("0");
});

test("details open by keyboard, show the raw event and close with Escape", async () => {
  await open();
  screen.getByRole("button", { name: "Test alert 2" }).focus();
  await userEvent.keyboard("{Enter}");
  const panel = within(await screen.findByRole("region", { name: "Test alert 2" }));
  expect(panel.getByText("Wazuh telemetry")).toBeVisible();
  expect(await panel.findByLabelText("Raw event JSON")).toHaveTextContent('"marker": "raw-2"');
  expect(panel.getByText("T1110")).toBeVisible();

  await userEvent.keyboard("{Escape}");
  expect(screen.queryByRole("region", { name: "Test alert 2" })).not.toBeInTheDocument();
});

test("'Same rule' filters by the rule of the open alert", async () => {
  await open();
  await userEvent.click(screen.getByText("Test alert 2"));
  await userEvent.click(await screen.findByRole("button", { name: "Same rule" }));
  await waitFor(() => expect(query()?.get("rule_id")).toBe("5702"));
});

test("a Wazuh failure is shown with its reason instead of old alerts", async () => {
  await open();
  backend.overrides["GET /wazuh/alerts"] = {
    status: 502,
    body: {
      error: { code: "timeout", message: "Wazuh did not respond in time.", request_id: "r", details: [] },
    },
  };
  await userEvent.click(screen.getByRole("button", { name: "Refresh" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Wazuh did not respond in time.");
  expect(screen.queryByRole("table")).not.toBeInTheDocument();
});

test("an empty result says so", async () => {
  backend.alerts = [];
  renderApp("/soc");
  expect(await screen.findByText("No alerts match this search.")).toBeVisible();
});
