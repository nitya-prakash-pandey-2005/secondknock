// @vitest-environment node
import { readFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { beforeAll, expect, it } from "vitest";
import { highPass, level, resampler } from "./signal";
import { join, mix, noise, pieces, seconds, silence, voice } from "./sounds";

/**
 * What the noise remover does to made-up sounds, with the real WebAssembly and the real worklet
 * code. Speech over noise is measured as the difference between the loudness while somebody
 * speaks and the loudness in the pauses.
 *
 * This says nothing about how well speech is recognised. That needs recordings of real people.
 */
const RATE = 48_000;

interface Processor {
  process: (inputs: Float32Array[][], outputs: Float32Array[][]) => boolean;
}
let Remover: new (options: { processorOptions: object }) => Processor;
let wasmBinary: ArrayBuffer;

beforeAll(async () => {
  const world = globalThis as Record<string, unknown>;
  world.AudioWorkletProcessor = class {
    port = { addEventListener: () => {}, start: () => {} };
  };
  world.registerProcessor = (_: string, type: typeof Remover) => (Remover = type);
  await import("@sapphi-red/web-noise-suppressor/rnnoiseWorklet.js");
  const file = createRequire(import.meta.url).resolve("@sapphi-red/web-noise-suppressor/rnnoise.wasm");
  wasmBinary = Uint8Array.from(await readFile(file)).buffer;
});

/** The code asks at its start where it runs. An audio thread has no `process`, unlike Node. */
function onAudioThread<T>(start: () => T): T {
  const world = globalThis as Record<string, unknown>;
  const own = world.process;
  world.process = undefined;
  try {
    return start();
  } finally {
    world.process = own;
  }
}

async function withoutNoise(sound: Float32Array): Promise<Float32Array> {
  const remover = onAudioThread(() => new Remover({ processorOptions: { maxChannels: 1, wasmBinary } }));
  const run = (block: Float32Array) => {
    const output = new Float32Array(128);
    remover.process([[block]], [[output]]);
    return output;
  };
  // Until it is ready, it gives exact silence. The capture worklet relies on that.
  expect(run(sound.slice(0, 128))).toEqual(new Float32Array(128));
  await new Promise((resolve) => setTimeout(resolve, 300));
  return join(
    ...pieces(sound, 128)
      .filter((p) => p.length === 128)
      .map(run),
  );
}

/** Everything that happens to the sound on the device, up to 16 kHz. */
const cleaned = async (sound: Float32Array) => resampler(RATE)(highPass(RATE)(await withoutNoise(sound)));

/** Three times two seconds of speech, with two seconds of pause before each. */
const talk = join(...[1, 2, 3].flatMap(() => [silence(RATE, 2), voice(RATE, 2)]));
const LENGTH = talk.length / RATE;

/** The first pause and the first words are left out: the remover has to get used to the noise. */
function overNoise(sound: Float32Array, rate: number) {
  const parts = (from: number) =>
    join(...[1, 2].map((n) => sound.slice((n * 4 + from + 0.2) * rate, (n * 4 + from + 1.8) * rate)));
  return level(parts(2)) - level(parts(0));
}

const fan = noise(RATE, LENGTH, -32, 4);
const hum = seconds(
  RATE,
  LENGTH,
  (t) => 0.05 * (Math.sin(2 * Math.PI * 50 * t) + 0.5 * Math.sin(2 * Math.PI * 100 * t)),
);
/** Noise in which the low sounds are the loudest, as from a road. */
const road = (() => {
  let last = 0;
  const brown = noise(RATE, LENGTH, -20, 8).map((x) => (last = 0.985 * last + 0.12 * x));
  const gain = 10 ** ((-32 - level(brown)) / 20);
  return brown.map((x) => x * gain);
})();

it.each([
  ["a fan", fan],
  ["a road", road],
  ["the hum of a power line", hum],
])("%s: the voice stands out by at least 10 dB more", async (name, background) => {
  const noisy = mix(talk, background);
  const [before, after] = [overNoise(noisy, RATE), overNoise(await cleaned(noisy), 16_000)];
  console.log(
    `${name}: ${before.toFixed(1)} dB before, ${after.toFixed(1)} dB after, gain ${(after - before).toFixed(1)}`,
  );
  expect(after - before).toBeGreaterThan(10);
});
