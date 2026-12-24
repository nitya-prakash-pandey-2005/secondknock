import type { Detail, Receipt } from "../../lib/contract";
import { deliveryDay } from "../../lib/format";
import {
  errorLabel,
  handover,
  inWords,
  lifecycleLabel,
  opLabel,
  paymentLabel,
  shipmentStatus,
  writeState,
} from "../../lib/labels";

/** Who may write to the customer now. */
export type Turn = "stopped" | "person" | "waiting" | "assistant";

export function turnOf({ lifecycle, holder, shipment }: Pick<Detail, "lifecycle" | "holder" | "shipment">): Turn {
  if (lifecycle === "opted_out" || shipment.opted_out) return "stopped";
  if (holder === "human") return "person";
  return lifecycle === "handed_over" ? "waiting" : "assistant";
}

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
    .filter(([, value]) => ["string", "number", "boolean"].includes(typeof value))
    .map(([name, value]) => `${inWords(name)}: ${String(value)}`)
    .join(", ");

/** What the customer agreed to, in words. */
export function wantedText({ op, wanted }: Pick<Receipt, "op" | "wanted">): string {
  switch (op) {
    case "reattempt":
      return deliveryDay(text(wanted.date), text(wanted.slot)) ?? "No day given";
    case "address":
      return join([wanted.line1, wanted.landmark, wanted.pincode]) || "Hidden in this view";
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
  if (op === "address" && Array.isArray(matched))
    return `Same ${matched.map((part) => ADDRESS_PARTS[String(part)] ?? String(part)).join(", ")}`;
  if (op === "payment-mode" && text(payment_mode)) return paymentLabel(String(payment_mode));
  if (op === "rto" && text(status)) return shipmentStatus(String(status)).label;
  if (op === "opt-out" && typeof opted_out === "boolean")
    return opted_out ? "Messages stopped" : "Messages not stopped";
  return allOf(confirmation) || null;
}

export const unfinished = (receipts: readonly Receipt[]) => receipts.filter((r) => writeState(r.state).open);

/** What happened to the conversation while somebody was about to act on an older state. */
export function whatChanged(before: Detail, after: Detail): string[] {
  const changes: string[] = [];
  if (before.holder !== after.holder)
    changes.push(
      after.holder === "human"
        ? "A colleague took over the conversation."
        : "The conversation went back to the assistant.",
    );
  if (before.lifecycle !== after.lifecycle)
    changes.push(
      after.handover_reason && after.lifecycle === "handed_over"
        ? `It now needs a person: ${handover(after.handover_reason).title.toLowerCase()}.`
        : `Its state is now "${lifecycleLabel(after.lifecycle).label}".`,
    );
  const seen = last(before.messages);
  const fresh = after.messages.filter((m) => m.seq > seen);
  const WROTE = { customer: "The customer", bot: "The assistant", human: "A colleague" };
  for (const author of ["customer", "bot", "human"] as const) {
    const count = fresh.filter((m) => m.author === author).length;
    if (count) changes.push(`${WROTE[author]} wrote ${count === 1 ? "a new message" : `${count} new messages`}.`);
  }
  for (const receipt of after.receipts) {
    const old = before.receipts.find((r) => r.idempotency_key === receipt.idempotency_key);
    if (old?.state !== receipt.state)
      changes.push(`${opLabel(receipt.op)}: ${writeState(receipt.state).label.toLowerCase()}.`);
  }
  return changes.length ? changes : ["Its record was updated a moment ago."];
}

/** The part of a timeline entry's data that means something to a person. */
export function eventDetail(data: Record<string, unknown>): string | undefined {
  const parts: string[] = [];
  const op = text(data.op);
  if (op) parts.push(opLabel(op));
  const confirmation = data.confirmation;
  const place = (confirmation && typeof confirmation === "object" ? confirmation : data) as Record<string, unknown>;
  const day = deliveryDay(text(place.date) ?? text(place.on_date), text(place.slot));
  if (day) parts.push(day);
  const code = text(data.code) ?? text(data.error_code);
  if (code) parts.push(errorLabel(code));
  const reason = text(data.reason) ?? text(data.handover_reason);
  if (reason) parts.push(handover(reason).title);
  if (data.may_have_happened === true) parts.push("The courier may have done it");
  return parts.length ? parts.join(". ") : undefined;
}
