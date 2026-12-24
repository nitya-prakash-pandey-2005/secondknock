import type { Chat, Courier, Language } from "../../lib/contract";

const CALL_STEPS = ["ringing", "active", "ended"];

/** Each of these only ever grows on the server. */
const marks = ({ messages, ended, call }: Chat) => [
  messages.at(-1)?.seq ?? 0,
  Number(ended),
  call ? CALL_STEPS.indexOf(call.state) + 1 : 0,
];

/**
 * The page asks every few seconds, so an answer can be older than what is on screen. The chat
 * has no version, but no message, no end and no step of the call is ever taken back.
 */
export function newerChat(old: Chat, fresh: Chat): Chat {
  if (old.id !== fresh.id) return fresh;
  const before = marks(old);
  return marks(fresh).some((mark, i) => mark < (before[i] as number)) ? old : fresh;
}

/** Which lines of the courier's record are different now. */
export function changedParts(old: Courier, fresh: Courier): string[] {
  const parts: string[] = [];
  if (old.status !== fresh.status) parts.push("status");
  if (old.next_attempt_date !== fresh.next_attempt_date || old.next_attempt_slot !== fresh.next_attempt_slot)
    parts.push("next");
  if (old.opted_out !== fresh.opted_out) parts.push("opted_out");
  return parts;
}

/** A tap puts the words into the box. The visitor still presses Send. */
export const WORDS_TO_TRY: Record<Language, string[]> = {
  en: ["Tomorrow evening", "Yes", "Nobody came to my door", "I want to talk to a person", "STOP"],
  hi: ["कल शाम", "हाँ", "कोई आया ही नहीं", "मुझे किसी से बात करनी है", "STOP"],
  hinglish: ["kal shaam", "haan", "koi aaya hi nahi", "mujhe kisi se baat karni hai", "STOP"],
  ta: ["நாளை மாலை", "ஆம்", "யாரும் வரவில்லை", "ஒருவரிடம் பேச வேண்டும்", "STOP"],
};
