import { describe, expect, it } from "vitest";
import type { Detail, Receipt } from "../../lib/contract";
import { eventLabel, handover, needsPerson, writeState } from "../../lib/labels";
import {
  courierText,
  eventDetail,
  mayReturn,
  newer,
  problemText,
  saidByCustomer,
  turnOf,
  unfinished,
  wantedText,
  whatChanged,
} from "./caseState";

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
  staff: null,
  customer_words: "haan",
  spoken: false,
  customer_confirmed_at: "2026-12-24T09:00:00Z",
  courier_confirmed_at: null,
};
const CASE = {
  ref: "r1",
  version: 4,
  lifecycle: "awaiting_customer",
  holder: "bot",
  held_by: null,
  handover_reason: null,
  shipment: { opted_out: false },
  messages: [{ seq: 5, author: "bot", text: "Which day?", at: "" }],
  timeline: [{ seq: 9, actor: "bot", kind: "message_sent", at: "", data: {} }],
  receipts: [],
} as unknown as Detail;

const NEW = { seq: 6, author: "customer", at: "", client_message_id: null, spoken: false } as const;

const MINE = { holder: "human", held_by: { login: "asha", me: true } } as const;
const THEIRS = { holder: "human", held_by: { login: "ravi", me: false } } as const;

describe("who may write", () => {
  it.each([
    ["assistant", {}],
    ["waiting", { lifecycle: "handed_over" }],
    ["mine", MINE],
    ["mine", { ...MINE, lifecycle: "handed_over" }],
    ["colleague", THEIRS],
    ["colleague", { holder: "human", held_by: null }],
    ["closed", { lifecycle: "closed" }],
    [
      "closed",
      { lifecycle: "done", timeline: [{ seq: 1, actor: "system", kind: "conversation_replaced", at: "", data: {} }] },
    ],
    ["mine", { ...MINE, lifecycle: "opted_out" }],
    ["stopped", { lifecycle: "opted_out" }],
    ["check", { lifecycle: "opted_out", handover_reason: "courier_unclear" }],
    ["check", { shipment: { ...CASE.shipment, opted_out: true }, handover_reason: "courier_says_opted_out" }],
    ["flagged", { handover_reason: "asked_for_human" }],
    ["flagged", { lifecycle: "done", handover_reason: "asked_for_human" }],
    ["stopped", { shipment: { ...CASE.shipment, opted_out: true } }],
  ] as [string, Partial<Detail>][])("%s for %j", (turn, change) => expect(turnOf({ ...CASE, ...change })).toBe(turn));
});

it("needs a person when it is handed over, held by one, or has a reason", () => {
  expect(needsPerson(CASE)).toBe(false);
  expect(needsPerson({ ...CASE, lifecycle: "handed_over" })).toBe(true);
  expect(needsPerson({ ...CASE, ...THEIRS })).toBe(true);
  expect(needsPerson({ ...CASE, lifecycle: "opted_out", handover_reason: "courier_unclear" })).toBe(true);
});

describe("who may return it", () => {
  it.each([
    [MINE, "agent", true],
    [THEIRS, "agent", false],
    [THEIRS, "viewer", false],
    [THEIRS, "admin", true],
    [{ holder: "bot", held_by: null }, "admin", false],
  ] as const)("%j for the role %s: %s", (held, role, may) => expect(mayReturn(held, { role })).toBe(may));
});

describe("answers in the wrong order", () => {
  it("keeps the later version", () => {
    const later = { ...CASE, version: 5 };
    expect(newer(later, CASE)).toBe(later);
    expect(newer(CASE, later)).toBe(later);
  });
  it("keeps the longer chat when the version is the same", () => {
    const longer = {
      ...CASE,
      messages: [...CASE.messages, { ...NEW, text: "" }],
    };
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
      ...THEIRS,
      messages: [...CASE.messages, { ...NEW, text: "kal" }],
      receipts: [RECEIPT],
    };
    expect(whatChanged(CASE, after)).toEqual([
      "ravi took over the conversation.",
      "The customer wrote a new message.",
      "New delivery attempt: sent, waiting.",
    ]);
  });
  it("gives the reason when it now needs a person", () => {
    const after: Detail = { ...CASE, lifecycle: "handed_over", handover_reason: "asked_for_human" };
    expect(whatChanged(CASE, after)).toEqual(["It now needs a person: the customer asked for a person."]);
  });
  it("notices a reason that comes or goes while the assistant talks", () => {
    const flagged: Detail = { ...CASE, handover_reason: "not_understood" };
    expect(whatChanged(CASE, flagged)).toEqual([
      "It now needs a person: the assistant did not understand the customer.",
    ]);
    expect(whatChanged(flagged, CASE)).toEqual(["It needs no person any more."]);
  });
  it("notices that it went from one person to another", () => {
    expect(whatChanged({ ...CASE, ...MINE }, { ...CASE, ...THEIRS })).toEqual(["ravi took over the conversation."]);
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
  it("says why a change was not made, or came too late to stop", () => {
    expect(problemText({ state: "settled", error_code: null })).toBeNull();
    expect(problemText({ state: "dropped", error_code: "WITHDRAWN" })).toBe("The customer took it back");
    expect(problemText({ state: "settled", error_code: "WITHDRAWN" })).toMatch(/took it back too late/);
    expect(problemText({ state: "dropped", error_code: "EARLIER_FAILED" })).toBe(
      "Not sent, because the new address or online payment before it was not accepted",
    );
    expect(problemText({ state: "rejected", error_code: "TOO_HEAVY" })).toBe("Too heavy");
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
  expect(eventDetail({ op: "reattempt", code: "MISMATCH", courier: { status: "RTO_CONFIRMED", date: null } })).toBe(
    "New delivery attempt. The courier's record shows something else. Its record shows: Going back to the seller",
  );
  expect(eventDetail({ op: "address", courier: { matched: [], differs: ["line1"] } })).toBe(
    "New address. Its record shows: A different address",
  );
  expect(eventDetail({ understood_by: "llm", intents: ["reschedule"] })).toBe(
    "Understood by: The language model, from masked text",
  );
  expect(eventDetail({ op: "reattempt", code: "EARLIER_FAILED" })).toMatch(/Not sent, because the new address/);
  expect(eventDetail({ reason: "withdrawn_too_late" })).toBe("The customer took it back too late");
  expect(eventDetail({ late: true })).toBe("After a late answer from the courier");
  expect(eventDetail({ asked_by: "visitor" })).toBe("The visitor did not want to wait for it");
  expect(eventDetail({ asked_by: "silence" })).toBeUndefined();
  expect(eventDetail({ outcome: "declined", seconds: 3, turns: 0 })).toBe("The customer declined it. After 3 seconds");
  expect(eventDetail({ something: "else" })).toBeUndefined();
});

it("shows what is newer than this page in words and without a colour", () => {
  expect(eventLabel({ kind: "parcel_weighed", actor: "system" })).toEqual({ title: "Parcel weighed" });
  expect(eventLabel({ kind: "person_promised", actor: "bot" }).title).toMatch(/told that a person/);
  expect(eventLabel({ kind: "handover_resolved", actor: "bot" }).title).toMatch(/no person needed/);
  expect(eventLabel({ kind: "write_withdrawn", actor: "customer" }).title).toMatch(/took the change back/);
  expect(handover("parcel_is_wet").title).toBe("Parcel is wet");
  expect(writeState("put_on_hold")).toEqual({ label: "Put on hold", tone: "neutral", open: false });
  expect(eventLabel({ kind: "message_sent", actor: "bot" }).title).toBe("Assistant wrote");
  expect(eventLabel({ kind: "message_sent", actor: "human" }).title).toBe("Your team wrote");
});

describe("decisions of the team", () => {
  const staff = { login: "asha", basis: "our_mistake", at: "" } as const;
  const theirs = { ...RECEIPT, state: "settled" } as const;
  const ours = { ...theirs, idempotency_key: "k2", staff, customer_words: null } as const;
  const facts = {
    on_date: "2026-12-26",
    slot: "evening",
    line1: "12 Test Street",
    landmark: null,
    pincode: "600001",
    prepaid: true,
    cancel: true,
    attempt_disputed: true,
  };

  it("are not shown as words of the customer", () => {
    const wanted = { line1: "12 Test Street", landmark: null, pincode: "600001" };
    const receipts = [
      ours,
      { ...ours, op: "address", wanted } as const,
      { ...ours, op: "payment-mode" } as const,
      { ...ours, op: "rto" } as const,
    ];
    expect(saidByCustomer({ facts, receipts })).toEqual({
      on_date: null,
      slot: null,
      line1: null,
      landmark: null,
      pincode: null,
      prepaid: false,
      cancel: false,
      attempt_disputed: true,
    });
  });

  it("hide nothing that the customer said before or after", () => {
    expect(saidByCustomer({ facts, receipts: [theirs] })).toEqual(facts);
    expect(saidByCustomer({ facts, receipts: [{ ...ours, state: "rejected" }] })).toEqual(facts);
    const later = { ...facts, on_date: "2026-12-28" };
    expect(saidByCustomer({ facts: later, receipts: [ours] })).toEqual(later);
  });

  it("stay the customer's when a person sends exactly what the customer had said yes to", () => {
    const unclear = { ...theirs, state: "handed_over" as const, wanted: ours.wanted };
    expect(saidByCustomer({ facts, receipts: [unclear, ours] })).toEqual(facts);
    const another = { ...unclear, wanted: { ...ours.wanted, slot: "morning" } };
    expect(saidByCustomer({ facts, receipts: [another, ours] })).toMatchObject({ on_date: null, slot: null });
  });

  it("end an unclear change of the same kind, once the courier has confirmed them", () => {
    const unclear = { ...RECEIPT, state: "handed_over" } as const;
    expect(unfinished([unclear, ours])).toEqual([]);
    expect(unfinished([unclear, { ...ours, state: "rejected" }])).toEqual([unclear]);
    expect(unfinished([unclear, { ...ours, op: "address" }])).toEqual([unclear]);
    expect(unfinished([ours, unclear])).toEqual([unclear]);
  });
});
