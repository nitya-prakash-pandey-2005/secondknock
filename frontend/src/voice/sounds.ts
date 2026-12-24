/** Made-up sounds for the tests. There is no recording of a person in this repository. */

export const seconds = (rate: number, length: number, sample: (t: number) => number) =>
  Float32Array.from({ length: Math.round(rate * length) }, (_, n) => sample(n / rate));

export const tone = (rate: number, length: number, pitch: number, height = 0.5) =>
  seconds(rate, length, (t) => height * Math.sin(2 * Math.PI * pitch * t));

export const silence = (rate: number, length: number) => new Float32Array(Math.round(rate * length));

/** The same "random" numbers in every run (mulberry32). */
export function random(seed: number) {
  let a = seed;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4_294_967_296;
  };
}

/** White noise of this loudness in decibels, as from a fan. */
export function noise(rate: number, length: number, db: number, seed = 1) {
  const next = random(seed);
  const height = Math.sqrt(3) * 10 ** (db / 20);
  return seconds(rate, length, () => height * (2 * next() - 1));
}

const VOWELS = [
  [730, 1090, 2440],
  [300, 2300, 3000],
  [570, 840, 2410],
  [440, 1020, 2240],
];

/**
 * Something like a voice: a pitch that moves, its overtones shaped like vowels, and four
 * syllables a second with gaps between them.
 */
export function voice(rate: number, length: number, db = -22) {
  const pitch = (t: number) => 130 + 25 * Math.sin(2 * Math.PI * 0.7 * t);
  let phase = 0;
  const raw = seconds(rate, length, (t) => {
    phase += (2 * Math.PI * pitch(t)) / rate;
    const vowel = VOWELS[Math.floor(t * 4) % VOWELS.length] as number[];
    const syllable = Math.max(0, Math.sin(Math.PI * ((t * 4) % 1))) ** 0.7;
    let sum = 0;
    for (let k = 1; k * pitch(t) < 3_800; k += 1) {
      const strength = vowel.reduce((s, f, i) => s + Math.exp(-(((k * pitch(t) - f) / 110) ** 2)) / (i + 1), 0.02);
      sum += strength * Math.sin(k * phase);
    }
    return syllable * sum;
  });
  const power = raw.reduce((s, x) => s + x * x, 0) / raw.length;
  const gain = 10 ** (db / 20) / Math.sqrt(power);
  return raw.map((x) => x * gain);
}

export const mix = (a: Float32Array, b: Float32Array) => a.map((x, i) => x + (b[i] ?? 0));

export function join(...parts: Float32Array[]) {
  const all = new Float32Array(parts.reduce((n, p) => n + p.length, 0));
  let at = 0;
  for (const part of parts) {
    all.set(part, at);
    at += part.length;
  }
  return all;
}

/** Cuts a sound into the pieces in which a microphone delivers it. */
export const pieces = (sound: Float32Array, size: number) =>
  Array.from({ length: Math.ceil(sound.length / size) }, (_, i) => sound.slice(i * size, (i + 1) * size));
