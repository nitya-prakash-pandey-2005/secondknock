// Records two walks through the real app: a customer on a phone, and the same parcel at the desk.
// Every answer comes from the server in SITE. If DIST names a built website, its pages are used
// instead of those the server has, so that a new look can be recorded before its release.
//   SITE=https://... DIST=/repo/frontend/dist FRAMES=/frames node docs/media/source/walk.mjs
// walk.py puts the pictures together.
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";

const { chromium } = createRequire(fileURLToPath(new URL("../../../frontend/package.json", import.meta.url)))("@playwright/test");
const { SITE, DIST, FRAMES } = process.env;
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png", ".woff2": "font/woff2" };
const browser = await chromium.launch({ args: ["--use-gl=swiftshader", "--enable-unsafe-swiftshader"] });

async function open(name, width, height, scale, options = {}) {
  const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: scale, ...options });
  if (DIST) {
    await context.route((url) => url.origin === SITE && !url.pathname.startsWith("/api"), async (route) => {
      const path = join(DIST, new URL(route.request().url()).pathname);
      const file = extname(path) && existsSync(path) ? path : join(DIST, "index.html");
      await route.fulfill({ body: readFileSync(file), contentType: TYPES[extname(file)] ?? "application/octet-stream" });
    });
  }
  const page = await context.newPage();
  const folder = `${FRAMES}/${name}`;
  mkdirSync(folder, { recursive: true });
  const cdp = await context.newCDPSession(page);
  const frames = [];
  let step = 0;
  cdp.on("Page.screencastFrame", async ({ data, metadata, sessionId }) => {
    const file = `${String(frames.length).padStart(4, "0")}.png`;
    frames.push({ file, at: metadata.timestamp, step });
    writeFileSync(`${folder}/${file}`, Buffer.from(data, "base64"));
    await cdp.send("Page.screencastFrameAck", { sessionId }).catch(() => {});
  });
  return {
    page,
    film: () => cdp.send("Page.startScreencast", { format: "png", maxWidth: width * scale, maxHeight: height * scale }),
    next: () => (step += 1),
    async done() {
      await page.waitForTimeout(700);
      await cdp.send("Page.stopScreencast");
      writeFileSync(`${folder}/frames.json`, JSON.stringify(frames));
      console.log(name, frames.length, "pictures");
      await context.close();
    },
  };
}
const type = async (page, text) => {
  await page.getByLabel("Your message").pressSequentially(text, { delay: 55 });
  await page.waitForTimeout(350);
  await page.keyboard.press("Enter");
};

// 1. The customer
const phone = await open("customer", 360, 640, 2, { isMobile: true, hasTouch: true });
await phone.page.goto(`${SITE}/try`, { waitUntil: "networkidle" });
await phone.page.getByRole("radio", { name: "Hinglish" }).check();
await phone.film();
await phone.page.waitForTimeout(900);
await phone.page.getByRole("button", { name: "Start the conversation" }).click();
const log = phone.page.getByRole("log", { name: "Your chat" });
await log.waitFor();
await phone.page.waitForTimeout(2600);
phone.next();
await type(phone.page, "kal subah bhej do");
await log.getByText(/sahi/i).last().waitFor({ timeout: 60000 });
phone.next();
await phone.page.waitForTimeout(2600);
await type(phone.page, "haan");
await log.getByText(/book ho/i).last().waitFor({ timeout: 90000 });
phone.next();
await phone.page.waitForTimeout(2200);
const link = phone.page.getByRole("link", { name: "Watch it on the desk" });
const awb = new URL(await link.getAttribute("href"), SITE).searchParams.get("awb") ?? decodeURIComponent(await link.getAttribute("href")).match(/awb=([\w-]+)/)[1];
await phone.page.getByRole("region", { name: "What the courier sees" }).evaluate((node) => node.scrollIntoView({ behavior: "smooth", block: "start" }));
await phone.page.waitForTimeout(2600);
await phone.done();

// 2. The desk
const desk = await open("desk", 1240, 760, 1);
await desk.page.goto(`${SITE}/login`, { waitUntil: "networkidle" });
await desk.page.getByLabel("User name").fill("agent");
await desk.page.getByLabel("Password", { exact: true }).fill("second-knock-desk");
await desk.page.keyboard.press("Enter");
await desk.page.waitForURL(/desk/);
await desk.page.waitForTimeout(3500);
// A pointer to follow with the eye. The real one is not part of a recording.
await desk.page.evaluate(() => {
  const dot = Object.assign(document.createElement("div"), { id: "pointer" });
  Object.assign(dot.style, { position: "fixed", left: "620px", top: "420px", width: "22px", height: "22px", margin: "-11px", borderRadius: "50%", background: "#ffb224", border: "3px solid #0b1733", opacity: "0.92", zIndex: "9999", pointerEvents: "none", transition: "left .55s ease, top .55s ease" });
  document.body.append(dot);
});
const point = async (target) => {
  await target.scrollIntoViewIfNeeded();
  const box = await target.boundingBox();
  await desk.page.evaluate(([x, y]) => Object.assign(document.getElementById("pointer").style, { left: `${x}px`, top: `${y}px` }), [box.x + Math.min(box.width / 2, 160), box.y + box.height / 2]);
  await desk.page.waitForTimeout(750);
};
const scrollTo = async (target) => {
  await target.evaluate((node) => window.scrollTo({ top: node.getBoundingClientRect().top + scrollY - 84, behavior: "smooth" }));
  await desk.page.waitForTimeout(1500);
};
await desk.film();
await desk.page.waitForTimeout(1500);
const row = desk.page.locator(`a[href*="/desk/"]`).filter({ hasText: awb }).first();
await point(row);
await row.click();
await desk.page.getByText("Decision receipts").first().waitFor();
desk.next();
await desk.page.waitForTimeout(2200);
const receipts = desk.page.getByText("Decision receipts").first();
await scrollTo(receipts);
desk.next();
await desk.page.waitForTimeout(2800);
await desk.page.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" }));
await desk.page.waitForTimeout(900);
const take = desk.page.getByRole("button", { name: "Take over" }).first();
desk.next();
await point(take);
await take.click();
await desk.page.getByText("Act for the customer").first().waitFor();
await desk.page.waitForTimeout(2600);
await desk.done();
console.log("shipment", awb);
await browser.close();
