import { expect, it } from "vitest";
import type { Chat } from "../../lib/contract";
import { changedParts, newerChat } from "./chatState";

const COURIER = { status: "NDR", next_attempt_date: null, next_attempt_slot: null, opted_out: false };
const chat = (seqs: number[], change: Partial<Chat> = {}): Chat => ({
  id: "c1",
  awb: "TEST1",
  ended: false,
  messages: seqs.map((seq) => ({ seq, author: "customer", text: "", at: "", client_message_id: null, spoken: false })),
  courier: COURIER,
  call: null,
  can_call: false,
  telegram: "off",
  whatsapp: "off",
  ...change,
});

it("does not go back to an older chat", () => {
  const now = chat([1, 2, 3]);
  expect(newerChat(now, chat([1, 2]))).toBe(now);
  const later = chat([1, 2, 3, 4]);
  expect(newerChat(now, later)).toBe(later);
});

it("does not reopen a chat that has ended with the same messages", () => {
  const ended = chat([1, 2], { ended: true });
  expect(newerChat(ended, chat([1, 2]))).toBe(ended);
});

it("does not let an older answer bring back a call that is over", () => {
  const call = (state: "ringing" | "active" | "ended") =>
    chat([1, 2], { call: { state, outcome: state === "ended" ? "completed" : null } });
  const over = call("ended");
  expect(newerChat(over, call("active"))).toBe(over);
  expect(newerChat(over, chat([1, 2]))).toBe(over);
  const ringing = call("ringing");
  expect(newerChat(chat([1, 2]), ringing)).toBe(ringing);
});

it("names the lines of the courier's record that changed", () => {
  const booked = { ...COURIER, status: "REATTEMPT_SCHEDULED", next_attempt_date: "2026-12-26" };
  expect(changedParts(COURIER, booked)).toEqual(["status", "next"]);
  expect(changedParts(COURIER, { ...COURIER, opted_out: true })).toEqual(["opted_out"]);
  expect(changedParts(COURIER, { ...COURIER })).toEqual([]);
});
