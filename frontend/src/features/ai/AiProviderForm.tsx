import { type FormEvent, useState } from "react";
import { Button } from "@/components/common/Button";
import { ConfirmDialog } from "@/components/common/ConfirmDialog";
import { CONTROL_CLASS, Field, TextField } from "@/components/common/Field";
import { Panel } from "@/components/common/Panel";
import {
  useAiModels,
  useDeleteAiProvider,
  useEnableAiProvider,
  useSaveAiProvider,
  useTestAiProvider,
} from "@/features/ai/queries";
import { CheckResult } from "@/features/integrations/CheckResult";
import { ApiError } from "@/services/api-client";
import type { AiProvider, AiProviderKind } from "@/types/api";

const KINDS: Record<AiProviderKind, { label: string; hint: string; model: string }> = {
  openai_compatible: {
    label: "Local model or compatible server",
    hint: "For Ollama, LM Studio, llama.cpp and other servers with the Chat Completions API. A model on this computer costs nothing and keeps your data here.",
    model: "",
  },
  anthropic: {
    label: "Claude (Anthropic)",
    hint: "Needs an API key from the Claude Console. Anthropic charges for each request.",
    model: "claude-opus-5-6",
  },
};
const DEFAULT_URL = "http://127.0.0.1:11434/v1";

export function AiProviderForm({ saved }: { saved: AiProvider | null }) {
  const save = useSaveAiProvider();
  const test = useTestAiProvider();
  const enable = useEnableAiProvider();
  const remove = useDeleteAiProvider();

  const [kind, setKind] = useState<AiProviderKind>(saved?.kind ?? "openai_compatible");
  const [url, setUrl] = useState(saved?.base_url ?? DEFAULT_URL);
  const [model, setModel] = useState(saved?.model ?? "");
  const [key, setKey] = useState("");
  const [isConfirming, setIsConfirming] = useState(false);

  const isLocalKind = kind === "openai_compatible";
  const isSameServer = saved?.kind === kind && (!isLocalKind || saved.base_url === url);
  const isDirty = !isSameServer || model !== saved.model || key !== "";
  const isBusy = save.isPending || test.isPending || enable.isPending || remove.isPending;
  const models = useAiModels(test.isSuccess && isSameServer);
  const canKeepKey = isSameServer && saved.has_api_key;

  const failure = save.error ?? test.error ?? enable.error ?? remove.error;
  const errors = failure instanceof ApiError ? failure.details : [];
  const errorFor = (field: string) =>
    errors.find((detail) => detail.field === `body.${field}`)?.message;
  const hasFieldError = ["base_url", "model", "api_key"].some(errorFor);

  function resetResults() {
    for (const mutation of [save, test, enable, remove]) mutation.reset();
  }

  function chooseKind(next: AiProviderKind) {
    setKind(next);
    setModel(saved?.kind === next ? saved.model : KINDS[next].model);
    setKey("");
    resetResults();
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    resetResults();
    save.mutate(
      {
        kind,
        model,
        ...(isLocalKind && { base_url: url }),
        ...(key && { api_key: key }),
      },
      {
        onSuccess: (provider) => {
          // Show what was stored; for example, the backend trims the address.
          setUrl(provider.base_url ?? DEFAULT_URL);
          setKey("");
          test.mutate();
        },
      },
    );
  }

  return (
    <Panel title="Provider">
      <form onSubmit={submit} className="space-y-4 p-4">
        <Field id="ai-kind" label="Type" hint={KINDS[kind].hint}>
          {(props) => (
            <select
              {...props}
              value={kind}
              onChange={(event) => chooseKind(event.target.value as AiProviderKind)}
              className={CONTROL_CLASS}
            >
              {Object.entries(KINDS).map(([value, { label }]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          )}
        </Field>
        {isLocalKind && (
          <TextField
            id="ai-url"
            label="Address"
            hint="The default is Ollama on this computer. Servers on other computers need https://."
            error={errorFor("base_url")}
            value={url}
            onChange={(event) => setUrl(event.target.value)}
            className="font-mono"
            autoComplete="off"
            spellCheck={false}
            required
          />
        )}
        <TextField
          id="ai-model"
          label="Model"
          hint={
            models.data?.models.length
              ? "The names that the server offers are suggested here."
              : "The exact name that the provider uses."
          }
          error={errorFor("model")}
          value={model}
          onChange={(event) => setModel(event.target.value)}
          list="ai-models"
          className="font-mono"
          autoComplete="off"
          spellCheck={false}
          required
        />
        <datalist id="ai-models">
          {models.data?.models.map((name) => (
            <option key={name} value={name} />
          ))}
        </datalist>
        <TextField
          id="ai-key"
          label={isLocalKind ? "API key (if the server needs one)" : "API key"}
          hint={canKeepKey ? "Leave empty to keep the saved key." : undefined}
          error={errorFor("api_key")}
          type="password"
          value={key}
          onChange={(event) => setKey(event.target.value)}
          autoComplete="new-password"
          required={!isLocalKind && !canKeepKey}
        />

        <div className="flex flex-wrap gap-2">
          <Button type="submit" disabled={isBusy || !isDirty}>
            {save.isPending ? "Saving…" : "Save and check"}
          </Button>
          {saved && (
            <>
              <Button
                disabled={isBusy || isDirty}
                onClick={() => {
                  resetResults();
                  test.mutate();
                }}
              >
                {test.isPending ? "Checking…" : "Check again"}
              </Button>
              <Button
                disabled={isBusy}
                onClick={() => {
                  resetResults();
                  enable.mutate(!saved.enabled);
                }}
              >
                {saved.enabled ? "Turn off" : "Turn on"}
              </Button>
              <Button disabled={isBusy} onClick={() => setIsConfirming(true)}>
                Remove
              </Button>
            </>
          )}
        </div>
        <p className="text-[13px] text-muted">
          The check asks only for the list of models. It does not generate text.
        </p>

        {failure && !hasFieldError && (
          <p role="alert">
            <span className="font-medium text-critical">Error:</span>{" "}
            {errors[0]?.message ?? failure.message}
          </p>
        )}
        {saved && !saved.enabled && <p>AI is turned off. Your settings are kept.</p>}
        {saved && !isBusy && <CheckResult check={saved.check} />}
      </form>

      {isConfirming && (
        <ConfirmDialog
          title="Remove the AI provider?"
          message="The saved address, model and API key are deleted from this application. Explanations that were already written are kept."
          confirmLabel="Remove"
          onCancel={() => setIsConfirming(false)}
          onConfirm={() => {
            setIsConfirming(false);
            resetResults();
            remove.mutate(undefined, {
              onSuccess: () => {
                setKind("openai_compatible");
                setUrl(DEFAULT_URL);
                setModel("");
                setKey("");
              },
            });
          }}
        />
      )}
    </Panel>
  );
}
