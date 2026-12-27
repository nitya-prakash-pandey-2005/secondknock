/**
 * What the server sends and accepts. contract.test.ts compares every type here with
 * api-schema.json, which comes from the server's own models. Lists that can grow on the server
 * (timeline kinds, shipment statuses, handover reasons) are plain text on both sides, so that a
 * new value is shown in words instead of breaking a screen.
 */
export type Language = "en" | "hi" | "hinglish" | "ta";
export type Reason =
  | "CUSTOMER_NOT_REACHABLE"
  | "ADDRESS_ISSUE"
  | "FUTURE_DELIVERY_REQUESTED"
  | "COD_NOT_READY"
  | "CUSTOMER_REFUSED"
  | "OTHER";
export type Lifecycle =
  "awaiting_customer" | "awaiting_confirmation" | "writing" | "done" | "handed_over" | "opted_out" | "closed";
export type Holder = "bot" | "human";
export type Author = "customer" | "bot" | "human";
export type WriteOp = "address" | "payment-mode" | "reattempt" | "rto" | "opt-out";
export type WriteState = "queued" | "in_flight" | "unknown" | "settled" | "rejected" | "handed_over" | "dropped";
export type Role = "viewer" | "agent" | "admin";

export interface Me {
  login: string;
  role: Role;
  guest: boolean;
  csrf_token: string;
}

export interface Message {
  seq: number;
  author: Author;
  text: string;
  at: string;
  /** Chosen by the page that sent it. `null` on what the assistant wrote, and at the desk on the customer's. */
  client_message_id: string | null;
  /** Said in the voice call, by the customer or by our voice. */
  spoken: boolean;
}

export type CallOutcome =
  | "completed"
  | "stopped"
  | "handed_over"
  | "address_in_chat"
  | "typed"
  | "taken_over"
  | "replaced"
  | "declined"
  | "missed"
  | "hung_up"
  | "no_microphone"
  | "silent"
  | "not_heard"
  | "lost"
  | "speech_failed"
  | "too_long"
  | "no_budget";

/** The one voice call of a conversation. It rings in the customer's page. */
export interface Call {
  state: "ringing" | "active" | "ended";
  outcome: CallOutcome | null;
}

export interface Courier {
  status: string;
  next_attempt_date: string | null;
  next_attempt_slot: string | null;
  opted_out: boolean;
}

/** The customer's side. Whoever knows `id` can write as the customer. */
export interface Chat {
  id: string;
  awb: string;
  ended: boolean;
  messages: Message[];
  courier: Courier;
  call: Call | null;
  /** The customer owes an answer, was not called yet, and calls are switched on. */
  can_call: boolean;
  /** "connected": the customer reads our messages there too, and can answer there. */
  telegram: "off" | "offered" | "connected";
  whatsapp: "off" | "offered" | "connected";
}

/** An address that opens our bot. It works once. */
export interface TelegramDoor {
  url: string;
}

/** Two messages that the customer sends in WhatsApp, in this order. */
export interface WhatsAppDoor {
  /** For Twilio, whose test number we use: the words, and an address that has them ready. */
  join: string;
  join_url: string;
  /** For us. It works once. */
  url: string;
}

/** One approved sentence of a call. */
export interface Spoken {
  /** On the screen. */
  text: string;
  /** For the voice, and the language it speaks. Hinglish is spoken from the Hindi sentence. */
  aloud: string;
  voice: Language;
  /** The pieces that have an audio file each. Empty: there is none. */
  parts: string[];
  /** It holds something about this customer, so only a voice inside the device may read it. */
  is_private: boolean;
}

export interface CallStep {
  chat: Chat;
  language: Language;
  /** What the speech service understood. */
  heard: string | null;
  say: Spoken[];
  is_over: boolean;
  /** What the page says without asking the server. */
  prompts: { say_again: Spoken; still_there: Spoken; moment: Spoken; trouble: Spoken };
}

/** Where a conversation stands now. What the courier has confirmed counts more than the talk. */
export type Outcome = "booked" | "returned" | "needs_person" | "online_payment" | "stopped" | "closed" | "open";

export interface LastMessage {
  author: Author;
  text: string;
  at: string;
}

export interface Summary {
  ref: string;
  awb: string;
  brand: string | null;
  customer_name: string | null;
  city: string | null;
  reason: Reason;
  language: Language;
  lifecycle: Lifecycle;
  holder: Holder;
  /** The person who has the conversation. A viewer sees only the first letter of the login. */
  held_by: { login: string; me: boolean } | null;
  handover_reason: string | null;
  simulated: boolean;
  outcome: Outcome;
  /** What the courier has confirmed. Only for a booked one. */
  booking: { day: string; slot: string } | null;
  /** Since when a person has to look at it. */
  waiting_since: string | null;
  last_message: LastMessage | null;
  last_customer_message: LastMessage | null;
  started_at: string;
  updated_at: string;
}

export interface Facts {
  on_date: string | null;
  slot: string | null;
  line1: string | null;
  landmark: string | null;
  pincode: string | null;
  prepaid: boolean;
  cancel: boolean;
  attempt_disputed: boolean;
}

export interface TimelineItem {
  seq: number;
  actor: "customer" | "bot" | "human" | "courier" | "system";
  kind: string;
  at: string;
  data: Record<string, unknown>;
}

export interface Receipt {
  decision_id: string;
  op: WriteOp;
  wanted: Record<string, string | null>;
  state: WriteState;
  attempts: number;
  idempotency_key: string;
  replayed: boolean | null;
  error_code: string | null;
  confirmation: Record<string, unknown> | null;
  understood_by: "rule" | "llm" | "local_address" | "person";
  /** Somebody of the team decided it. `null`: the customer said yes, and the words follow. */
  staff: { login: string; basis: StaffBasis; at: string } | null;
  /** The message with the yes. Private words in it are hidden for everybody. */
  customer_words: string | null;
  /** They said it in the voice call, so these are the words that the speech service heard. */
  spoken: boolean;
  customer_confirmed_at: string | null;
  /** `null` until the courier's own record has proved the change. */
  courier_confirmed_at: string | null;
}

export interface Detail extends Summary {
  /** What a person saw when they pressed a button. The server refuses an old one with 409 `changed`. */
  version: number;
  facts: Facts;
  shipment: Courier & { payment_mode: string | null; cod_amount: string | null };
  messages: Message[];
  /** The conversation is so long that only its newest part is here. */
  has_older_messages: boolean;
  timeline: TimelineItem[];
  receipts: Receipt[];
  suggested_reply: string | null;
}

export interface ConversationPage {
  items: Summary[];
  next_cursor: string | null;
  counts: { needs_human: number; active: number; done: number };
}

/** What became of the failed deliveries of a period. Everyone is counted once, at one end. */
export interface Flow {
  contacted: number;
  answered: number;
  agreed: number;
  /** All outcomes, always in the same order. `agreed`, `answered` (and nothing more) and `silent` say how far they came. */
  ends: { outcome: Outcome; total: number; agreed: number; answered: number; silent: number }[];
  /** What the booked parcels are worth. `null` if no amount is known. */
  booked_inr: string | null;
  includes_simulated: boolean;
}

/** A decision that the courier has confirmed completely. */
export interface LatestDecision {
  ref: string;
  awb: string;
  customer_name: string | null;
  language: Language;
  simulated: boolean;
  /** The customer's words before the yes. `null` if they said everything at once. */
  asked: string | null;
  receipts: Receipt[];
}

export interface Overview {
  /** The days of `period`. */
  first: string;
  last: string;
  today: Flow;
  period: Flow;
  waiting: { count: number; longest_since: string | null };
  decisions: LatestDecision[];
}

/** `null` means that there is nothing to count yet. It is not zero. */
export interface Metrics {
  contacted: number;
  answered: number;
  /** Said yes to at least one change. What the team decided is not here. */
  agreed: number;
  resolved: number;
  rescue_booked: number;
  /** The part of these that a person of the team booked, for example after a phone call. */
  rescue_by_team: number;
  /** A share between 0 and 1. */
  rescue_booked_rate: number | null;
  fixed_without_slot: number;
  /** Voice calls that rang, and those that the customer answered. */
  calls: number;
  calls_answered: number;
  /** The customer says that nobody came. It is their word, and no proof. */
  disputed: number;
  median_minutes_to_first_message: number | null;
  /** The share of first messages that went out within 30 minutes, between 0 and 1. */
  within_30_minutes_rate: number | null;
  median_minutes_to_resolve: number | null;
  cost_per_rescue_inr: number | null;
  cost_parts: { llm: number | null; messages: number | null; voice: number | null; hosting: number | null };
  by_reason: { reason: Reason; contacted: number; rescue_booked: number; disputed: number }[];
  by_language: { language: Language; contacted: number; rescue_booked: number }[];
  /** By the day of our first message. Days without one are left out. */
  by_day: { day: string; contacted: number; rescue_booked: number }[];
  includes_simulated: boolean;
}

export interface Tally {
  name: string;
  total: number;
  passed: number;
}

export interface EvalRun {
  set_name: string;
  approach: string;
  code_version: string;
  total: number;
  passed: number;
  results: { by_language: Tally[]; by_outcome: Tally[] };
  finished_at: string | null;
}
export interface Quality {
  items: EvalRun[];
}

export interface Brand {
  id: string;
  name: string;
  tone: "warm" | "neutral";
  allowed_ops: WriteOp[];
  languages: Language[];
  max_reschedules: number;
  max_pincode_failures: number;
}
export interface BrandList {
  items: Brand[];
}

// ---------- what we send. The server refuses a field that it does not know. ----------

export interface Credentials {
  login: string;
  password: string;
}
export interface Seen {
  version: number;
}
export interface PersonMessage {
  text: string;
  client_message_id: string;
}

/** Why somebody of the team acts for the customer. */
export type StaffBasis = "asked_by_phone" | "asked_in_chat" | "our_mistake" | "brand_decided";
export type Slot = "morning" | "afternoon" | "evening";
/** What the form offers. All rules about days and slots are the server's. */
export interface Choices {
  /** A day without a slot cannot be booked. */
  days: { date: string; slots: Slot[] }[];
  /** What the courier has now. */
  address: { line1: string | null; landmark: string | null; pincode: string | null };
  /** For each basis, the reason that the courier stores with a return. */
  return_reasons: Record<string, string>;
}
export interface PersonAction {
  /** One press of the button. Sent twice, it is done once. */
  action_id: string;
  version: number;
  op: WriteOp;
  basis: StaffBasis;
  date?: string | null;
  slot?: Slot | null;
  line1?: string | null;
  landmark?: string | null;
  pincode?: string | null;
}
export interface PhoneNumber {
  phone: string | null;
}
/** What the driver noted, as one of our names. The courier's own text is never shown. */
export type Remark =
  | "not_ordered"
  | "refused_at_door"
  | "wrong_pincode"
  | "incomplete_address"
  | "place_not_found"
  | "no_cash"
  | "asked_for_later"
  | "no_answer";
export interface FailedAttempt {
  at: string | null;
  number: number | null;
  reason: Reason;
  remark: Remark | null;
  noticed_at: string;
}
export interface OtherConversation {
  ref: string;
  started_at: string;
  ended_at: string | null;
  lifecycle: Lifecycle;
  timeline: TimelineItem[];
}
/** What happened to the parcel outside of this conversation, and who of the team did what in it. */
export interface Story {
  attempts: FailedAttempt[];
  others: OtherConversation[];
  people: { seq: number; login: string }[];
}

/** `id` and `name` may go along, but only unchanged. */
export type BrandSettings = Omit<Brand, "id" | "name"> & { id?: string | null; name?: string | null };
export interface NewChat {
  reason: Reason;
  language: Language;
  /** The same on every try of one start, so that trying again makes no second shipment. */
  client_request_id: string;
}
export interface NewMessage {
  text: string;
  client_message_id: string;
}
export interface AnswerCall {
  /** Chosen by the page, so that a second window cannot speak in the same call. */
  device: string;
}
export interface EndCall {
  device: string;
  reason: HangUp;
}
/** Why the page ends a call. The other reasons only the server can know. */
export type HangUp = "declined" | "missed" | "hung_up" | "no_microphone" | "silent" | "not_heard" | "lost" | "typed";
