/** Mirrors backend/app/schemas. Update both sides together. */

export interface ErrorDetail {
  field: string;
  message: string;
}

export interface ErrorBody {
  code: string;
  message: string;
  request_id: string | null;
  details: ErrorDetail[];
}

export interface DatabaseHealth {
  status: "ok" | "error";
  message: string;
  schema_revision: string | null;
  expected_revision: string | null;
}

export interface Health {
  status: "ok" | "degraded";
  version: string;
  checked_at: string;
  database: DatabaseHealth;
}

export interface IntegrationStatus {
  status: "not_configured";
}

export interface SystemInfo {
  name: string;
  version: string;
  started_at: string;
  python_version: string;
  platform: string;
  sqlite_version: string;
  listen_address: string;
  data_dir: string;
  database_path: string;
  integrations: {
    wazuh_manager: IntegrationStatus;
    wazuh_indexer: IntegrationStatus;
    ai_provider: IntegrationStatus;
  };
}
