import { describe, expect, it } from "vitest";
import { safeNext } from "./session";

describe("safeNext", () => {
  it.each(["/desk/r1?reason=OTHER", "/metrics"])("goes back to %j", (next) => expect(safeNext(next)).toBe(next));

  it.each([
    null,
    "",
    "desk",
    "https://evil.example/desk",
    "//evil.example/desk",
    "/\\evil.example/desk",
    "/\t/evil.example",
    "javascript:alert(1)",
    "/login?next=/login",
  ])("does not follow %j", (next) => expect(safeNext(next)).toBe("/desk"));
});
