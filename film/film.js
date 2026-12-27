/*
 * The film as a function of time: seek(seconds) always gives the same picture. The places are in
 * places.js, what they are made of is in world.js, and the times come from script.json through sound.py.
 */
import { PLACES } from "./places.js";
import { MARK, Studio, clamp, loadFont, mix, part, soft } from "./world.js";

const TIMING = window.TIMING, FPS = 24;
const query = new URLSearchParams(location.search);
const scale = Number(query.get("scale") ?? 1), passes = Number(query.get("passes") ?? 10);
const studio = new Studio(1920 * scale, 1080 * scale);
document.getElementById("film").append(studio.renderer.domElement);

// --- What was filmed on the live site --------------------------------------------------------

const picture = (src) => new Promise((done, failed) => {
  const image = new Image();
  image.onload = () => done(image);
  image.onerror = () => failed(new Error(`${src} is missing`));
  image.src = src;
});
/** The recordings are older than the mark of the product: the new mark goes over the old one. Nothing else is touched. */
function renew(image, [x, y, w, h], ground, size) {
  const c = document.createElement("canvas"), g = c.getContext("2d");
  ((c.width = image.naturalWidth), (c.height = image.naturalHeight));
  g.drawImage(image, 0, 0);
  g.fillStyle = ground;
  g.fillRect(x, y, w, h);
  for (const [points, color] of [[MARK.first, "#00663f"], [MARK.second, "#00663f"], [MARK.parcel, "#ffb224"]]) {
    g.fillStyle = color;
    g.beginPath();
    for (const [a, b] of points) g.lineTo(x + w / 2 + ((a - 32) * size) / 56, y + h / 2 + ((b - 32) * size) / 56);
    g.fill();
  }
  return c;
}
const talks = {};
async function load(name) {
  const { frames, marks } = await (await fetch(`shots/${name}/frames.json`)).json();
  talks[name] = { marks, times: frames.map((f) => f.at), images: await Promise.all(frames.map(async (f) => renew(await picture(`shots/${name}/${f.file}`), [18, 8, 34, 44], "#f3f8f4", 32))) };
}
const shots = {
  /** The picture of a recording at a moment of the recording. */
  shot(name, at) {
    const { times, images } = talks[name];
    let n = 0;
    while (n + 1 < times.length && times[n + 1] <= at) n++;
    return images[n];
  },
  marks: (name) => talks[name].marks,
  /** Film time to recording time, through pairs of [film, recording]. */
  through(t, pairs) {
    if (t <= pairs[0][0]) return pairs[0][1];
    for (let n = 1; n < pairs.length; n++) if (t < pairs[n][0]) return mix(pairs[n - 1][1], pairs[n][1], part(t, pairs[n - 1][0], pairs[n][0]));
    return pairs.at(-1)[1];
  },
  /** How loud the call is at a moment of its scene. */
  loud: (t) => TIMING.wave[clamp(Math.round(t * 60), 0, TIMING.wave.length - 1)] ?? 0,
};

// --- Words over the picture ------------------------------------------------------------------

/** The words that are said, in pieces short enough to read. */
function captions() {
  const all = [];
  for (const scene of TIMING.scenes) for (const line of scene.lines) {
    const words = line.sub ?? line.text, pieces = (words.match(/[^.?!:,]+[.?!:,]+(?=\s|$)|[^.?!:,]+$/g) ?? [words]).map((p) => p.trim());
    const joined = [];
    for (const piece of pieces) joined.length && (joined.at(-1) + piece).length < 44 ? (joined[joined.length - 1] += ` ${piece}`) : joined.push(piece);
    const letters = joined.reduce((s, p) => s + p.length + 4, 0);
    let from = scene.at + line.from;
    for (const [n, piece] of joined.entries()) {
      const to = from + ((line.to - line.from) * (piece.length + 4)) / letters;
      all.push({ from, to: n === joined.length - 1 ? to + 0.3 : to, text: piece, who: line.who });
      from = to;
    }
  }
  return all;
}
// What is real, said at the moment it can be seen: [scene, from, to, words].
const TAGS = [
  ["phone", null, null, "Recorded on the live site"],
  ["langs", null, null, "Recorded on the live site"],
  ["call", (c) => c.up, null, "The product's own voice"],
  ["desk", null, null, "The live site, 27 December"],
];
const [small, caption, tag] = ["small", "caption", "tag"].map((id) => document.getElementById(id)), CAPTIONS = captions();

// --- Time ------------------------------------------------------------------------------------

const built = [];
function draw(time, count = passes) {
  const now = clamp(time, 0, TIMING.length - 1e-4), index = Math.max(0, TIMING.scenes.findLastIndex((s) => s.at <= now)), scene = TIMING.scenes[index], at = now - scene.at;
  const { place, update } = (built[index] ??= PLACES[scene.id](scene.cues, scene, shots));
  // One place goes dark before the next one is there.
  const come = index ? 0.22 : 0.9, leave = index < TIMING.scenes.length - 1 ? 0.16 : 0.7;
  studio.lastPass.uniforms.fade.value = soft(part(at, -0.02, come)) * soft(1 - part(at, scene.length - leave, scene.length - 0.01));
  studio.picture(place, (t) => update(clamp(t, 0, scene.length)), at, count, 0.5 / FPS);
  const words = CAPTIONS.find((x) => time >= x.from && time < x.to);
  caption.textContent = words?.text ?? "";
  caption.className = words?.who ?? "";
  small.textContent = scene.id === "end" && at > scene.cues.url ? "A working demo. The people are invented, and the courier is a sandbox." : "";
  tag.textContent = TAGS.find(([id, from, to]) => id === scene.id && at >= (from?.(scene.cues) ?? 0) && at < (to?.(scene.cues) ?? Infinity))?.[3] ?? "";
}

async function start() {
  await Promise.all([loadFont(), ...[...document.fonts].map((f) => f.load())]);
  [shots.desk] = await Promise.all([picture("shots/desk.jpg").then((p) => renew(p, [66, 40, 76, 80], "#fefefe", 64)), ...["booking", "english", "hindi", "tamil"].map(load)]);
  window.seek = draw;
  if (window.isRendering) return;
  const begin = performance.now() - Number(location.hash.slice(1) || 0) * 1000;
  const loop = () => (draw(((performance.now() - begin) / 1000) % TIMING.length, 2), requestAnimationFrame(loop));
  location.hash.includes("!") ? draw(Number(location.hash.slice(2))) : loop();
}
start().catch((error) => ((window.failed = String(error.stack ?? error)), console.error(error)));
