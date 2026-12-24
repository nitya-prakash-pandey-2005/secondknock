import type { Page } from "@playwright/test";
import { expect, test } from "./helpers";

/** Collects requests for the 3D code. */
function sceneRequests(page: Page) {
  const found: string[] = [];
  page.on("request", (r) => /\/scene-[^/]+\.js$/.test(r.url()) && found.push(r.url()));
  return found;
}

/** Makes the test browser, which has no graphics chip, answer like a phone that has one. */
async function pretendCapable(page: Page) {
  await page.addInitScript(() => {
    const original = WebGL2RenderingContext.prototype.getParameter;
    WebGL2RenderingContext.prototype.getParameter = function (this: WebGL2RenderingContext, name: number) {
      const UNMASKED_RENDERER = 0x9246;
      return name === UNMASKED_RENDERER ? "Adreno (TM) 619" : (original.call(this, name) as unknown);
    };
    Object.defineProperty(navigator, "hardwareConcurrency", { value: 8 });
    Object.defineProperty(navigator, "deviceMemory", { value: 8 });
  });
}

const settle = (page: Page) => page.waitForTimeout(3500);
const still = (page: Page) => page.getByRole("img", { name: /Map of India/ });

test("a capable device loads the 3D part by itself, after the page has loaded", async ({ page }) => {
  const requests = sceneRequests(page);
  await pretendCapable(page);
  let beforeLoad = -1;
  page.once("load", () => (beforeLoad = requests.length));
  await page.goto("/");
  await page.locator(".journey").scrollIntoViewIfNeeded();
  await expect.poll(() => requests.length).toBe(1);
  expect(beforeLoad).toBe(0);
});

test("a device that draws with its processor keeps the still picture", async ({ page }) => {
  const requests = sceneRequests(page);
  await page.goto("/");
  await page.locator(".journey").scrollIntoViewIfNeeded();
  await expect(page.getByRole("button", { name: "Play" })).toBeVisible();
  await settle(page);
  expect(requests).toEqual([]);
  await expect(still(page)).toBeVisible();
});

test("reduced motion keeps the still picture and downloads no 3D code", async ({ page }) => {
  const requests = sceneRequests(page);
  await pretendCapable(page);
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  await page.locator(".journey").scrollIntoViewIfNeeded();
  await settle(page);
  expect(requests).toEqual([]);
  await expect(still(page)).toBeVisible();
  // The finished case is there to read, in every language of the example.
  const example = page.locator(".story");
  await expect(example.getByText("Booked and checked")).toBeVisible();
  await example.getByRole("button", { name: "English" }).click();
  await expect(example.getByText("Customer: Yes", { exact: true })).toBeVisible();
});

test("a browser without WebGL shows the picture and offers no Play button", async ({ page }) => {
  const requests = sceneRequests(page);
  await page.addInitScript(() => {
    HTMLCanvasElement.prototype.getContext = () => null;
  });
  await page.goto("/");
  await page.locator(".journey").scrollIntoViewIfNeeded();
  await settle(page);
  await expect(still(page)).toBeVisible();
  await expect(page.getByRole("button", { name: "Play" })).toHaveCount(0);
  expect(requests).toEqual([]);
});

test("the visitor may say yes in the example, and then it is booked", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Play" }).click();
  await page.locator(".story").scrollIntoViewIfNeeded();
  await expect(page.locator(".story-result")).toBeHidden();
  await page.locator(".story-answer button").click({ timeout: 15_000 });
  await expect(page.locator(".story-result")).toBeVisible();
});

test("Play tells the story, and it waits while it is off screen or paused", async ({ page }) => {
  const messages = page.locator(".story-chat li[data-from]");
  const requests = sceneRequests(page);
  await page.goto("/");
  await page.locator(".story").scrollIntoViewIfNeeded();
  await page.getByRole("button", { name: "Play" }).click();
  await page.locator(".story").scrollIntoViewIfNeeded();
  await expect(messages).toHaveCount(1);

  await page.locator(".site-foot").scrollIntoViewIfNeeded();
  await page.waitForTimeout(500);
  const before = await messages.count();
  // The longest wait between two messages is 4.4 seconds.
  await page.waitForTimeout(4600);
  expect(await messages.count()).toBe(before);

  await page.locator(".story").scrollIntoViewIfNeeded();
  await expect.poll(() => messages.count(), { timeout: 10_000 }).toBeGreaterThan(before);
  await page.getByRole("button", { name: "Pause" }).click();
  const paused = await messages.count();
  await page.waitForTimeout(4600);
  expect(await messages.count()).toBe(paused);
  // This browser has no graphics chip, so the still picture stays and no 3D code comes.
  await expect(still(page)).toBeVisible();
  expect(requests).toEqual([]);
});
