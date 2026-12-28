import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { backend, lastRequest, PASSED, renderApp } from "@/test/render-app";
import type { Connection } from "@/types/api";

const MANAGER: Connection = {
  kind: "manager",
  host: "wazuh.test",
  port: 55000,
  username: "reader",
  has_password: true,
  tls_mode: "system",
  certificate_fingerprint: null,
  check: PASSED,
};
const agent = (id: string, name: string, isLocal: boolean) => ({
  id,
  name,
  ip: null,
  status: "active",
  has_local_name: isLocal,
});

test("suggests the agent with this computer's name, and saves only on request", async () => {
  backend.connections = { manager: MANAGER };
  backend.checks = { ...backend.checks, manager: PASSED };
  backend.agents = [agent("000", "server", false), agent("001", "laptop", true)];
  renderApp("/integrations");
  const panel = within(await screen.findByRole("region", { name: "This computer" }));
  expect(await panel.findByLabelText("Wazuh agent")).toHaveValue("001");
  expect(panel.getByText("No agent is chosen yet.")).toBeVisible();
  expect(lastRequest("PUT", "/wazuh/endpoint")).toBeUndefined();
  await userEvent.click(panel.getByRole("button", { name: "This is my computer" }));
  expect(await panel.findByText("Chosen: laptop")).toBeVisible();
  expect(lastRequest("PUT", "/wazuh/endpoint")?.body).toEqual({ agent_id: "001" });
});

test("agents are not offered without a working Manager", async () => {
  backend.connections = { manager: { ...MANAGER, check: { ...PASSED, state: "check_failed" } } };
  renderApp("/integrations");
  await screen.findByText(/Passwords are stored/);
  expect(screen.queryByText("This computer")).not.toBeInTheDocument();
});
