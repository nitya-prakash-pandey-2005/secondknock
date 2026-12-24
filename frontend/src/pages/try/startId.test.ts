import { afterEach, expect, it, vi } from "vitest";
import { forgetStart, startId } from "./startId";

afterEach(() => {
  forgetStart();
  vi.useRealTimers();
});

it("keeps the ID of a start until the server has answered", () => {
  const id = startId("OTHER", "en");
  expect(startId("OTHER", "en")).toBe(id);
  // A reload keeps nothing but the storage of the tab.
  expect(sessionStorage.getItem("secondknock:try:start")).toContain(id);
  forgetStart();
  expect(startId("OTHER", "en")).not.toBe(id);
});

it("takes a new ID for another choice, and for the same one much later", () => {
  vi.useFakeTimers({ now: new Date("2026-12-24T09:00:00Z") });
  const id = startId("OTHER", "en");
  expect(startId("OTHER", "ta")).not.toBe(id);
  const second = startId("OTHER", "en");
  vi.setSystemTime(new Date("2026-12-24T09:11:00Z"));
  expect(startId("OTHER", "en")).not.toBe(second);
});
