// Checks the built files: how much code a first visit downloads, and what must not ship.
import { readdir, readFile } from "node:fs/promises";
import { gzipSync } from "node:zlib";

const FIRST_LOAD_LIMIT = 200_000;

const manifest = JSON.parse(await readFile("dist/.vite/manifest.json", "utf8"));
const compressed = async (file) => gzipSync(await readFile(`dist/${file}`)).length;

/** A chunk and everything it imports straight away. Late imports are listed separately in the manifest. */
function withImports(key, seen = new Set()) {
  if (seen.has(key)) return seen;
  seen.add(key);
  for (const next of manifest[key].imports ?? []) withImports(next, seen);
  return seen;
}

const first = withImports("index.html");
let firstLoad = 0;
for (const key of first) firstLoad += await compressed(manifest[key].file);
console.log(
  `First load: ${(firstLoad / 1000).toFixed(1)} kB of compressed JavaScript (limit ${FIRST_LOAD_LIMIT / 1000})`,
);

const problems = [];
if (firstLoad > FIRST_LOAD_LIMIT) problems.push("The first load is over the limit.");

const scene = Object.keys(manifest).find((key) => key.endsWith("journey/scene.ts"));
if (!scene || first.has(scene)) problems.push("The 3D scene must be a separate file that loads late.");
else console.log(`3D scene, loaded late: ${((await compressed(manifest[scene].file)) / 1000).toFixed(1)} kB`);

const call = Object.keys(manifest).find((key) => key.endsWith("voice/CallPanel.tsx"));
if (!call || first.has(call)) problems.push("The part for calls must be a separate file that loads late.");
else console.log(`Call, loaded when it rings: ${((await compressed(manifest[call].file)) / 1000).toFixed(1)} kB`);

for (const file of await readdir("dist/assets")) {
  if (!file.endsWith(".js")) continue;
  const code = await readFile(`dist/assets/${file}`, "utf8");
  if (code.includes("SAMPLE-01")) problems.push(`The component gallery is in ${file}. It is for development only.`);
}

const html = await readFile("dist/index.html", "utf8");
if (/<script(?![^>]*\bsrc=)|<style|\sstyle=|\son\w+=/i.test(html))
  problems.push("index.html has inline code or styles.");
if (html.includes("%VITE_")) problems.push("index.html has an address that was not filled in.");

for (const problem of problems) console.error(problem);
process.exit(problems.length ? 1 : 0);
