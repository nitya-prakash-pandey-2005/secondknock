import { describe, expect, it } from "vitest";
import { langOf } from "./script";

describe("langOf", () => {
  it.each([
    ["कल शाम", "hi"],
    ["நாளை மாலை", "ta"],
    ["ok कल शाम", "hi"],
  ])("finds the script of %j", (text, lang) => expect(langOf(text)).toBe(lang));

  it.each(["kal shaam", "Tomorrow evening", "", "400021"])("leaves %j to the page language", (text) => {
    expect(langOf(text)).toBeUndefined();
  });
});
