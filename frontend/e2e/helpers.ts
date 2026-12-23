import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test as base } from "@playwright/test";

/** Every test fails if the page logs an error or asks another host for anything. */
export const test = base.extend<{ cleanPage: void }>({
  cleanPage: [
    async ({ page, baseURL }, use) => {
      const problems: string[] = [];
      page.on("console", (m) => m.type() === "error" && problems.push(`console: ${m.text()}`));
      page.on("pageerror", (e) => problems.push(`error: ${e.message}`));
      page.on("request", (r) => {
        const url = new URL(r.url());
        const local = url.origin === baseURL || ["data:", "blob:"].includes(url.protocol);
        if (!local) problems.push(`request to another host: ${r.url()}`);
      });
      await use();
      expect(problems).toEqual([]);
    },
    { auto: true },
  ],
});

export { expect };

export const LANGUAGES = [
  { name: "English", reply: "Tomorrow evening", font: "Inter" },
  { name: "हिन्दी", reply: "कल शाम", font: "Noto Sans Devanagari" },
  { name: "Hinglish", reply: "kal shaam", font: "Inter" },
  { name: "தமிழ்", reply: "நாளை மாலை", font: "Noto Sans Tamil" },
];

export async function expectNoSidewaysScroll(page: Page) {
  const extra = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(extra, "pixels wider than the screen").toBe(0);
}

export async function expectAccessible(page: Page) {
  const { violations } = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"])
    .analyze();
  const summary = violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
  expect(summary).toEqual([]);
}
