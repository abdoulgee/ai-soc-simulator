import { DefinitionList } from "@/components/common/DefinitionList";
import { ErrorState } from "@/components/common/ErrorState";
import { PageHeader } from "@/components/common/PageHeader";
import { Panel } from "@/components/common/Panel";
import { useSystemInfo } from "@/features/system/queries";
import { formatDateTime } from "@/utils/format";

export function SettingsPage() {
  const info = useSystemInfo();

  return (
    <>
      <PageHeader
        title="Settings"
        description="Read-only for now. These values are set with environment variables."
      />
      <div className="max-w-3xl space-y-6 p-6">
        {info.isError ? (
          <ErrorState
            title="Settings could not be loaded"
            error={info.error}
            onRetry={() => void info.refetch()}
            isRetrying={info.isFetching}
          />
        ) : info.isPending ? (
          <p role="status" className="text-muted">
            Loading settings…
          </p>
        ) : (
          <>
            <Panel title="Data storage">
              <DefinitionList
                items={[
                  { term: "Data directory", value: info.data.data_dir, mono: true },
                  { term: "Database", value: info.data.database_path, mono: true },
                ]}
              />
            </Panel>
            <Panel title="About">
              <DefinitionList
                items={[
                  { term: "Version", value: info.data.version, mono: true },
                  { term: "Listening on", value: info.data.listen_address, mono: true },
                  { term: "Started", value: formatDateTime(info.data.started_at) },
                  { term: "Python", value: info.data.python_version, mono: true },
                  { term: "SQLite", value: info.data.sqlite_version, mono: true },
                  { term: "Platform", value: info.data.platform, mono: true },
                ]}
              />
            </Panel>
          </>
        )}
      </div>
    </>
  );
}
