import { existsSync, mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";
import { chromium, type Locator, type Page, test as atTheServer } from "@playwright/test";
import { busyDesk } from "./mock/busy";
import { caseList, expect, signIn, test } from "./screens";

/**
 * The two moving pictures of the README: a customer on a phone, and the desk. They are recorded when
 * the variable FRAMES names a folder. docs/media/source/README.md has the command.
 */
const { SITE, FRAMES } = process.env;
/** The tests move the clock to noon. This one stays. */
const seconds = () => (performance.timeOrigin + performance.now()) / 1000;

async function film(page: Page, name: string, maxWidth: number, maxHeight: number) {
  const folder = `${FRAMES}/${name}`;
  mkdirSync(folder, { recursive: true });
  const cdp = await page.context().newCDPSession(page);
  const frames: { file: string; at: number; step: number }[] = [];
  let step = 0;
  cdp.on("Page.screencastFrame", ({ data, sessionId }) => {
    const file = `${String(frames.length).padStart(4, "0")}.png`;
    frames.push({ file, at: seconds(), step });
    writeFileSync(`${folder}/${file}`, Buffer.from(data, "base64"));
    cdp.send("Page.screencastFrameAck", { sessionId }).catch(() => {});
  });
  await cdp.send("Page.startScreencast", { format: "png", maxWidth, maxHeight });
  return {
    /** The same picture counts for the next step too, until something changes on the screen. */
    next() {
      step += 1;
      const file = frames.at(-1)?.file;
      if (file) frames.push({ file, at: seconds(), step });
    },
    async stop() {
      await page.waitForTimeout(700);
      await cdp.send("Page.stopScreencast");
      writeFileSync(`${folder}/frames.json`, JSON.stringify(frames));
    },
  };
}

atTheServer("a customer on a phone, with the real server", async () => {
  atTheServer.skip(!SITE, "SITE names the server that answers");
  atTheServer.setTimeout(240_000);
  // The window itself has the size and the sharpness. An emulated phone is filmed at half of it.
  const browser = await chromium.launch({
    args: ["--window-size=360,740", "--force-device-scale-factor=2", "--enable-unsafe-swiftshader"],
  });
  const page = await (await browser.newContext({ viewport: null })).newPage();
  // The pages of this folder, and the answers of the server. So a new look can be filmed before its release.
  await page.route(
    (url) => url.origin === SITE && !url.pathname.startsWith("/api"),
    async (route) => {
      const file = path.join("dist", new URL(route.request().url()).pathname);
      await route.fulfill({ path: path.extname(file) && existsSync(file) ? file : "dist/index.html" });
    },
  );
  await page.goto(`${SITE}/try`, { waitUntil: "networkidle" });
  await page.getByRole("radio", { name: "Hinglish" }).check();
  const recording = await film(page, "customer", 720, 1480);
  const chat = page.getByRole("log", { name: "Your chat" });
  const write = async (text: string) => {
    await page.getByLabel("Your message").pressSequentially(text, { delay: 55 });
    await page.waitForTimeout(350);
    await page.keyboard.press("Enter");
  };
  await page.waitForTimeout(900);
  await page.getByRole("button", { name: "Start the conversation" }).click();
  await chat.waitFor({ timeout: 60_000 });
  await page.waitForTimeout(2600);
  recording.next();
  await write("kal subah bhej do");
  await chat.getByText(/sahi/i).last().waitFor({ timeout: 60_000 });
  recording.next();
  await page.waitForTimeout(2600);
  await write("haan");
  await chat
    .getByText(/book ho/i)
    .last()
    .waitFor({ timeout: 90_000 });
  recording.next();
  await page.waitForTimeout(2200);
  await recording.stop();
  await browser.close();
});

test.describe("the desk, with the sample data of the tests", () => {
  test.use({ viewport: { width: 1240, height: 760 } });

  test("from the whole day to one receipt, and a person who takes over", async ({ page, mock }) => {
    test.setTimeout(120_000);
    const { conversations, overview } = busyDesk();
    Object.assign(mock, { conversations, overview });
    await signIn(page, "asha");
    await page.getByRole("heading", { name: /^What became of/ }).waitFor();
    await page.waitForTimeout(2500);
    // A pointer to follow with the eye. The real one is not part of a recording.
    await page.evaluate(() => {
      const dot = Object.assign(document.createElement("div"), { id: "pointer" });
      Object.assign(dot.style, {
        position: "fixed",
        left: "700px",
        top: "600px",
        width: "22px",
        height: "22px",
        margin: "-11px",
        borderRadius: "50%",
        background: "#ffb224",
        border: "3px solid #0b1733",
        zIndex: "9999",
        pointerEvents: "none",
        transition: "left .5s ease, top .5s ease",
      });
      document.body.append(dot);
    });
    const point = async (target: Locator) => {
      await target.scrollIntoViewIfNeeded();
      const box = await target.boundingBox();
      if (!box) throw new Error("There is nothing to point at.");
      await page.evaluate(
        ([left, top]) => Object.assign(document.getElementById("pointer")?.style ?? {}, { left, top }),
        [`${box.x + Math.min(box.width / 2, 120)}px`, `${box.y + box.height / 2}px`],
      );
      await page.waitForTimeout(650);
    };
    const press = async (target: Locator) => {
      await point(target);
      await target.click();
    };

    const recording = await film(page, "desk", 1240, 760);
    await page.waitForTimeout(1600);
    await press(page.getByRole("link", { name: "96 Booked", exact: true }));
    await page.getByText(/^Booked, since/).waitFor();
    await page.waitForTimeout(700);
    recording.next();
    await press(caseList(page).getByRole("link", { name: "Asha" }).first());
    await page.getByRole("heading", { name: "Decision receipts" }).waitFor();
    await page.waitForTimeout(2300);
    recording.next();
    await press(page.getByText("Evidence", { exact: true }).first());
    await page
      .getByRole("heading", { name: "Decision receipts" })
      .evaluate((heading) => heading.scrollIntoView({ block: "start", behavior: "smooth" }));
    await page.waitForTimeout(3200);
    await press(page.getByRole("link", { name: "Live desk" }));
    recording.next();
    await press(caseList(page).getByRole("link", { name: "Tanvi" }).first());
    await press(page.getByRole("button", { name: "Take over" }));
    await press(page.getByRole("button", { name: "Book a delivery day" }));
    await press(page.getByRole("group", { name: "Day" }).locator("label").nth(1));
    await press(page.getByRole("group", { name: "Time" }).locator("label").last());
    const reason = page.getByLabel("Reason for this change");
    await point(reason);
    await reason.selectOption("asked_in_chat");
    await press(page.getByRole("button", { name: /^Book / }));
    await expect(page.getByText("The courier has confirmed it")).toBeVisible();
    await page.waitForTimeout(1500);
    await recording.stop();
  });
});
