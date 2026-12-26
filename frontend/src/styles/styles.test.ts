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

  // The home page has two shadows of its own.
  it("keeps colours out of the pages of the app", () => {
    const strays = files
      .filter(({ name }) => !/tokens\.css|landing\.css/.test(name))
      .flatMap(({ name, text }) => (text.match(/#[0-9a-f]{3,8}\b|rgba?\(/gi) ?? []).map((c) => `${name}: ${c}`));
    expect(strays).toEqual([]);
  });
});

type Colours = Record<string, string>;

function readTheme(start: string): Colours {
  const text = readFileSync("src/styles/tokens.css", "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
  const from = text.indexOf(start);
  expect(from, start).toBeGreaterThanOrEqual(0);
  const block = text.slice(from, text.indexOf("\n}", from));
  return Object.fromEntries([...block.matchAll(/(--[\w-]+):\s*([^;]+);/g)].map((m) => [m[1], m[2]?.trim()]));
}
const light = readTheme(":root {");
const dark = readTheme(':root[data-theme="dark"]');

function valueOf(theme: Colours, name: string): string {
  const value = theme[name] ?? "";
  const other = /^var\((--[\w-]+)\)$/.exec(value)?.[1];
  return other ? valueOf(theme, other) : value;
}
/** Every colour in it. A gradient has more than one, and the text has to be readable on each. */
const stepsOf = (theme: Colours, name: string) => valueOf(theme, name).match(/#[0-9a-f]{6}\b/g) ?? [];

function brightness(colour: string) {
  const [r = 0, g = 0, b = 0] = [1, 3, 5]
    .map((i) => parseInt(colour.slice(i, i + 2), 16) / 255)
    .map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
/** The contrast of WCAG: 1 for the same colour, 21 for black on white. */
function contrast(one: string, other: string) {
  const [bright = 0, dim = 0] = [brightness(one), brightness(other)].sort((a, b) => b - a);
  return (bright + 0.05) / (dim + 0.05);
}

const SURFACES = ["--bg", "--surface", "--surface-2", "--well", "--solid", "--raised", "--hover"];
const SOFT = ["--accent-soft", "--good-soft", "--watch-soft", "--alert-soft", "--info-soft"];
const TEXT = 4.5;
const LARGE_OR_SHAPE = 3;

const PAIRS: [what: string[], on: string[], least: number][] = [
  [["--text", "--text-2", "--muted"], [...SURFACES, ...SOFT], TEXT],
  [["--accent", "--good", "--good-strong", "--watch", "--alert", "--info", "--special"], SURFACES, TEXT],
  [["--accent", "--accent-strong"], ["--accent-soft"], TEXT],
  [["--good"], ["--good-soft"], TEXT],
  [["--watch"], ["--watch-soft"], TEXT],
  [["--alert"], ["--alert-soft"], TEXT],
  [["--info"], ["--info-soft"], TEXT],
  [["--on-accent"], ["--fill", "--good-fill", "--alert-fill", "--grad-action"], TEXT],
  [["--on-accent-2"], ["--fill", "--grad-action"], TEXT],
  [["--on-frame", "--on-frame-2"], ["--frame", "--grad-bar"], TEXT],
  [["--on-knock"], ["--grad-knock", "--hue-sun"], TEXT],
  [["--deep-text", "--deep-muted"], ["--deep", "--deep-glow"], TEXT],
  [["--text"], ["--pen-1", "--pen-2", "--pen-3"], TEXT],
  [["--line-input"], SURFACES, LARGE_OR_SHAPE],
  [["--grad-word"], ["--bg", "--surface"], LARGE_OR_SHAPE],
  [["--grad-word-deep"], ["--deep"], LARGE_OR_SHAPE],
  [["--flow-main", "--flow-booked", "--flow-person"], ["--deep"], LARGE_OR_SHAPE],
  [["--bar", "--good-strong"], ["--surface"], LARGE_OR_SHAPE],
];

describe.each([
  ["light", light],
  ["dark", { ...light, ...dark }],
])("%s", (_, theme) => {
  it("is easy to read everywhere", () => {
    const weak = PAIRS.flatMap(([what, on, least]) =>
      what.flatMap((text) =>
        on.flatMap((back) => {
          const [front, behind] = [stepsOf(theme, text), stepsOf(theme, back)];
          if (!front.length || !behind.length) return [`${text} on ${back}: no colour`];
          const worst = Math.min(...front.flatMap((a) => behind.map((b) => contrast(a, b))));
          return worst < least ? [`${text} on ${back}: ${worst.toFixed(2)}, needs ${least}`] : [];
        }),
      ),
    );
    expect(weak).toEqual([]);
  });
});

it("the dark look has no setting that the light one does not know", () => {
  expect(Object.keys(dark).filter((name) => !(name in light))).toEqual([]);
});
