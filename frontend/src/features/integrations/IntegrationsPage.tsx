import { ErrorState } from "@/components/common/ErrorState";
import { PageHeader } from "@/components/common/PageHeader";
import { ConnectionForm } from "@/features/integrations/ConnectionForm";
import { EndpointPanel } from "@/features/integrations/EndpointPanel";
import { useConnections } from "@/features/integrations/queries";

export function IntegrationsPage() {
  const connections = useConnections();
  const { data } = connections;

  return (
    <>
      <PageHeader
        title="Integrations"
        description="Connect a Wazuh 4.x installation. This application only reads from it."
      />
      <div className="max-w-6xl space-y-4 p-6">
        {connections.isError ? (
          <ErrorState
            title="Connections could not be loaded"
            error={connections.error}
            onRetry={() => void connections.refetch()}
            isRetrying={connections.isFetching}
          />
        ) : !data ? (
          <p role="status" className="text-muted">
            Loading connections…
          </p>
        ) : (
          <>
            <div className="grid items-start gap-6 xl:grid-cols-2">
              {(["manager", "indexer"] as const).map((kind) => (
                <ConnectionForm key={kind} kind={kind} saved={data[kind]} />
              ))}
            </div>
            {data.manager?.check.state === "check_passed" && <EndpointPanel />}
            <p className="text-muted">
              {data.secret_storage === "keyring"
                ? "Passwords are stored in your desktop keyring."
                : "No desktop keyring is in use. Passwords are stored in a file that only your user account can read, without encryption."}
            </p>
          </>
        )}
      </div>
    </>
  );
}
