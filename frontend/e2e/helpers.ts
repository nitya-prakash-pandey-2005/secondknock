import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test as base } from "@playwright/test";
import { moveClock, TO_NOON } from "./noon";

/** Every test fails if the page logs an error or asks another host for anything. */
export const test = base.extend<{ allowedProblems: RegExp | null; cleanPage: void }>({
  /** For a test that breaks something on purpose. */
  allowedProblems: [null, { option: true }],
  cleanPage: [
    async ({ page, baseURL, allowedProblems }, use) => {
      await page.addInitScript(moveClock, TO_NOON);
      const problems: string[] = [];
      page.on("console", (m) => {
        // The browser notes every refused or lost API call. The screens have to handle those.
        const isApi = m.location().url.startsWith(`${baseURL}/api/`);
        if (m.type() === "error" && !isApi) problems.push(`console: ${m.text()}`);
      });
      page.on("pageerror", (e) => problems.push(`error: ${e.message}`));
      page.on("request", (r) => {
        const url = new URL(r.url());
        const local = url.origin === baseURL || ["data:", "blob:"].includes(url.protocol);
        if (!local) problems.push(`request to another host: ${r.url()}`);
      });
      await use();
      expect(problems.filter((p) => !allowedProblems?.test(p))).toEqual([]);
    },
    { auto: true },
  ],
});

export { expect };

export const LANGUAGES = [
  { name: "English", reply: "Tomorrow evening", font: "Hanken Grotesk" },
  { name: "हिन्दी", reply: "कल शाम", font: "Noto Sans Devanagari" },
  { name: "Hinglish", reply: "kal shaam", font: "Hanken Grotesk" },
  { name: "தமிழ்", reply: "நாளை மாலை", font: "Noto Sans Tamil" },
];

export async function expectNoSidewaysScroll(page: Page) {
  const extra = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(extra, "pixels wider than the screen").toBe(0);
}

export async function expectAccessible(page: Page) {
  // A label that is still fading in is pale for a moment. What counts is the finished page.
  await page.evaluate(() =>
    Promise.all(
      document
        .getAnimations()
        .filter((a) => a.playState === "running" && a.effect?.getComputedTiming().endTime !== Infinity)
        .map((a) => a.finished.catch(() => undefined)),
    ),
  );
  const { violations } = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"])
    .analyze();
  const summary = violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
  expect(summary).toEqual([]);
}
