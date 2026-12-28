import { expect, test, vi } from "vitest";
import { api, ApiError } from "@/services/api-client";

function stubFetch(implementation: typeof fetch) {
  const mock = vi.fn(implementation);
  vi.stubGlobal("fetch", mock);
  return mock;
}

async function failure(): Promise<ApiError> {
  const error = await api.health().then(
    () => null,
    (reason: unknown) => reason,
  );
  expect(error).toBeInstanceOf(ApiError);
  return error as ApiError;
}

test("returns the parsed body from the versioned path", async () => {
  const mock = stubFetch(async () => Response.json({ status: "ok" }));
  await expect(api.health()).resolves.toEqual({ status: "ok" });
  expect(mock.mock.calls[0]?.[0]).toBe("/api/v1/health");
});

test("keeps the backend's error code, message and request ID", async () => {
  stubFetch(async () =>
    Response.json(
      { error: { code: "internal_error", message: "Failed.", request_id: "abc", details: [] } },
      { status: 500 },
    ),
  );
  expect(await failure()).toMatchObject({
    code: "internal_error",
    message: "Failed.",
    requestId: "abc",
    status: 500,
  });
});

test("reports a network failure as unreachable", async () => {
  stubFetch(async () => {
    throw new TypeError("fetch failed");
  });
  expect((await failure()).code).toBe("unreachable");
});

test("reports a proxy error without a JSON body as unreachable", async () => {
  stubFetch(async () => new Response("", { status: 502 }));
  expect((await failure()).code).toBe("unreachable");
});

test("rejects a successful response that is not JSON", async () => {
  stubFetch(async () => new Response("<html></html>"));
  expect((await failure()).code).toBe("invalid_response");
});
