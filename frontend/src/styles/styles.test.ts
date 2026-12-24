import { readdirSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const files = readdirSync("src", { recursive: true, encoding: "utf8" })
  .filter((name) => name.endsWith(".css"))
  .map((name) => ({ name: name.replaceAll("\\", "/"), text: readFileSync(`src/${name}`, "utf8") }));
const all = files.map((f) => f.text).join("\n");

describe("the look is set in one place", () => {
  it("defines every setting that a page uses", () => {
    const code = readdirSync("src", { recursive: true, encoding: "utf8" }).filter((name) => /\.tsx?$/.test(name));
    const drawn = code.flatMap((name) => [...readFileSync(`src/${name}`, "utf8").matchAll(/\btoken\("(--[\w-]+)"/g)]);
    const defined = new Set([...all.matchAll(/(--[\w-]+)\s*:/g)].map((m) => m[1]));
    const missing = [...all.matchAll(/var\((--[\w-]+)/g), ...drawn]
      .map((m) => m[1])
      .filter((name) => !defined.has(name));
    expect([...new Set(missing)]).toEqual([]);
  });

  // The home page has pictures drawn in CSS, with a few colours of their own.
  it("keeps colours out of the pages of the app", () => {
    const strays = files
      .filter(({ name }) => !/tokens\.css|landing\.css/.test(name))
      .flatMap(({ name, text }) => (text.match(/#[0-9a-f]{3,8}\b|rgba?\(/gi) ?? []).map((c) => `${name}: ${c}`));
    expect(strays).toEqual([]);
  });
});
