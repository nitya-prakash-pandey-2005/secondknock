// Takes a picture of every screen at phone and desktop width, for people to look at.
//   node scripts/screenshots.mjs http://localhost:4173 <folder>
import { chromium } from "@playwright/test";

const [address, folder] = process.argv.slice(2);
const SIZES = { 390: 844, 1440: 900 };
const LANGUAGES = { english: "English", hindi: "हिन्दी", hinglish: "Hinglish", tamil: "தமிழ்" };

const browser = await chromium.launch({ args: ["--enable-unsafe-swiftshader"] });
for (const [width, height] of Object.entries(SIZES)) {
  const page = await browser.newPage({
    viewport: { width: Number(width), height },
    deviceScaleFactor: width === "390" ? 2 : 1,
    reducedMotion: "reduce",
  });
  const save = (target, name) => target.screenshot({ path: `${folder}/${name}-${width}.png` });

  await page.goto(address);
  await page.evaluate(() => document.fonts.ready);
  await save(page, "landing-top");
  for (const [file, name] of Object.entries(LANGUAGES)) {
    await page.getByRole("radio", { name }).check({ force: true });
    await page.evaluate(() => document.fonts.ready);
    await save(page.locator("#chat"), `chat-${file}`);
  }
  await page.getByRole("radio", { name: "English" }).check({ force: true });
  await page.getByRole("button", { name: "Fill in round numbers" }).click();
  await page.screenshot({ path: `${folder}/landing-full-${width}.png`, fullPage: true });

  await page.goto(`${address}/desk`);
  await save(page, "desk");
  await page.close();
}
await browser.close();
