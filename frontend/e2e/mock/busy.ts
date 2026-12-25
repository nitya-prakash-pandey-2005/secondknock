import type {
  Author,
  Detail,
  EvalRun,
  Facts,
  Language,
  Lifecycle,
  Overview,
  Reason,
  Receipt,
} from "../../src/lib/contract";
import { conversation, decisionsOf, flow, nextDay, receipt } from "./data";

/**
 * A desk on a busy day, for pictures and for tests with many rows. All of it is written for this
 * file: the people do not exist, and no sentence comes from a real customer.
 */
const HELLO: Record<Language, string> = {
  en: "Hello! This is an automated delivery assistant. Your parcel did not reach you. Which day and time would suit you?",
  hinglish:
    "Namaste! Yeh automated delivery assistant hai. Aapka parcel aap tak nahi pahuncha. Kaunsa din aur time theek rahega?",
  hi: "नमस्ते! यह ऑटोमेटेड डिलीवरी असिस्टेंट है। आपका पार्सल आप तक नहीं पहुँचा। कौन सा दिन और समय ठीक रहेगा?",
  ta: "வணக்கம்! இது தானியங்கி டெலிவரி உதவியாளர். உங்கள் பார்சல் உங்களிடம் வரவில்லை. எந்த நாள், எந்த நேரம் வசதியாக இருக்கும்?",
};
/** Above it stands whose parcel it is, and the cash to pay, as in the server's first message. */
const TITLE: Record<Language, string> = {
  en: "Your parcel from Neem & Co, cash on delivery: Rs 1299",
  hinglish: "Neem & Co se aapka parcel, cash on delivery: Rs 1299",
  hi: "Neem & Co से आपका पार्सल, डिलीवरी पर नकद: ₹1299",
  ta: "உங்கள் பார்சல்: Neem & Co, டெலிவரியின்போது ரொக்கம்: ₹1299",
};
const SURE: Record<Language, string> = {
  en: "Is this correct? Please reply Yes.",
  hinglish: "Kya yeh sahi hai? Haan likhein.",
  hi: "क्या यह सही है? कृपया हाँ लिखें।",
  ta: "இது சரியா? ஆம் என்று எழுதுங்கள்.",
};
/** The question and the news name the day, in the words of the server's templates. */
const DAY_WORDS: Record<Language, { locale: string; slots: string[]; ask: string; done: string }> = {
  en: {
    locale: "en-GB",
    slots: ["morning", "afternoon", "evening"],
    ask: "Delivery: {day}.",
    done: "Your delivery is booked for {day}.",
  },
  hinglish: {
    locale: "en-GB",
    slots: ["subah", "dopahar", "shaam"],
    ask: "Delivery: {day}.",
    done: "Aapki delivery book ho gayi hai: {day}.",
  },
  hi: {
    locale: "hi",
    slots: ["सुबह", "दोपहर", "शाम"],
    ask: "डिलीवरी: {day}।",
    done: "आपकी डिलीवरी बुक हो गई है: {day}",
  },
  ta: {
    locale: "ta",
    slots: ["காலை", "மதியம்", "மாலை"],
    ask: "டெலிவரி: {day}.",
    done: "உங்கள் டெலிவரி பதிவாகிவிட்டது: {day}.",
  },
};
function dayIn(language: Language, days: number, time: string) {
  const { locale, slots, ask, done } = DAY_WORDS[language];
  const written = (part: Intl.DateTimeFormatOptions) =>
    new Intl.DateTimeFormat(locale, { ...part, timeZone: "UTC" }).format(new Date(nextDay(days)));
  const words = [written({ weekday: "long" }), written({ day: "numeric", month: "long" })];
  const day = `${words.join(", ")}, ${slots[["morning", "afternoon", "evening"].indexOf(time)]}`;
  return { ask: ask.replace("{day}", day), done: done.replace("{day}", day) };
}
const TEAM: Record<Language, string> = {
  en: "Our delivery team will take this over. Somebody will answer here.",
  hinglish: "Hamari delivery team ise dekhegi. Koi yahin jawab dega.",
  hi: "हमारी डिलीवरी टीम इसे देखेगी। कोई यहीं जवाब देगा।",
  ta: "எங்கள் டெலிவரி குழு இதைப் பார்க்கும். ஒருவர் இங்கே பதிலளிப்பார்.",
};

type Who = [name: string, city: string, language: Language, reason: Reason, minutes: number];
const start = ([name, city, language, reason, minutes]: Who, talk: [Author, string][]) => ({
  name: `${name} (demo)`,
  city,
  language,
  reason,
  minutes,
  talk: [["bot", `${TITLE[language]}\n${HELLO[language]}`] as [Author, string], ...talk],
});
const NOTHING: Facts = {
  on_date: null,
  slot: null,
  line1: null,
  landmark: null,
  pincode: null,
  prepaid: false,
  cancel: false,
  attempt_disputed: false,
};

/** A person has to look, for one of the server's reasons. */
const waits = (
  who: Who,
  why: string,
  said: string | null,
  change: Partial<Detail> = {},
  before: [Author, string][] = [],
): Detail =>
  conversation(start(who, said ? [...before, ["customer", said], ["bot", TEAM[who[2]]]] : []), {
    lifecycle: "handed_over",
    handover_reason: why,
    ...change,
  });

/** The customer said yes and the courier has confirmed it. */
const agreed = (
  who: Who,
  asked: string,
  yes: string,
  { ask, done }: { ask: string; done: string },
  facts: Partial<Facts>,
  receipts: Receipt[],
): Detail =>
  conversation(
    start(who, [
      ["customer", asked],
      ["bot", `${ask} ${SURE[who[2]]}`],
      ["customer", yes],
      ["bot", done],
    ]),
    {
      lifecycle: "done",
      simulated: who[4] % 2 === 0,
      facts: { ...NOTHING, ...facts },
      receipts: receipts.map((r) => ({ ...r, customer_words: yes })),
    },
    3,
  );
const slot = (days: number, time: string, change: Partial<Receipt> = {}) => {
  const wanted = { date: nextDay(days), slot: time };
  return receipt({ wanted, confirmation: { proof: "answer", status: "REATTEMPT_SCHEDULED", ...wanted }, ...change });
};
const booked = (who: Who, asked: string, yes: string, days: number, time: string, facts: Partial<Facts> = {}) =>
  agreed(who, asked, yes, dayIn(who[2], days, time), { on_date: nextDay(days), slot: time, ...facts }, [
    slot(days, time),
  ]);

/** What the courier's record shows after the confirmed changes. */
function withRecord(detail: Detail): Detail {
  for (const { op, state, wanted } of detail.receipts) {
    if (state !== "settled") continue;
    if (op === "reattempt")
      Object.assign(detail.shipment, {
        status: "REATTEMPT_SCHEDULED",
        next_attempt_date: wanted.date,
        next_attempt_slot: wanted.slot,
      });
    if (op === "rto") detail.shipment.status = "RTO_CONFIRMED";
  }
  return detail;
}

const talks = (who: Who, lifecycle: Lifecycle, said: string | null, facts: Partial<Facts> = {}): Detail =>
  conversation(
    start(
      who,
      said
        ? [
            ["customer", said],
            ["bot", SURE[who[2]]],
          ]
        : [],
    ),
    {
      lifecycle,
      simulated: who[4] % 2 === 0,
      facts: { ...NOTHING, ...facts },
    },
  );

/** Three sets, one of them large and without a description on the page, with numbers that show the weak spots. */
export function manyRuns(): EvalRun[] {
  const tally = (names: string[], rows: [passed: number, total: number][]) =>
    names.map((name, i) => ({ name, passed: rows[i]?.[0] ?? 0, total: rows[i]?.[1] ?? 0 }));
  const languages = ["en", "hi", "hinglish", "ta"];
  const outcomes = ["reattempt", "address_update", "handover", "opt_out", "prepaid", "rto"];
  const run = (
    set_name: string,
    approach: string,
    byLanguage: [number, number][],
    byOutcome: [number, number][],
  ): EvalRun => ({
    set_name,
    approach,
    code_version: "abc1234def5678abc1234def5678abc1234def56",
    total: byLanguage.reduce((sum, [, total]) => sum + total, 0),
    passed: byLanguage.reduce((sum, [passed]) => sum + passed, 0),
    results: { by_language: tally(languages, byLanguage), by_outcome: tally(outcomes, byOutcome) },
    finished_at: "2026-12-24T06:30:00Z",
  });
  return [
    run(
      "Set A",
      "rules only",
      [
        [80, 80],
        [80, 80],
        [84, 85],
        [54, 55],
      ],
      [
        [140, 140],
        [54, 55],
        [30, 30],
        [20, 20],
        [24, 24],
        [30, 31],
      ],
    ),
    run(
      "Set B",
      "rules only",
      [
        [62, 75],
        [55, 75],
        [52, 75],
        [44, 75],
      ],
      [
        [118, 160],
        [25, 45],
        [22, 25],
        [14, 14],
        [16, 28],
        [18, 28],
      ],
    ),
    run(
      "Set B",
      "rules + LLM",
      [
        [72, 75],
        [67, 75],
        [70, 75],
        [61, 75],
      ],
      [
        [149, 160],
        [38, 45],
        [23, 25],
        [14, 14],
        [22, 28],
        [24, 28],
      ],
    ),
    run(
      "Set C",
      "rules + LLM",
      [
        [1310, 1400],
        [1180, 1300],
        [1255, 1350],
        [820, 950],
      ],
      [
        [2210, 2400],
        [760, 900],
        [580, 620],
        [330, 330],
        [325, 370],
        [360, 380],
      ],
    ),
  ];
}

export function busyDesk(): { conversations: Detail[]; overview: Overview } {
  const conversations = [
    waits(
      ["Farhan", "Bhopal", "hinglish", "CUSTOMER_NOT_REACHABLE", 14],
      "withdrawn_too_late",
      "nahi ruko, kal mat bhejna",
      { receipts: [slot(1, "morning", { error_code: "WITHDRAWN" })] },
      [
        ["customer", "kal subah bhej do"],
        ["bot", `${dayIn("hinglish", 1, "morning").ask} ${SURE.hinglish}`],
        ["customer", "haan"],
        ["bot", dayIn("hinglish", 1, "morning").done],
      ],
    ),
    waits(
      ["Tanvi", "Pune", "en", "CUSTOMER_NOT_REACHABLE", 19],
      "courier_unclear",
      "Yes",
      {
        facts: { ...NOTHING, on_date: nextDay(2), slot: "evening" },
        receipts: [
          slot(2, "evening", {
            state: "handed_over",
            attempts: 5,
            error_code: "NO_ANSWER",
            confirmation: null,
            customer_words: "Yes",
            courier_confirmed_at: null,
          }),
        ],
      },
      [
        ["customer", "Friday evening would be perfect"],
        ["bot", `${dayIn("en", 2, "evening").ask} ${SURE.en}`],
      ],
    ),
    waits(
      ["Revathi", "Madurai", "ta", "ADDRESS_ISSUE", 23],
      "asked_for_human",
      "ஒருவரிடம் பேச வேண்டும், வழி சொல்வது கடினம்",
    ),
    waits(
      ["Suresh", "Jaipur", "hi", "CUSTOMER_NOT_REACHABLE", 31],
      "asked_for_human",
      "मैं घर पर ही था, कोई नहीं आया। किसी से बात कराइए",
      {
        facts: { ...NOTHING, attempt_disputed: true },
      },
    ),
    waits(
      ["Joseph", "Kochi", "en", "ADDRESS_ISSUE", 38],
      "pincode_failures",
      "It is the blue gate after the water tank",
    ),
    waits(
      ["Shabana", "Hyderabad", "hinglish", "COD_NOT_READY", 44],
      "changed_mind_after_return",
      "sorry, ab parcel chahiye, wapas mat bhejo",
    ),
    waits(
      ["Gurpreet", "Ludhiana", "hinglish", "CUSTOMER_NOT_REACHABLE", 52],
      "not_understood",
      "wo jo gali ke end mein tha na",
    ),
    waits(["Kavitha", "Salem", "ta", "COD_NOT_READY", 58], "asked_for_human", "பணம் கட்டிவிட்டேன், மீண்டும் ஏன் கேட்கிறீர்கள்?"),
    waits(
      ["Nikhil", "Nagpur", "en", "FUTURE_DELIVERY_REQUESTED", 66],
      "too_many_changes",
      "Make it Thursday, no wait, Friday",
    ),
    waits(["Ayesha", "Lucknow", "hi", "ADDRESS_ISSUE", 71], "fix_saved_no_slot", "नया पता यही है, दिन बाद में बताऊँगी"),
    ...(
      [
        ["Kabir", "Indore", "hinglish", "no_reply", null],
        ["Deepak", "Kanpur", "hi", "action_not_allowed", "क्या पार्सल मेरी दुकान पर मिल सकता है?"],
        ["Meenakshi", "Trichy", "ta", "asked_for_human", "டெலிவரி செய்பவரின் எண் கிடைக்குமா?"],
        ["Rohit", "Surat", "hinglish", "courier_refused", "parso dopahar ko bhej do"],
        ["Zainab", "Mysuru", "en", "not_understood", "ok but my brother has the thing"],
        ["Harleen", "Amritsar", "en", "asked_for_human", "Please ask somebody to call my office"],
        ["Imran", "Patna", "hinglish", "no_reply", null],
        ["Anjali", "Ranchi", "hi", "pincode_failures", "पिनकोड यही है, बीस साल से यहीं रहती हूँ"],
        ["Thomas", "Thrissur", "en", "asked_for_human", "Can I pick it up from your office?"],
        ["Devika", "Vizag", "en", "no_reply", null],
        ["Vikram", "Jodhpur", "hinglish", "not_understood", "haan wahi jo pehle bola tha"],
        ["Karthika", "Erode", "ta", "no_reply", null],
        ["Divya", "Guntur", "en", "fix_saved_no_slot", "I will pay online, day later"],
        ["Asha", "Nashik", "hinglish", "no_reply", null],
        ["Farhan", "Aligarh", "hi", "asked_for_human", "दो बार गलत पते पर गए हैं"],
        ["Tanvi", "Raipur", "en", "no_reply", null],
        ["Kabir", "Gwalior", "hinglish", "action_not_allowed", "aadha paisa abhi, aadha baad mein"],
      ] as const
    ).map(([name, city, language, why, said], i) =>
      waits([name, city, language, "CUSTOMER_NOT_REACHABLE", 80 + i * 13], why, said, { simulated: i % 2 === 0 }),
    ),

    booked(
      ["Asha", "Nashik", "hinglish", "CUSTOMER_NOT_REACHABLE", 9],
      "main ghar pe hi thi, kal shaam ko bhej do",
      "haan",
      1,
      "evening",
      {
        attempt_disputed: true,
      },
    ),
    booked(["Karthika", "Coimbatore", "ta", "COD_NOT_READY", 26], "நாளை காலை பணம் தயாராக இருக்கும்", "ஆம்", 1, "morning"),
    agreed(
      ["Divya", "Bengaluru", "en", "ADDRESS_ISSUE", 47],
      "The gate number is 14, not 41. Come on Saturday afternoon",
      "yes, that is right",
      {
        ask: `New address: Gate 14, Lake View Road. ${dayIn("en", 3, "afternoon").ask}`,
        done: `The courier now has your new address: Gate 14, Lake View Road. ${dayIn("en", 3, "afternoon").done}`,
      },
      { line1: "Gate 14, Lake View Road", on_date: nextDay(3), slot: "afternoon" },
      [
        receipt({
          op: "address",
          wanted: { line1: "Gate 14, Lake View Road" },
          confirmation: { proof: "read", matched: ["line1"] },
        }),
        slot(3, "afternoon"),
      ],
    ),
    agreed(
      ["Harleen", "Mohali", "en", "CUSTOMER_REFUSED", 63],
      "I bought it in a shop, please take it back",
      "Yes",
      {
        ask: "The parcel will be returned to the seller and will not be delivered.",
        done: "The return is confirmed. The parcel will go back to the seller.",
      },
      { cancel: true },
      [receipt({ op: "rto", wanted: {}, confirmation: { proof: "read", status: "RTO_CONFIRMED" } })],
    ),
    booked(
      ["Deepak", "Varanasi", "hi", "FUTURE_DELIVERY_REQUESTED", 88],
      "परसों दोपहर में घर पर रहूँगा",
      "हाँ जी",
      2,
      "afternoon",
    ),
    booked(
      ["Vikram", "Udaipur", "hinglish", "CUSTOMER_NOT_REACHABLE", 102],
      "shaam 6 ke baad koi bhi din",
      "haan theek hai",
      1,
      "evening",
    ),
    booked(
      ["Zainab", "Chennai", "en", "CUSTOMER_NOT_REACHABLE", 131],
      "Friday morning please, I work on other days",
      "Yes",
      2,
      "morning",
    ),
    talks(["Joseph", "Kollam", "en", "CUSTOMER_NOT_REACHABLE", 6], "awaiting_confirmation", "Tomorrow after lunch"),
    talks(["Meenakshi", "Vellore", "ta", "CUSTOMER_NOT_REACHABLE", 15], "awaiting_customer", null),
    talks(
      ["Gurpreet", "Patiala", "hinglish", "COD_NOT_READY", 34],
      "awaiting_customer",
      "online pay kar sakta hoon kya",
    ),
    talks(["Nikhil", "Thane", "en", "ADDRESS_ISSUE", 77], "awaiting_customer", null),
    conversation(start(["Anjali", "Cuttack", "hi", "CUSTOMER_REFUSED", 95], [["customer", "STOP"]]), {
      lifecycle: "opted_out",
    }),
    talks(["Thomas", "Goa", "en", "CUSTOMER_NOT_REACHABLE", 240], "closed", null),
  ];
  const day = { today: nextDay(0), from: nextDay(-6) };
  const longest = conversations.flatMap((c) => c.waiting_since ?? []).sort()[0] ?? null;
  return {
    conversations: conversations.map(withRecord),
    overview: {
      first: day.from,
      last: day.today,
      today: flow(
        {
          booked: [7, 0, 0],
          returned: [1, 0, 0],
          needs_person: [2, 3, 2],
          stopped: [0, 1, 0],
          open: [1, 2, 5],
        },
        "5420.00",
        true,
      ),
      period: flow(
        {
          booked: [96, 0, 0],
          returned: [11, 0, 0],
          needs_person: [9, 10, 8],
          online_payment: [4, 0, 0],
          stopped: [0, 7, 0],
          closed: [0, 5, 21],
          open: [3, 14, 24],
        },
        "74310.00",
        true,
      ),
      waiting: { count: 27, longest_since: longest },
      decisions: decisionsOf(conversations),
    },
  };
}
