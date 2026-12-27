/*
 * Films the live site for the phone and the tablet on the table. The pictures are what the browser
 * showed, and their times are written beside them. One thing is changed: the demo data names a real
 * shop, and a film must not. It reads "Demo Store" here.
 *   SITE=https://your.server node film/record.mjs booking pincode stop english hindi tamil desk
 * Needs Chrome and the packages of the web app (npm ci in frontend).
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const { chromium } = createRequire(new URL("../frontend/package.json", import.meta.url))("@playwright/test");
const SITE = process.env.SITE;
if (!SITE) throw new Error("SITE names the server to film.");
const HERE = fileURLToPath(new URL("shots/", import.meta.url));

/** What the customer types, and a word of the answer to wait for. */
const TALKS = {
  booking: { language: "Hinglish", say: [["kal subah bhej do", /sahi/i], ["haan", /book ho/i]] },
  pincode: {
    language: "Hinglish",
    say: [["address galat hai", /address|pata/i], ["Flat 302, Shanti Heights, Andheri East, 400001", /400001/], ["400069", /400069.*\?/s]],
  },
  stop: { language: "Hinglish", say: [["refund milega kya?", /refund/i], ["STOP", /message nahi/i]] },
  english: { language: "English", say: [["tomorrow morning works", /\?/]] },
  hindi: { language: "हिन्दी", say: [["कल सुबह भेज दो", /\?/]] },
  tamil: { language: "தமிழ்", say: [["நாளை காலை அனுப்புங்க", /\?/]] },
};

const browser = await chromium.launch({
  executablePath: process.env.CHROME ?? "C:/Program Files/Google/Chrome/Application/chrome.exe",
});

/** Runs in the page before its own code. */
function rename() {
  const change = (node) => {
    if (node.nodeType === 3) {
      const text = node.nodeValue.replaceAll("Wakefit", "Demo Store");
      if (text !== node.nodeValue) node.nodeValue = text;
    } else for (const child of node.childNodes) change(child);
  };
  new MutationObserver((all) => all.forEach((m) => (m.type === "characterData" ? change(m.target) : m.addedNodes.forEach(change)))).observe(
    document, { childList: true, subtree: true, characterData: true });
}

async function film(page, name) {
  const folder = `${HERE}${name}`;
  mkdirSync(folder, { recursive: true });
  const cdp = await page.context().newCDPSession(page);
  const frames = [];
  const begin = Date.now();
  let running = true;
  let before = "";
  const loop = (async () => {
    while (running) {
      const at = (Date.now() - begin) / 1000;
      const { data } = await cdp.send("Page.captureScreenshot", { format: "jpeg", quality: 90 });
      if (data !== before) {
        const file = `${String(frames.length).padStart(3, "0")}.jpg`;
        writeFileSync(`${folder}/${file}`, Buffer.from(data, "base64"));
        frames.push({ file, at: Number(at.toFixed(2)) });
        before = data;
      }
      await new Promise((r) => setTimeout(r, 60));
    }
  })();
  const marks = {};
  return {
    mark: (what) => (marks[what] = Number(((Date.now() - begin) / 1000).toFixed(2))),
    async stop() {
      running = false;
      await loop;
      writeFileSync(`${folder}/frames.json`, JSON.stringify({ frames, marks }));
      console.log(name, frames.length, "pictures", JSON.stringify(marks));
    },
  };
}

/** The desk as a guest sees it: the newest conversation of the demo that ended with "haan". */
async function desk() {
  const context = await browser.newContext({ viewport: { width: 1280, height: 820 }, deviceScaleFactor: 2, colorScheme: "light", reducedMotion: "reduce" });
  await context.addInitScript(rename);
  const page = await context.newPage();
  await page.goto(`${SITE}/login`, { waitUntil: "networkidle" });
  await page.getByRole("button", { name: /guest/i }).first().click();
  const rows = page.locator("main a[href^='/desk/']");
  await rows.first().waitFor({ timeout: 60_000 });
  const href = await rows.evaluateAll((all) => all.find((a) => /demo/.test(a.innerText) && /haan/.test(a.innerText))?.getAttribute("href"));
  if (!href) throw new Error("The desk shows no booking of the demo. Record a booking first.");
  await page.goto(`${SITE}${href}`, { waitUntil: "networkidle" });
  await page.waitForTimeout(1500);
  await page.screenshot({ path: `${HERE}desk.jpg`, type: "jpeg", quality: 90 });
  await context.close();
}

for (const name of process.argv.slice(2)) {
  if (name === "desk") {
    await desk();
    continue;
  }
  const talk = TALKS[name];
  if (!talk) {
    console.log(`${name}: not a talk`);
    continue;
  }
  const context = await browser.newContext({ viewport: { width: 390, height: 800 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: "light", reducedMotion: "reduce" });
  await context.addInitScript(rename);
  const page = await context.newPage();
  await page.goto(`${SITE}/try`, { waitUntil: "networkidle" });
  await page.getByRole("radio", { name: talk.language, exact: true }).check();
  await page.getByRole("button", { name: "Start the conversation" }).click();
  const chat = page.getByRole("log", { name: "Your chat" });
  await chat.waitFor({ timeout: 60_000 });
  await page.waitForTimeout(2500);
  const recording = await film(page, name);
  await page.waitForTimeout(900);
  for (const [n, [text, answer]] of talk.say.entries()) {
    recording.mark(`type${n + 1}`);
    await page.getByLabel("Your message").pressSequentially(text, { delay: 60 });
    await page.waitForTimeout(250);
    const seen = await chat.innerText();
    await page.keyboard.press("Enter");
    recording.mark(`sent${n + 1}`);
    for (let wait = 0; wait < 240; wait++) {
      const now = await chat.innerText();
      if (now.length > seen.length + text.length + 12 && answer.test(now.slice(seen.length))) break;
      await page.waitForTimeout(150);
    }
    recording.mark(`answer${n + 1}`);
    await page.waitForTimeout(1500);
  }
  await recording.stop();
  writeFileSync(`${HERE}${name}/words.txt`, await chat.innerText());
  console.log(await chat.innerText(), "\n---");
  await context.close();
}
await browser.close();
