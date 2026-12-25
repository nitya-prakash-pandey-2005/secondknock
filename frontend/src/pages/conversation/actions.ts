import type { Choices, Detail, PersonAction, Receipt, Slot, StaffBasis, WriteOp } from "../../lib/contract";
import { deliveryDay } from "../../lib/format";
import { writeState } from "../../lib/labels";

/** What the form "Act for the customer" holds, and what follows from it. No rule of the courier is
 * repeated here: the server offers the days, and it refuses what cannot be done. */
export interface Draft {
  basis: StaffBasis | "";
  date: string;
  slot: Slot | "";
  line1: string;
  landmark: string;
  pincode: string;
}

/** What goes to the server, without the two fields that belong to the press of the button. */
export type Asked = Omit<PersonAction, "action_id" | "version">;

export const ORDER: WriteOp[] = ["reattempt", "address", "payment-mode", "rto", "opt-out"];

export const openDays = ({ days }: Choices) => days.filter((day) => day.slots.length > 0);

/** The address starts as the courier has it. A day is never chosen beforehand. */
export const emptyDraft = ({ address }: Choices): Draft => ({
  basis: "",
  date: "",
  slot: "",
  line1: address.line1 ?? "",
  landmark: address.landmark ?? "",
  pincode: address.pincode ?? "",
});

/** `null` while something is missing. */
export function askedFor(op: WriteOp, draft: Draft): Asked | null {
  const { basis, date, slot } = draft;
  if (!basis) return null;
  if (op === "reattempt") return date && slot ? { op, basis, date, slot } : null;
  if (op !== "address") return { op, basis };
  const [line1, landmark, pincode] = [draft.line1.trim(), draft.landmark.trim(), draft.pincode.trim()];
  return line1 && pincode ? { op, basis, line1, landmark: landmark || null, pincode } : null;
}

/** What the courier will be told, line by line. */
export function toldToCourier(asked: Asked, choices: Choices, shipment: Detail["shipment"]): [string, string][] {
  switch (asked.op) {
    case "reattempt": {
      const now = deliveryDay(shipment.next_attempt_date, shipment.next_attempt_slot);
      const day = deliveryDay(asked.date, asked.slot) ?? "";
      return [["Deliver on", day], ...(now ? [["Instead of", now] as [string, string]] : [])];
    }
    case "address":
      return [
        ["Address", asked.line1 ?? ""],
        ["Landmark", asked.landmark ?? "None"],
        ["Pincode", asked.pincode ?? ""],
      ];
    case "payment-mode":
      return [["Payment", "Online, no cash at the door"]];
    case "rto":
      return [
        ["Parcel", "Back to the seller"],
        ["Reason given", choices.return_reasons[asked.basis] ?? ""],
      ];
    case "opt-out":
      return [["Messages", "None to this customer any more"]];
  }
}

/** The button says what it does, so that nobody has to remember the form. */
export function confirmLabel(op: WriteOp, asked: Asked | null): string {
  switch (op) {
    case "reattempt":
      return asked ? `Book ${deliveryDay(asked.date, asked.slot)}` : "Book this day";
    case "address":
      return "Send the new address";
    case "payment-mode":
      return "Switch to online payment";
    case "rto":
      return "Send the parcel back";
    case "opt-out":
      return "Stop all messages";
  }
}

const WAITING = ["queued", "in_flight", "unknown"];

/** Why an action has no sense now, from what the page shows already. The server decides in the end. */
export function whyNot(op: WriteOp, { receipts, shipment }: Pick<Detail, "receipts" | "shipment">): string | null {
  if (op === "opt-out") return null;
  if (receipts.some((r) => WAITING.includes(r.state))) return "Waits for the courier's last answer";
  if (shipment.status.startsWith("RTO")) return op === "rto" ? "Already on its way back" : "The parcel is going back";
  if (op === "payment-mode" && shipment.payment_mode?.toUpperCase().startsWith("PREPAID")) return "Already online";
  return null;
}

/** The receipt of this press: a decision of the team that was not there before it. */
export const receiptOf = (op: WriteOp, before: ReadonlySet<string>, { receipts }: Pick<Detail, "receipts">) =>
  receipts.findLast((r) => r.staff && r.op === op && !before.has(r.decision_id));

export type Outcome = "confirmed" | "waiting" | "refused" | "unclear";
export function outcomeOf({ state }: Pick<Receipt, "state">): Outcome {
  if (state === "settled") return "confirmed";
  if (state === "handed_over") return "unclear";
  return writeState(state).open ? "waiting" : "refused";
}
