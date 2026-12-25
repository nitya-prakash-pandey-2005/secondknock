import type { FailedAttempt, Remark, StaffBasis, WriteOp } from "../../lib/contract";
import { fullTime } from "../../lib/format";
import { inWords, reasonLabel } from "../../lib/labels";

/** The words for what the team decides, and for what the driver noted. */

export const BASES: Record<StaffBasis, string> = {
  asked_by_phone: "Customer asked on the phone",
  asked_in_chat: "Customer asked in this chat",
  our_mistake: "We correct our own mistake",
  brand_decided: "The brand decided it",
};
export const basisLabel = (basis: string) => BASES[basis as StaffBasis] ?? inWords(basis);

/** The names of the buttons. The runbook uses the same. */
export const ACTIONS: Record<WriteOp, string> = {
  reattempt: "Book a delivery day",
  address: "Correct the address",
  "payment-mode": "Switch to online payment",
  rto: "Send the parcel back",
  "opt-out": "Record a STOP",
};

const REMARKS: Record<Remark, string> = {
  not_ordered: "they did not order it",
  refused_at_door: "refused at the door",
  wrong_pincode: "wrong pincode",
  incomplete_address: "the address is not complete",
  place_not_found: "the place was not found",
  no_cash: "no cash at home",
  asked_for_later: "they want it later",
  no_answer: "nobody answered",
};

export const attemptTitle = ({ number }: Pick<FailedAttempt, "number">) =>
  number === null ? "Delivery failed" : `Delivery attempt ${number} failed`;

/** Only what the courier has told us. A missing time is said, not guessed. */
export function attemptDetail({ at, reason, remark, noticed_at }: FailedAttempt): string {
  const parts = [reasonLabel(reason)];
  if (remark) parts.push(`The driver noted: ${REMARKS[remark] ?? inWords(remark)}`);
  if (!at) parts.push(`The courier gave no time. We heard of it on ${fullTime(noticed_at)}`);
  return parts.join(". ");
}
