/** The example case at the top of the page. One clock drives the chat, the map and the captions. */
export const STAGES = [
  "The delivery fails",
  "The assistant asks the customer",
  "The customer agrees a time",
  "The courier has the new time",
] as const;

/** When each of the five messages appears, in seconds. */
const MESSAGES = [0.6, 2.6, 4.2, 8.6, 10.2] as const;
/** When the assistant starts to write its next message. */
const WRITING = [3.2, 9] as const;
export const YES_AT = MESSAGES[3];
export const END = 11;

export interface Moment {
  /** How many messages are there. */
  messages: number;
  isWriting: boolean;
  /** The question is open, and the visitor may press the answer. */
  asks: boolean;
  booked: boolean;
  /** Which of STAGES is showing. */
  stage: number;
}

export function momentAt(seconds: number): Moment {
  const messages = MESSAGES.filter((at) => at <= seconds).length;
  const booked = messages === MESSAGES.length;
  return {
    messages,
    isWriting: (seconds >= WRITING[0] && messages === 2) || (seconds >= WRITING[1] && messages === 4),
    asks: messages === 3,
    booked,
    stage: booked ? 3 : messages >= 3 ? 2 : messages >= 1 ? 1 : 0,
  };
}

export type StoryLanguage = "hi" | "ta" | "en";

export const STORY_LANGUAGES: readonly { id: StoryLanguage; name: string }[] = [
  { id: "hi", name: "हिन्दी" },
  { id: "ta", name: "தமிழ்" },
  { id: "en", name: "English" },
];

/** Question, answer, offer, yes, result. An invented case on Friday 8 January 2027. */
export const STORY: Record<StoryLanguage, readonly [string, string, string, string, string]> = {
  hi: [
    "नमस्ते! नकद तैयार नहीं था, इसलिए पार्सल नहीं दिया जा सका। किस दिन दोबारा आएँ?",
    "कल शाम को नकद तैयार रहेगा",
    "डिलीवरी: कल, शाम। क्या यह सही है?",
    "हाँ",
    "आपकी डिलीवरी कल शाम के लिए बुक हो गई है।",
  ],
  ta: [
    "வணக்கம்! பணம் தயாராக இல்லாததால் பார்சலை வழங்க முடியவில்லை. எந்த நாள் மீண்டும் வரலாம்?",
    "நாளை மாலை பணம் தயாராக இருக்கும்",
    "டெலிவரி: நாளை, மாலை. இது சரியா?",
    "ஆம்",
    "உங்கள் டெலிவரி நாளை மாலைக்கு பதிவு செய்யப்பட்டது.",
  ],
  en: [
    "Hello! The cash was not ready, so we could not hand over the parcel. When should we come back?",
    "Tomorrow evening, cash will be ready",
    "Delivery: tomorrow, evening. Is that right?",
    "Yes",
    "Your delivery is booked for tomorrow evening.",
  ],
};
