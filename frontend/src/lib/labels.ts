import type { Tone } from "../ui/Badge";
import type {
  Author,
  BrandSettings,
  CallOutcome,
  Language,
  Lifecycle,
  Outcome,
  Reason,
  Role,
  Summary,
  TimelineItem,
  WriteOp,
  WriteState,
} from "./contract";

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

/** The same news in both tones. A test compares them with the sentences that the server sends. */
export const TONE_SAMPLES: Record<BrandSettings["tone"], string> = {
  neutral: "Your delivery is booked for Friday, 25 December, evening.",
  warm: "All done! 🎉 Your delivery is booked for Friday, 25 December, evening.",
};

export const LIFECYCLES: Record<Lifecycle, { label: string; tone: Tone }> = {
  awaiting_customer: { label: "Waiting for the customer", tone: "neutral" },
  awaiting_confirmation: { label: "Waiting for a yes", tone: "info" },
  writing: { label: "Sending to the courier", tone: "info" },
  done: { label: "Settled", tone: "good" },
  handed_over: { label: "Handed to your team", tone: "watch" },
  opted_out: { label: "Customer said STOP", tone: "neutral" },
  closed: { label: "Closed", tone: "neutral" },
};
export const lifecycleLabel = (lifecycle: string) =>
  LIFECYCLES[lifecycle as Lifecycle] ?? { label: inWords(lifecycle), tone: "neutral" as const };

/** Where a conversation stands. `label` is short enough for a picture, `text` says it alone. */
export const OUTCOMES: Record<Outcome, { label: string; text: string; tone: Tone }> = {
  booked: { label: "Booked", text: "Booked", tone: "good" },
  returned: { label: "Going back", text: "Goes back to the seller", tone: "neutral" },
  online_payment: { label: "Pays online", text: "Pays online, no day agreed yet", tone: "info" },
  needs_person: { label: "Needs a person", text: "Needs a person", tone: "watch" },
  stopped: { label: "Said STOP", text: "Customer said STOP", tone: "neutral" },
  open: { label: "Still open", text: "Still open", tone: "info" },
  closed: { label: "Closed", text: "Closed without a booking", tone: "neutral" },
};

/** The same rule as the server's `counts.needs_human`: a reason stays while the assistant talks again. */
export const needsPerson = ({
  lifecycle,
  holder,
  handover_reason,
}: Pick<Summary, "lifecycle" | "holder" | "handover_reason">) =>
  lifecycle === "handed_over" || holder === "human" || Boolean(handover_reason);

export const AUTHORS: Record<Author, string> = {
  customer: "Customer",
  bot: "Assistant",
  human: "Your team",
};

/** Who has a conversation that a person took over. */
export const holderName = ({ held_by }: Pick<Summary, "held_by">) =>
  held_by?.me ? "You" : held_by?.login || "A colleague";

export const ROLES: Record<Role, string> = { viewer: "Viewer", agent: "Agent", admin: "Admin" };

/**
 * Why a person has to look, and what to do about it. `urgent`: the customer may be told wrong things.
 * `now`: the courier may be doing something that nobody wants. Only these are red.
 */
export const HANDOVERS: Record<string, { title: string; advice: string; urgent?: boolean; now?: boolean }> = {
  asked_for_human: {
    title: "The customer asked for a person",
    advice: "They expect an answer from your team, not from the assistant.",
    urgent: true,
  },
  says_they_have_it: {
    title: "The customer says they have the parcel",
    advice: "The courier recorded a failed delivery. Check its record before anyone comes again.",
    urgent: true,
  },
  says_they_paid: {
    title: "The customer says they have paid",
    advice: "Check the payment with the seller before the driver asks for money.",
    urgent: true,
  },
  wrong_number: {
    title: "This number belongs to someone else",
    advice: "Write nothing about the parcel here. Ask the seller for the customer's number.",
    urgent: true,
  },
  needs_help: {
    title: "They need something the assistant cannot do",
    advice: "For example a new phone number, a damaged item, a complaint or a neighbor who takes it.",
  },
  not_understood: {
    title: "The assistant did not understand the customer",
    advice: "Read their last messages and answer them yourself.",
  },
  no_reply: {
    title: "The customer did not reply",
    advice: "They were reminded once. Look whether the parcel still needs a decision.",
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
    now: true,
  },
  withdrawn_too_late: {
    title: "The customer took it back too late",
    advice: "They no longer want the change, but the courier may already have made it. Check its record first.",
    urgent: true,
    now: true,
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
  person: "Decided by a person",
};

const STATUSES: Record<string, { label: string; tone: Tone }> = {
  // Every parcel here has failed once. It is where the work begins, not an alarm.
  NDR: { label: "Delivery failed", tone: "neutral" },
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

/** Every kind that the server writes. contract.test.ts fails when one is missing here. */
export const EVENTS: Record<string, { title: string; tone?: Tone }> = {
  conversation_started: { title: "Conversation started" },
  conversation_replaced: { title: "A newer conversation replaced this one" },
  message_received: { title: "Customer wrote" },
  message_read: { title: "Message read" },
  message_sent: { title: "Assistant wrote" },
  person_promised: { title: "Customer was told that a person will answer" },
  handed_over: { title: "Handed to your team", tone: "watch" },
  handover_resolved: { title: "Solved, no person needed any more", tone: "good" },
  taken_over: { title: "A person took over", tone: "info" },
  given_back: { title: "Returned to the assistant" },
  person_acted: { title: "Your team decided for the customer", tone: "info" },
  number_viewed: { title: "Phone number looked up" },
  opted_out: { title: "Customer said STOP", tone: "watch" },
  write_queued: { title: "Change ready for the courier" },
  write_sent: { title: "Change sent to the courier" },
  write_delayed: { title: "Courier could not be reached", tone: "watch" },
  write_unknown: { title: "No clear answer from the courier", tone: "watch" },
  write_settled: { title: "Courier confirmed", tone: "good" },
  write_refused: { title: "Courier refused", tone: "alert" },
  write_dropped: { title: "Change not made" },
  write_withdrawn: { title: "Customer took the change back", tone: "watch" },
  write_handed_over: { title: "Change given to your team", tone: "alert" },
  call_ringing: { title: "Automated call to the customer" },
  call_answered: { title: "Customer answered the call", tone: "info" },
  call_ended: { title: "Call ended" },
  telegram_connected: { title: "Customer went on in Telegram", tone: "info" },
  whatsapp_connected: { title: "Customer went on in WhatsApp", tone: "info" },
  texts_deleted: { title: "Messages, name and address deleted" },
};

/** Why the one automated call was over. */
export const CALL_OUTCOMES: Record<CallOutcome, string> = {
  completed: "Everything was said",
  stopped: "The customer said STOP",
  handed_over: "A person has to answer",
  address_in_chat: "Goes on in the chat, because addresses are not taken by voice",
  typed: "The customer writes instead",
  taken_over: "A person took over",
  replaced: "A newer conversation replaced this one",
  declined: "The customer declined it",
  missed: "Nobody answered",
  hung_up: "The customer hung up",
  no_microphone: "The microphone could not be used",
  silent: "The customer said nothing",
  not_heard: "The customer could not be heard well enough",
  lost: "The connection was lost",
  speech_failed: "The speech service did not work",
  too_long: "It took too long",
  no_budget: "The money for speech was used up for the day",
};
export const callOutcome = (outcome: string) => CALL_OUTCOMES[outcome as CallOutcome] ?? inWords(outcome);
/** A kind that is newer than this page is shown by its own name, without a colour. */
export const eventLabel = ({ kind, actor }: Pick<TimelineItem, "kind" | "actor">): { title: string; tone?: Tone } =>
  kind === "message_sent" && actor === "human"
    ? { title: "Your team wrote" }
    : (EVENTS[kind] ?? { title: inWords(kind) });

export const ERROR_CODES: Record<string, string> = {
  SUNDAY: "No deliveries on Sunday",
  BAD_DATE: "Date not possible",
  BAD_SLOT: "Slot not possible",
  BAD_MODE: "Payment change not possible",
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
  WITHDRAWN: "The customer took it back",
  EARLIER_FAILED: "Not sent, because the new address or online payment before it was not accepted",
  OTHER: "The courier gave a reason that we do not know",
  WRONG_SHIPMENT: "The courier answered about another shipment",
};
export const errorLabel = (code: string) => ERROR_CODES[code] ?? inWords(code);

/** What the server writes in the place of a customer's words: they may hold an address, or they are deleted. */
const NO_WORDS = new Map([
  ["•••", "hidden here"],
  ["[deleted]", "deleted"],
]);
/** Why there are no words to show. `undefined`: these are the customer's own. */
export const noWords = (text: string) => NO_WORDS.get(text);
