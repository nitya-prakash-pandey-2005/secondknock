import type { Tone } from "../ui/Badge";
import type { Author, Language, Lifecycle, Reason, Role, TimelineItem, WriteOp, WriteState } from "./contract";

/** "write_settled" becomes "Write settled". Used for names that the server may add later. */
export const inWords = (code: string) => {
  const text = code.replace(/[_-]+/g, " ").trim().toLowerCase();
  return text.charAt(0).toUpperCase() + text.slice(1);
};

export const REASONS: Record<Reason, string> = {
  CUSTOMER_NOT_REACHABLE: "Nobody was reached",
  ADDRESS_ISSUE: "Address problem",
  FUTURE_DELIVERY_REQUESTED: "Asked for another day",
  COD_NOT_READY: "Cash was not ready",
  CUSTOMER_REFUSED: "Parcel was refused",
  OTHER: "Another problem",
};
export const reasonLabel = (reason: string) => REASONS[reason as Reason] ?? inWords(reason);

export const LANGUAGES: Record<Language, { name: string; english: string; tag: string }> = {
  en: { name: "English", english: "English", tag: "en" },
  hi: { name: "हिन्दी", english: "Hindi", tag: "hi" },
  hinglish: { name: "Hinglish", english: "Hinglish", tag: "hi-Latn" },
  ta: { name: "தமிழ்", english: "Tamil", tag: "ta" },
};
export const languageLabel = (language: string) => LANGUAGES[language as Language]?.english ?? inWords(language);

export const LIFECYCLES: Record<Lifecycle, { label: string; tone: Tone }> = {
  awaiting_customer: { label: "Waiting for the customer", tone: "neutral" },
  awaiting_confirmation: { label: "Waiting for a yes", tone: "info" },
  writing: { label: "Sending to the courier", tone: "info" },
  done: { label: "Settled", tone: "good" },
  handed_over: { label: "Needs a person", tone: "alert" },
  opted_out: { label: "Customer said STOP", tone: "neutral" },
  closed: { label: "Closed", tone: "neutral" },
};
export const lifecycleLabel = (lifecycle: string) =>
  LIFECYCLES[lifecycle as Lifecycle] ?? { label: inWords(lifecycle), tone: "neutral" as const };

export const AUTHORS: Record<Author, string> = {
  customer: "Customer",
  bot: "Assistant",
  human: "Your team",
};

export const ROLES: Record<Role, string> = { viewer: "Viewer", agent: "Agent", admin: "Admin" };

/** Why a person has to look, and what to do about it. `urgent`: the customer may be told wrong things. */
const HANDOVERS: Record<string, { title: string; advice: string; urgent?: boolean }> = {
  asked_for_human: {
    title: "The customer asked for a person",
    advice: "They expect an answer from your team, not from the assistant.",
    urgent: true,
  },
  no_reply: {
    title: "The customer did not reply",
    advice: "They were reminded once. The assistant will not write again.",
  },
  fix_saved_no_slot: {
    title: "Fix saved, but no delivery day",
    advice: "The courier has the new address or payment. No new attempt is booked until a day is agreed.",
  },
  pincode_failures: {
    title: "The pincode did not work three times",
    advice: "Ask for the pincode again, or for another address that the courier serves.",
  },
  too_many_changes: {
    title: "The customer keeps changing the slot",
    advice: "Two changes were booked. The next one needs your decision.",
  },
  changed_mind_after_return: {
    title: "They want the parcel after a return was confirmed",
    advice: "Check with the courier before you answer. The assistant never undoes a return.",
    urgent: true,
  },
  action_not_allowed: {
    title: "The brand does not allow this request",
    advice: "Settings show which actions the assistant may take.",
  },
  courier_refused: {
    title: "The courier did not accept the change",
    advice: "Look at the receipt for the evidence before you answer.",
    urgent: true,
  },
  courier_unclear: {
    title: "Nobody could confirm the change",
    advice: "The courier may or may not have booked it. Check its record before you answer.",
    urgent: true,
  },
  courier_says_opted_out: {
    title: "The courier says this customer opted out",
    advice: "Nobody may write to them any more.",
  },
};
export const handover = (reason: string) =>
  HANDOVERS[reason] ?? { title: inWords(reason), advice: "Read the conversation before you answer." };

export const OPS: Record<WriteOp, string> = {
  address: "New address",
  "payment-mode": "Pay online instead of cash",
  reattempt: "New delivery attempt",
  rto: "Return to the seller",
  "opt-out": "Stop all messages",
};
export const opLabel = (op: string) => OPS[op as WriteOp] ?? inWords(op);

export const WRITE_STATES: Record<WriteState, { label: string; tone: Tone; open: boolean }> = {
  queued: { label: "Not sent yet", tone: "watch", open: true },
  in_flight: { label: "Sent, waiting", tone: "watch", open: true },
  unknown: { label: "No answer yet", tone: "watch", open: true },
  settled: { label: "Courier confirmed", tone: "good", open: false },
  rejected: { label: "Courier refused", tone: "alert", open: false },
  handed_over: { label: "Needs a person", tone: "alert", open: true },
  dropped: { label: "Not sent", tone: "neutral", open: false },
};
export const writeState = (state: string) =>
  WRITE_STATES[state as WriteState] ?? { label: inWords(state), tone: "neutral" as const, open: false };

export const UNDERSTOOD: Record<string, string> = {
  rule: "Our fixed rules",
  llm: "The language model, from masked text",
  local_address: "The address reader on our own server",
};

const STATUSES: Record<string, { label: string; tone: Tone }> = {
  NDR: { label: "Delivery failed", tone: "alert" },
  REATTEMPT_SCHEDULED: { label: "New attempt booked", tone: "good" },
  RTO_CONFIRMED: { label: "Going back to the seller", tone: "watch" },
};
export const shipmentStatus = (status: string) =>
  STATUSES[status] ?? { label: inWords(status), tone: "neutral" as const };

const PAYMENTS: Record<string, string> = {
  COD: "Cash on delivery",
  PREPAID: "Paid online",
  PREPAID_PENDING: "Online, waiting for payment",
};
export const paymentLabel = (mode: string) => PAYMENTS[mode.toUpperCase()] ?? inWords(mode);

const EVENTS: Record<string, { title: string; tone?: Tone }> = {
  delivery_failed: { title: "Delivery failed", tone: "alert" },
  contacted: { title: "Customer contacted" },
  message_received: { title: "Customer wrote" },
  message_sent: { title: "Message sent" },
  confirmed: { title: "Customer said yes", tone: "info" },
  reminder: { title: "Reminder sent" },
  handover: { title: "Handed to your team", tone: "alert" },
  taken_over: { title: "A person took over", tone: "info" },
  takeover: { title: "A person took over", tone: "info" },
  returned: { title: "Returned to the assistant" },
  opted_out: { title: "Customer said STOP", tone: "watch" },
  write_queued: { title: "Change ready for the courier" },
  write_sent: { title: "Change sent to the courier" },
  write_delayed: { title: "Courier could not be reached", tone: "watch" },
  write_unknown: { title: "No clear answer from the courier", tone: "watch" },
  write_settled: { title: "Courier confirmed", tone: "good" },
  write_refused: { title: "Courier refused", tone: "alert" },
  write_dropped: { title: "Change not sent" },
  write_handed_over: { title: "Unclear change given to your team", tone: "alert" },
};
export const eventLabel = ({ kind }: Pick<TimelineItem, "kind">): { title: string; tone?: Tone } =>
  EVENTS[kind] ?? { title: inWords(kind) };

const ERROR_CODES: Record<string, string> = {
  SUNDAY: "No deliveries on Sunday",
  BAD_DATE: "Date not possible",
  BAD_SLOT: "Slot not possible",
  BAD_PINCODE: "Pincode not valid",
  NOT_SERVICEABLE: "Pincode not served",
  BAD_ADDRESS: "Address too short",
  OPTED_OUT: "Customer opted out",
  NO_ANSWER: "The courier did not answer",
  MISMATCH: "The courier's record shows something else",
  UNAVAILABLE: "The courier could not be reached",
  NOT_FOUND: "The courier does not know this shipment",
  UNAUTHORIZED: "The courier did not accept our key",
  NO_API_KEY: "No courier key is set up",
  WRONG_SHIPMENT: "The courier answered about another shipment",
};
export const errorLabel = (code: string) => ERROR_CODES[code] ?? inWords(code);
