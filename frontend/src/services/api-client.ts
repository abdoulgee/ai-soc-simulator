import type { ErrorBody, ErrorDetail, Health, SystemInfo } from "@/types/api";

const BASE_PATH = "/api/v1";
const TIMEOUT_MS = 10_000;

export class ApiError extends Error {
  override name = "ApiError";

  constructor(
    message: string,
    readonly code: string,
    readonly status: number | null = null,
    readonly requestId: string | null = null,
    readonly details: ErrorDetail[] = [],
  ) {
    super(message);
  }
}

function readErrorBody(body: unknown): ErrorBody | null {
  if (typeof body !== "object" || body === null || !("error" in body)) return null;
  const error = body.error as Partial<ErrorBody> | null;
  return typeof error?.code === "string" && typeof error.message === "string"
    ? (error as ErrorBody)
    : null;
}

/** Every backend call goes through here, so failures always surface as an ApiError. */
async function request<T>(path: string, signal?: AbortSignal): Promise<T> {
  const timeout = AbortSignal.timeout(TIMEOUT_MS);
  let response: Response;
  let body: unknown;
  try {
    response = await fetch(BASE_PATH + path, {
      headers: { Accept: "application/json" },
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    });
    const text = await response.text();
    try {
      body = JSON.parse(text);
    } catch {
      body = undefined;
    }
  } catch (error) {
    if (signal?.aborted) throw error;
    if (timeout.aborted) {
      throw new ApiError("The backend did not respond in time.", "timeout");
    }
    throw new ApiError("The backend cannot be reached. Check that it is running.", "unreachable");
  }

  if (response.ok && body !== undefined) return body as T;

  const error = readErrorBody(body);
  if (error) {
    throw new ApiError(
      error.message,
      error.code,
      response.status,
      error.request_id,
      error.details,
    );
  }
  // The backend always answers in JSON. Anything else comes from a proxy in front of it.
  if (response.status >= 500) {
    throw new ApiError(
      "The backend cannot be reached. Check that it is running.",
      "unreachable",
      response.status,
    );
  }
  throw new ApiError(
    "The backend sent an unexpected response.",
    "invalid_response",
    response.status,
  );
}

export const api = {
  health: (signal?: AbortSignal) => request<Health>("/health", signal),
  systemInfo: (signal?: AbortSignal) => request<SystemInfo>("/system/info", signal),
};
