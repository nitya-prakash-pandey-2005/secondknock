import type { BrowserContext } from "@playwright/test";
import { voice } from "../src/voice/sounds";

const RATE = 16_000;
/** A sentence of something like speech, as whole numbers so that it is quick to send. */
const SPEECH = Array.from(voice(RATE, 1.6, -20), (x) => Math.round(x * 32_767));

/**
 * A room is never quite silent. This one hums like the mains. The noise remover takes a hum away
 * for certain and within 3 seconds. With hiss, which is random, it sometimes takes a minute.
 */
const HUM = 0.01;
/** How loud the page hears the hum if nothing removes it. */
export const ROOM = HUM * Math.sqrt((1 + 0.5 ** 2) / 2);

declare global {
  interface Window {
    speakNow: () => void;
    said: string[];
    microphones: number;
    /** How loud the page hears each moment, from 0 to 1. */
    levels: number[];
  }
}

/** A room with a customer in it, who says a sentence at each `speakNow()`. And a voice that takes no time. */
export async function plugIn(context: BrowserContext, microphone: "works" | "refused" = "works") {
  await context.addInitScript(
    ({ speech, rate, microphone, hum }) => {
      window.said = [];
      window.microphones = 0;
      window.levels = [];
      const Node = window.AudioWorkletNode;
      window.AudioWorkletNode = class extends Node {
        constructor(...parts: ConstructorParameters<typeof Node>) {
          super(...parts);
          this.port.addEventListener("message", ({ data }: MessageEvent<{ samples?: Float32Array }>) => {
            if (!data.samples) return;
            const power = data.samples.reduce((sum, x) => sum + x * x, 0) / data.samples.length;
            window.levels.push(Math.sqrt(power));
          });
        }
      };
      const listen = () => {
        window.microphones += 1;
        if (microphone === "refused") return Promise.reject(new DOMException("no", "NotAllowedError"));
        const room = new AudioContext();
        // In stereo, as some microphones are, whatever the page asks for.
        const cable = room.createMediaStreamDestination();
        for (const [frequency, gain] of [
          [50, hum],
          [100, hum / 2],
        ] as const) {
          const mains = new OscillatorNode(room, { frequency });
          mains.connect(new GainNode(room, { gain })).connect(cable);
          mains.start();
        }
        window.speakNow = () => {
          const buffer = room.createBuffer(1, speech.length, rate);
          buffer.copyToChannel(
            Float32Array.from(speech, (x) => x / 32_767),
            0,
          );
          const mouth = new AudioBufferSourceNode(room, { buffer });
          mouth.connect(cable);
          mouth.start();
        };
        return Promise.resolve(cable.stream);
      };
      Object.defineProperty(navigator.mediaDevices, "getUserMedia", { value: listen });

      class Utterance {
        onend: (() => void) | null = null;
        onerror: (() => void) | null = null;
        voice: unknown = null;
        constructor(readonly text: string) {}
      }
      Object.defineProperty(window, "SpeechSynthesisUtterance", { value: Utterance });
      Object.defineProperty(window, "speechSynthesis", {
        value: {
          getVoices: () => [{ lang: "en-IN", localService: true, name: "Test voice" }],
          cancel: () => {},
          speak: (words: Utterance) => {
            if (words.text) window.said.push(words.text);
            setTimeout(() => words.onend?.(), 10);
          },
        },
      });
    },
    { speech: SPEECH, rate: RATE, microphone, hum: HUM },
  );
}
