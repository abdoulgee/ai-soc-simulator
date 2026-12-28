import { type ChangeEvent, type FormEvent, useState } from "react";
import { Button } from "@/components/common/Button";
import { ConfirmDialog } from "@/components/common/ConfirmDialog";
import { CONTROL_CLASS, Field, TextField } from "@/components/common/Field";
import { Panel } from "@/components/common/Panel";
import { StatusIndicator } from "@/components/common/StatusIndicator";
import {
  useDeleteConnection,
  useSaveConnection,
  useTestConnection,
} from "@/features/integrations/queries";
import { CHECK_VIEWS } from "@/features/system/queries";
import { ApiError } from "@/services/api-client";
import type { Connection, ConnectionCheck, ConnectionKind, TlsMode } from "@/types/api";
import { formatDateTime } from "@/utils/format";

const KINDS = {
  manager: {
    title: "Wazuh Manager",
    purpose: "Used to check the Wazuh version and read agent information.",
    port: 55000,
    certificate: "/var/ossec/api/configuration/ssl/server.crt",
  },
  indexer: {
    title: "Wazuh Indexer",
    purpose: "Used to read alerts. It has its own address and login.",
    port: 9200,
    certificate: "/etc/wazuh-indexer/certs/root-ca.pem",
  },
};

const TLS_MODES: { value: TlsMode; label: string; hint: string }[] = [
  {
    value: "pinned",
    label: "Trust only a certificate I choose",
    hint: "Works with the certificates that Wazuh generates. The host name is not compared.",
  },
  {
    value: "custom_ca",
    label: "Use my own certificate authority",
    hint: "The server's certificate must be signed by this authority and match the host.",
  },
  {
    value: "system",
    label: "Use the certificates this computer trusts",
    hint: "For servers with a certificate from a public or company authority.",
  },
  {
    value: "insecure",
    label: "Do not verify (not secure)",
    hint: "Anyone on the network path could read your password. Use only for a short test.",
  },
];

const needsCertificate = (mode: TlsMode) => mode === "pinned" || mode === "custom_ca";

function CheckResult({ check }: { check: ConnectionCheck }) {
  return (
    <div role="status" className="space-y-0.5">
      <StatusIndicator {...CHECK_VIEWS[check.state]} />
      {check.message && <p>{check.message}</p>}
      {check.checked_at && (
        <p className="text-[13px] text-muted">
          Checked {formatDateTime(check.checked_at)}.
          {check.state === "check_failed" &&
            check.last_success_at &&
            ` Last worked ${formatDateTime(check.last_success_at)}.`}
        </p>
      )}
    </div>
  );
}

interface Props {
  kind: ConnectionKind;
  saved: Connection | null;
}

export function ConnectionForm({ kind, saved }: Props) {
  const text = KINDS[kind];
  const save = useSaveConnection(kind);
  const test = useTestConnection(kind);
  const remove = useDeleteConnection(kind);

  const [host, setHost] = useState(saved?.host ?? "");
  const [port, setPort] = useState(String(saved?.port ?? text.port));
  const [username, setUsername] = useState(saved?.username ?? "");
  const [password, setPassword] = useState("");
  const [tlsMode, setTlsMode] = useState<TlsMode>(saved?.tls_mode ?? "pinned");
  const [certificate, setCertificate] = useState<string>();
  const [isConfirming, setIsConfirming] = useState(false);

  const isBusy = save.isPending || test.isPending || remove.isPending;
  const isDirty =
    !saved ||
    host !== saved.host ||
    port !== String(saved.port) ||
    username !== saved.username ||
    tlsMode !== saved.tls_mode ||
    password !== "" ||
    certificate !== undefined;
  const addressChanged = saved !== null && (host !== saved.host || port !== String(saved.port));
  const canKeepPassword = saved?.has_password === true && !addressChanged;

  const failure = save.error ?? test.error ?? remove.error;
  const errors = failure instanceof ApiError ? failure.details : [];
  const errorFor = (field: string) =>
    errors.find((detail) => detail.field === `body.${field}`)?.message;

  async function chooseCertificate(event: ChangeEvent<HTMLInputElement>) {
    setCertificate(await event.target.files?.[0]?.text());
  }

  function clear() {
    setHost("");
    setPort(String(text.port));
    setUsername("");
    setPassword("");
    setTlsMode("pinned");
    setCertificate(undefined);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    test.reset();
    save.mutate(
      {
        host,
        port: Number(port),
        username,
        tls_mode: tlsMode,
        ...(password && { password }),
        ...(needsCertificate(tlsMode) && certificate && { certificate_pem: certificate }),
      },
      {
        onSuccess: (connection) => {
          // Show what was stored; for example, the backend trims the host name.
          setHost(connection.host);
          setPassword("");
          setCertificate(undefined);
          test.mutate();
        },
      },
    );
  }

  return (
    <Panel title={text.title}>
      <form onSubmit={submit} className="space-y-4 p-4">
        <p className="text-muted">{text.purpose}</p>

        <div className="grid gap-4 sm:grid-cols-[1fr_7rem]">
          <TextField
            id={`${kind}-host`}
            label="Host"
            hint="Name or IP address"
            error={errorFor("host")}
            value={host}
            onChange={(event) => setHost(event.target.value)}
            className="font-mono"
            autoComplete="off"
            spellCheck={false}
            required
          />
          <TextField
            id={`${kind}-port`}
            label="Port"
            error={errorFor("port")}
            type="number"
            min={1}
            max={65535}
            value={port}
            onChange={(event) => setPort(event.target.value)}
            className="font-mono"
            required
          />
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            id={`${kind}-username`}
            label="Username"
            error={errorFor("username")}
            value={username}
            onChange={(event) => setUsername(event.target.value)}
            autoComplete="off"
            spellCheck={false}
            required
          />
          <TextField
            id={`${kind}-password`}
            label="Password"
            hint={
              canKeepPassword
                ? "Leave empty to keep the saved password."
                : addressChanged
                  ? "Enter the password again for the new address."
                  : undefined
            }
            error={errorFor("password")}
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            autoComplete="new-password"
            required={!canKeepPassword}
          />
        </div>

        <Field
          id={`${kind}-tls`}
          label="Server certificate"
          hint={TLS_MODES.find((mode) => mode.value === tlsMode)?.hint}
        >
          {(props) => (
            <select
              {...props}
              value={tlsMode}
              onChange={(event) => setTlsMode(event.target.value as TlsMode)}
              className={CONTROL_CLASS}
            >
              {TLS_MODES.map((mode) => (
                <option key={mode.value} value={mode.value}>
                  {mode.label}
                </option>
              ))}
            </select>
          )}
        </Field>

        {needsCertificate(tlsMode) && (
          <TextField
            // A new key clears the chosen file after saving.
            key={saved?.certificate_fingerprint ?? "none"}
            id={`${kind}-certificate`}
            label="Certificate file"
            hint={
              <>
                PEM format. Wazuh keeps it on its server at{" "}
                <span className="font-mono break-all">{text.certificate}</span>
                {saved?.certificate_fingerprint && (
                  <>
                    . Saved certificate (SHA-256):{" "}
                    <span className="font-mono break-all">{saved.certificate_fingerprint}</span>
                  </>
                )}
              </>
            }
            error={errorFor("certificate_pem")}
            type="file"
            accept=".pem,.crt,.cer"
            onChange={(event) => void chooseCertificate(event)}
            required={!saved?.certificate_fingerprint}
          />
        )}

        <div className="flex flex-wrap gap-2">
          <Button type="submit" disabled={isBusy || !isDirty}>
            {save.isPending ? "Saving…" : "Save and check"}
          </Button>
          {saved && (
            <>
              <Button
                onClick={() => {
                  save.reset();
                  test.mutate();
                }}
                disabled={isBusy || isDirty}
              >
                {test.isPending ? "Checking…" : "Check again"}
              </Button>
              <Button onClick={() => setIsConfirming(true)} disabled={isBusy}>
                Remove
              </Button>
            </>
          )}
        </div>

        {failure && errors.length === 0 && (
          <p role="alert">
            <span className="font-medium text-critical">Error:</span> {failure.message}
          </p>
        )}
        {saved && !isBusy && <CheckResult check={saved.check} />}
      </form>

      {isConfirming && (
        <ConfirmDialog
          title={`Remove the ${text.title} connection?`}
          message="The saved address, password and certificate are deleted from this application. Wazuh itself is not changed."
          confirmLabel="Remove"
          onCancel={() => setIsConfirming(false)}
          onConfirm={() => {
            setIsConfirming(false);
            save.reset();
            test.reset();
            remove.mutate(undefined, { onSuccess: clear });
          }}
        />
      )}
    </Panel>
  );
}
