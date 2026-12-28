import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test } from "vitest";
import { backend, lastRequest, NOT_CONFIGURED, PASSED, renderApp } from "@/test/render-app";

const PATH = "/wazuh/connections/manager";
const manager = () => within(screen.getByRole("region", { name: "Wazuh Manager" }));
const button = (name: string) => manager().getByRole("button", { name });

async function open() {
  renderApp("/integrations");
  await screen.findByRole("region", { name: "Wazuh Manager" });
}

function saveManager() {
  backend.connections = {
    manager: {
      kind: "manager",
      host: "wazuh.test",
      port: 55000,
      username: "reader",
      has_password: true,
      tls_mode: "pinned",
      certificate_fingerprint: "AA:BB",
      check: PASSED,
    },
  };
  backend.checks = { manager: PASSED, indexer: NOT_CONFIGURED };
}

test("a new connection is saved, then checked", async () => {
  await open();
  const user = userEvent.setup();
  await user.type(manager().getByLabelText("Host"), "wazuh.test");
  await user.type(manager().getByLabelText("Username"), "reader");
  await user.type(manager().getByLabelText("Password"), "secret");
  await user.upload(
    manager().getByLabelText("Certificate file"),
    new File(["PEM DATA"], "server.crt"),
  );
  // jsdom's validation does not see files attached by user-event, so skip validation here.
  button("Save and check").closest("form")?.setAttribute("novalidate", "");
  await user.click(button("Save and check"));

  expect(await manager().findByText("Check passed")).toBeVisible();
  expect(lastRequest("PUT", PATH)?.body).toEqual({
    host: "wazuh.test",
    port: 55000,
    username: "reader",
    password: "secret",
    tls_mode: "pinned",
    certificate_pem: "PEM DATA",
  });
  expect(within(screen.getByRole("region", { name: "Wazuh Indexer" })).getByLabelText("Port")).toHaveValue(9200);
});

test("the password field is masked and never filled with the saved password", async () => {
  saveManager();
  await open();
  const password = manager().getByLabelText("Password");
  expect(password).toHaveAttribute("type", "password");
  expect(password).toHaveValue("");
  expect(password).not.toBeRequired();
});

test("a new address needs the password again", async () => {
  saveManager();
  await open();
  await userEvent.type(manager().getByLabelText("Host"), "2");
  expect(manager().getByLabelText("Password")).toBeRequired();
  expect(manager().getByText("Enter the password again for the new address.")).toBeVisible();
  expect(button("Check again")).toBeDisabled();
});

test("a failed check explains the problem", async () => {
  saveManager();
  backend.testResult = {
    ...PASSED,
    state: "check_failed",
    error_code: "authentication_failed",
    message: "Wazuh rejected the username or password.",
  };
  await open();
  await userEvent.click(button("Check again"));
  expect(await manager().findByText("Check failed")).toBeVisible();
  expect(manager().getByText("Wazuh rejected the username or password.")).toBeVisible();
});

test("a rejected field shows its error next to the field", async () => {
  saveManager();
  backend.overrides[`PUT ${PATH}`] = {
    status: 422,
    body: {
      error: {
        code: "validation_error",
        message: "The request is not valid.",
        request_id: "x",
        details: [{ field: "body.host", message: "enter only a host name" }],
      },
    },
  };
  await open();
  await userEvent.type(manager().getByLabelText("Username"), "2");
  await userEvent.click(button("Save and check"));
  await waitFor(() => expect(manager().getByLabelText("Host")).toBeInvalid());
  expect(manager().getByText("enter only a host name")).toBeVisible();
  expect(lastRequest("POST", `${PATH}/test`)).toBeUndefined();
});

test("turning verification off is a visible, deliberate choice", async () => {
  await open();
  expect(manager().getByLabelText("Server certificate")).toHaveValue("pinned");
  await userEvent.selectOptions(manager().getByLabelText("Server certificate"), "insecure");
  expect(manager().getByText(/could read your password/)).toBeVisible();
  expect(manager().queryByLabelText("Certificate file")).not.toBeInTheDocument();
});

test("removing a connection needs confirmation", async () => {
  saveManager();
  await open();
  await userEvent.click(button("Remove"));
  await userEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Cancel" }));
  expect(lastRequest("DELETE", PATH)).toBeUndefined();

  await userEvent.click(button("Remove"));
  await userEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Remove" }));
  await waitFor(() => expect(manager().getByLabelText("Host")).toHaveValue(""));
  expect(manager().queryByRole("button", { name: "Check again" })).not.toBeInTheDocument();
});

beforeEach(() => {
  backend.testResult = PASSED;
});
