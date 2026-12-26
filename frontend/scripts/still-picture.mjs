// Draws the finished moment of both 3D scenes and saves them as the pictures that people see
// before, or instead of, the animation. Run it again after changing a scene or a colour, with
// the dev server up. It uses the Chrome of this computer:
//   node scripts/still-picture.mjs http://localhost:5173
import { writeFile } from "node:fs/promises";
import { chromium } from "@playwright/test";

const MAP = { from: "journey/scene.ts", make: "createScene", width: 1120, height: 1120 };
const PICTURES = [
  { ...MAP, to: "journey/still.webp", theme: "light" },
  { ...MAP, to: "journey/still-dark.webp", theme: "dark" },
  {
    from: "record/parcel.ts",
    make: "createParcel",
    to: "record/parcel.webp",
    width: 1000,
    height: 860,
    theme: "light",
  },
];
const HOME = "src/pages/landing";

const browser = await chromium.launch({
  channel: process.env.CI ? undefined : "chrome",
  args: ["--enable-unsafe-swiftshader"],
});
const page = await browser.newPage({ viewport: { width: 1200, height: 1200 }, reducedMotion: "reduce" });
await page.goto(process.argv[2]);
for (const { from, make, to, width, height, theme } of PICTURES) {
  const picture = await page.evaluate(
    async ([module, name, w, h, look]) => {
      document.documentElement.dataset.theme = look;
      const canvas = document.createElement("canvas");
      canvas.style.cssText = `position:fixed;inset:0;width:${w}px;height:${h}px`;
      document.body.append(canvas);
      await document.fonts.ready; // the parcel's label is written with the page's fonts
      const scene = (await import(module))[name](canvas);
      scene.drawFinished();
      const url = canvas.toDataURL("image/webp", 0.86);
      scene.dispose();
      canvas.remove();
      return url;
    },
    [`/${HOME}/${from}`, make, width, height, theme],
  );
  const bytes = Buffer.from(picture.split(",")[1], "base64");
  await writeFile(`${HOME}/${to}`, bytes);
  console.log(to, bytes.length, "bytes");
}
await browser.close();
