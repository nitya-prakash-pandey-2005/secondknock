// The drawn pictures of the README, light and dark, the icons for phones, and the picture for shared links.
//   docker compose -f compose.dev.yaml run --rm web sh -c "npm ci && node ../docs/media/source/pictures.mjs"
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const { chromium } = createRequire(here("../../../frontend/package.json"))("@playwright/test");
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 860, height: 600 }, deviceScaleFactor: 2 });
for (const picture of ["problem", "path"]) {
  for (const theme of ["light", "dark"]) {
    await page.goto(`file://${here("pictures.html")}?${picture}&${theme}`);
    await page.evaluate(() => document.fonts.ready);
    await page.locator(`#${picture}`).screenshot({ path: here(`../${picture}-${theme}.png`) });
  }
}
const card = await browser.newPage({ viewport: { width: 1200, height: 630 } });
await card.goto(`file://${here("pictures.html")}?social`);
await card.evaluate(() => document.fonts.ready);
await card.locator("#social").screenshot({ path: here("../../../frontend/public/social.png") });
// A phone cuts its own corners, so a picture for its home screen has none and no transparent part. Some
// phones cut a circle, so the mark stays inside the middle 80 percent. Apple cuts less, so there it is larger.
const mark = readFileSync(here("logo/icon.webp"), "base64");
for (const [name, size, zoom] of [["apple-touch-icon", 180, 1.2], ["icon-192", 192, 1], ["icon-512", 512, 1]]) {
  const icon = await browser.newPage({ viewport: { width: size, height: size } });
  await icon.setContent(`<body style="margin:0;overflow:hidden"><img style="display:block;width:100vw;scale:${zoom}" src="data:image/webp;base64,${mark}">`);
  await icon.screenshot({ path: here(`../../../frontend/public/${name}.png`) });
}
await browser.close();
