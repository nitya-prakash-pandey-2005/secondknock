import { describe, expect, it } from "vitest";
import { evenOut, type Filter, highPass, level, RATE, resampler, toPcm16 } from "./signal";
import { join, pieces, seconds, silence, tone } from "./sounds";

/** How much louder or quieter a tone comes out, in decibels. The first tenth of a second settles. */
function change(filter: Filter, rate: number, pitch: number, rateAfter = rate) {
  const before = tone(rate, 1, pitch);
  return level(filter(before).slice(rateAfter / 10)) - level(before);
}

describe("the high-pass filter at 80 Hz", () => {
  it.each([16_000, 44_100, 48_000])("takes hum away and leaves the voice, at %i samples a second", (rate) => {
    expect(change(highPass(rate), rate, 20)).toBeLessThan(-23);
    expect(change(highPass(rate), rate, 80)).toBeCloseTo(-3, 0);
    expect(Math.abs(change(highPass(rate), rate, 200))).toBeLessThan(0.3);
    expect(Math.abs(change(highPass(rate), rate, 3_000))).toBeLessThan(0.1);
  });

  it("removes a constant offset", () => {
    const after = highPass(RATE)(new Float32Array(RATE).fill(0.4));
    expect(level(after.slice(RATE / 2))).toBeLessThan(-90);
  });
});

describe("resampling to 16 kHz", () => {
  it.each([48_000, 44_100, 32_000, 8_000])("keeps length and loudness of a voice from %i", (rate) => {
    const after = resampler(rate)(tone(rate, 1, 1_000));
    // The filter keeps the last moment back: less than 5 milliseconds.
    expect(Math.abs(after.length - RATE)).toBeLessThan(RATE * 0.005);
    for (const pitch of [200, 1_000, 3_000])
      expect(Math.abs(change(resampler(rate), rate, pitch, RATE))).toBeLessThan(0.1);
  });

  it("keeps the pitch", () => {
    const after = resampler(44_100)(tone(44_100, 1, 440)).slice(1_600);
    const crossings = after.reduce((n, x, i) => n + (i > 0 && (after[i - 1] as number) < 0 && x >= 0 ? 1 : 0), 0);
    expect(Math.abs(crossings / (after.length / RATE) - 440)).toBeLessThan(2);
  });

  it.each([
    [48_000, 9_000],
    [48_000, 15_000],
    [44_100, 9_000],
    [44_100, 21_000],
  ])("does not fold a tone above 8 kHz back into the voice (%i, %i Hz)", (rate, pitch) => {
    expect(change(resampler(rate), rate, pitch, RATE)).toBeLessThan(-60);
    // Without a filter, every third sample of a 9 kHz tone would be a tone of 7 kHz just as loud.
    const naive = tone(48_000, 1, 9_000).filter((_, i) => i % 3 === 0);
    expect(level(naive)).toBeGreaterThan(-10);
  });

  it("gives the same samples whatever the pieces are", () => {
    const sound = tone(44_100, 0.5, 700);
    const whole = resampler(44_100)(sound);
    const filter = resampler(44_100);
    const inPieces = join(...pieces(sound, 128).map(filter));
    expect(inPieces.length).toBe(whole.length);
    expect(Math.max(...inPieces.map((x, i) => Math.abs(x - (whole[i] as number))))).toBeLessThan(1e-6);
  });

  it("changes nothing at 16 kHz", () => {
    const sound = tone(RATE, 0.1, 500);
    expect(resampler(RATE)(sound)).toBe(sound);
  });
});

describe("loudness", () => {
  it("is measured in decibels", () => {
    expect(level(tone(RATE, 1, 100, 1))).toBeCloseTo(-3.01, 1);
    expect(level(silence(RATE, 1))).toBe(-100);
    expect(level(new Float32Array(0))).toBe(-100);
  });

  it("is evened out, but not without limit", () => {
    expect(level(evenOut(tone(RATE, 1, 200, 0.05)))).toBeCloseTo(-20, 0);
    expect(level(evenOut(tone(RATE, 1, 200, 1)))).toBeCloseTo(-20, 0);
    const faint = tone(RATE, 1, 200, 0.001);
    expect(level(evenOut(faint)) - level(faint)).toBeCloseTo(18, 0);
  });

  it("never pushes a loud syllable over the edge", () => {
    const turn = join(tone(RATE, 2, 200, 0.01), tone(RATE, 0.05, 200, 0.8));
    const after = evenOut(turn);
    expect(Math.max(...after)).toBeLessThanOrEqual(0.9001);
    expect(evenOut(silence(RATE, 0.1))).toEqual(silence(RATE, 0.1));
  });
});

it("writes 16-bit samples, lowest byte first", () => {
  const bytes = toPcm16(Float32Array.from([0, 1, -1, 0.5, 2, -2]));
  const view = new DataView(bytes);
  const read = Array.from({ length: 6 }, (_, i) => view.getInt16(i * 2, true));
  expect(read).toEqual([0, 32_767, -32_767, 16_384, 32_767, -32_767]);
  expect(toPcm16(seconds(RATE, 1, () => 0)).byteLength).toBe(32_000);
});
