import type { Language, Spoken } from "../lib/contract";
import { LANGUAGES } from "../lib/labels";
import { clipsFor, type Playable } from "./clips";

/**
 * Says approved sentences, one at a time. The best way that this device has:
 *
 *     1. our own audio files, made once from the approved texts (backend: voice/make_clips.py)
 *     2. a voice of the browser for this language
 *     3. none: the sentence is on the screen, and there is time to read it
 *
 * A browser voice may be a service on the internet. A sentence that holds something about the
 * customer therefore only goes to a voice that works inside the device.
 */
export interface Voice {
  /** Has to be called while a button is being pressed. Otherwise some browsers stay silent. */
  wake: () => void;
  /** Resolves when it is said, or stopped. */
  say: (sentence: Spoken) => Promise<void>;
  /** A short ring, once. Without a press on the page before, a browser may keep it silent. */
  ring: () => void;
  /** Whether it can be heard, or only read. */
  canSay: (sentence: Spoken) => boolean;
  /** The short tone after which the customer speaks. */
  tone: () => Promise<void>;
  stop: () => void;
  close: () => void;
}

/** Hinglish: only for a sentence that we have in Latin letters alone, which a Hindi voice would spell out. */
const VOICES: Record<Language, string> = { en: "en", hi: "hi", hinglish: "en-IN", ta: "ta" };

export function pickVoice(
  voices: readonly SpeechSynthesisVoice[],
  language: Language,
  isPrivate: boolean,
): SpeechSynthesisVoice | undefined {
  const tag = (voice: SpeechSynthesisVoice) => voice.lang.replace("_", "-").toLowerCase();
  const wanted = VOICES[language].toLowerCase();
  const usable = voices
    .filter((voice) => tag(voice) === wanted || tag(voice).startsWith(`${wanted}-`))
    .filter((voice) => voice.localService || !isPrivate);
  // An Indian accent, if there is one, and rather a voice that needs no network.
  const rank = (voice: SpeechSynthesisVoice) => (tag(voice).endsWith("-in") ? 0 : 2) + (voice.localService ? 0 : 1);
  return usable.sort((a, b) => rank(a) - rank(b))[0];
}

/** Time to read a sentence that nobody can hear. */
const readingMs = (text: string) => 1_200 + 65 * text.length;
/** If a browser never says that it has finished. */
const longestMs = (text: string) => 4_000 + 160 * text.length;
const GAP_MS = 220;
/** Rather another voice than a long silence in a call. */
const LONGEST_LOAD_MS = 4_000;

/** Quieter than this, compared with the loudest moment of the recording, nobody is speaking. */
const SILENCE = 0.02;
const [BEFORE_WORD_S, AFTER_WORD_S] = [0.04, 0.09];

/**
 * Where somebody speaks in a recording. The files begin with up to 1.4 seconds of silence, and
 * a sentence is often put together from several of them: "Delivery:", "Saturday", "26"...
 */
export function spokenPart(samples: Float32Array, rate: number): { from: number; seconds: number } {
  const floor = SILENCE * samples.reduce((most, sample) => Math.max(most, Math.abs(sample)), 0);
  const isLoud = (sample: number) => Math.abs(sample) > floor;
  const [first, last] = [samples.findIndex(isLoud), samples.findLastIndex(isLoud)];
  if (first < 0) return { from: 0, seconds: samples.length / rate };
  const from = Math.max(first / rate - BEFORE_WORD_S, 0);
  return { from, seconds: Math.min((last + 1) / rate + AFTER_WORD_S, samples.length / rate) - from };
}

export class DeviceVoice implements Voice {
  private context: AudioContext | null = null;
  private readonly sounds = new Map<string, Promise<AudioBuffer>>();
  /** Grows with every stop, so that what was going on knows that it is over. */
  private round = 0;
  private halt: () => void = () => {};

  private get speech(): SpeechSynthesis | undefined {
    return globalThis.speechSynthesis;
  }

  wake() {
    this.context ??= new AudioContext();
    void this.context.resume();
    // The list of voices is loaded when somebody asks for it the first time.
    this.speech?.getVoices();
    if (this.speech) this.speech.speak(new SpeechSynthesisUtterance(""));
  }

  canSay(sentence: Spoken) {
    return clipsFor(sentence.parts, sentence.voice) !== null || this.voiceFor(sentence) !== undefined;
  }

  async say(sentence: Spoken) {
    const round = (this.round += 1);
    const isWanted = () => round === this.round;
    const clips = clipsFor(sentence.parts, sentence.voice);
    if (clips && (await this.play(clips, isWanted))) return;
    const voice = this.voiceFor(sentence);
    if (isWanted() && voice && (await this.speak(sentence.aloud, voice))) return;
    if (isWanted()) await this.wait(readingMs(sentence.text));
  }

  ring() {
    this.context ??= new AudioContext();
    for (const at of [0, 0.25, 0.9, 1.15]) this.beep(620, at, 0.18);
  }

  async tone() {
    this.beep(740, 0, 0.14);
    // Longer than the tone, so that the microphone does not hear its end.
    await this.wait(260);
  }

  private beep(pitch: number, after: number, length: number) {
    const context = this.context;
    if (!context) return;
    const start = context.currentTime + after;
    const [sound, volume] = [context.createOscillator(), context.createGain()];
    sound.frequency.value = pitch;
    volume.gain.setValueAtTime(0, start);
    volume.gain.linearRampToValueAtTime(0.12, start + 0.02);
    volume.gain.linearRampToValueAtTime(0, start + length);
    sound.connect(volume).connect(context.destination);
    sound.start(start);
    sound.stop(start + length + 0.01);
  }

  stop() {
    this.round += 1;
    this.halt();
    this.speech?.cancel();
  }

  close() {
    this.stop();
    if (this.context && this.context.state !== "closed") void this.context.close();
    this.context = null;
  }

  private voiceFor({ voice, is_private }: Spoken) {
    return pickVoice(this.speech?.getVoices() ?? [], voice, is_private);
  }

  /** False if a file could not be played. Then another way has to be found. */
  private async play(clips: readonly Playable[], isWanted: () => boolean): Promise<boolean> {
    const context = this.context;
    if (!context) return false;
    try {
      const sounds = await Promise.all(clips.map(({ url }) => this.load(context, url)));
      for (const [at, sound] of sounds.entries()) {
        if (!isWanted()) return true;
        const { from, seconds } = spokenPart(sound.getChannelData(0), sound.sampleRate);
        const pauseMs = at < sounds.length - 1 ? clips[at]!.pauseMs : 0;
        const source = context.createBufferSource();
        source.buffer = sound;
        source.connect(context.destination);
        source.start(0, from, seconds);
        await this.wait(seconds * 1_000 + pauseMs, () => source.stop());
      }
      return true;
    } catch {
      return false;
    }
  }

  private load(context: AudioContext, url: string): Promise<AudioBuffer> {
    let sound = this.sounds.get(url);
    if (!sound) {
      sound = fetch(url, { signal: AbortSignal.timeout(LONGEST_LOAD_MS) })
        .then((answer) => (answer.ok ? answer.arrayBuffer() : Promise.reject(new Error("no file"))))
        .then((bytes) => context.decodeAudioData(bytes));
      this.sounds.set(url, sound);
      sound.catch(() => this.sounds.delete(url));
    }
    return sound;
  }

  /** False if the browser refused before a word was said. */
  private speak(text: string, voice: SpeechSynthesisVoice): Promise<boolean> {
    return new Promise((resolve) => {
      const words = new SpeechSynthesisUtterance(text);
      words.voice = voice;
      words.lang = voice.lang;
      words.rate = 0.95;
      const finish = (isSaid: boolean) => {
        clearTimeout(limit);
        words.onend = words.onerror = null;
        resolve(isSaid);
      };
      const limit = setTimeout(() => {
        this.speech?.cancel();
        finish(true);
      }, longestMs(text));
      words.onend = () => setTimeout(() => finish(true), GAP_MS);
      words.onerror = (event) => finish(["canceled", "interrupted"].includes(event.error));
      this.halt = () => finish(true);
      this.speech?.speak(words);
    });
  }

  private wait(ms: number, onHalt: () => void = () => {}): Promise<void> {
    return new Promise((resolve) => {
      const timer = setTimeout(resolve, ms);
      this.halt = () => {
        clearTimeout(timer);
        onHalt();
        resolve();
      };
    });
  }
}

/** For the attribute `lang` of a sentence on the screen. */
export const tagOf = (language: Language) => LANGUAGES[language].tag;
