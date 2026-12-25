import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Language } from "../lib/contract";
import { clipsFor, urlsOf } from "./clips";
import { DeviceVoice, pickVoice, spokenPart } from "./voice";

const voice = (lang: string, localService = true, name = lang) =>
  ({ lang, localService, name }) as SpeechSynthesisVoice;

describe("the browser's voice", () => {
  const all = [voice("en-US"), voice("en_IN", false), voice("hi-IN", false), voice("fr-FR")];

  it("is one for the language, with an Indian accent if there is one", () => {
    expect(pickVoice(all, "en", false)?.lang).toBe("en_IN");
    expect(pickVoice(all, "hi", false)?.lang).toBe("hi-IN");
    expect(pickVoice([...all, voice("en-IN", true, "inside")], "en", false)?.name).toBe("inside");
  });

  it("works inside the device when the sentence is about this customer", () => {
    expect(pickVoice(all, "en", true)?.lang).toBe("en-US");
    expect(pickVoice(all, "hi", true)).toBeUndefined();
  });

  it("is left out when none fits: a Hindi voice cannot read Roman letters", () => {
    expect(pickVoice(all, "ta", false)).toBeUndefined();
    expect(pickVoice([voice("hi-IN"), voice("en-US")], "hinglish", false)).toBeUndefined();
    expect(pickVoice(all, "hinglish", false)?.lang).toBe("en_IN");
  });
});

describe("our own audio files", () => {
  const urls = urlsOf(
    [
      { language: "en", text: "Delivery:", file: "a.mp3" },
      { language: "en", text: "Tuesday", file: "b.mp3" },
      { language: "en", text: "gone", file: "missing.mp3" },
    ],
    { "./clips/a.mp3": "/assets/a.mp3", "./clips/b.mp3": "/assets/b.mp3" },
  );

  it("are used when every piece of the sentence has one", () => {
    expect(clipsFor(["Delivery:", "Tuesday"], "en", urls)).toEqual([
      { url: "/assets/a.mp3", pauseMs: 60 },
      { url: "/assets/b.mp3", pauseMs: 60 },
    ]);
    expect(clipsFor(["Delivery:", "Wednesday"], "en", urls)).toBeNull();
    expect(clipsFor(["gone"], "en", urls)).toBeNull();
    expect(clipsFor(["Delivery:"], "ta", urls)).toBeNull();
    expect(clipsFor([], "en", urls)).toBeNull();
  });
});

describe("the silence around a recording", () => {
  const RATE = 1_000;
  const recording = (...parts: [seconds: number, level: number][]) =>
    Float32Array.from(parts.flatMap(([seconds, level]) => Array<number>(seconds * RATE).fill(level)));

  it("is left out, but the word keeps its soft beginning and end", () => {
    const part = spokenPart(recording([1.4, 0.001], [2, 0.5], [0.4, 0]), RATE);
    expect(part.from).toBeCloseTo(1.36);
    expect(part.seconds).toBeCloseTo(2.13);
  });

  it("stays where it is a pause between two words", () => {
    const part = spokenPart(recording([0.5, 0], [1, 0.5], [0.6, 0], [1, 0.5], [0.5, 0]), RATE);
    expect(part.from).toBeCloseTo(0.46);
    expect(part.seconds).toBeCloseTo(2.73);
  });

  it("never reaches outside the recording", () => {
    expect(spokenPart(recording([2, 0.5]), RATE)).toEqual({ from: 0, seconds: 2 });
    expect(spokenPart(recording([1, 0]), RATE)).toEqual({ from: 0, seconds: 1 });
  });

  it("is a breath where a sentence ends, and next to nothing inside one", () => {
    const urls = new Map(
      ["morning.", "क्या यह सही है?", "ठीक है।", "Saturday,", "26"].map((text) => [`en\n${text}`, text]),
    );
    expect(
      clipsFor(["morning.", "क्या यह सही है?", "ठीक है।", "Saturday,", "26"], "en", urls)?.map((c) => c.pauseMs),
    ).toEqual([320, 320, 320, 140, 60]);
  });
});

describe("saying a sentence", () => {
  const spoken: { text: string; voice: SpeechSynthesisVoice | null; end: () => void }[] = [];
  class Utterance {
    voice: SpeechSynthesisVoice | null = null;
    lang = "";
    rate = 1;
    onend: (() => void) | null = null;
    onerror: ((event: { error: string }) => void) | null = null;
    constructor(readonly text: string) {}
  }
  const cancel = vi.fn();
  const install = (voices: SpeechSynthesisVoice[]) => {
    vi.stubGlobal("SpeechSynthesisUtterance", Utterance);
    vi.stubGlobal("speechSynthesis", {
      getVoices: () => voices,
      cancel,
      speak: (u: Utterance) => spoken.push({ text: u.text, voice: u.voice, end: () => u.onend?.() }),
    });
  };
  const sentence = (text: string, language: Language = "en", is_private = false) => ({
    text: `Shown: ${text}`,
    aloud: text,
    voice: language,
    parts: [],
    is_private,
  });
  const settled = async (promise: Promise<void>) => {
    let isDone = false;
    void promise.then(() => (isDone = true));
    await vi.advanceTimersByTimeAsync(0);
    return isDone;
  };

  beforeEach(() => {
    vi.useFakeTimers();
    spoken.length = 0;
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("takes as long as the browser needs for it", async () => {
    install([voice("en-IN")]);
    const saying = new DeviceVoice().say(sentence("Which day?"));
    expect(await settled(saying)).toBe(false);
    expect(spoken.map(({ text }) => text)).toEqual(["Which day?"]);
    spoken[0]!.end();
    await vi.advanceTimersByTimeAsync(300);
    expect(await settled(saying)).toBe(true);
  });

  it("does not wait for ever for a browser that forgets to tell", async () => {
    install([voice("en-IN")]);
    const saying = new DeviceVoice().say(sentence("Hi"));
    await vi.advanceTimersByTimeAsync(5_000);
    expect(await settled(saying)).toBe(true);
  });

  it("gives time to read when there is no voice, or none inside the device", async () => {
    install([voice("en-IN", false)]);
    for (const [text, language, isPrivate] of [
      ["எந்த நாள்?", "ta", false],
      ["Please pay Rs 499.", "en", true],
    ] as const) {
      const device = new DeviceVoice();
      const shown = sentence(text, language, isPrivate);
      expect(device.canSay(shown)).toBe(false);
      const saying = device.say(shown);
      expect(await settled(saying)).toBe(false);
      await vi.advanceTimersByTimeAsync(1_200 + 65 * shown.text.length);
      expect(await settled(saying)).toBe(true);
    }
    expect(spoken).toEqual([]);
  });

  it("stops at once", async () => {
    install([voice("en-IN")]);
    const device = new DeviceVoice();
    const saying = device.say(sentence("A long sentence"));
    await settled(saying);
    device.stop();
    expect(await settled(saying)).toBe(true);
    expect(cancel).toHaveBeenCalled();
  });
});
