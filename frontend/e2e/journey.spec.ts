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
  await expect(example.getByText("Yes", { exact: true })).toBeVisible();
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
  await page.locator(".journey").scrollIntoViewIfNeeded();
  await page.getByRole("button", { name: "Play" }).click();
  await expect(page.locator(".story-result")).toBeHidden();
  await page.locator(".story-answer button").click({ timeout: 15_000 });
  await expect(page.locator(".story-result")).toBeVisible();
});

test("Play starts it, Pause stops it, and it rests while off screen", async ({ page }) => {
  await page.addInitScript(() => {
    const original = window.requestAnimationFrame.bind(window);
    const counter = window as unknown as { frames: number };
    counter.frames = 0;
    window.requestAnimationFrame = (callback) => {
      counter.frames += 1;
      return original(callback);
    };
  });
  const frames = () => page.evaluate(() => (window as unknown as { frames: number }).frames);
  const isMoving = async () => {
    const before = await frames();
    await page.waitForTimeout(700);
    return (await frames()) > before + 1;
  };
  await page.goto("/");
  await page.locator(".journey").scrollIntoViewIfNeeded();
  await page.getByRole("button", { name: "Play" }).click();
  await expect(page.locator(".journey-steps [data-on]")).toHaveCount(1);
  // It has to go on, but not at a certain speed: this machine draws without a graphics chip.
  const soFar = await frames();
  await expect.poll(frames).toBeGreaterThan(soFar + 1);

  await page.locator(".site-foot").scrollIntoViewIfNeeded();
  await expect.poll(isMoving).toBe(false);
  await page.locator(".journey").scrollIntoViewIfNeeded();
  await expect.poll(isMoving).toBe(true);

  await page.getByRole("button", { name: "Pause" }).click();
  await expect.poll(isMoving).toBe(false);
});
