import { describe, expect, it } from "vitest";
import type { Detail, Receipt } from "../../lib/contract";
import { courierText, eventDetail, newer, turnOf, unfinished, wantedText, whatChanged } from "./caseState";

const RECEIPT: Receipt = {
  decision_id: "d1",
  op: "reattempt",
  wanted: { date: "2026-12-26", slot: "evening" },
  state: "in_flight",
  attempts: 1,
  idempotency_key: "k1",
  replayed: null,
  error_code: null,
  confirmation: null,
  understood_by: "rule",
  confirmed_at: null,
};
const CASE = {
  ref: "r1",
  version: 4,
  lifecycle: "awaiting_customer",
  holder: "bot",
  handover_reason: null,
  shipment: { opted_out: false },
  messages: [{ seq: 5, author: "bot", text: "Which day?", at: "" }],
  timeline: [{ seq: 9, actor: "bot", kind: "contacted", at: "", data: {} }],
  receipts: [],
} as unknown as Detail;

describe("who may write", () => {
  it.each([
    ["assistant", {}],
    ["waiting", { lifecycle: "handed_over" }],
    ["person", { holder: "human" }],
    ["person", { holder: "human", lifecycle: "handed_over" }],
    ["stopped", { holder: "human", lifecycle: "opted_out" }],
    ["stopped", { shipment: { ...CASE.shipment, opted_out: true } }],
  ] as [string, Partial<Detail>][])("%s for %j", (turn, change) => expect(turnOf({ ...CASE, ...change })).toBe(turn));
});

describe("answers in the wrong order", () => {
  it("keeps the later version", () => {
    const later = { ...CASE, version: 5 };
    expect(newer(later, CASE)).toBe(later);
    expect(newer(CASE, later)).toBe(later);
  });
  it("keeps the longer chat when the version is the same", () => {
    const longer = { ...CASE, messages: [...CASE.messages, { seq: 6, author: "customer" as const, text: "", at: "" }] };
    expect(newer(longer, CASE)).toBe(longer);
  });
  it("takes an equal answer, because other fields may be new", () => {
    const same = { ...CASE };
    expect(newer(CASE, same)).toBe(same);
  });
});

describe("what changed", () => {
  it("names who acted and what is new", () => {
    const after: Detail = {
      ...CASE,
      version: 6,
      holder: "human",
      messages: [...CASE.messages, { seq: 6, author: "customer", text: "kal", at: "" }],
      receipts: [RECEIPT],
    };
    expect(whatChanged(CASE, after)).toEqual([
      "A colleague took over the conversation.",
      "The customer wrote a new message.",
      "New delivery attempt: sent, waiting.",
    ]);
  });
  it("gives the reason when it now needs a person", () => {
    const after: Detail = { ...CASE, lifecycle: "handed_over", handover_reason: "asked_for_human" };
    expect(whatChanged(CASE, after)).toEqual(["It now needs a person: the customer asked for a person."]);
  });
  it("never says nothing", () => {
    expect(whatChanged(CASE, { ...CASE, version: 5 })).toHaveLength(1);
  });
});

describe("receipts in words", () => {
  it("says what was agreed and what the courier shows", () => {
    expect(wantedText(RECEIPT)).toBe("Sat 26 Dec, evening");
    expect(courierText(RECEIPT)).toBeNull();
    const confirmation = { proof: "answer", status: "REATTEMPT_SCHEDULED", date: "2026-12-26", slot: "morning" };
    expect(courierText({ ...RECEIPT, confirmation })).toBe("Sat 26 Dec, morning");
    expect(courierText({ op: "address", confirmation: { matched: ["line1", "pincode"] } })).toBe(
      "Same street, pincode",
    );
    expect(courierText({ op: "payment-mode", confirmation: { payment_mode: "PREPAID_PENDING" } })).toBe(
      "Online, waiting for payment",
    );
  });
  it("counts a change without an answer as unfinished", () => {
    const states = ["queued", "in_flight", "unknown", "handed_over", "settled", "rejected", "dropped"] as const;
    const open = unfinished(states.map((state) => ({ ...RECEIPT, state })));
    expect(open.map((r) => r.state)).toEqual(["queued", "in_flight", "unknown", "handed_over"]);
  });
});

it("turns the data of an event into words, and leaves out what it does not know", () => {
  expect(
    eventDetail({ op: "reattempt", confirmation: { date: "2026-12-26", slot: "evening" }, internal: { a: 1 } }),
  ).toBe("New delivery attempt. Sat 26 Dec, evening");
  expect(eventDetail({ op: "reattempt", code: "NO_ANSWER", may_have_happened: true })).toBe(
    "New delivery attempt. The courier did not answer. The courier may have done it",
  );
  expect(eventDetail({ something: "else" })).toBeUndefined();
});
