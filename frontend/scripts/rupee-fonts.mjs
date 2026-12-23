// The Latin font files do not contain the rupee sign. This takes that one sign from the
// larger files and saves it, so nobody downloads 80 kB for a single character.
//   node scripts/rupee-fonts.mjs      (run again only when a font package changes)
import { mkdir, readFile, writeFile } from "node:fs/promises";
import subsetFont from "subset-font";

await mkdir("src/fonts", { recursive: true });
for (const font of ["inter", "space-grotesk"]) {
  const source = await readFile(`node_modules/@fontsource-variable/${font}/files/${font}-latin-ext-wght-normal.woff2`);
  const rupee = await subsetFont(source, "₹", { targetFormat: "woff2" });
  await writeFile(`src/fonts/${font}-rupee.woff2`, rupee);
  console.log(font, rupee.length, "bytes");
}
