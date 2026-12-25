import type { Detail, Me, Receipt } from "../../lib/contract";
import { deliveryDay } from "../../lib/format";
import {
  callOutcome,
  errorLabel,
  handover,
  holderName,
  inWords,
  lifecycleLabel,
  opLabel,
  paymentLabel,
  shipmentStatus,
  UNDERSTOOD,
  writeState,
} from "../../lib/labels";
import { basisLabel } from "./staffWords";

/**
 * Whose turn it is. `mine` and `colleague`: a person has taken it over. `flagged`: the assistant
 * talks again, but somebody still has to look. `check`: the same after a STOP, so without writing.
 */
export type Turn = "stopped" | "check" | "mine" | "colleague" | "closed" | "waiting" | "flagged" | "assistant";

type CaseState = Pick<Detail, "lifecycle" | "holder" | "held_by" | "handover_reason" | "shipment" | "timeline">;

/** Nobody may write to this customer any more, whoever has the conversation. */
export const saidStop = ({ lifecycle, shipment }: Pick<Detail, "lifecycle" | "shipment">) =>
  lifecycle === "opted_out" || shipment.opted_out;

export function turnOf(detail: CaseState): Turn {
  const { lifecycle, holder, held_by, handover_reason, timeline } = detail;
  if (holder === "human") return held_by?.me ? "mine" : "colleague";
  // A settled conversation stays "done" when a newer one replaces it, but nobody can take it over.
  if (lifecycle === "closed" || timeline.some((e) => e.kind === "conversation_replaced")) return "closed";
  if (saidStop(detail)) return handover_reason ? "check" : "stopped";
  if (lifecycle === "handed_over") return "waiting";
  return handover_reason ? "flagged" : "assistant";
}

/** An admin may also return what somebody else holds, for example after that person has gone home. */
export const mayReturn = ({ holder, held_by }: Pick<Detail, "holder" | "held_by">, me: Pick<Me, "role">) =>
  holder === "human" && (Boolean(held_by?.me) || me.role === "admin");

const last = (list: readonly { seq: number }[]) => Math.max(0, ...list.map((x) => x.seq));

/** Two answers can arrive in the wrong order. This keeps the later state of the conversation. */
export function newer(old: Detail, fresh: Detail): Detail {
  if (old.ref !== fresh.ref) return fresh;
  const marks = (d: Detail) => [d.version, last(d.messages), last(d.timeline)];
  const [before, after] = [marks(old), marks(fresh)];
  return after.some((n, i) => n < (before[i] ?? 0)) ? old : fresh;
}

const text = (value: unknown) => (typeof value === "string" && value ? value : null);
const join = (values: unknown[]) => values.map(text).filter(Boolean).join(", ");
const allOf = (values: Record<string, unknown>) =>
  Object.entries(values)
    .filter(([, value]) => ["string", "number", "boolean"].includes(typeof value) && value !== "")
    .map(([name, value]) => `${inWords(name)}: ${String(value)}`)
    .join(", ");

/** What the customer agreed to, in words. */
export function wantedText({ op, wanted }: Pick<Receipt, "op" | "wanted">): string {
  switch (op) {
    case "reattempt":
      return deliveryDay(text(wanted.date), text(wanted.slot)) ?? "No day given";
    case "address":
      return join([wanted.line1, wanted.landmark, wanted.pincode]) || "An address, not shown here";
    case "payment-mode":
      return "Pay online";
    case "rto":
      return "Send the parcel back";
    case "opt-out":
      return "No more messages";
    default:
      return allOf(wanted);
  }
}

const ADDRESS_PARTS: Record<string, string> = {
  line1: "street",
  landmark: "landmark",
  pincode: "pincode",
  city: "city",
};

/** What the courier's own system showed afterwards. */
export function courierText({ op, confirmation }: Pick<Receipt, "op" | "confirmation">): string | null {
  if (!confirmation) return null;
  const { matched, payment_mode, status, opted_out } = confirmation;
  if (op === "reattempt" && text(confirmation.date))
    return deliveryDay(text(confirmation.date), text(confirmation.slot));
  if (op === "address" && Array.isArray(matched) && matched.length === 0) return "A different address";
  if (op === "address" && Array.isArray(matched))
    return `Same ${matched.map((part) => ADDRESS_PARTS[String(part)] ?? String(part)).join(", ")}`;
  if (op === "payment-mode" && text(payment_mode)) return paymentLabel(String(payment_mode));
  if ((op === "rto" || op === "reattempt") && text(status)) return shipmentStatus(String(status)).label;
  if (op === "opt-out" && typeof opted_out === "boolean")
    return opted_out ? "Messages stopped" : "Messages not stopped";
  return allOf(confirmation) || null;
}

/** What went wrong with a change. A change that was taken back and is done all the same came too late. */
export function problemText({ state, error_code }: Pick<Receipt, "state" | "error_code">): string | null {
  if (!error_code) return null;
  if (state === "settled" && error_code === "WITHDRAWN")
    return "The customer took it back too late. The courier had already done it";
  return errorLabel(error_code);
}

/** What still has no result. An unclear change does not matter any more once the courier has
 * confirmed another one of the same kind after it. */
export const unfinished = (receipts: readonly Receipt[]) =>
  receipts.filter((r, i) => {
    const isOvertaken = receipts
      .slice(i + 1)
      .some((x) => x.op === r.op && x.idempotency_key !== r.idempotency_key && x.state === "settled");
    return writeState(r.state).open && !(r.state === "handed_over" && isOvertaken);
  });

const WISHES = ["date", "slot", "line1", "pincode"];

/** The facts without those that only somebody of the team has decided. The customer did not say them. */
export function saidByCustomer({ facts, receipts }: Pick<Detail, "facts" | "receipts">): Detail["facts"] {
  const said = { ...facts };
  const decided = (op: Receipt["op"]) => {
    const latest = receipts.findLast((r) => r.op === op && r.state === "settled");
    if (!latest?.staff) return null;
    // After an unclear answer, a person often sends exactly what the customer had said yes to.
    const wasTheirs = receipts.some(
      (r) => r.op === op && !r.staff && WISHES.every((wish) => r.wanted[wish] === latest.wanted[wish]),
    );
    return wasTheirs ? null : latest.wanted;
  };
  const day = decided("reattempt");
  if (day && day.date === facts.on_date && day.slot === facts.slot) said.on_date = said.slot = null;
  const address = decided("address");
  if (address && address.line1 === facts.line1 && address.pincode === facts.pincode)
    said.line1 = said.landmark = said.pincode = null;
  if (decided("payment-mode")) said.prepaid = false;
  if (decided("rto")) said.cancel = false;
  return said;
}

/** What happened to the conversation while somebody was about to act on an older state. */
export function whatChanged(before: Detail, after: Detail): string[] {
  const changes: string[] = [];
  if (before.holder !== after.holder || before.held_by?.login !== after.held_by?.login)
    changes.push(
      after.holder === "human"
        ? `${holderName(after)} took over the conversation.`
        : "The conversation went back to the assistant.",
    );
  if (before.lifecycle !== after.lifecycle)
    changes.push(
      after.handover_reason && after.lifecycle === "handed_over"
        ? `It now needs a person: ${handover(after.handover_reason).title.toLowerCase()}.`
        : `Its state is now "${lifecycleLabel(after.lifecycle).label}".`,
    );
  else if (before.handover_reason !== after.handover_reason && before.holder === after.holder)
    changes.push(
      after.handover_reason
        ? `It now needs a person: ${handover(after.handover_reason).title.toLowerCase()}.`
        : "It needs no person any more.",
    );
  const seen = last(before.messages);
  const fresh = after.messages.filter((m) => m.seq > seen);
  const WROTE = { customer: "The customer", bot: "The assistant", human: "Your team" };
  for (const author of ["customer", "bot", "human"] as const) {
    const count = fresh.filter((m) => m.author === author).length;
    if (count) changes.push(`${WROTE[author]} wrote ${count === 1 ? "a new message" : `${count} new messages`}.`);
  }
  for (const receipt of after.receipts) {
    const old = before.receipts.find((r) => r.idempotency_key === receipt.idempotency_key);
    if (old?.state !== receipt.state)
      changes.push(`${opLabel(receipt.op)}: ${writeState(receipt.state).label.toLowerCase()}.`);
  }
  return changes.length ? changes : ["We could not see what is different. Read the conversation and try again."];
}

const record = (value: unknown) => (value && typeof value === "object" ? (value as Record<string, unknown>) : null);

/** What came of looking up the phone number. */
const LOOKUPS: Record<string, string> = {
  shown: "Read from the courier and shown once",
  none: "The courier has no number for this parcel",
};

/** The part of a timeline entry's data that means something to a person. */
export function eventDetail(data: Record<string, unknown>): string | undefined {
  const parts: string[] = [];
  const op = text(data.op) as Receipt["op"] | null;
  if (op) parts.push(opLabel(op));
  const confirmed = op && courierText({ op, confirmation: record(data.confirmation) });
  if (confirmed) parts.push(confirmed);
  const code = text(data.code);
  if (code) parts.push(errorLabel(code));
  // What the courier's record showed when it did not fit.
  const shown = op && courierText({ op, confirmation: record(data.courier) });
  if (shown) parts.push(`Its record shows: ${shown}`);
  const reason = text(data.reason);
  if (reason) parts.push(handover(reason).title);
  const reader = text(data.understood_by);
  if (reader) parts.push(`Understood by: ${UNDERSTOOD[reader] ?? inWords(reader)}`);
  if (data.asked_by === "visitor") parts.push("The visitor did not want to wait for it");
  const outcome = text(data.outcome);
  if (outcome) parts.push(LOOKUPS[outcome] ?? callOutcome(outcome));
  const basis = text(data.basis);
  if (basis) parts.push(`Because: ${basisLabel(basis)}`);
  if (typeof data.seconds === "number") parts.push(`After ${data.seconds} seconds`);
  if (data.may_have_happened === true) parts.push("The courier may have done it");
  if (data.late === true) parts.push("After a late answer from the courier");
  return parts.length ? parts.join(". ") : undefined;
}
