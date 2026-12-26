import { expect, expectAccessible, expectNoSidewaysScroll, LANGUAGES, test } from "./helpers";

test.beforeEach(async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
});

test("a visitor reads the page, tries the chat and the calculator", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Rebook failed deliveries over chat");
  await expect(page.getByRole("link", { name: "Try as customer" }).first()).toBeInViewport();
  await expect(page.getByRole("link", { name: "View the console" }).first()).toBeInViewport();

  const chat = page.getByRole("figure").filter({ hasText: "Example conversation" });
  for (const { name, reply } of LANGUAGES) {
    await page.getByRole("radio", { name }).check({ force: true });
    await expect(chat.getByText(reply, { exact: true })).toBeVisible();
    await expectNoSidewaysScroll(page);
  }

  const preview = page.locator("#console");
  await preview.getByRole("button", { name: "Needs a person" }).click();
  await expect(preview.getByRole("rowheader", { name: "Fatima Sheikh" })).toBeVisible();
  await expect(preview.getByRole("rowheader", { name: "Sunita Devi" })).toHaveCount(0);

  await page.getByLabel("Orders per month").fill("20000");
  await page.getByLabel("Failed deliveries", { exact: true }).fill("15");
  await page.getByLabel("Cost of one returned parcel").fill("150");
  await page.getByLabel("Failed deliveries you assume are rescued").fill("20");
  await expect(page.getByText("₹90,000").first()).toBeVisible();
  await expect(page.getByText("not a result we measured")).toBeVisible();
  await expectNoSidewaysScroll(page);
});

test("a link to the site has a picture, and every icon is there", async ({ page }) => {
  await page.goto("/");
  const picture = await page.locator('meta[property="og:image"]').getAttribute("content");
  expect(picture).toMatch(/\/social\.png$/);
  const icons = await page
    .locator('link[rel="icon"], link[rel="apple-touch-icon"]')
    .evaluateAll((links) => links.map((link) => (link as HTMLLinkElement).href));
  expect(icons).toHaveLength(2);
  for (const address of [picture ?? "", ...icons]) {
    const answer = await page.request.get(address);
    expect(answer.headers()["content-type"], address).toMatch(/^image\//);
  }
});

test("a phone can put the desk on its home screen", async ({ page, isMobile }) => {
  test.skip(isMobile, "The same file for both.");
  await page.goto("/");
  const cdp = await page.context().newCDPSession(page);
  // The browser itself reads the file here, under the security policy of the page.
  const { url, errors, data } = await cdp.send("Page.getAppManifest");
  expect(url).toMatch(/\/manifest\.webmanifest$/);
  expect(errors).toEqual([]);
  const { icons, start_url } = JSON.parse(data ?? "{}") as {
    start_url: string;
    icons: { src: string; sizes: string; type: string }[];
  };
  expect(start_url).toBe("/desk");
  for (const { src, sizes, type } of icons) {
    const answer = await page.request.get(src);
    expect(answer.headers()["content-type"], src).toContain(type);
    if (type !== "image/png") continue;
    const picture = await answer.body();
    expect(`${picture.readUInt32BE(16)}x${picture.readUInt32BE(20)}`, src).toBe(sizes);
  }
});

test("each language is drawn with our own font", async ({ page }) => {
  await page.goto("/");
  const cdp = await page.context().newCDPSession(page);
  await cdp.send("DOM.enable");
  await cdp.send("CSS.enable");
  for (const { name, font } of LANGUAGES) {
    await page.getByRole("radio", { name }).check({ force: true });
    await page.evaluate(() => document.fonts.ready);
    const { root } = await cdp.send("DOM.getDocument");
    const { nodeIds } = await cdp.send("DOM.querySelectorAll", { nodeId: root.nodeId, selector: ".bubble p" });
    expect(nodeIds.length).toBeGreaterThan(3);
    const used = new Set<string>();
    for (const nodeId of nodeIds) {
      const { fonts } = await cdp.send("CSS.getPlatformFontsForNode", { nodeId });
      for (const f of fonts) {
        expect(f.isCustomFont, `${f.familyName} comes from the visitor's computer`).toBe(true);
        used.add(f.familyName);
      }
    }
    expect(
      [...used].some((f) => f.startsWith(font)),
      `${name} uses ${[...used].join(", ")}`,
    ).toBe(true);
  }
});

test("everything works from the keyboard", async ({ page }) => {
  await page.goto("/");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to content" })).toBeFocused();
  await page.keyboard.press("Enter");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Try as customer" }).first()).toBeFocused();

  await page.getByRole("radio", { name: "English" }).focus();
  await page.keyboard.press("ArrowRight");
  await expect(page.getByRole("radio", { name: "हिन्दी" })).toBeChecked();
  await expect(page.getByText("कल शाम", { exact: true })).toBeVisible();

  await page.keyboard.press("Tab");
  await expect(page.getByLabel("Orders per month")).toBeFocused();
  for (const text of ["500", "10", "120", "50"]) {
    await page.keyboard.type(text);
    await page.keyboard.press("Tab");
  }
  // 500 x 10% = 50. Half of them is 25. 25 x 120 = 3,000.
  await expect(page.getByText("₹3,000").first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Back to the example" })).toBeFocused();
});

test("has no automatic accessibility findings in any language", async ({ page }) => {
  await page.goto("/");
  for (const { name } of LANGUAGES) {
    await page.getByRole("radio", { name }).check({ force: true });
    await expectAccessible(page);
  }
});

test("letters are not cut off in any language", async ({ page }) => {
  await page.goto("/");
  for (const { name } of LANGUAGES) {
    await page.getByRole("radio", { name }).check({ force: true });
    await page.evaluate(() => document.fonts.ready);
    const cut = await page.evaluate(() =>
      [...document.querySelectorAll<HTMLElement>("main *")]
        .filter((e) => !e.classList.contains("sr-only") && getComputedStyle(e).overflow !== "visible")
        .filter((e) => e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1)
        .map((e) => e.className || e.tagName),
    );
    expect(cut).toEqual([]);
  }
});
