import { describe, expect, it } from "vitest";
import { LOOP_SECONDS, stageAt, STAGES } from "./stages";

describe("journey stages", () => {
  it("goes arrive, no answer, chat, second knock, in that order", () => {
    expect(STAGES.map((s) => s.id)).toEqual(["arrive", "no-answer", "chat", "second-knock"]);
  });
  it("starts with the parcel arriving and ends with the second knock", () => {
    expect(stageAt(0)).toBe(0);
    expect(stageAt(LOOP_SECONDS - 0.01)).toBe(3);
  });
  it("moves to the next stage exactly when the previous one ends", () => {
    const end = STAGES[0]?.seconds ?? 0;
    expect(stageAt(end - 0.01)).toBe(0);
    expect(stageAt(end)).toBe(1);
  });
  it("repeats", () => {
    expect(stageAt(LOOP_SECONDS + 0.5)).toBe(0);
  });
});
