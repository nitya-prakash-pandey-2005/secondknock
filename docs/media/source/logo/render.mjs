// The mark in 3D: node docs/media/source/logo/render.mjs <folder for the PNG files> [name ...]
// It needs `npm ci` in frontend/, a graphics card, and Chrome: set CHROME if it is somewhere else.
import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";

const here = (name) => new URL(name, import.meta.url);
const { base, ...shots } = JSON.parse(readFileSync(here("shots.json"), "utf8"));
const [folder = ".", ...names] = process.argv.slice(2);
const program = process.env.CHROME ?? "C:/Program Files/Google/Chrome/Application/chrome.exe";
const profile = resolve(folder, "browser");
mkdirSync(folder, { recursive: true });
const chrome = spawn(program, ["--headless=new", `--user-data-dir=${profile}`, "--no-first-run", "--allow-file-access-from-files", "--remote-debugging-port=0", "--ignore-gpu-blocklist", "about:blank"], { stdio: ["ignore", "ignore", "pipe"] });
const address = await new Promise((found, failed) => {
  let words = "";
  chrome.stderr.on("data", (more) => {
    words += more;
    const match = /ws:\/\/\S+/.exec(words);
    if (match) found(match[0]);
  });
  setTimeout(() => failed(new Error(`Chrome did not start. ${words}`)), 20000);
});

const socket = new WebSocket(address), waiting = new Map();
await new Promise((open) => (socket.onopen = open));
let last = 0, sessionId;
socket.onmessage = ({ data }) => {
  const { id, result, error } = JSON.parse(data), { done, failed } = waiting.get(id) ?? {};
  if (error) failed?.(new Error(error.message));
  else done?.(result);
};
const send = (method, params = {}) =>
  new Promise((done, failed) => {
    waiting.set(++last, { done, failed });
    socket.send(JSON.stringify({ id: last, method, params, sessionId }));
  });
const run = async (expression) => {
  const { result, exceptionDetails } = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
  if (exceptionDetails) throw new Error(exceptionDetails.exception?.description ?? exceptionDetails.text);
  return result.value;
};

try {
  const { targetId } = await send("Target.createTarget", { url: here("studio.html").href });
  ({ sessionId } = await send("Target.attachToTarget", { targetId, flatten: true }));
  for (let tries = 0; !(await run("window.ready === true")); tries++) {
    if (tries > 100) throw new Error("The studio did not open. Run `npm ci` in frontend/ first.");
    await new Promise((later) => setTimeout(later, 100));
  }
  for (const name of names.length ? names : Object.keys(shots)) {
    const { png, spp, seconds } = await run(`shoot(${JSON.stringify({ ...base, ...shots[name] })})`);
    writeFileSync(join(folder, `${name}.png`), Buffer.from(png.split(",")[1], "base64"));
    console.log(`${name}.png: ${spp} passes in ${Math.round(seconds)} s`);
  }
} finally {
  const closed = once(chrome, "exit");
  await send("Browser.close").catch(() => chrome.kill());
  await closed;
  rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
}
