/*
 * Pictures of film.html, one for each frame, straight into ffmpeg.
 *   node render.mjs still <out folder> <seconds> <seconds> ...      single pictures, to look at
 *   node render.mjs part <from frame> <to frame> <out.mp4>          a part of the film
 * Needs Chrome and ffmpeg (FFMPEG=path).
 */
import { spawn } from "node:child_process";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const FPS = 24;
const [mode, ...rest] = process.argv.slice(2);
const page = `${pathToFileURL(join(fileURLToPath(new URL(".", import.meta.url)), "film.html")).href}?passes=${process.env.PASSES ?? 10}&scale=${process.env.SCALE ?? 1}`;
const chrome = process.env.CHROME ?? "C:/Program Files/Google/Chrome/Application/chrome.exe";
const profile = mkdtempSync(join(tmpdir(), "film-"));
const browser = spawn(chrome, ["--headless=new", "--hide-scrollbars", "--no-first-run", "--disable-extensions", "--force-color-profile=srgb", "--allow-file-access-from-files", "--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist",
  "--remote-debugging-port=0", `--user-data-dir=${profile}`, "--window-size=1920,1080", "about:blank"], { stdio: ["ignore", "ignore", "pipe"] });

const address = await new Promise((resolve, reject) => {
  let log = "";
  browser.stderr.on("data", (data) => {
    log += data;
    const found = log.match(/ws:\/\/[^\s]+/);
    if (found) resolve(found[0]);
  });
  setTimeout(() => reject(new Error(`Chrome did not start: ${log}`)), 20_000).unref();
});
const port = new URL(address).port;
const target = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((x) => x.type === "page");
const socket = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve) => (socket.onopen = resolve));
const waiting = new Map();
let last = 0;
socket.onmessage = ({ data }) => {
  const message = JSON.parse(data);
  waiting.get(message.id)?.(message);
  waiting.delete(message.id);
};
const send = (method, params = {}) =>
  new Promise((resolve, reject) => {
    waiting.set(++last, (m) => (m.error ? reject(new Error(m.error.message)) : resolve(m.result)));
    socket.send(JSON.stringify({ id: last, method, params }));
  });
const run = async (expression) => {
  const { result, exceptionDetails } = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
  if (exceptionDetails) throw new Error(exceptionDetails.exception?.description ?? exceptionDetails.text);
  return result.value;
};

await send("Page.enable");
await send("Emulation.setDeviceMetricsOverride", { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });
await send("Page.addScriptToEvaluateOnNewDocument", { source: "window.isRendering = true" });
await send("Page.navigate", { url: page });
// The page itself waits for every font and picture before it offers seek().
for (let n = 0; !(await run("typeof window.seek === 'function'")); n++) {
  const failed = (await run("window.failed ?? ''")) || (n > 600 && "The film did not start.");
  if (failed) throw new Error(failed);
  await new Promise((r) => setTimeout(r, 100));
}
const shot = async (seconds, format, quality) => {
  await run(`seek(${seconds}); new Promise((r) => requestAnimationFrame(() => r(true)))`);
  return Buffer.from((await send("Page.captureScreenshot", { format, quality, optimizeForSpeed: true })).data, "base64");
};

if (mode === "still") {
  const [folder, ...times] = rest;
  for (const at of times) writeFileSync(join(folder, `${Number(at).toFixed(2).padStart(6, "0")}.jpg`), await shot(Number(at), "jpeg", 90));
} else {
  const [from, to, file] = [Number(rest[0]), Number(rest[1]), rest[2]];
  const ffmpeg = spawn(process.env.FFMPEG ?? "ffmpeg", ["-v", "error", "-y", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", String(FPS), "-i", "-",
    "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", "-threads", "2", file], { stdio: ["pipe", "inherit", "inherit"] });
  const start = Date.now();
  for (let n = from; n < to; n++) {
    if (!ffmpeg.stdin.write(await shot(n / FPS, "jpeg", 95))) await new Promise((r) => ffmpeg.stdin.once("drain", r));
    if ((n - from) % 300 === 299) console.log(`${file}: ${n - from + 1} of ${to - from}, ${((Date.now() - start) / (n - from + 1)).toFixed(0)} ms each`);
  }
  ffmpeg.stdin.end();
  const code = await new Promise((r) => ffmpeg.on("close", r));
  if (code) process.exitCode = code;
}
await send("Browser.close").catch(() => {});
await new Promise((r) => setTimeout(r, 600));
browser.kill();
rmSync(profile, { recursive: true, force: true, maxRetries: 5 });
process.exit();
