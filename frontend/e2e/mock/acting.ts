import { randomUUID } from "node:crypto";
import type { Choices, Detail, Me, PersonAction, Story, WriteOp } from "../../src/lib/contract";
import { nextDay, nextSeq, receipt } from "./data";

/** The part of the stand-in server where a person acts for the customer. */

const isSunday = (day: string) => new Date(`${day}T00:00:00Z`).getUTCDay() === 0;

/** The next days without a delivery on Sunday, as the real calendar has them. */
export const choices = (): Choices => ({
  days: [1, 2, 3].map(nextDay).map((date) => ({
    date,
    slots: isSunday(date) ? [] : ["morning", "afternoon", "evening"],
  })),
  address: { line1: "12 Test Street", landmark: null, pincode: "600001" },
  return_reasons: {
    asked_by_phone: "Customer does not want the parcel",
    asked_in_chat: "Customer does not want the parcel",
    our_mistake: "Return confirmed by the support team",
    brand_decided: "The seller asked for the parcel back",
  },
});

/** The pincode that this courier does not serve. */
export const FAR_AWAY = "999999";

/** Why the action is refused, in the words of the server. */
export function whyNot(
  found: Detail,
  body: PersonAction,
  me: Me,
): [status: number, code: string, message: string] | null {
  if (found.shipment.opted_out) return [409, "opted_out", "The customer said STOP. Nothing more can be arranged here."];
  if (found.held_by?.login !== me.login) return [409, "not_yours", "Please take over the conversation first."];
  if (body.version !== found.version) return [409, "changed", "The conversation has changed. Please look at it again."];
  if (body.pincode === FAR_AWAY) return [422, "pincode_not_served", "The courier does not deliver to this pincode."];
  return null;
}

const NEWS: Record<WriteOp, string | null> = {
  reattempt: "Your delivery is booked.",
  address: "Your new address is saved.",
  "payment-mode": "You can now pay online.",
  rto: "The parcel goes back to the seller.",
  "opt-out": null,
};

/** What the courier does with it: it confirms, it refuses, or it gives no clear answer. */
export type Courier = "confirms" | "refuses" | "is silent";

/** The decision, its receipt, and what the courier then has. Gives the message to the customer. */
export function carryOut(found: Detail, action: PersonAction, me: Me, courier: Courier): string | null {
  const { op, basis, date = null, slot = null, line1 = null, landmark = null, pincode = null } = action;
  const at = new Date().toISOString();
  const wanted: Record<WriteOp, Record<string, string | null>> = {
    reattempt: { date, slot },
    address: { line1, landmark, pincode },
    "payment-mode": { mode: "prepaid" },
    rto: { reason: choices().return_reasons[basis] ?? null },
    "opt-out": {},
  };
  const confirmation = {
    reattempt: { proof: "read", status: "REATTEMPT_SCHEDULED", date, slot },
    address: { proof: "read", matched: ["line1", "pincode"] },
    "payment-mode": { proof: "read", payment_mode: "PREPAID" },
    rto: { proof: "read", status: "RTO_CONFIRMED" },
    "opt-out": { proof: "read", opted_out: true },
  }[op];
  const isDone = courier === "confirms";
  found.receipts.push(
    receipt({
      op,
      wanted: wanted[op],
      state: isDone ? "settled" : courier === "refuses" ? "rejected" : "unknown",
      error_code: courier === "refuses" ? "OTHER" : null,
      confirmation: isDone ? confirmation : null,
      understood_by: "person",
      staff: { login: me.login, basis, at },
      customer_words: null,
      customer_confirmed_at: null,
      courier_confirmed_at: isDone ? at : null,
    }),
  );
  found.timeline.push({ seq: nextSeq(), actor: "human", kind: "person_acted", at, data: { op, basis } });
  if (!isDone) return null;
  if (op === "reattempt")
    Object.assign(found.shipment, {
      status: "REATTEMPT_SCHEDULED",
      next_attempt_date: date,
      next_attempt_slot: slot,
    });
  if (op === "reattempt" || op === "rto") {
    found.lifecycle = "done";
    // Whoever asked for a person still wants one.
    if (found.handover_reason !== "asked_for_human") found.handover_reason = null;
  }
  if (op === "reattempt") Object.assign(found.facts, { on_date: date, slot });
  if (op === "payment-mode") found.shipment.payment_mode = "PREPAID";
  if (op === "rto") found.shipment.status = "RTO_CONFIRMED";
  if (op === "opt-out") {
    found.shipment.opted_out = true;
    found.lifecycle = "opted_out";
  }
  return NEWS[op];
}

/** One failed attempt for everybody. Arjun's parcel had a conversation two days before, too. */
export function story(found: Detail, me: Me): Story {
  const started = Date.parse(found.started_at);
  const before = (minutes: number) => new Date(started - minutes * 60_000).toISOString();
  const attempts: Story["attempts"] = [
    { at: before(95), number: 1, reason: found.reason, remark: "no_answer", noticed_at: before(1) },
  ];
  const people = found.timeline
    .filter((e) => e.actor === "human")
    .map((e) => ({ seq: e.seq, login: me.role === "viewer" ? "a•••" : "asha" }));
  if (found.customer_name !== "Arjun Verma") return { attempts, others: [], people };
  const event = (minutes: number, actor: "system" | "bot", kind: string, data = {}) => ({
    seq: nextSeq(),
    actor,
    kind,
    at: before(minutes),
    data,
  });
  return {
    attempts: [
      { at: before(2_975), number: 1, reason: "ADDRESS_ISSUE", remark: "place_not_found", noticed_at: before(2_881) },
      { at: before(95), number: 2, reason: found.reason, remark: "no_answer", noticed_at: before(1) },
    ],
    others: [
      {
        ref: randomUUID(),
        started_at: before(2_880),
        ended_at: before(1),
        lifecycle: "done",
        timeline: [
          event(2_880, "system", "conversation_started"),
          event(2_879, "bot", "write_settled", { op: "address", confirmation: { matched: ["line1"] } }),
        ],
      },
    ],
    people,
  };
}
