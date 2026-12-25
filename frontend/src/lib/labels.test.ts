// @vitest-environment node
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { TONE_SAMPLES } from "./labels";

const sentences = readFileSync("../backend/src/secondknock/replies/templates/en.toml", "utf8");
const [neutral = "", warm = ""] = sentences.split("[warm]");

/** The approved sentence of the server, with the day of the example. */
function booked(table: string) {
  const sentence = /^done_reattempt = "(.+)"$/m.exec(table)?.[1];
  return sentence?.replace("{date}", "Friday, 25 December").replace("{slot}", "evening");
}

describe("the examples on the Settings page", () => {
  it("are what a customer really reads", () => {
    expect(TONE_SAMPLES).toEqual({ neutral: booked(neutral), warm: booked(warm) });
  });
});
