import type { Page } from "@playwright/test";
import { caseList, expect, expectAccessible, expectNoSidewaysScroll, signIn, test } from "./screens";

const theme = (page: Page) => page.evaluate(() => document.documentElement.dataset.theme);
/** What a visitor who chose the dark look left behind on an earlier visit. */
const chooseDark = (page: Page) => page.addInitScript(() => localStorage.setItem("secondknock:theme", "dark"));
const toDark = (page: Page) => page.getByRole("button", { name: "Switch to dark mode" });
const toLight = (page: Page) => page.getByRole("button", { name: "Switch to light mode" });

test("a first visit is light, and a choice stays", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/");
  await expect(toDark(page)).toBeVisible();
  expect(await theme(page)).toBe("light");

  await toDark(page).click();
  await expect(toLight(page)).toBeVisible();
  expect(await theme(page)).toBe("dark");
  const bar = page.locator('meta[name="theme-color"]');
  await expect(bar).toHaveAttribute("content", "#07130c");

  // The choice counts on every page and after a reload.
  await page.goto("/login");
  await expect(toLight(page)).toBeVisible();
  await page.goto("/try");
  expect(await theme(page)).toBe("dark");
  await toLight(page).click();
  await expect.poll(() => theme(page)).toBe("light");
  await page.reload();
  expect(await theme(page)).toBe("light");
});

test("the dark look is there before the app has loaded", async ({ page }) => {
  await chooseDark(page);
  await page.route(/assets\/index-.*\.js/, () => undefined); // never answered
  await page.goto("/", { waitUntil: "commit" });
  await expect.poll(() => theme(page)).toBe("dark");
  await expect
    .poll(() => page.evaluate(() => getComputedStyle(document.documentElement).backgroundColor))
    .toBe("rgb(7, 19, 12)"); // --bg of the dark theme in tokens.css
  await page.unrouteAll({ behavior: "ignoreErrors" });
});

test.describe("in the dark", () => {
  test.use({ contextOptions: { reducedMotion: "reduce" } });

  test("every page has no automatic accessibility findings and fits", async ({ page, isMobile }) => {
    test.slow();
    await chooseDark(page);
    const check = async () => {
      await expectNoSidewaysScroll(page);
      await expectAccessible(page);
    };
    await page.goto("/");
    await expect(page.getByRole("img", { name: /Map of India/ })).toBeVisible();
    await check();
    await page.goto("/login");
    await expect(page.getByRole("button", { name: "Continue as a guest" })).toBeVisible();
    await check();
    await page.goto("/try");
    await check();
    await page.getByRole("button", { name: "Start the conversation" }).click();
    await page.getByLabel("Your message").fill("Tomorrow evening");
    await page.getByRole("button", { name: "Send" }).click();
    await page.getByText("Is this correct?").waitFor();
    await check();
    await signIn(page, "asha");
    for (const path of ["/desk", "/metrics", "/quality", "/settings"]) {
      await page.goto(path);
      await expect(page.getByRole("main").getByText("Loading")).toHaveCount(0);
      await check();
    }
    await page.goto("/desk");
    await caseList(page).getByRole("link").first().click();
    await expect(page.getByRole("log")).toBeVisible();
    await check();
    if (isMobile) {
      await page.getByRole("radio", { name: /Case and receipts/ }).check({ force: true });
      await check();
    }
  });
});
