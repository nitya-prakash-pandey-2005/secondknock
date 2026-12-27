import { randomUUID } from "node:crypto";
import type {
  Author,
  Brand,
  Detail,
  EvalRun,
  Flow,
  Language,
  Metrics,
  Outcome,
  Overview,
  Reason,
  Receipt,
  Summary,
  TimelineItem,
} from "../../src/lib/contract";

/** Made-up conversations for the tests. No name, address or shipment here is real. */

const ago = (minutes: number) => new Date(Date.now() - minutes * 60_000).toISOString();
/** A delivery day that is always in the future. */
export const nextDay = (days: number) =>
  new Date(Date.now() + days * 86_400_000 + 5.5 * 3_600_000).toISOString().slice(0, 10);

export const SCRIPT = `<img src=x onerror="document.title='broken'"><script>document.title='broken'</script>`;

let seq = 100;
export const nextSeq = () => (seq += 1);

export interface Start {
  name: string;
  city: string;
  reason: Reason;
  language: Language;
  minutes: number;
  talk: [Author, string][];
}

/** What the engine notes down while it talks. */
function timelineOf(talk: Start["talk"], minutes: number): TimelineItem[] {
  const entry = (actor: TimelineItem["actor"], kind: string, at: string, data = {}) => ({
    seq: nextSeq(),
    actor,
    kind,
    at,
    data,
  });
  return [
    entry("system", "conversation_started", ago(minutes)),
    ...talk.flatMap(([author], i) => {
      const at = ago(minutes - i);
      if (author !== "customer") return [entry(author, "message_sent", at)];
      const read = { understood_by: "rule", intents: ["reschedule"] };
      return [entry("customer", "message_received", at), entry("bot", "message_read", at, read)];
    }),
  ];
}

/** The same rule as the server's metrics/groups.py. */
function outcomeOf(d: Detail): Outcome {
  const done = (op: Receipt["op"]) => d.receipts.some((r) => r.op === op && r.state === "settled");
  if (done("rto")) return "returned";
  if (done("reattempt")) return "booked";
  if (d.lifecycle === "handed_over" || d.holder === "human" || d.handover_reason) return "needs_person";
  if (done("payment-mode")) return "online_payment";
  if (d.lifecycle === "opted_out") return "stopped";
  return d.lifecycle === "done" || d.lifecycle === "closed" ? "closed" : "open";
}

/** Fills in what the server works out from the rest. */
export function settle(d: Detail): Detail {
  const outcome = outcomeOf(d);
  const { on_date: day, slot } = d.facts;
  const said = d.messages.findLast((m) => m.author === "customer");
  const last = d.timeline.findLast((e) => ["handed_over", "given_back"].includes(e.kind));
  return {
    ...d,
    outcome,
    booking: outcome === "booked" && day && slot ? { day, slot } : null,
    waiting_since:
      last?.kind === "handed_over" && (d.handover_reason || d.lifecycle === "handed_over") ? last.at : null,
    last_customer_message: said ? { author: said.author, text: said.text, at: said.at } : null,
  };
}

export function conversation(
  { name, city, reason, language, minutes, talk }: Start,
  change: Partial<Detail> = {},
  courierSeconds = 0,
): Detail {
  const messages = talk.map(([author, text], i) => ({
    seq: nextSeq(),
    author,
    text,
    at: ago(minutes - i),
    client_message_id: author === "human" ? randomUUID() : null,
    spoken: false,
  }));
  const newest = messages.at(-1);
  const timeline = timelineOf(talk, minutes);
  if (change.lifecycle === "handed_over" || change.handover_reason)
    timeline.push({
      seq: nextSeq(),
      actor: "bot",
      kind: "handed_over",
      at: ago(minutes - talk.length),
      data: { reason: change.handover_reason },
    });
  return settle({
    ref: randomUUID(),
    awb: `TEST${1000 + (nextSeq() % 9000)}`,
    brand: "Neem & Co",
    customer_name: name,
    city,
    reason,
    language,
    lifecycle: "awaiting_customer",
    holder: "bot",
    held_by: null,
    handover_reason: null,
    simulated: false,
    outcome: "open",
    booking: null,
    waiting_since: null,
    last_customer_message: null,
    last_message: newest ? { author: newest.author, text: newest.text, at: newest.at } : null,
    started_at: ago(minutes),
    updated_at: newest?.at ?? ago(minutes),
    version: 3,
    facts: {
      on_date: null,
      slot: null,
      line1: null,
      landmark: null,
      pincode: null,
      prepaid: false,
      cancel: false,
      attempt_disputed: false,
    },
    shipment: {
      status: "NDR",
      payment_mode: "COD",
      cod_amount: "1299.00",
      next_attempt_date: null,
      next_attempt_slot: null,
      opted_out: false,
    },
    messages,
    has_older_messages: false,
    timeline,
    suggested_reply: null,
    ...change,
    receipts: (change.receipts ?? []).map((one) => {
      // The times of a receipt follow from the message in which the customer said yes.
      const yes = messages.find((m) => m.author === "customer" && m.text === one.customer_words)?.at;
      if (!yes) return one;
      const proven = new Date(Date.parse(yes) + courierSeconds * 1_000).toISOString();
      return { ...one, customer_confirmed_at: yes, courier_confirmed_at: one.courier_confirmed_at && proven };
    }),
  });
}

export function receipt(change: Partial<Receipt> = {}): Receipt {
  const day = nextDay(1);
  return {
    decision_id: randomUUID(),
    op: "reattempt",
    wanted: { date: day, slot: "evening" },
    state: "settled",
    attempts: 1,
    idempotency_key: randomUUID(),
    replayed: false,
    error_code: null,
    confirmation: { proof: "answer", status: "REATTEMPT_SCHEDULED", date: day, slot: "evening" },
    understood_by: "rule",
    staff: null,
    customer_words: "haan",
    spoken: false,
    customer_confirmed_at: ago(4),
    courier_confirmed_at: ago(3),
    ...change,
  };
}

export function conversations(): Detail[] {
  const day = nextDay(1);
  return [
    conversation(
      {
        name: "Meera Iyer",
        city: "Chennai",
        reason: "ADDRESS_ISSUE",
        language: "ta",
        minutes: 14,
        talk: [
          [
            "bot",
            "வணக்கம்! இது தானியங்கி டெலிவரி உதவியாளர். முகவரியில் சிக்கல் இருப்பதால் உங்கள் பார்சலை வழங்க முடியவில்லை. வீட்டு எண், தெரு, அருகிலுள்ள அடையாளம் மற்றும் 6 இலக்க பின்கோடை அனுப்புங்கள்.",
          ],
          ["customer", "எனக்கு ஒரு நபரிடம் பேச வேண்டும், முகவரியை விளக்குவது கடினம்"],
          ["bot", "எங்கள் டெலிவரி குழு இதை எடுத்துக்கொள்ளும். ஒருவர் இங்கே பதிலளிப்பார்."],
        ],
      },
      {
        lifecycle: "handed_over",
        handover_reason: "asked_for_human",
        suggested_reply: "டெலிவரியில் என்ன சிக்கல் என்று சொல்லுங்கள்.",
      },
    ),
    conversation(
      {
        name: "Arjun Verma",
        city: "Lucknow",
        reason: "CUSTOMER_NOT_REACHABLE",
        language: "hinglish",
        minutes: 31,
        talk: [
          [
            "bot",
            "Namaste! Yeh automated delivery assistant hai. Aapka parcel deliver nahi ho paya. Kaunsa din aur time theek rahega: subah, dopahar ya shaam?",
          ],
          ["customer", "kal shaam ko bhej do"],
          ["bot", "Delivery kal, shaam. Kya yeh sahi hai? Haan likhein."],
          ["customer", "haan"],
        ],
      },
      {
        lifecycle: "handed_over",
        handover_reason: "courier_unclear",
        facts: {
          on_date: day,
          slot: "evening",
          line1: null,
          landmark: null,
          pincode: null,
          prepaid: false,
          cancel: false,
          attempt_disputed: true,
        },
        receipts: [
          receipt({
            state: "handed_over",
            attempts: 5,
            error_code: "NO_ANSWER",
            confirmation: null,
            courier_confirmed_at: null,
          }),
        ],
      },
    ),
    conversation(
      {
        name: "Sunita Devi",
        city: "Patna",
        reason: "COD_NOT_READY",
        language: "hi",
        minutes: 42,
        talk: [
          [
            "bot",
            "नमस्ते! यह ऑटोमेटेड डिलीवरी असिस्टेंट है। नकद भुगतान तैयार नहीं था, इसलिए पार्सल नहीं दिया जा सका। क्या आप ऑनलाइन भुगतान करना चाहेंगे, या किसी और दिन आएँ?",
          ],
          ["customer", "कल शाम को नकद तैयार रहेगा"],
          ["bot", "डिलीवरी: कल, शाम। क्या यह सही है? कृपया हाँ लिखें।"],
          ["customer", "हाँ"],
          ["bot", "आपकी डिलीवरी कल शाम के लिए बुक हो गई है।"],
        ],
      },
      {
        lifecycle: "done",
        facts: {
          on_date: day,
          slot: "evening",
          line1: null,
          landmark: null,
          pincode: null,
          prepaid: false,
          cancel: false,
          attempt_disputed: false,
        },
        shipment: {
          status: "REATTEMPT_SCHEDULED",
          payment_mode: "COD",
          cod_amount: "649.50",
          next_attempt_date: day,
          next_attempt_slot: "evening",
          opted_out: false,
        },
        receipts: [receipt({ attempts: 2, replayed: true, customer_words: "हाँ" })],
      },
    ),
    conversation(
      {
        name: "Rahul Nair",
        city: "Kochi",
        reason: "FUTURE_DELIVERY_REQUESTED",
        language: "en",
        minutes: 55,
        talk: [
          [
            "bot",
            "Hello! This is an automated delivery assistant. You asked for your parcel on another day. Which day and time would you prefer?",
          ],
          ["customer", "Tomorrow morning"],
          ["bot", "Delivery: tomorrow, morning. Is this correct? Please reply Yes."],
        ],
      },
      { lifecycle: "awaiting_confirmation", simulated: true },
    ),
    conversation(
      {
        name: "Fatima Sheikh",
        city: "Mumbai",
        reason: "CUSTOMER_REFUSED",
        language: "en",
        minutes: 180,
        talk: [
          ["bot", "Hello! This is an automated delivery assistant. Would you still like to receive your parcel?"],
          ["customer", "STOP"],
          ["bot", "We have stopped these messages. You will not receive any more from us."],
        ],
      },
      {
        lifecycle: "opted_out",
        simulated: true,
        shipment: {
          status: "NDR",
          payment_mode: "PREPAID",
          cod_amount: null,
          next_attempt_date: null,
          next_attempt_slot: null,
          opted_out: true,
        },
        receipts: [
          receipt({
            op: "opt-out",
            wanted: {},
            confirmation: { proof: "read", opted_out: true },
            customer_words: "STOP",
          }),
        ],
      },
    ),
  ];
}

/** What a hostile customer, courier or brand could put into every free text the server passes on. */
export function hostile(): Detail {
  return conversation(
    {
      name: SCRIPT,
      city: SCRIPT,
      reason: "OTHER",
      language: "en",
      minutes: 2,
      talk: [
        ["customer", SCRIPT],
        ["bot", SCRIPT],
        ["human", SCRIPT],
      ],
    },
    {
      awb: "TESTBAD",
      brand: SCRIPT,
      lifecycle: "handed_over",
      holder: "human",
      held_by: { login: "asha", me: true },
      handover_reason: SCRIPT,
      suggested_reply: SCRIPT,
      facts: {
        on_date: null,
        slot: SCRIPT,
        line1: SCRIPT,
        landmark: SCRIPT,
        pincode: SCRIPT,
        prepaid: true,
        cancel: true,
        attempt_disputed: true,
      },
      shipment: {
        status: SCRIPT,
        payment_mode: SCRIPT,
        cod_amount: "1.00",
        next_attempt_date: nextDay(1),
        next_attempt_slot: SCRIPT,
        opted_out: false,
      },
      timeline: [
        {
          seq: nextSeq(),
          actor: "courier",
          kind: SCRIPT,
          at: ago(1),
          data: { op: SCRIPT, code: SCRIPT, reason: SCRIPT },
        },
      ],
      receipts: [
        receipt({
          op: "address",
          wanted: { line1: SCRIPT, landmark: SCRIPT, pincode: SCRIPT },
          confirmation: { matched: [SCRIPT], proof: SCRIPT },
          customer_words: SCRIPT,
          error_code: SCRIPT,
        }),
      ],
    },
  );
}

export const summaryOf = (d: Detail): Summary => ({
  ref: d.ref,
  awb: d.awb,
  brand: d.brand,
  customer_name: d.customer_name,
  city: d.city,
  reason: d.reason,
  language: d.language,
  lifecycle: d.lifecycle,
  holder: d.holder,
  held_by: d.held_by,
  handover_reason: d.handover_reason,
  simulated: d.simulated,
  outcome: d.outcome,
  booking: d.booking,
  waiting_since: d.waiting_since,
  last_message: d.last_message,
  last_customer_message: d.last_customer_message,
  started_at: d.started_at,
  updated_at: d.updated_at,
});

const OUTCOMES: Outcome[] = ["booked", "returned", "needs_person", "online_payment", "stopped", "closed", "open"];

/** `ends`: for each outcome how many agreed, only answered, and never answered. */
export function flow(
  ends: Partial<Record<Outcome, [agreed: number, answered: number, silent: number]>>,
  booked_inr: string | null = null,
  includes_simulated = false,
): Flow {
  const all = OUTCOMES.map((outcome) => {
    const [agreed, answered, silent] = ends[outcome] ?? [0, 0, 0];
    return { outcome, total: agreed + answered + silent, agreed, answered, silent };
  });
  const sum = (part: "total" | "agreed" | "answered") => all.reduce((n, end) => n + end[part], 0);
  const agreed = sum("agreed");
  return {
    contacted: sum("total"),
    answered: agreed + sum("answered"),
    agreed,
    ends: all,
    booked_inr,
    includes_simulated,
  };
}

export function decisionsOf(list: Detail[]): Overview["decisions"] {
  return list
    .filter((d) => d.receipts.length > 0)
    .filter((d) => d.receipts.every((r) => r.state === "settled" && r.error_code !== "WITHDRAWN"))
    .map((d) => {
      const yes = d.receipts[0]?.customer_words;
      const said = d.messages.filter((m) => m.author === "customer").map((m) => m.text);
      const asked = said[said.lastIndexOf(yes ?? "") - 1] ?? null;
      const { ref, awb, customer_name, language, simulated, receipts } = d;
      return { ref, awb, customer_name, language, simulated, asked, receipts };
    })
    .slice(0, 6);
}

/** What the server would count for these conversations. All of them began today. */
export function overviewOf(list: Detail[]): Overview {
  const ends: Parameters<typeof flow>[0] = {};
  let worth = 0;
  for (const d of list) {
    const end = (ends[d.outcome] ??= [0, 0, 0]);
    const agreed = d.receipts.some((r) => r.op !== "opt-out");
    end[agreed ? 0 : d.last_customer_message ? 1 : 2] += 1;
    if (d.outcome === "booked") worth += Number(d.shipment.cod_amount ?? 0);
  }
  const all = flow(
    ends,
    worth ? worth.toFixed(2) : null,
    list.some((d) => d.simulated),
  );
  const waiting = list.filter((d) => d.lifecycle === "handed_over" || d.holder === "human" || d.handover_reason);
  return {
    first: nextDay(-6),
    last: nextDay(0),
    today: all,
    period: all,
    waiting: {
      count: waiting.length,
      longest_since: waiting.flatMap((d) => d.waiting_since ?? []).sort()[0] ?? null,
    },
    decisions: decisionsOf(list),
  };
}

export const metrics = (): Metrics => ({
  contacted: 48,
  answered: 39,
  agreed: 27,
  resolved: 31,
  rescue_booked: 20,
  rescue_by_team: 4,
  rescue_booked_rate: 20 / 48,
  fixed_without_slot: 3,
  calls: 9,
  calls_answered: 5,
  disputed: 6,
  median_minutes_to_first_message: 0.4,
  within_30_minutes_rate: 0.96,
  median_minutes_to_resolve: 135,
  cost_per_rescue_inr: 1.4,
  cost_parts: { llm: 3.0, messages: 14.4, voice: 0.2, hosting: 10.4 },
  by_reason: [
    { reason: "CUSTOMER_NOT_REACHABLE", contacted: 21, rescue_booked: 12, disputed: 5 },
    { reason: "ADDRESS_ISSUE", contacted: 11, rescue_booked: 3, disputed: 1 },
    { reason: "COD_NOT_READY", contacted: 9, rescue_booked: 5, disputed: 0 },
    { reason: "CUSTOMER_REFUSED", contacted: 7, rescue_booked: 0, disputed: 0 },
  ],
  by_language: [
    { language: "hinglish", contacted: 19, rescue_booked: 9 },
    { language: "hi", contacted: 12, rescue_booked: 5 },
    { language: "en", contacted: 10, rescue_booked: 4 },
    { language: "ta", contacted: 7, rescue_booked: 2 },
  ],
  by_day: [
    { day: nextDay(-6), contacted: 5, rescue_booked: 2 },
    { day: nextDay(-5), contacted: 9, rescue_booked: 4 },
    { day: nextDay(-4), contacted: 11, rescue_booked: 6 },
    { day: nextDay(-2), contacted: 8, rescue_booked: 3 },
    { day: nextDay(-1), contacted: 12, rescue_booked: 5 },
    { day: nextDay(0), contacted: 3, rescue_booked: 0 },
  ],
  includes_simulated: true,
});

export const noMetrics = (): Metrics => ({
  contacted: 0,
  answered: 0,
  agreed: 0,
  resolved: 0,
  rescue_booked: 0,
  rescue_by_team: 0,
  rescue_booked_rate: null,
  fixed_without_slot: 0,
  calls: 0,
  calls_answered: 0,
  disputed: 0,
  median_minutes_to_first_message: null,
  within_30_minutes_rate: null,
  median_minutes_to_resolve: null,
  cost_per_rescue_inr: null,
  cost_parts: { llm: null, messages: null, voice: null, hosting: null },
  by_reason: [],
  by_language: [],
  by_day: [],
  includes_simulated: false,
});

export const runs = (): EvalRun[] => [
  {
    // As `python -m evals.save` writes them.
    set_name: "Set B",
    approach: "rules + LLM",
    code_version: "abc1234def5678abc1234def5678abc1234def56",
    total: 300,
    passed: 282,
    results: {
      by_language: [
        { name: "en", total: 80, passed: 78 },
        { name: "hi", total: 75, passed: 70 },
        { name: "hinglish", total: 80, passed: 75 },
        { name: "ta", total: 65, passed: 59 },
      ],
      by_outcome: [
        { name: "reattempt", total: 140, passed: 134 },
        { name: "opt_out", total: 40, passed: 40 },
        { name: "handover", total: 120, passed: 108 },
      ],
    },
    finished_at: "2026-12-24T06:30:00Z",
  },
];

export const brands = (): Brand[] => [
  {
    id: "6f1f2a52-0000-4000-8000-000000000001",
    name: "Neem & Co",
    tone: "warm",
    allowed_ops: ["address", "payment-mode", "reattempt", "rto", "opt-out"],
    languages: ["en", "hi", "hinglish", "ta"],
    max_reschedules: 2,
    max_pincode_failures: 3,
  },
];
