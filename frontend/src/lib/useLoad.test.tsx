import { act, cleanup, renderHook, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ApiError } from "./api";
import { useLoad } from "./useLoad";

afterEach(cleanup);

/** A read whose answers are given by hand, in any order. */
function byHand() {
  const waiting: { give: (n: number) => void; fail: (e: Error) => void }[] = [];
  const read = vi.fn(() => new Promise<number>((give, fail) => waiting.push({ give, fail })));
  return { read, answer: (i: number, n: number) => act(async () => waiting[i]?.give(n)), waiting };
}

it("keeps the old data on screen while it reads again", async () => {
  const { read, answer } = byHand();
  const { result } = renderHook(() => useLoad("a", read));
  expect(result.current.value).toEqual({ status: "loading" });
  await answer(0, 1);
  act(() => result.current.refresh());
  expect(result.current.value).toEqual({ status: "ready", data: 1 });
  expect(result.current.refreshing).toBe(true);
  await answer(1, 2);
  expect(result.current.value).toEqual({ status: "ready", data: 2 });
});

it("turns many refreshes during one read into a single read after it", async () => {
  const { read, answer } = byHand();
  const { result } = renderHook(() => useLoad("a", read));
  act(() => {
    result.current.refresh();
    result.current.refresh();
    result.current.refresh();
  });
  expect(read).toHaveBeenCalledTimes(1);
  await answer(0, 1);
  await waitFor(() => expect(read).toHaveBeenCalledTimes(2));
});

it("drops an answer for a conversation that is no longer open", async () => {
  const { read, answer } = byHand();
  const { result, rerender } = renderHook(({ key }) => useLoad(key, read), { initialProps: { key: "a" } });
  rerender({ key: "b" });
  await answer(0, 1);
  expect(result.current.value).toEqual({ status: "loading" });
  await answer(1, 2);
  expect(result.current.value).toEqual({ status: "ready", data: 2 });
});

it("says that the data is old when a refresh fails, and asks how to merge", async () => {
  const { read, answer, waiting } = byHand();
  const { result } = renderHook(() => useLoad("a", read, Math.max));
  await answer(0, 5);
  act(() => result.current.put(3));
  expect(result.current.value).toEqual({ status: "ready", data: 5 });
  act(() => result.current.refresh());
  await act(async () => waiting[1]?.fail(new ApiError(0, "no_connection", "No answer.")));
  expect(result.current.stale).toBe("No answer.");
  expect(result.current.value).toEqual({ status: "ready", data: 5 });
});
