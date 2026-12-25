import type { Language } from "../lib/contract";
import list from "./clips/clips.json";

/**
 * The audio files of our approved sentences. backend/src/secondknock/voice/make_clips.py makes
 * them and writes the list, and a test of the backend fails if a sentence has changed since.
 * There may be none yet: then the browser's own voice speaks.
 */
export interface Clip {
  language: string;
  /** Exactly the text that is spoken in it. */
  text: string;
  file: string;
}

export interface Playable {
  url: string;
  /** Until the next piece: a breath where a sentence ends, next to nothing between two words. */
  pauseMs: number;
}

const pauseAfter = (text: string) => (/[.?!।]$/.test(text) ? 320 : text.endsWith(",") ? 140 : 60);

const files = import.meta.glob<string>("./clips/*.mp3", { eager: true, query: "?url", import: "default" });

export function urlsOf(clips: readonly Clip[], urls: Readonly<Record<string, string>>): Map<string, string> {
  const found = new Map<string, string>();
  for (const { language, text, file } of clips) {
    const url = urls[`./clips/${file}`];
    if (url) found.set(`${language}\n${text}`, url);
  }
  return found;
}

const known = urlsOf(list as Clip[], files);

/** The files for these pieces, in order. `null` if one is missing: half a sentence helps nobody. */
export function clipsFor(
  parts: readonly string[],
  language: Language,
  urls: ReadonlyMap<string, string> = known,
): Playable[] | null {
  const found = parts.flatMap((part) => {
    const url = urls.get(`${language}\n${part}`);
    return url ? [{ url, pauseMs: pauseAfter(part) }] : [];
  });
  return parts.length > 0 && found.length === parts.length ? found : null;
}
