import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { DeviceFacts } from "../journey/chooseView";

const device = vi.hoisted(() => ({ facts: {} as DeviceFacts }));
vi.mock("../journey/readDevice", () => ({ readDevice: () => device.facts }));

const FAST: DeviceFacts = { reducedMotion: false, saveData: false, webgl: "fast", memoryGb: 8, cores: 8 };
let scroll: (isIntersecting: boolean) => void;

beforeEach(() => {
  vi.useFakeTimers();
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      constructor(tell: (entries: { isIntersecting: boolean }[]) => void) {
        scroll = (isIntersecting) => tell([{ isIntersecting }]);
      }
      observe() {}
      disconnect() {}
    },
  );
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.resetModules();
});

async function show(facts: DeviceFacts) {
  device.facts = facts;
  // A new copy each time, because the page looks at the device once and remembers.
  const { useScene } = await import("./useScene");
  const scene = { play: vi.fn(), pause: vi.fn(), dispose: vi.fn() };
  let tooSlow: (() => void) | undefined;
  const load = vi.fn((onTooSlow: (() => void) | undefined) => {
    tooSlow = onTooSlow;
    return Promise.resolve(scene);
  });
  const frame = { current: document.createElement("div") };
  const { result, unmount } = renderHook(() => useScene(frame, load));
  const settle = () => act(async () => vi.advanceTimersByTimeAsync(4000));
  const scrollTo = async (isThere: boolean) => {
    act(() => scroll(isThere));
    await settle();
  };
  await settle();
  return { result, unmount, scene, load, scrollTo, settle, slowDown: () => act(() => tooSlow?.()) };
}

it("loads the 3D code when it is on screen, and rests while it is not", async () => {
  const { scene, load, scrollTo, unmount } = await show(FAST);
  expect(load).not.toHaveBeenCalled();
  await scrollTo(true);
  expect(load).toHaveBeenCalledTimes(1);
  expect(scene.play).toHaveBeenCalledTimes(1);
  await scrollTo(false);
  expect(scene.pause).toHaveBeenCalled();
  await scrollTo(true);
  expect(scene.play).toHaveBeenCalledTimes(2);
  expect(load).toHaveBeenCalledTimes(1);
  unmount();
  expect(scene.dispose).toHaveBeenCalledTimes(1);
});

it("goes back to the picture when the animation is too slow", async () => {
  const { result, scene, scrollTo, slowDown } = await show(FAST);
  await scrollTo(true);
  slowDown();
  expect(result.current.mode).toBe("still");
  expect(scene.dispose).toHaveBeenCalled();
});

it("plays without the 3D part where a processor would have to draw it", async () => {
  const { result, load, scrollTo, settle } = await show({ ...FAST, webgl: "slow" });
  await scrollTo(true);
  expect(result.current).toMatchObject({ mode: "still", canPlay: true });
  act(() => result.current.toggle());
  await settle();
  expect(result.current.mode).toBe("playing");
  expect(load).not.toHaveBeenCalled();
});

it("gives the 3D part to somebody who asks for it, also with less motion set", async () => {
  const { result, load, scrollTo, settle } = await show({ ...FAST, reducedMotion: true });
  await scrollTo(true);
  expect(load).not.toHaveBeenCalled();
  act(() => result.current.toggle());
  await settle();
  // No speed check: the person asked for it.
  expect(load).toHaveBeenCalledExactlyOnceWith(undefined);
});
