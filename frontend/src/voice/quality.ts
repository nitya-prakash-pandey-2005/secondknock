import type { Turn } from "./turns";

/**
 * Looks at a turn before it is sent. A bad recording costs as much as a good one and leads to
 * wrong words, so it is better to ask again.
 *
 *     noise       a cough, a door, a fan that went on. Nobody has spoken, so nothing is said
 *     good        goes to the speech service
 *     the others  the voice asks to say it once more
 */
export type Quality = "good" | "noise" | "too_quiet" | "clipped" | "too_long";

const SHORTEST_VOICE_MS = 140;
const LEAST_ABOVE_ROOM_DB = 6;
const QUIETEST_DB = -47;
const MOST_CLIPPED = 0.01;

export function qualityOf({ voiceMs, voiceDb, roomDb, clipped, isCut }: Turn): Quality {
  if (voiceMs < SHORTEST_VOICE_MS || voiceDb - roomDb < LEAST_ABOVE_ROOM_DB) return "noise";
  if (isCut) return "too_long";
  if (clipped > MOST_CLIPPED) return "clipped";
  return voiceDb < QUIETEST_DB ? "too_quiet" : "good";
}
