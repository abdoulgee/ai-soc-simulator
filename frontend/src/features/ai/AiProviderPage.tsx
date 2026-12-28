import { ErrorState } from "@/components/common/ErrorState";
import { PageHeader } from "@/components/common/PageHeader";
import { Panel } from "@/components/common/Panel";
import { AiProviderForm } from "@/features/ai/AiProviderForm";
import { useAiSettings } from "@/features/ai/queries";

export function AiProviderPage() {
  const settings = useAiSettings();
  const { data } = settings;
  return (
    <>
      <PageHeader
        title="AI Providers"
        description="Optional. Scenarios, investigations and scores work without AI."
      />
      <div className="max-w-6xl p-6">
        {settings.isError ? (
          <ErrorState
            title="The AI settings could not be loaded"
            error={settings.error}
            onRetry={() => void settings.refetch()}
            isRetrying={settings.isFetching}
          />
        ) : !data ? (
          <p role="status" className="text-muted">
            Loading AI settings…
          </p>
        ) : (
          <div className="grid items-start gap-6 xl:grid-cols-2">
            <AiProviderForm saved={data.provider} />
            <Panel title="What AI can and cannot do">
              <div className="max-w-prose space-y-4 p-4">
                <div>
                  <h3 className="font-medium">Vary an exercise</h3>
                  <p className="text-muted">
                    The model chooses details and timing for the approved actions of a scenario. It
                    receives the scenario description and the list of permitted actions. The
                    application checks the plan, and the safety controller checks every action again
                    before it runs.
                  </p>
                </div>
                <div>
                  <h3 className="font-medium">Explain your results</h3>
                  <p className="text-muted">
                    Only when you ask for it. The model receives the scenario, your answers with
                    their results, and your written report. It does not receive your notes, Wazuh
                    alerts or passwords.
                  </p>
                </div>
                <div>
                  <h3 className="font-medium">Never</h3>
                  <p className="text-muted">
                    AI cannot run commands, add actions, or change a score.
                  </p>
                </div>
                <p className="text-muted">
                  {data.secret_storage === "keyring"
                    ? "The API key is stored in your desktop keyring."
                    : "No desktop keyring is in use. The API key is stored in a file that only your user account can read, without encryption."}
                </p>
              </div>
            </Panel>
          </div>
        )}
      </div>
    </>
  );
}
