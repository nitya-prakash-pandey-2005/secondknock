import { describe, expect, it } from "vitest";
import { END, momentAt, STAGES, STORY, STORY_LANGUAGES, YES_AT } from "./story";

describe("the example case", () => {
  it("starts with a failed delivery and nothing said", () => {
    expect(momentAt(0)).toEqual({ messages: 0, isWriting: false, asks: false, booked: false, stage: 0 });
  });
  it("is booked only after the customer has said yes", () => {
    for (let t = 0; t < YES_AT; t += 0.05) expect(momentAt(t).booked).toBe(false);
    expect(momentAt(YES_AT)).toMatchObject({ messages: 4, booked: false });
    expect(momentAt(END)).toMatchObject({ messages: 5, booked: true, asks: false, isWriting: false });
  });
  it("offers the answer while the question is open, and not before or after", () => {
    const open = Array.from({ length: END * 10 + 1 }, (_, i) => i / 10).filter((t) => momentAt(t).asks);
    expect(open.length).toBeGreaterThan(20);
    expect(open.every((t) => momentAt(t).messages === 3)).toBe(true);
  });
  it("goes through the four parts in order", () => {
    const seen = Array.from({ length: END * 10 + 1 }, (_, i) => momentAt(i / 10).stage);
    expect(seen).toEqual([...seen].sort((a, b) => a - b));
    expect([...new Set(seen)]).toEqual(STAGES.map((_, i) => i));
  });
  it("is told in full in every language", () => {
    for (const { id } of STORY_LANGUAGES) expect(STORY[id].filter(Boolean)).toHaveLength(5);
  });
});
