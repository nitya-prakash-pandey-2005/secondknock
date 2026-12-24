/**
 * Small steps of signal processing for the voice call. Sound is always mono, in samples between
 * -1 and 1. Nothing here knows about the browser, so every step is tested on made-up sounds.
 */

/** What the speech service works with. */
export const RATE = 16_000;

/** Takes the sound in pieces of any size and remembers what it needs from the piece before. */
export type Filter = (block: Float32Array) => Float32Array;

/**
 * Takes away what lies below the voice: hum, wind, a hand on the phone. A second-order
 * Butterworth filter, with the formulas of the W3C Audio EQ Cookbook.
 */
export function highPass(rate: number, cutoff = 80): Filter {
  const w = (2 * Math.PI * cutoff) / rate;
  const alpha = Math.sin(w) / Math.SQRT2;
  const gain = (1 + Math.cos(w)) / 2 / (1 + alpha);
  const a1 = (-2 * Math.cos(w)) / (1 + alpha);
  const a2 = (1 - alpha) / (1 + alpha);
  let [x1, x2, y1, y2] = [0, 0, 0, 0];
  return (block) =>
    block.map((x) => {
      const y = gain * (x - 2 * x1 + x2) - a1 * y1 - a2 * y2;
      [x2, x1, y2, y1] = [x1, x, y1, y];
      return y;
    });
}

const divisor = (a: number, b: number): number => (b === 0 ? a : divisor(b, a % b));

/** One low-pass filter for each position that an output sample can have between two input samples. */
function lowPassTable(up: number, half: number, cutoff: number): Float32Array[] {
  return Array.from({ length: up }, (_, phase) => {
    const taps = Float32Array.from({ length: 2 * half }, (_, k) => {
      const t = k - half + 1 - phase / up;
      const sinc = t === 0 ? 1 : Math.sin(2 * Math.PI * cutoff * t) / (2 * Math.PI * cutoff * t);
      const x = (Math.PI * t) / half;
      // A Blackman window.
      return Math.abs(t) > half ? 0 : sinc * (0.42 + 0.5 * Math.cos(x) + 0.08 * Math.cos(2 * x));
    });
    const sum = taps.reduce((a, b) => a + b, 0);
    return taps.map((tap) => tap / sum);
  });
}

/**
 * Changes the number of samples per second. Just leaving samples out would fold every sound
 * above 8 kHz back into the voice, so a windowed-sinc low-pass filter takes those away first.
 */
export function resampler(from: number, to = RATE): Filter {
  if (from === to) return (block) => block;
  const shared = divisor(from, to);
  const [up, down] = [to / shared, from / shared];
  const half = Math.ceil(21 * Math.max(1, from / to));
  const table = lowPassTable(up, half, 0.47 * Math.min(1, to / from));
  let kept = new Float32Array(half);
  // Where the next output sample lies, in steps of 1/up of an input sample from the start of `kept`.
  let at = (half - 1) * up;
  return (block) => {
    const input = new Float32Array(kept.length + block.length);
    input.set(kept);
    input.set(block, kept.length);
    const output: number[] = [];
    for (; Math.floor(at / up) + half < input.length; at += down) {
      const start = Math.floor(at / up) - half + 1;
      const taps = table[at % up] as Float32Array;
      let sum = 0;
      for (let k = 0; k < taps.length; k += 1) sum += (input[start + k] as number) * (taps[k] as number);
      output.push(sum);
    }
    const used = Math.floor(at / up) - half + 1;
    kept = input.slice(used);
    at -= used * up;
    return Float32Array.from(output);
  };
}

const SILENCE_DB = -100;

/** How loud it is, in decibels below the loudest possible sound: speech is near -25, silence -100. */
export function level(block: Float32Array): number {
  if (!block.length) return SILENCE_DB;
  const power = block.reduce((sum, x) => sum + x * x, 0) / block.length;
  return power > 0 ? Math.max(SILENCE_DB, 10 * Math.log10(power)) : SILENCE_DB;
}

const LOUDNESS_DB = -20;
const MOST_GAIN = 8;
const LOUDEST_SAMPLE = 0.9;

/** Brings a turn to an even loudness, without pushing any part of it over the edge. */
export function evenOut(turn: Float32Array): Float32Array {
  const peak = turn.reduce((most, x) => Math.max(most, Math.abs(x)), 0);
  if (!peak) return turn;
  const gain = Math.min(10 ** ((LOUDNESS_DB - level(turn)) / 20), MOST_GAIN, LOUDEST_SAMPLE / peak);
  return turn.map((x) => x * gain);
}

/** 16-bit samples, little-endian, as the server takes them. */
export function toPcm16(sound: Float32Array): ArrayBuffer {
  const view = new DataView(new ArrayBuffer(sound.length * 2));
  sound.forEach((x, i) => view.setInt16(i * 2, Math.round(Math.max(-1, Math.min(1, x)) * 32_767), true));
  return view.buffer;
}
