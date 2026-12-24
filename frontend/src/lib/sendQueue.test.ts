import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "./api";
import type { NewMessage } from "./contract";
import { drop } from "./keep";
import { forgetQueues, newId, notYetShown, type Outgoing, queueFor, SendQueue } from "./sendQueue";

const LOST = new ApiError(0, "no_connection", "No answer.");
const post = vi.fn<(message: NewMessage) => Promise<string>>();
const ids = () => post.mock.calls.map(([m]) => m.client_message_id);
const texts = () => post.mock.calls.map(([m]) => m.text);
const flush = () => vi.advanceTimersByTimeAsync(0);

beforeEach(() => {
  vi.useFakeTimers({ now: new Date("2026-12-24T09:00:00Z") });
  post.mockReset();
  sessionStorage.clear();
  drop("q");
});
afterEach(() => vi.useRealTimers());

describe("SendQueue", () => {
  it("keeps the message until the server has answered", async () => {
    let answer: (value: string) => void = () => {};
    post.mockReturnValue(new Promise((resolve) => (answer = resolve)));
    const queue = new SendQueue("q", post);
    const taker = vi.fn();
    queue.onAnswer(taker);
    queue.add("kal shaam");
    expect(queue.getSnapshot()).toMatchObject([{ text: "kal shaam", state: "sending" }]);
    expect(sessionStorage.getItem("secondknock:q")).toContain("kal shaam");
    answer("fresh");
    await flush();
    expect(taker).toHaveBeenCalledWith("fresh");
    expect(queue.getSnapshot()).toEqual([]);
    expect(sessionStorage.getItem("secondknock:q")).toBe("[]");
  });

  it("repeats a message with the same ID after a lost connection", async () => {
    post.mockRejectedValueOnce(LOST).mockRejectedValueOnce(LOST).mockResolvedValue("ok");
    const queue = new SendQueue("q", post);
    queue.add("yes");
    await vi.advanceTimersByTimeAsync(5_000);
    expect(post).toHaveBeenCalledTimes(3);
    expect(new Set(ids()).size).toBe(1);
    expect(queue.getSnapshot()).toEqual([]);
  });

  it("gives up after a while, says so, and tries again with the same ID when asked", async () => {
    post.mockRejectedValue(LOST);
    const queue = new SendQueue("q", post);
    queue.add("yes");
    await vi.advanceTimersByTimeAsync(60_000);
    expect(post).toHaveBeenCalledTimes(4);
    expect(queue.getSnapshot()).toMatchObject([{ state: "failed", problem: "No answer." }]);
    post.mockResolvedValue("ok");
    queue.retry();
    await flush();
    expect(new Set(ids()).size).toBe(1);
    expect(queue.getSnapshot()).toEqual([]);
  });

  it("tries at once when the network is back", async () => {
    post.mockRejectedValueOnce(LOST).mockResolvedValue("ok");
    new SendQueue("q", post).add("yes");
    await flush();
    window.dispatchEvent(new Event("online"));
    await flush();
    expect(post).toHaveBeenCalledTimes(2);
  });

  it("goes on after a reload with the same ID", async () => {
    post.mockReturnValueOnce(new Promise(() => {}));
    new SendQueue("q", post).add("haan");
    post.mockResolvedValue("ok");
    const afterReload = new SendQueue("q", post);
    afterReload.resume();
    await flush();
    expect(texts()).toEqual(["haan", "haan"]);
    expect(new Set(ids()).size).toBe(1);
    expect(afterReload.getSnapshot()).toEqual([]);
  });

  it("does not send an old message without asking", async () => {
    post.mockReturnValueOnce(new Promise(() => {}));
    new SendQueue("q", post).add("haan");
    vi.setSystemTime(new Date("2026-12-24T12:00:00Z"));
    const later = new SendQueue("q", post);
    later.resume();
    await flush();
    expect(post).toHaveBeenCalledTimes(1);
    expect(later.getSnapshot()).toMatchObject([{ state: "failed" }]);
  });

  it("keeps the order: a later message waits for an earlier one", async () => {
    post.mockRejectedValueOnce(LOST).mockResolvedValue("ok");
    const queue = new SendQueue("q", post);
    queue.add("yes");
    queue.add("STOP");
    await vi.advanceTimersByTimeAsync(5_000);
    expect(texts()).toEqual(["yes", "yes", "STOP"]);
    expect(new Set(ids()).size).toBe(2);
  });

  it("shows a refusal, never repeats it, and lets the next message through", async () => {
    post.mockRejectedValueOnce(new ApiError(422, "promise", "This promises money."));
    const queue = new SendQueue("q", post);
    queue.add("free delivery for you");
    await flush();
    expect(queue.getSnapshot()).toMatchObject([{ state: "refused", problem: "This promises money." }]);
    post.mockResolvedValue("ok");
    queue.add("We will come tomorrow");
    await flush();
    queue.retry();
    await flush();
    expect(texts()).toEqual(["free delivery for you", "We will come tomorrow"]);
  });

  it("waits for a new sign-in without losing the message", async () => {
    post.mockRejectedValueOnce(new ApiError(401, "not_signed_in", "Sign in."));
    const queue = new SendQueue("q", post);
    queue.add("Hello");
    await vi.advanceTimersByTimeAsync(60_000);
    expect(post).toHaveBeenCalledTimes(1);
    expect(queue.getSnapshot()).toMatchObject([{ text: "Hello", state: "failed" }]);
  });
});

describe("signing out", () => {
  it("forgets unsent messages of the desk and keeps the customer chat", async () => {
    post.mockRejectedValue(LOST);
    queueFor("desk:asha:1", post).add("Hello from Asha");
    queueFor("try:1", post).add("kal shaam");
    await flush();
    forgetQueues("desk:");
    await vi.advanceTimersByTimeAsync(60_000);
    expect(sessionStorage.getItem("secondknock:desk:asha:1")).toBeNull();
    expect(sessionStorage.getItem("secondknock:try:1")).toContain("kal shaam");
    expect(queueFor("desk:asha:1", post).getSnapshot()).toEqual([]);
  });
});

describe("notYetShown", () => {
  const mine = (id: string): Outgoing => ({ id, text: "yes", at: 0, state: "sending" });
  const theirs = (client_message_id: string | null) => ({
    seq: 5,
    text: "yes",
    author: "customer" as const,
    at: "",
    client_message_id,
    spoken: false,
  });

  it("hides a message that the server already lists", () => {
    expect(notYetShown([mine("a")], [theirs("a")])).toEqual([]);
  });
  it("keeps one with the same words as another", () => {
    expect(notYetShown([mine("a"), mine("b")], [theirs(null), theirs("a")])).toEqual([mine("b")]);
  });
});

it("makes proper random UUIDs", () => {
  expect(newId()).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
  expect(newId()).not.toBe(newId());
});
