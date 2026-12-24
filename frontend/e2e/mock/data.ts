import { randomUUID } from "node:crypto";
import type {
  Author,
  Brand,
  Detail,
  EvalRun,
  Language,
  Metrics,
  Reason,
  Receipt,
  Summary,
} from "../../src/lib/contract";

/** Made-up conversations for the tests. No name, address or shipment here is real. */

const ago = (minutes: number) => new Date(Date.now() - minutes * 60_000).toISOString();
/** A delivery day that is always in the future. */
export const nextDay = (days: number) =>
  new Date(Date.now() + days * 86_400_000 + 5.5 * 3_600_000).toISOString().slice(0, 10);

export const SCRIPT = `<img src=x onerror="document.title='broken'"><script>document.title='broken'</script>`;

let seq = 100;
export const nextSeq = () => (seq += 1);

interface Start {
  name: string;
  city: string;
  reason: Reason;
  language: Language;
  minutes: number;
  talk: [Author, string][];
}

function conversation({ name, city, reason, language, minutes, talk }: Start, change: Partial<Detail> = {}): Detail {
  const messages = talk.map(([author, text], i) => ({ seq: nextSeq(), author, text, at: ago(minutes - i) }));
  const newest = messages.at(-1);
  return {
    ref: randomUUID(),
    awb: `TEST${1000 + (nextSeq() % 9000)}`,
    brand: "Neem & Co",
    customer_name: name,
    city,
    reason,
    language,
    lifecycle: "awaiting_customer",
    holder: "bot",
    handover_reason: null,
    simulated: false,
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
    timeline: [
      { seq: nextSeq(), actor: "courier", kind: "delivery_failed", at: ago(minutes + 9), data: {} },
      { seq: nextSeq(), actor: "bot", kind: "contacted", at: ago(minutes), data: {} },
    ],
    receipts: [],
    suggested_reply: null,
    ...change,
  };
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
    confirmed_at: ago(3),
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
        suggested_reply: "வணக்கம், நான் டெலிவரி குழுவைச் சேர்ந்தவன். உங்கள் வீட்டு எண்ணையும் தெருவின் பெயரையும் அனுப்ப முடியுமா?",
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
            confirmed_at: null,
          }),
        ],
        suggested_reply: "Namaste, main delivery team se hoon. Main courier se check karke aapko yahin bataunga.",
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
        receipts: [receipt({ attempts: 2, replayed: true })],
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
            understood_by: "rule",
          }),
        ],
      },
    ),
  ];
}

/** What a hostile customer, courier or brand could put into every text the server passes on. */
export function hostile(): Detail {
  return conversation(
    {
      name: SCRIPT,
      city: SCRIPT,
      reason: SCRIPT as Reason,
      language: SCRIPT as Language,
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
      handover_reason: SCRIPT,
      suggested_reply: SCRIPT,
      facts: {
        on_date: SCRIPT,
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
        cod_amount: SCRIPT,
        next_attempt_date: SCRIPT,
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
          op: SCRIPT as Receipt["op"],
          state: SCRIPT as Receipt["state"],
          understood_by: SCRIPT as Receipt["understood_by"],
          wanted: { [SCRIPT]: SCRIPT },
          confirmation: { [SCRIPT]: SCRIPT, proof: SCRIPT },
          error_code: SCRIPT,
          idempotency_key: SCRIPT,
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
  handover_reason: d.handover_reason,
  simulated: d.simulated,
  last_message: d.last_message,
  started_at: d.started_at,
  updated_at: d.updated_at,
});

export const metrics = (): Metrics => ({
  contacted: 48,
  resolved: 31,
  rescue_booked: 20,
  rescue_booked_rate: 20 / 48,
  fixed_without_slot: 3,
  median_minutes_to_first_message: 0.4,
  median_minutes_to_resolve: 135,
  cost_per_rescue_inr: 1.4,
  cost_parts: { llm: 3.2, messages: 14.4, hosting: 10.4 },
  by_reason: [
    { reason: "CUSTOMER_NOT_REACHABLE", contacted: 21, rescue_booked: 12 },
    { reason: "ADDRESS_ISSUE", contacted: 11, rescue_booked: 3 },
    { reason: "COD_NOT_READY", contacted: 9, rescue_booked: 5 },
    { reason: "CUSTOMER_REFUSED", contacted: 7, rescue_booked: 0 },
  ],
  includes_simulated: true,
});

export const noMetrics = (): Metrics => ({
  contacted: 0,
  resolved: 0,
  rescue_booked: 0,
  rescue_booked_rate: null,
  fixed_without_slot: 0,
  median_minutes_to_first_message: null,
  median_minutes_to_resolve: null,
  cost_per_rescue_inr: null,
  cost_parts: { llm: 0, messages: 0, hosting: 0 },
  by_reason: [],
  includes_simulated: false,
});

export const runs = (): EvalRun[] => [
  {
    set_name: "Set B: new hard conversations",
    approach: "rules and language model",
    code_version: "abc1234",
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
