import type { Language, Reason } from "../../lib/contract";
import { drop, keep, kept } from "../../lib/keep";
import { newId } from "../../lib/sendQueue";

const KEY = "try:start";
/** Later than this, the same choice means a new conversation. */
const STILL_THE_SAME_MS = 10 * 60_000;

interface Start {
  id: string;
  reason: Reason;
  language: Language;
  at: number;
}

/**
 * One start keeps its ID over every try and over a reload, until the server has answered. So an
 * answer that got lost leads back to the shipment that was already made, and not to a second one.
 */
export function startId(reason: Reason, language: Language): string {
  const last = kept<Start>(KEY);
  if (last && last.reason === reason && last.language === language && Date.now() - last.at < STILL_THE_SAME_MS)
    return last.id;
  const id = newId();
  keep(KEY, { id, reason, language, at: Date.now() } satisfies Start);
  return id;
}

export const forgetStart = () => drop(KEY);
