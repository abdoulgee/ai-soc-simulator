import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { DraftSaver } from "@/features/investigations/draft-saver";
import { makeInvestigation } from "@/test/render-app";
import type { Investigation, InvestigationInput } from "@/types/api";

beforeEach(() => void vi.useFakeTimers());
afterEach(() => void vi.useRealTimers());

function setup() {
  const requests: { input: InvestigationInput; finish: () => void; fail: () => void }[] = [];
  const saver = new DraftSaver(
    makeInvestigation({ revision: 4 }),
    (input) =>
      new Promise<Investigation>((resolve, reject) => {
        requests.push({
          input,
          finish: () => resolve(makeInvestigation({ revision: input.revision + 1 })),
          fail: () => reject(new Error("offline")),
        });
      }),
  );
  const write = (text: string) => saver.change(() => ({ affected_systems: text }));
  const texts = () => requests.map(({ input }) => input.affected_systems);
  return { saver, requests, write, texts };
}

test("quick changes become one request", async () => {
  const { saver, requests, write, texts } = setup();
  for (const text of ["a", "ab", "abc"]) write(text);
  expect(saver.getSnapshot().state).toBe("waiting");
  await vi.advanceTimersByTimeAsync(1_000);
  expect(texts()).toEqual(["abc"]);
  expect(requests[0]?.input.revision).toBe(4);
  requests[0]?.finish();
  await vi.advanceTimersByTimeAsync(0);
  expect(saver.getSnapshot().state).toBe("saved");
  expect(saver.revision).toBe(5);
});

test("changes during a request are sent after it with the new revision", async () => {
  const { requests, write, texts, saver } = setup();
  write("first");
  await vi.advanceTimersByTimeAsync(1_000);
  write("second");
  await vi.advanceTimersByTimeAsync(5_000);
  expect(texts()).toEqual(["first"]);
  requests[0]?.finish();
  await vi.advanceTimersByTimeAsync(0);
  expect(texts()).toEqual(["first", "second"]);
  expect(requests[1]?.input.revision).toBe(5);
  requests[1]?.finish();
  await saver.flush();
  expect(saver.getSnapshot().state).toBe("saved");
});

test("a failed save keeps the work and can be repeated", async () => {
  const { requests, write, saver, texts } = setup();
  write("work");
  const failed = expect(saver.flush()).rejects.toThrow("offline");
  requests[0]?.fail();
  await failed;
  expect(saver.getSnapshot()).toMatchObject({
    state: "failed",
    work: { affected_systems: "work" },
  });
  const saved = saver.flush();
  requests[1]?.finish();
  await saved;
  expect(texts()).toEqual(["work", "work"]);
  expect(saver.getSnapshot()).toMatchObject({ state: "saved", error: null });
});
