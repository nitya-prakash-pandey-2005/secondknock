// Draws one moment of the 3D journey and saves it as the picture that people see before, or
// instead of, the animation. Run it again after changing the scene, with the dev server up:
//   node scripts/still-picture.mjs http://localhost:5174 13.4
import { writeFile } from "node:fs/promises";
import { chromium } from "@playwright/test";

const [address, seconds] = process.argv.slice(2);
const browser = await chromium.launch({ args: ["--enable-unsafe-swiftshader"] });
const page = await browser.newPage({ viewport: { width: 1000, height: 800 } });
await page.goto(address);
const picture = await page.evaluate(async (at) => {
  const { createScene } = await import("/src/pages/landing/journey/scene.ts");
  const canvas = document.createElement("canvas");
  canvas.style.cssText = "position:fixed;inset:0;width:960px;height:720px";
  document.body.append(canvas);
  const scene = createScene(canvas, { onStage: () => {} });
  scene.drawAt(at);
  return canvas.toDataURL("image/webp", 0.86);
}, Number(seconds));
await browser.close();
const bytes = Buffer.from(picture.split(",")[1], "base64");
await writeFile("src/pages/landing/journey/still.webp", bytes);
console.log("still.webp", bytes.length, "bytes");
