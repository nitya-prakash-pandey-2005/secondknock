import type { BrowserContext } from "@playwright/test";
import { voice } from "../src/voice/sounds";

const RATE = 16_000;
/** A sentence of something like speech, as whole numbers so that it is quick to send. */
const SPEECH = Array.from(voice(RATE, 1.6, -20), (x) => Math.round(x * 32_767));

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
    ({ speech, rate, microphone }) => {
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
        const cable = room.createMediaStreamDestination();
        // A room is never quite silent. This hiss has a level of 0.006.
        const air = room.createBuffer(1, room.sampleRate, room.sampleRate);
        const samples = air.getChannelData(0);
        for (let i = 0; i < samples.length; i += 1) samples[i] = (Math.random() - 0.5) * 0.02;
        const hiss = new AudioBufferSourceNode(room, { buffer: air, loop: true });
        hiss.connect(cable);
        hiss.start();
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
    { speech: SPEECH, rate: RATE, microphone },
  );
}
