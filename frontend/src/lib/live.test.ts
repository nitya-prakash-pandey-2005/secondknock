import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { api, ApiError } from "./api";
import { type Change, openStream } from "./live";

class FakeSource {
  static readonly CLOSED = 2;
  static all: FakeSource[] = [];
  readyState = 1;
  onopen = () => {};
  onerror = () => {};
  onmessage: (event: { data: string }) => void = () => {};
  close = vi.fn();
  constructor(readonly url: string) {
    FakeSource.all.push(this);
  }
}

const changes: Change[] = [];
const states: string[] = [];
let stop = () => {};
const newest = () => FakeSource.all.at(-1) as FakeSource;

beforeEach(() => {
  vi.useFakeTimers();
  FakeSource.all = [];
  changes.length = states.length = 0;
  vi.stubGlobal("EventSource", FakeSource);
  vi.spyOn(api, "tryEvents").mockResolvedValue();
  stop = openStream(
    (c) => changes.push(c),
    (s) => states.push(s),
  );
});
afterEach(() => {
  stop();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it("passes on what changed, and reads everything again for a line it does not understand", () => {
  newest().onopen();
  newest().onmessage({ data: `{"ref":"r1","kind":"message_received"}` });
  newest().onmessage({ data: "?" });
  expect(changes).toEqual([{ ref: "r1", kind: "message_received" }, null]);
});

it("says that it is reconnecting and catches up afterwards", () => {
  newest().onopen();
  newest().readyState = 0;
  newest().onerror();
  newest().onopen();
  expect(states).toEqual(["live", "reconnecting", "live"]);
  expect(changes).toEqual([null]);
  expect(FakeSource.all).toHaveLength(1);
});

it("opens a new stream when the browser gave up, waiting longer each time", () => {
  for (const pause of [2_000, 4_000]) {
    newest().readyState = FakeSource.CLOSED;
    const before = FakeSource.all.length;
    newest().onerror();
    vi.advanceTimersByTime(pause - 1);
    expect(FakeSource.all).toHaveLength(before);
    vi.advanceTimersByTime(1);
    expect(FakeSource.all).toHaveLength(before + 1);
  }
  expect(api.tryEvents).toHaveBeenCalledTimes(2);
});

it("waits as long as the server asks, and says when too many pages are open", async () => {
  vi.mocked(api.tryEvents).mockRejectedValueOnce(new ApiError(429, "too_many_streams", "Too many open pages.", 30));
  newest().readyState = FakeSource.CLOSED;
  newest().onerror();
  await vi.advanceTimersByTimeAsync(29_000);
  expect(states).toEqual(["reconnecting", "crowded"]);
  expect(FakeSource.all).toHaveLength(1);
  await vi.advanceTimersByTimeAsync(1_000);
  expect(FakeSource.all).toHaveLength(2);
  newest().onopen();
  expect(states.at(-1)).toBe("live");
});

it("stops for good when the screen closes", () => {
  newest().readyState = FakeSource.CLOSED;
  newest().onerror();
  stop();
  vi.advanceTimersByTime(60_000);
  expect(FakeSource.all).toHaveLength(1);
});
