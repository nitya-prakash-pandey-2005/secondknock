import { describe, expect, it } from "vitest";
import { qualityOf } from "./quality";
import { level, RATE } from "./signal";
import { join, mix, noise, pieces, silence, tone, voice } from "./sounds";
import { type Turn, TurnFinder } from "./turns";

/** Every turn that is found, and when. The room is known for two seconds before, as in a call. */
function turnsIn(sound: Float32Array, { room = noise(RATE, 2, -60, 9), size = 341, clipped = 0 } = {}) {
  const finder = new TurnFinder();
  for (const piece of pieces(room, size)) finder.learn(piece);
  const found: { turn: Turn; at: number }[] = [];
  pieces(sound, size).forEach((piece, i) => {
    const turn = finder.hear(piece, clipped);
    if (turn) found.push({ turn, at: ((i + 1) * size) / RATE });
  });
  return found;
}
const inRoom = (db: number, ...parts: Float32Array[]) => {
  const sound = join(...parts);
  return mix(sound, noise(RATE, sound.length / RATE, db, 3));
};
const quiet = (length: number) => silence(RATE, length);

describe("a turn", () => {
  it.each([-70, -60, -50, -42, -36])("is found in a room of %i dB, once, with all of its sound", (room) => {
    const words = voice(RATE, 1.5);
    const found = turnsIn(inRoom(room, quiet(0.6), words, quiet(2)), { room: noise(RATE, 2, room, 9) });
    expect(found).toHaveLength(1);
    const { turn, at } = found[0]!;
    // It ends eight tenths of a second after the last word.
    expect(at).toBeGreaterThan(2.7);
    expect(at).toBeLessThan(3.1);
    const length = turn.sound.length / RATE;
    expect(length).toBeGreaterThan(1.45);
    expect(length).toBeLessThan(2.1);
    expect(qualityOf(turn)).toBe("good");
  });

  it("may have a pause for thinking in it", () => {
    const found = turnsIn(inRoom(-60, quiet(0.5), voice(RATE, 0.8), quiet(0.6), voice(RATE, 0.8), quiet(1.5)));
    expect(found).toHaveLength(1);
    expect(found[0]!.turn.sound.length / RATE).toBeGreaterThan(2.1);
  });

  it("can be as short as a yes", () => {
    const found = turnsIn(inRoom(-60, quiet(0.5), voice(RATE, 0.3), quiet(1.5)));
    expect(found.map(({ turn }) => qualityOf(turn))).toEqual(["good"]);
  });

  it("begins before the first loud moment, so no letter is lost", () => {
    const [found] = turnsIn(join(noise(RATE, 1, -60), voice(RATE, 1), noise(RATE, 1.5, -60)));
    const before = found!.turn.sound.slice(0, RATE / 10);
    expect(level(before)).toBeLessThan(-50);
  });

  it("does not depend on the size of the pieces", () => {
    const sound = inRoom(-55, quiet(0.5), voice(RATE, 1), quiet(1.5));
    const lengths = [128, 341, 1024].map((size) => turnsIn(sound, { size })[0]!.turn.sound.length);
    expect(new Set(lengths).size).toBe(1);
  });

  it("is cut off after 14 seconds", () => {
    const [first] = turnsIn(inRoom(-60, quiet(0.3), voice(RATE, 16), quiet(1)));
    expect(first!.turn.isCut).toBe(true);
    expect(first!.turn.sound.length / RATE).toBeCloseTo(14, 1);
    expect(qualityOf(first!.turn)).toBe("too_long");
  });
});

describe("no turn", () => {
  it("in silence, nor in the noise of a room", () => {
    expect(turnsIn(quiet(5), { room: quiet(2) })).toEqual([]);
    for (const db of [-60, -45, -30])
      expect(turnsIn(noise(RATE, 6, db, 5), { room: noise(RATE, 2, db, 6) }), `${db} dB`).toEqual([]);
  });

  it("while it only learns the room", () => {
    const finder = new TurnFinder();
    for (const piece of pieces(voice(RATE, 3), 320)) finder.learn(piece);
    expect(finder.isHearing).toBe(false);
  });

  it("for a click, and a knock is taken for noise", () => {
    const click = (length: number) => inRoom(-60, quiet(0.5), tone(RATE, length, 900, 0.8), quiet(1.5));
    expect(turnsIn(click(0.03))).toEqual([]);
    expect(turnsIn(click(0.09)).map(({ turn }) => qualityOf(turn))).toEqual(["noise"]);
  });

  it("for a fan that goes on in the middle: it becomes part of the room", () => {
    const fan = noise(RATE, 6, -35, 7);
    const found = turnsIn(join(noise(RATE, 1, -60), fan));
    expect(found.map(({ turn }) => qualityOf(turn))).toEqual(["noise"]);
    // And a voice above the fan is still heard.
    const words = turnsIn(join(noise(RATE, 1, -60), mix(join(quiet(4), voice(RATE, 1), quiet(1)), fan)));
    expect(words.map(({ turn }) => qualityOf(turn))).toEqual(["noise", "good"]);
  });
});

describe("a bad recording", () => {
  it("too loud for the microphone", () => {
    const sound = inRoom(-60, quiet(0.5), voice(RATE, 1), quiet(1.5));
    expect(turnsIn(sound, { clipped: 0.05 }).map(({ turn }) => qualityOf(turn))).toEqual(["clipped"]);
    expect(turnsIn(sound, { clipped: 0.001 }).map(({ turn }) => qualityOf(turn))).toEqual(["good"]);
  });

  it("too far away from the microphone", () => {
    const sound = inRoom(-75, quiet(0.5), voice(RATE, 1, -50), quiet(1.5));
    expect(turnsIn(sound).map(({ turn }) => qualityOf(turn))).toEqual(["too_quiet"]);
  });
});
