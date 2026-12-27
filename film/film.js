/*
 * The scenes of the film, as a function of time: seek(seconds) always gives the same picture.
 * What lies on the table comes from table.js, the times come from script.json through sound.py.
 */
import {
  GOLD, GREEN, HAND, HEAD, INK, LOGO, Studio, THREE, TYPE,
  both, chance, clamp, device, doorway, into, marker, mix, out, paper, parcel, part, soft, stampInk, stamper, text, twine,
} from "./table.js";

const TIMING = window.TIMING, FPS = 24;
const query = new URLSearchParams(location.search);
const scale = Number(query.get("scale") ?? 1), passes = Number(query.get("passes") ?? 12);
const studio = new Studio(1920 * scale, 1080 * scale);
document.getElementById("film").append(studio.renderer.domElement);

// --- What was filmed on the live site --------------------------------------------------------

const picture = (src) => new Promise((done, failed) => {
  const image = new Image();
  image.onload = () => done(image);
  image.onerror = () => failed(new Error(`${src} is missing`));
  image.src = src;
});
const talks = {};
async function load(name) {
  const { frames, marks } = await (await fetch(`shots/${name}/frames.json`)).json();
  talks[name] = { marks, times: frames.map((f) => f.at), images: await Promise.all(frames.map((f) => picture(`shots/${name}/${f.file}`))) };
}
/** The picture of a recording at a moment of the recording. */
function shot(name, at) {
  const { times, images } = talks[name];
  let n = 0;
  while (n + 1 < times.length && times[n + 1] <= at) n++;
  return images[n];
}
/** Film time to recording time, through pairs of [film, recording]. */
function through(t, pairs) {
  if (t <= pairs[0][0]) return pairs[0][1];
  for (let n = 1; n < pairs.length; n++) if (t < pairs[n][0]) return mix(pairs[n - 1][1], pairs[n][1], part(t, pairs[n - 1][0], pairs[n][0]));
  return pairs.at(-1)[1];
}

// --- Ways to move ----------------------------------------------------------------------------

let hits = [];
/** A thing comes down and lands at the moment `at`. */
function land(thing, t, at, { x = 0, y = 0, z = 0, turn = 0, from = [0.4, 3.4, 1.4], spin = 0.5, time = 0.36 } = {}) {
  const p = part(t, at - time, at), after = Math.max(0, t - at);
  thing.visible = p > 0;
  const q = out(p), wobble = Math.exp(-after * 13) * Math.sin(after * 42) * (p === 1 ? 1 : 0);
  thing.position.set(mix(x + from[0], x, q), y + from[1] * (1 - into(p)) * (p < 1 ? 1 : 0) + Math.max(0, wobble) * 0.03, mix(z + from[2], z, q));
  thing.rotation.set((1 - q) * 0.7, turn + spin * (1 - q) + wobble * 0.012, (1 - q) * -0.35);
}
// A paper with another one on it lies flat, or its corners come through.
const flat = (thing, t, at = 1e6) => (thing.scale.y = 1 - 0.92 * part(t, at - 0.1, at + 0.1));
const lie = (thing, x, z, turn = 0, y = 0) => (thing.position.set(x, y, z), (thing.rotation.y = turn), thing);

function camera(t, keys) {
  let n = 0;
  while (n + 2 < keys.length && t >= keys[n + 1][0]) n++;
  const [a, b] = [keys[n], keys[n + 1] ?? keys[n]], p = both(part(t, a[0], b[0]));
  for (const [k, name] of [[1, "to"], [2, "from"]]) studio.look[name].set(...[0, 1, 2].map((i) => mix(a[k][i], b[k][i], p)));
  studio.look.lens = mix(a[3] ?? 0.03, b[3] ?? 0.03, p);
  // Nobody holds a camera quite still, and it goes slowly closer.
  studio.look.from.x += Math.sin(t * 0.5) * 0.09;
  studio.look.from.y += Math.sin(t * 0.37 + 1) * 0.05;
  studio.look.from.lerp(studio.look.to, 0.0055 * t);
}

function lamp({ x = 0, z = 0, from = [-5.5, 11, -4.5], power = 3.6, size = 0.55, wide = 0.46, sky = 0.42, color = "#ffd6a2", wood = BROWN }) {
  Object.assign(studio.light, { power, size, wide, sky, color });
  studio.light.from.set(from[0] + x, from[1], from[2] + z);
  studio.light.to.set(x, 0, z);
  studio.wood.color.set(wood);
}
const BROWN = "#a06d44", FOREST = "#3d8a5c", NIGHT = "#4a63a6", OAK = "#c08a55";

/** A block that comes down on a sheet at one moment, and the ink that stays: u, v from the middle of the sheet. */
function press(group, sheet, words, { u = 0, v = 0, turn = 0, at, gone = Infinity, ...look }) {
  const ink = Object.assign(stampInk(words, look), { u, v, turn, on: false }), block = stamper([ink.w, ink.h]);
  sheet.userData.inks.push(ink);
  group.add(block);
  return (t) => {
    const on = t >= at && t < gone;
    if (on !== ink.on) ((ink.on = on), sheet.userData.repaint());
    const down = part(t, at - 0.24, at), up = part(t, at + 0.09, at + 0.5), a = sheet.rotation.y;
    const x = sheet.position.x + u * Math.cos(a) + v * Math.sin(a), z = sheet.position.z - u * Math.sin(a) + v * Math.cos(a);
    block.visible = down > 0 && up < 1;
    block.position.set(x + into(up) * 2.2 + (1 - down) * 0.8, sheet.position.y + 0.05 + (1 - into(down)) * 4.2 + into(up) * 5.4, z + into(up) * 1.8);
    block.rotation.set(0, a + turn, (1 - down) * -0.25 - up * 0.3);
    hits.push([at, 0.055]);
  };
}

// --- The scenes ------------------------------------------------------------------------------

const row = (g, x, y, w) => {
  g.fillStyle = "rgba(10,40,25,.16)";
  g.fillRect(x, y, w, 1.6);
};
const sticky = (words, seed, tone = "#f7d768") => paper(2.2, 1.6, (g) => text(g, words, 16, 42, 29, { font: HAND, color: "#2b2413" }), { tone, seed, curl: 0.12 });

const SCENES = {
  door(g, c) {
    const house = doorway(), box = parcel(), slip = paper(3.5, 2.6, (d, W) => {
      d.fillStyle = INK;
      d.fillRect(0, 0, W, 48);
      text(d, "SORRY, WE MISSED YOU", W / 2, 36, 29, { font: HEAD, weight: 400, color: "#fff", align: "center", spread: 1.5 });
      for (const [n, [a, b]] of [["Attempt", "2"], ["Reason", "nobody answered"], ["To collect", "₹399, cash"]].entries()) {
        text(d, a, 18, 84 + n * 38, 14, { font: TYPE, weight: 500, color: "#55604f" });
        text(d, b, 118, 87 + n * 38, 25, { font: HAND, color: "#1a2f7a" });
        row(d, 18, 96 + n * 38, W - 36);
      }
    }, { tone: "#f2ead6", seed: 4, curl: 0.07 }), ask = paper(3.7, 1.1, (d, W) => text(d, "When are you home?", W / 2, 69, 37, { font: HAND, color: GREEN, align: "center" }), { tone: "#fbf6e6", seed: 8, curl: 0.2 });
    lie(house, 0, -1.4);
    lie(box, 1.55, 0.6, -0.32);
    const stamp = press(g, slip, "NOT DELIVERED", { u: 0.42, v: 0.72, turn: 0.07, at: c.stamp, size: 38 });
    g.add(house, box, slip, ask);
    return (t) => {
      const knock = [c.k1, c.k2, c.k3, c.k4].reduce((s, k) => s + (t > k ? Math.exp(-(t - k) * 22) * Math.sin((t - k) * 90) : 0), 0);
      house.userData.hinge.rotation.y = 0.012 * knock;
      house.rotation.x = -0.004 * knock;
      box.position.y = Math.max(0, knock) * 0.012;
      land(slip, t, c.slip, { x: -0.9, z: 3.35, turn: 0.1, from: [0.7, 1.6, -3.2], spin: 1.1, time: 0.62 });
      stamp(t);
      land(ask, t, c.ask, { x: 1.95, z: 4.55, y: 0.17, turn: -0.09, from: [2.4, 2.4, 2] });
      camera(t, [[0, [0, 1.95, -1], [-1.7, 2.9, 9.3], 0.032], [c.slip - 0.5, [0, 1.9, -1], [-1.2, 2.9, 8.7], 0.032], [c.slip + 0.75, [-0.55, 0, 3.35], [-0.6, 5.6, 7.7], 0.032], [c.ask - 0.5, [-0.5, 0, 3.5], [-0.5, 5.2, 7.6], 0.032], [c.ask + 0.5, [0.3, 0, 3.75], [0.3, 6, 8.2], 0.032]]);
      lamp({ x: 0, z: 1, from: [-5.5, 8.5, 9], wide: 0.46, power: 3, sky: 0.22 });
    };
  },

  oldway(g, c) {
    const random = chance(5), sheet = paper(7.4, 5.4, (d, W) => {
      text(d, "failed_deliveries.xlsx", 18, 30, 17, { font: TYPE, weight: 700, color: "#3b4a40" });
      const cols = [18, 88, 300, 520];
      ["Row", "Parcel", "Reason", "Called"].forEach((name, n) => text(d, name, cols[n], 62, 14, { font: TYPE, weight: 700, color: "#6d7568" }));
      for (let n = 0; n < 13; n++) {
        const y = 92 + n * 35, hot = n === 5;
        row(d, 14, y + 11, W - 28);
        const values = [String(113 + n), `DLV•••${String(1207 + n * 371).slice(-4)}`, ["nobody home", "phone off", "wrong pincode", "nobody home"][Math.floor(random() * 4)], ["-", "-", "1x", "2x"][Math.floor(random() * 4)]];
        if (hot) values.splice(2, 2, "nobody home", "");
        values.forEach((v, k) => text(d, v, cols[k], y, 16, { font: TYPE, weight: hot ? 700 : 500, color: hot ? "#111" : "#4d574c" }));
      }
    }, { tone: "#eef0ea", seed: 12, curl: 0.03 });
    const ring = marker(6.6, 0.62, "ring", "rgba(196,30,20,.95)", 5);
    const phone = device(1.75, 3.55, { round: 0.22 });
    const notes = [sticky("Call 1\n6:40 pm", 21), sticky("Call 2\n8:05 pm", 22), sticky("Tomorrow?", 23)];
    const spots = [[1.25, -1.95, 0.08], [1.75, -0.2, -0.1], [1.15, 1.5, 0.06]];
    const stamps = ["NO ANSWER", "SWITCHED OFF", "CALL AGAIN"].map((w, n) => press(g, notes[n], w, { u: 0.05, v: n === 2 ? 0.12 : 0.44, turn: -0.06, at: [c.s1, c.s2, c.s3][n] + 0.16, size: 25, seed: n + 4 }));
    lie(ring, -1.62, 0.02, 0.05, 0.06);
    g.add(sheet, ring, phone, ...notes);
    return (t) => {
      land(sheet, t, 0.35, { x: -1.6, z: 0.1, turn: 0.05, from: [-1.4, 3, 2] });
      ring.userData.grow(part(t, c.row, c.row + 0.55));
      const calls = clamp(Math.floor((t - c.ring1) / 1.25) + 1, 0, 9), pulse = Math.sin(part((t - c.ring1) % 1.25, 0, 0.8) * Math.PI);
      phone.userData.paint((d, W, H) => {
        d.fillStyle = "#0d1712";
        d.fillRect(0, 0, W, H);
        text(d, "Row 118", W / 2, 88, 27, { color: "#fff", align: "center" });
        text(d, t < c.s2 ? "Calling" + ".".repeat(1 + (calls % 3)) : "Call ended", W / 2, 118, 15, { color: "#93b5a2", align: "center", weight: 500 });
        d.fillStyle = "#d33b2c";
        d.beginPath();
        d.arc(W / 2, H - 66, 25, 0, 7);
        d.fill();
        text(d, "✕", W / 2, H - 58, 22, { color: "#fff", align: "center" });
      }, `${calls % 3}${t < c.s2}`);
      lie(phone, 4.35 + (t > c.ring1 && t < c.s1 ? Math.sin(t * 190) * 0.012 * pulse : 0), 0.25, -0.1);
      notes.forEach((note, n) => land(note, t, [c.s1, c.s2, c.s3][n], { x: spots[n][0], z: spots[n][1], turn: spots[n][2], y: 0.1 + n * 0.01, from: [1.6, 2.6, 0.5], time: 0.28 }));
      stamps.forEach((s) => s(t));
      camera(t, [[0, [-1.6, 0, -0.2], [-1.5, 7.4, 4.8]], [c.row, [-1.6, 0, -0.4], [-1.6, 6.2, 3.8]], [c.ring1, [1.1, 0, 0.3], [1.1, 7.6, 5.2]], [c.s3 + 1, [1, 0, 0.35], [1, 7.4, 5]]]);
      lamp({ x: 0.8, z: 0.2, wide: 0.44 });
    };
  },

  hundred(g, c) {
    const count = 100, random = chance(17), order = [...Array(count).keys()].sort(() => random() - 0.5), lit = new Set(order.slice(0, 35)), rank = new Map(order.map((n, k) => [n, k]));
    const box = parcel(1, 1, 1, { label: false }), body = box.children[0];
    const many = new THREE.InstancedMesh(body.geometry, Object.assign(body.material, { color: new THREE.Color("#fff") }), count), tape = new THREE.InstancedMesh(new THREE.BoxGeometry(0.2, 1.02, 1.02), box.children[1].material, count);
    many.castShadow = many.receiveShadow = tape.receiveShadow = true;
    many.frustumCulled = tape.frustumCulled = false;
    const tag = paper(4.4, 1.5, (d) => {
      text(d, "35", 20, 122, 118, { font: HEAD, weight: 400, color: GREEN });
      text(d, "of 100 customers\nare reached by phone", 150, 62, 28, { weight: 800 });
      text(d, "Source: the client's own brief", 152, 126, 13, { font: TYPE, weight: 500, color: "#5c665b" });
    }, { seed: 31, curl: 0.16 });
    g.add(many, tape, tag);
    const at = new THREE.Object3D(), color = new THREE.Color(), lime = new THREE.Color("#9be52c");
    return (t) => {
      for (let n = 0; n < count; n++) {
        const col = n % 20, line = Math.floor(n / 20), k = rank.get(n), here = c.wave + col * 0.045 + line * 0.03, drop = part(t, here - 0.22, here);
        const on = lit.has(n) ? part(t, c.lit + k * 0.02, c.lit + k * 0.02 + 0.18) : 0;
        const leave = lit.has(n) ? 0 : into(part(t, c.back + (col / 20) * 0.9, c.back + (col / 20) * 0.9 + 1.5));
        at.position.set((col - 9.5) * 0.58 - leave * 16, (1 - into(drop)) * 3 * (drop < 1 ? 1 : 0) + Math.sin(on * Math.PI) * 0.3, (line - 2) * 0.72 + 0.75);
        at.rotation.set(0, (((n * 37) % 11) - 5) * 0.018, 0);
        at.scale.set(0.42, 0.32, 0.42).multiplyScalar(drop > 0 ? 1 : 0.0001);
        at.updateMatrix();
        many.setMatrixAt(n, at.matrix);
        tape.setMatrixAt(n, at.matrix);
        many.setColorAt(n, color.set("#c99560").lerp(lime, on));
      }
      many.instanceMatrix.needsUpdate = tape.instanceMatrix.needsUpdate = many.instanceColor.needsUpdate = true;
      land(tag, t, c.lit + 0.75, { x: -0.6, z: -2.05, turn: 0.03 });
      camera(t, [[0, [0, 0, 0.4], [0, 8.2, 6.6]], [c.back, [0, 0, 0.1], [0, 8.6, 6.2]], [c.back + 3, [-0.6, 0, 0], [-0.4, 8.2, 6]]]);
      lamp({ x: 0, z: 0.2, wide: 0.5, power: 3.2 });
    };
  },

  second(g, c) {
    const title = paper(8.2, 2.5, (d, W) => text(d, "A SECOND KNOCK", W / 2, 173, 116, { font: HEAD, weight: 400, color: "#ffc23c", align: "center", spread: 3 }), { tone: "#07402a", seed: 41, curl: 0.14, sharp: 220 });
    const phone = device(2.6, 5.333);
    phone.userData.show(shot("booking", 0));
    g.add(title, phone);
    return (t) => {
      land(title, t, c.title, { x: 0, z: 0.1, turn: 0.03, from: [0, 4, 1.4], spin: 0.25, time: 0.24 });
      const gone = into(part(t, c.phone - 0.25, c.phone + 0.35));
      title.position.z -= gone * 9;
      const come = out(part(t, c.phone, c.phone + 0.6)), shake = [0, 0.24].reduce((s, k) => s + (t > c.note + k && t < c.note + k + 0.2 ? Math.sin(t * 200) * 0.02 : 0), 0);
      lie(phone, shake, mix(9, 0.35, come), 0.05 + (1 - come) * 0.3 + shake * 0.6);
      phone.visible = come > 0;
      hits.push([c.title, 0.09]);
      camera(t, [[0, [0, 0, 0.1], [0, 8, 5.4]], [c.phone, [0, 0, 0.1], [0, 7.4, 5]], [c.note + 0.2, [0, 0, 0.75], [0.1, 6.4, 5]], [c.note + 2, [0, 0, 0.95], [0.1, 4.7, 4]]]);
      const dark = t < c.title - 0.04 ? 0.16 : 1;
      lamp({ power: 3.1 * dark, sky: 0.3 * dark, wood: FOREST });
    };
  },

  chat(g, c) {
    const { marks } = talks.booking, phone = device(2.6, 5.333);
    const said = paper(2.7, 1.1, (d, W) => text(d, "kal subah", W / 2, 72, 47, { font: HAND, color: "#1a2f7a", align: "center" }), { seed: 51, curl: 0.2, tone: "#fbf6e6" });
    const day = paper(3.9, 2.35, (d, W) => {
      d.fillStyle = GREEN;
      d.fillRect(0, 0, W, 38);
      text(d, "WHAT IT UNDERSTOOD", 16, 26, 15, { font: TYPE, color: "#fff" });
      text(d, "MONDAY 28 DEC", 18, 112, 56, { font: HEAD, weight: 400, spread: 1 });
      text(d, "MORNING", 18, 188, 56, { font: HEAD, weight: 400, color: GREEN, spread: 1 });
    }, { seed: 52, curl: 0.12 });
    const thread = twine([[2.2, 0.08, -1.55], [2.9, 0.06, -1.25], [2.35, 0.06, -0.85], [2.6, 0.1, -0.55]]);
    const stamp = press(g, day, "BOOKED", { u: 1.0, v: 0.62, turn: 0.13, at: c.ok, size: 42, color: "#0a7a4a", seed: 9 });
    lie(phone, -2.4, 0.1, 0.05);
    g.add(phone, said, day, thread);
    return (t) => {
      phone.userData.show(shot("booking", through(t, [[c.me, marks.type1], [c.me + 1.4, marks.sent1], [c.echo, marks.answer1 + 0.3], [c.yes, marks.type2], [c.yes + 0.5, marks.sent2], [c.ok - 0.1, marks.answer2 + 0.2], [c.ok + 1, 99]])));
      land(said, t, c.card, { x: 1.6, z: -2, turn: 0.06 });
      land(day, t, c.card + 0.75, { x: 2.15, z: 0.5, turn: -0.04, from: [2, 3.4, 1] });
      thread.userData.grow(soft(part(t, c.card + 0.2, c.card + 0.7)));
      stamp(t);
      camera(t, [[0, [-2.4, 0, 1.0], [-2.1, 5.2, 4.5]], [c.card - 0.6, [-2.4, 0, 0.95], [-2.1, 4.9, 4.3]], [c.card + 0.5, [0.1, 0, -0.05], [0.1, 7.6, 5]], [c.yes - 0.4, [0.1, 0, 0], [0.1, 7.6, 5]], [c.yes + 0.4, [-0.6, 0, 0.7], [-0.6, 6.4, 5]], [c.ok + 0.2, [0.5, 0, 0.55], [0.5, 6.6, 5]]]);
      lamp({ x: 0.2, z: 0.1, wide: 0.42, wood: FOREST });
    };
  },

  langs(g, c) {
    const names = ["English", "हिन्दी", "Hinglish", "தமிழ்"], files = ["english", "hindi", "booking", "tamil"], turns = [0.05, -0.035, 0.03, -0.05];
    const phones = files.map((name, n) => {
      const phone = device(2.42, 3.4, { round: 0.24 });
      phone.userData.show(shot(name, name === "booking" ? talks.booking.marks.type2 - 0.3 : 99), [0, 0.293, 1, 0.685]);
      return phone;
    });
    const tags = names.map((name, n) => paper(1.75, 0.66, (d, W) => text(d, name, W / 2, 46, 36, { font: HAND, align: "center", color: INK }), { tone: "#f7d768", seed: 61 + n, curl: 0.12 }));
    g.add(...phones, ...tags);
    return (t) => {
      phones.forEach((phone, n) => {
        const at = [c.p1, c.p2, c.p3, c.p4][n], come = out(part(t, at - 0.5, at + 0.12));
        phone.visible = come > 0;
        lie(phone, (n - 1.5) * 2.74, mix(9, 0.45, come), turns[n] + (1 - come) * 0.5);
        land(tags[n], t, at + 0.2, { x: (n - 1.5) * 2.74, z: -1.85, y: 0.04, turn: -turns[n] * 1.4, time: 0.26 });
      });
      camera(t, [[0, [0, 0, 0.45], [0, 9, 5.9]], [6, [0, 0, 0.45], [0, 8.6, 5.6]]]);
      lamp({ wide: 0.52, wood: FOREST });
    };
  },

  one(g, c) {
    const words = "Mon 28 Dec, morning";
    const us = paper(3.1, 2.2, (d) => {
      d.drawImage(logo, 18, 24, 92, 92);
      text(d, "SecondKnock", 118, 80, 27, { weight: 800 });
      text(d, "asks the courier", 118, 104, 14, { font: TYPE, weight: 500, color: "#55604f" });
    }, { seed: 71, curl: 0.15 });
    let written = -1;
    const book = paper(5, 5.2, (d, W, H, now) => {
      d.fillStyle = "#6d4a2c";
      d.fillRect(0, 0, 20, H);
      text(d, "THE COURIER'S RECORD", 40, 52, 33, { font: HEAD, weight: 400, spread: 1 });
      text(d, "Next attempt", 42, 98, 15, { font: TYPE, weight: 700, color: "#6d7568" });
      for (let n = 0; n < 9; n++) row(d, 36, 148 + n * 42, W - 60);
      d.save();
      d.beginPath();
      d.rect(30, 100, (W - 40) * (now ?? 0), 48);
      d.clip();
      text(d, words, 48, 139, 34, { font: HAND, color: "#1a2f7a" });
      d.restore();
    }, { tone: "#f3ecd8", seed: 72, curl: 0.08 });
    const order = () => paper(2.5, 0.8, (d, W) => (text(d, "BOOK", 14, 34, 24, { font: HEAD, weight: 400, color: GREEN, spread: 1 }), text(d, words, 14, 62, 21, { font: HAND, color: INK })), { tone: "#fbf6e6", seed: 73, curl: 0.12 });
    const first = order(), again = order(), answer = paper(1.5, 0.75, (d, W) => text(d, "done", W / 2, 52, 40, { font: HAND, color: GREEN, align: "center" }), { tone: "#dfeecb", seed: 74, curl: 0.2 });
    const thread = twine([[-2.62, 0.07, 0.1], [-1.8, 0.05, 0.5], [-0.8, 0.05, -0.1], [0.4, 0.1, 0.05]]);
    const still = press(g, book, "STILL ONE", { u: 0.1, v: 0.45, turn: -0.07, at: c.twice, size: 56, color: "#a86a00", seed: 6 });
    const proof = press(g, us, "CONFIRMED", { u: 0.3, v: 0.62, turn: 0.06, at: c.proof, size: 34, color: "#0a7a4a", seed: 12 });
    const ring = marker(4.3, 0.8, "ring", "rgba(0,120,70,.95)", 6);
    lie(us, -4, -0.1, 0.05);
    lie(book, 2.9, 0.1, -0.03);
    lie(ring, 2.75, -1.27, -0.03, 0.05);
    g.add(us, book, first, again, answer, thread, ring);
    const travel = (slip, t, at, z) => {
      const p = both(part(t, at, at + 0.75)), sink = part(t, at + 0.7, at + 1);
      slip.visible = t > at - 0.02 && sink < 1;
      slip.position.set(mix(-3.6, 1.7, p), 0.12 + Math.sin(p * Math.PI) * 0.7, mix(0.2, z, p));
      slip.rotation.set(0, mix(0.25, -0.05, p), Math.sin(p * Math.PI) * 0.18);
      slip.scale.setScalar(1 - sink * 0.999);
    };
    return (t) => {
      thread.userData.grow(1);
      travel(first, t, c.send, -1.2);
      travel(again, t, c.again, -1.2);
      const now = Math.round(part(t, c.book, c.book + 0.5) * 12) / 12;
      if (now !== written) book.userData.repaint((written = now));
      // The answer starts its way back, and a gust takes it off the table.
      const back = part(t, c.lost - 0.45, c.lost + 0.05), fall = part(t, c.lost, c.lost + 0.85);
      answer.visible = back > 0 && fall < 1;
      answer.position.set(mix(1.6, -0.9, out(back)) - into(fall) * 2.6, 0.12 + Math.sin(back * 1.6) * 0.5 + Math.sin(fall * Math.PI) * 1.6, mix(-0.9, 0.4, back) + into(fall) * 8);
      answer.rotation.set(fall * 5, fall * 3, fall * 4);
      still(t);
      ring.userData.grow(part(t, c.proof - 0.75, c.proof - 0.15));
      proof(t);
      camera(t, [[0, [-0.2, 0, 0], [-0.2, 8.4, 5.6]], [c.lost + 0.9, [-0.2, 0, 0], [-0.2, 8.2, 5.4]], [c.twice + 0.2, [1.3, 0, -0.1], [1.3, 7, 4.8]], [c.proof - 0.9, [1.6, 0, -0.5], [1.6, 6.3, 4.2]], [c.proof + 0.2, [-0.6, 0, -0.1], [-0.6, 7.8, 5.2]]]);
      lamp({ wide: 0.48, wood: FOREST });
    };
  },

  call(g, c, scene) {
    const phone = device(2.3, 4.75), wave = TIMING.wave, long = c.down - c.up, colors = scene.lines.filter((l) => l.who);
    let drawn = -1;
    const strip = paper(7, 1.75, (d, W, H, now) => {
      for (let x = 8; x < W; x += 22) for (const y of [7, H - 11]) (d.fillStyle = "rgba(0,0,0,.16)"), d.fillRect(x, y, 9, 4);
      text(d, "THE CALL", 14, 32, 13, { font: TYPE, color: "#6d7568" });
      const bars = 150;
      for (let n = 0; n < bars * (now ?? 0); n++) {
        const at = c.up + (n / bars) * long, who = colors.find((l) => at >= l.from - 0.05 && at <= l.to + 0.1);
        let loud = 0;
        for (let k = Math.floor(at * 60); k < (at + long / bars) * 60; k++) loud = Math.max(loud, wave[k] ?? 0);
        const tall = who ? 4 + loud ** 0.7 * 96 : 3;
        d.fillStyle = who?.who === "customer" ? "#d98200" : GREEN;
        d.fillRect(14 + (n / bars) * (W - 28), H / 2 + 8 - tall / 2, (W - 28) / bars - 1.5, tall);
      }
    }, { tone: "#f4f1e8", seed: 81, curl: 0.06 });
    const lines = colors.map((line, n) => paper(6.4, 1.35, (d, W) => {
      const mine = line.who === "customer";
      text(d, mine ? "SHE SAYS" : "THE ASSISTANT SAYS", 18, 32, 14, { font: TYPE, color: mine ? "#9a5b00" : GREEN });
      let size = 34;
      d.font = `700 ${size}px ${HAND}`;
      while (d.measureText(line.text).width > W - 40) d.font = `700 ${--size}px ${HAND}`;
      text(d, line.text, 18, 90, size, { font: HAND, color: INK });
    }, { tone: line.who === "customer" ? "#f7d768" : "#fbf6e6", seed: 82 + n, curl: 0.16 }));
    lie(strip, 1.95, -1.35, 0.02);
    g.add(phone, strip, ...lines);
    return (t) => {
      const ringing = t > c.ring && t < c.up, live = t >= c.up && t < c.down, seconds = Math.max(0, Math.floor(Math.min(t, c.down) - c.up));
      lie(phone, -3.6 + (ringing ? Math.sin(t * 190) * 0.014 : 0), 0.05, 0.07);
      const pulse = ringing ? Math.floor(t * 12) % 12 : 0;
      phone.userData.paint((d, W, H) => {
        d.fillStyle = "#08281b";
        d.fillRect(0, 0, W, H);
        if (ringing) for (let n = 0; n < 3; n++) {
          d.strokeStyle = `rgba(255,190,60,${0.5 * (1 - ((pulse / 12 + n / 3) % 1))})`;
          d.lineWidth = 3;
          d.beginPath();
          d.arc(W / 2, 170, 52 + ((pulse / 12 + n / 3) % 1) * 60, 0, 7);
          d.stroke();
        }
        d.fillStyle = "#fff";
        d.beginPath();
        d.arc(W / 2, 170, 50, 0, 7);
        d.fill();
        d.drawImage(logo, W / 2 - 34, 136, 68, 68);
        text(d, "Your parcel", W / 2, 278, 26, { color: "#fff", align: "center" });
        text(d, "Automated call", W / 2, 304, 15, { color: "#9fc7b2", align: "center", weight: 500 });
        text(d, ringing || t <= c.ring ? "ringing" : t < c.down ? `0:${String(seconds).padStart(2, "0")}` : "Call ended", W / 2, 340, 20, { font: TYPE, color: "#ffc23c", align: "center" });
        d.fillStyle = live || t >= c.down ? "#d33b2c" : "#17a866";
        d.beginPath();
        d.arc(W / 2, H - 70, 30, 0, 7);
        d.fill();
        text(d, live || t >= c.down ? "✕" : "✓", W / 2, H - 61, 26, { color: "#fff", align: "center" });
      }, `${pulse}|${seconds}|${live}|${ringing}`);
      const now = Math.round(part(t, c.up, c.down) * 150) / 150;
      if (now !== drawn) strip.userData.repaint((drawn = now));
      lines.forEach((line, n) => land(line, t, colors[n].from + 0.12, { x: 1.95 + (n % 2 ? 0.12 : -0.1), z: 0.95 + (n % 3) * 0.05, y: 0.02 + n * 0.035, turn: [0.03, -0.035, 0.05, -0.02, -0.06][n], from: [1.5, 2.6, 2], time: 0.32 }));
      lines.forEach((line, n) => flat(line, t, colors[n + 1]?.from));
      camera(t, [[0, [-3.5, 0, 0.2], [-3.2, 6.2, 5]], [c.up - 0.5, [-3.4, 0, 0.1], [-3.1, 5.6, 4.5]], [c.up + 0.6, [0.35, 0, 0.1], [0.35, 8.1, 5.4]], [c.down, [0.45, 0, 0.1], [0.45, 7.7, 5.1]]]);
      lamp({ x: 0.3, wide: 0.42, power: 2.7, sky: 0.42, color: "#e6e4ff", wood: NIGHT });
    };
  },

  pincode(g, c) {
    const label = paper(6.9, 4.5, (d, W) => {
      d.fillStyle = INK;
      d.fillRect(0, 0, W, 44);
      text(d, "DELIVER TO", 20, 32, 24, { font: HEAD, weight: 400, color: "#fff", spread: 2 });
      text(d, "Flat 302, Shanti Heights\nAndheri East", 22, 108, 42, { font: HAND, color: "#1a2f7a", line: 1.35 });
      text(d, "PINCODE", 22, 252, 18, { font: TYPE, color: "#6d7568" });
      row(d, 20, 208, W - 40);
    }, { seed: 91, curl: 0.05 });
    const was = [..."400001"], now = [..."400069"];
    const tile = (digit, tone, color, seed) => paper(0.86, 1.14, (d, W) => text(d, digit, W / 2, 92, 88, { font: HEAD, weight: 400, align: "center", color }), { tone, curl: 0.02, seed, sharp: 260 });
    const tiles = was.map((digit, n) => {
      const group = new THREE.Group(), front = tile(digit, "#f5f2ea", INK, 92 + n), back = tile(now[n], "#dcefc4", "#00532f", 99 + n);
      back.rotation.x = Math.PI;
      back.position.y = -0.012;
      group.add(front, back);
      g.add(group);
      return group;
    });
    const phone = device(2.42, 3.6, { round: 0.24 }), { marks } = talks.pincode;
    const bad = press(g, label, "NOT SERVED", { u: 1.95, v: -0.05, turn: 0.1, at: c.bad, gone: c.ok, size: 44, seed: 14 });
    const good = press(g, label, "CHECKED", { u: 2, v: -0.05, turn: -0.06, at: c.ok, size: 48, color: "#0a7a4a", seed: 15 });
    g.add(label, phone);
    return (t) => {
      land(label, t, 0.35, { x: -1.75, z: 0.05, turn: 0.03, from: [-1, 3, 2] });
      const lifted = t < 0.35 ? label.position.y : 0;
      tiles.forEach((group, n) => {
        const at = c.flap + n * 0.13, p = part(t, at, at + 0.34), q = both(p);
        group.visible = label.visible;
        group.position.set(-4.62 + n * 0.98 + (label.position.x + 1.75), 0.09 + lifted + Math.sin(q * Math.PI) * 0.62, 1.3 - n * 0.03 + (label.position.z - 0.05));
        group.rotation.set(-q * Math.PI, 0.03, 0);
      });
      bad(t);
      good(t);
      phone.userData.show(shot("pincode", through(t, [[0, marks.type2 + 3], [c.bad - 0.4, marks.sent2], [c.bad, marks.type3 - 0.1], [c.flap, marks.type3], [c.flap + 0.7, marks.sent3], [c.ok, 99]])), [0, 0.277, 1, 0.7255]);
      lie(phone, 3.55, 0.1, -0.05);
      camera(t, [[0, [-1.5, 0, 0.1], [-1.4, 7.2, 5]], [c.bad - 0.7, [-1.4, 0, 0.3], [-1.3, 6.4, 4.7]], [c.bad + 0.7, [-0.1, 0, 0.2], [-0.1, 8.3, 5.5]], [c.ok + 1.4, [-0.1, 0, 0.2], [-0.1, 7.9, 5.2]]]);
      lamp({ x: 0.3, wide: 0.45, wood: FOREST });
    };
  },

  rules(g, c) {
    const { marks } = talks.stop, far = 13, phones = [0, 1].map(() => device(2.42, 3.6, { round: 0.24 }));
    const refund = paper(4.6, 2.5, (d, W) => text(d, "refund milega kya?", W / 2, 88, 46, { font: HAND, color: "#1a2f7a", align: "center" }), { tone: "#fbf6e6", seed: 111, curl: 0.18 });
    const stop = paper(5.4, 3.9, (d, W) => text(d, "STOP", W / 2, 262, 240, { font: HEAD, weight: 400, color: "#fff", align: "center", spread: 6 }), { tone: "#cf3022", seed: 112, curl: 0.12 });
    const note = paper(8.6, 2.6, (d, W) => {
      text(d, "BEFORE THE AI MODEL READS IT", 24, 40, 17, { font: TYPE, color: "#6d7568" });
      text(d, "Call me on 90000 00012, kal subah", 24, 150, 53, { font: HAND, color: "#1a2f7a" });
    }, { tone: "#fbf6e6", seed: 113, curl: 0.06 });
    const tape = paper(2.95, 0.82, (d, W) => text(d, "[PHONE]", W / 2, 57, 44, { font: TYPE, color: "#ffc23c", align: "center" }), { tone: "#101512", seed: 114, curl: 0.03 });
    const no = press(g, refund, "NO PROMISES", { u: 0.2, v: 0.72, turn: -0.05, at: c.no, size: 50, seed: 16 });
    const means = press(g, stop, "MEANS STOP", { u: 0.95, v: 1.42, turn: 0.05, at: c.stop + 0.5, size: 46, color: INK, seed: 17 });
    phones[0].userData.show(shot("stop", marks.type2 - 0.2), [0, 0.277, 1, 0.7255]);
    phones[1].userData.show(shot("stop", 99), [0, 0.277, 1, 0.7255]);
    lie(phones[0], -far - 2.9, 0.1, 0.05);
    lie(phones[1], -2.9, 0.1, -0.04);
    g.add(...phones, refund, stop, note, tape);
    return (t) => {
      land(refund, t, c.refund, { x: -far + 1.5, z: -0.35, turn: 0.04 });
      no(t);
      land(stop, t, c.stop, { x: 1.4, z: 0, turn: -0.05, from: [0, 4.4, 1], time: 0.22 });
      means(t);
      land(note, t, c.mask, { x: far, z: 0, turn: 0.02 });
      land(tape, t, c.tape + 0.34, { x: far + 0.22, z: 0.13, y: 0.07, turn: 0.035, from: [2.2, 1.6, 0.6], spin: 0.35, time: 0.34 });
      hits.push([c.stop, 0.1]);
      const go = (at) => soft(part(t, at - 0.42, at + 0.02)), x = -far + go(c.stop) * far + go(c.mask) * far;
      camera(t, [[0, [x, 0, 0.2], [x, 7.2, 5]], [9, [x, 0, 0.2], [x, 6.6, 4.6]]]);
      lamp({ x, wide: 0.42, wood: FOREST });
    };
  },

  desk(g, c) {
    const W = 8.6, H = (W * 1640) / 2560, tablet = device(W, H, { round: 0.18, bezel: 0.16, pixels: 297 });
    tablet.userData.show(desk);
    const pen = (x0, y0, x1, y1) => {
      const mark = marker((x1 - x0) * W, (y1 - y0) * H, "fill", "rgba(255,214,40,1)");
      mark.material = new THREE.MeshBasicMaterial({ map: mark.userData.map, transparent: true, blending: THREE.MultiplyBlending, premultipliedAlpha: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4 });
      lie(mark, ((x0 + x1) / 2 - 0.5) * W, ((y0 + y1) / 2 - 0.5) * H, 0, 0.275);
      tablet.add(mark);
      return mark;
    };
    const take = pen(0.392, 0.24, 0.5, 0.3), agreed = pen(0.735, 0.684, 0.882, 0.74), shows = pen(0.735, 0.767, 0.85, 0.796);
    g.add(tablet);
    return (t) => {
      const come = out(part(t, c.in - 0.1, c.in + 0.6));
      lie(tablet, 0, mix(9, 0, come), -0.035 + (1 - come) * 0.25);
      take.userData.grow(out(part(t, c.take, c.take + 0.4)) * (1 - part(t, c.agreed - 0.9, c.agreed - 0.7)));
      agreed.userData.grow(out(part(t, c.agreed, c.agreed + 0.55)));
      shows.userData.grow(out(part(t, c.shows, c.shows + 0.55)));
      camera(t, [[0, [0, 0, 0.1], [0, 7.4, 4.8]], [c.take - 0.5, [0, 0, 0], [0, 7, 4.5]], [c.take + 0.5, [0.1, 0, -0.7], [0.1, 4.7, 2.6], 0.022], [c.agreed - 1.1, [0.3, 0, -0.6], [0.3, 4.6, 2.6], 0.022], [c.agreed, [2.35, 0, 0.75], [2.3, 3.7, 3.1], 0.022], [c.shows + 2, [2.35, 0, 0.9], [2.3, 3.4, 3.1], 0.022]]);
      lamp({ wide: 0.46, power: 3, wood: FOREST });
    };
  },

  numbers(g, c) {
    const far = 15, random = chance(23);
    const field = (count, right, columns, x0) => {
      const wrong = new Set([...Array(count).keys()].sort(() => random() - 0.5).slice(0, count - right)), step = 10.4 / columns;
      const dots = new THREE.InstancedMesh(new THREE.CylinderGeometry(step * 0.37, step * 0.37, 0.09, 20), new THREE.MeshStandardMaterial({ roughness: 0.45 }), count), at = new THREE.Object3D(), color = new THREE.Color();
      dots.castShadow = dots.receiveShadow = true;
      dots.frustumCulled = false;
      g.add(dots);
      return (t, from) => {
        for (let n = 0; n < count; n++) {
          const col = n % columns, line = Math.floor(n / columns), here = from + col * 0.028 + line * 0.035, drop = part(t, here - 0.18, here);
          at.position.set(x0 + (col - (columns - 1) / 2) * step, 0.05 + (1 - into(drop)) * 2 * (drop < 1 ? 1 : 0), -2.55 + line * step);
          at.scale.setScalar(drop > 0 ? 1 : 0.0001);
          at.updateMatrix();
          dots.setMatrixAt(n, at.matrix);
          dots.setColorAt(n, color.set(wrong.has(n) ? "#d23a28" : "#4fae2b"));
        }
        dots.instanceMatrix.needsUpdate = dots.instanceColor.needsUpdate = true;
      };
    };
    const result = (a, b, words, color, seed) => paper(7.2, 1.95, (d, W) => {
      text(d, a, 22, 165, 160, { font: HEAD, weight: 400, color, spread: 2 });
      text(d, `of ${b}`, 290, 84, 52, { font: HEAD, weight: 400, color: "#5c665b" });
      text(d, words, 292, 122, 23, { weight: 700, line: 1.3 });
    }, { seed, curl: 0.14 });
    const dots = [field(279, 279, 31, -far), field(296, 216, 37, 0)];
    const cards = [result("279", "279", "of the client's own conversations\nended right, from start to end", GREEN, 121), result("216", "296", "hard ones, locked away\nbefore we tuned the rules", "#b86b00", 122)];
    const honest = paper(4, 0.86, (d, W) => text(d, "We publish both.", W / 2, 57, 40, { font: HAND, align: "center", color: "#fff" }), { tone: "#07402a", seed: 123, curl: 0.12 });
    honest.scale.setScalar(0.8);
    const twiceCard = paper(7.4, 4.5, (d, W) => {
      text(d, "DOUBLE BOOKINGS", W / 2, 88, 72, { font: HEAD, weight: 400, align: "center", spread: 2 });
      text(d, "in 1,828 changes at a simulated courier", W / 2, 426, 19, { font: TYPE, weight: 500, align: "center", color: "#55604f" });
    }, { seed: 124, curl: 0.12 });
    const zero = press(g, twiceCard, "ZERO", { v: 0.26, turn: 0.05, at: c.zero, size: 132, color: "#00633a", seed: 18 });
    g.add(...cards, honest, twiceCard);
    return (t) => {
      dots[0](t, c.a + 0.1);
      dots[1](t, c.b + 0.1);
      land(cards[0], t, c.a + 0.5, { x: -far, z: 1.55, turn: 0.025, y: 0.02 });
      land(cards[1], t, c.b + 0.5, { x: -0.3, z: 1.35, turn: -0.02, y: 0.02 });
      land(honest, t, c.both, { x: 2.35, z: 0.6, turn: -0.05, y: 0.05 });
      flat(cards[1], t, c.both);
      land(twiceCard, t, c.c, { x: far, z: 0.1, turn: 0.02 });
      zero(t);
      const go = (at) => soft(part(t, at - 0.42, at + 0.02)), x = -far + go(c.b) * far + go(c.c) * far;
      camera(t, [[0, [x, 0, 0], [x, 8.6, 5.6]], [18, [x, 0, 0], [x, 7.8, 5.1]]]);
      lamp({ x, wide: 0.5, wood: FOREST });
    };
  },

  crash(g, c) {
    const steps = ["Save\nthe yes", "Send it to\nthe courier", "Check\nits answer", "Save\nthe proof", "Tell the\ncustomer"], gap = 2.12;
    const cards = steps.map((words, n) => paper(1.92, 1.65, (d) => {
      text(d, String(n + 1), 14, 52, 46, { font: HEAD, weight: 400, color: GOLD });
      text(d, words, 14, 96, 28, { weight: 800, line: 1.12 });
    }, { seed: 131 + n, curl: 0.16 }));
    cards.forEach((card, n) => lie(card, (n - 2) * gap, -0.25 + (n % 2 ? 0.09 : -0.04), [0.05, -0.04, 0.03, -0.05, 0.04][n]));
    const thread = twine([[-5.6, 0.05, 1.15], [-3.6, 0.05, 1.28], [-1.2, 0.05, 1.1], [1.2, 0.05, 1.28], [3.6, 0.05, 1.12], [5.6, 0.05, 1.22]]);
    const token = parcel(0.62, 0.42, 0.52, { label: false });
    const right = paper(6.2, 1.7, (d, W) => text(d, "ENDED RIGHT", W / 2, 132, 118, { font: HEAD, weight: 400, align: "center", color: "#fff", spread: 3 }), { tone: "#0b7a49", seed: 19, curl: 0.12 });
    g.add(...cards, thread, token, right);
    return (t) => {
      thread.userData.grow(1);
      const slot = (c.cutEnd - c.cut) / 9, n = clamp(Math.floor((t - c.cut) / slot), 0, 8), inside = (t - c.cut) - n * slot, running = t > c.cut && t < c.cutEnd;
      // Before a step, after a step: the token waits in the dark and goes on when the light is back.
      const at = (k) => (Math.ceil(k / 2) - 2) * gap + (k % 2 ? -0.72 : 0.72) * (k === 0 ? -1 : 1);
      const x = t < c.cut ? at(0) - 0.5 : t >= c.cutEnd ? mix(at(8), 2 * gap + 0.75, part(t, c.cutEnd, c.cutEnd + 0.3)) : mix(at(Math.max(0, n - 1)), at(n), soft(part(inside, 0.17, slot * 0.8)));
      lie(token, x, 1.2, 0.2 + x * 0.12, 0.02);
      const off = running && inside < 0.17;
      land(right, t, c.ok, { x: 0.1, z: 0.25, turn: 0.045, y: 0.2, from: [0, 4.2, 1.2], spin: 0.25, time: 0.24 });
      hits.push([c.ok, 0.08]);
      camera(t, [[0, [0, 0, 0.25], [0, 8.4, 5.6]], [c.cutEnd, [0, 0, 0.25], [0, 7.9, 5.3]], [c.ok + 0.6, [0, 0, 0.1], [0, 7.4, 5]]]);
      lamp({ wide: 0.5, power: off ? 0.03 : running && inside < 0.24 ? 4.2 : 3.1, sky: off ? 0.05 : 0.3, wood: NIGHT });
    };
  },

  home(g, c) {
    const house = doorway(), box = parcel(), under = new THREE.Group();
    const leaf = (day, date, tone, seed) => paper(1.7, 1.9, (d, W) => {
      d.fillStyle = tone;
      d.fillRect(0, 0, W, 48);
      text(d, day, W / 2, 36, 31, { font: HEAD, weight: 400, color: "#fff", align: "center", spread: 3 });
      text(d, date, W / 2, 158, 112, { font: HEAD, weight: 400, align: "center" });
    }, { seed, curl: 0.12, tone: "#f8f4e8" });
    const monday = leaf("MONDAY", "28", GREEN, 141), sunday = leaf("SUNDAY", "27", "#8b8f86", 142);
    lie(house, 0, -1.4);
    under.add(monday);
    lie(monday, -2.7, 1.2, 0.16);
    g.add(house, box, under, sunday);
    return (t) => {
      const knock = [c.k1, c.k2, c.k3, c.k4].reduce((s, k) => s + (t > k ? Math.exp(-(t - k) * 22) * Math.sin((t - k) * 90) : 0), 0), open = both(part(t, c.open, c.open + 1.1)), tear = part(t, 1.25, 1.95);
      sunday.visible = tear < 1;
      sunday.position.set(-2.7 - into(tear) * 5, 0.05 + Math.sin(tear * 2.4) * 2.2, 1.2 + into(tear) * 3);
      sunday.rotation.set(-tear * 2.4, 0.16 + tear, tear * 1.8);
      const { hinge, inside, person, glow, panes } = house.userData;
      person.visible = open > 0.02;
      person.position.x = -0.2 + Math.sin(t * 2.2) * 0.012;
      hinge.rotation.y = 0.012 * knock + open * 1.75;
      inside.material.color.set("#ffc56e").multiplyScalar(open * 1.05);
      glow.intensity = open * 7;
      for (const pane of panes) pane.material.emissiveIntensity = 0.12 + open * 0.75;
      const go = both(part(t, c.take, c.take + 1.15));
      lie(box, mix(1.55, 1.02, soft(part(go, 0, 0.7))), mix(0.75, -0.62, go), mix(-0.32, -0.08, go), 0.12 * soft(part(go, 0.25, 0.5)));
      camera(t, [[0, [-0.6, 1.5, 0], [-2.6, 4, 9.8], 0.032], [c.k3, [-0.2, 1.7, -0.6], [-1.6, 3.6, 10], 0.032], [c.open + 0.9, [0, 1.75, -1], [-0.5, 3, 9.2], 0.032], [c.take + 3.5, [0, 1.7, -1], [-0.2, 2.8, 8.3], 0.032]]);
      lamp({ x: 0, z: 1, from: [-8, 8, 7.5], wide: 0.5, power: 3.7, sky: 0.75, color: "#ffe6bd", wood: OAK, size: 0.35 });
    };
  },

  end(g, c) {
    const name = paper(8.8, 2.65, (d, W) => {
      d.drawImage(logo, 44, 42, 176, 176);
      text(d, "SecondKnock", 238, 172, 98, { weight: 800, spread: -3 });
    }, { tone: "#fbf8ee", seed: 151, curl: 0.12, sharp: 220 });
    const line = paper(7.9, 0.98, (d, W) => text(d, "Every failed delivery deserves a second knock.", W / 2, 62, 36, { font: HAND, align: "center", color: "#fff" }), { tone: "#07402a", seed: 152, curl: 0.12 });
    const url = paper(8.9, 0.98, (d, W) => {
      text(d, "TRY IT AS A CUSTOMER", 20, 30, 13, { font: TYPE, color: "#8a5a00" });
      text(d, "secondknock.indiasouthcentral.cloudapp.azure.com/try", 20, 72, 27, { font: TYPE, color: INK, spread: -0.5 });
    }, { tone: "#ffd45e", seed: 153, curl: 0.1 });
    const box = parcel(1.9, 1.05, 1.5, { seed: 7 });
    lie(box, 5.7, -2.3, -0.4);
    g.add(name, line, url, box);
    return (t) => {
      small.textContent = t > c.url ? "A working demo. The people are invented, and the courier is a sandbox." : "";
      land(name, t, c.k2, { x: -0.1, z: -1.15, turn: 0.02, from: [0, 4, 1], spin: 0.2, time: 0.26 });
      land(line, t, c.line + 0.2, { x: -0.2, z: 0.75, turn: -0.025, y: 0.05 });
      land(url, t, c.url, { x: 0.1, z: 1.85, turn: 0.012, y: 0.05 });
      hits.push([c.k2, 0.08]);
      camera(t, [[0, [0, 0, 0.1], [0, 8.8, 5.6]], [9, [0, 0, 0.1], [0, 7.9, 5.1]]]);
      lamp({ wide: 0.48, power: 3.3, wood: FOREST });
    };
  },
};

// --- Time ------------------------------------------------------------------------------------

// What is on the table, said at the moment it lies there: [scene, from, to, words].
const TAGS = [
  ["second", (c) => c.phone + 0.3, null, "Recorded on the live site"],
  ["chat", null, null, "Recorded on the live site"],
  ["langs", null, null, "Recorded on the live site"],
  ["call", (c) => c.up, null, "The product's own voice"],
  ["pincode", null, null, "Recorded on the live site"],
  ["rules", null, (c) => c.mask - 0.3, "Recorded on the live site"],
  ["desk", null, null, "The live site, 27 December"],
];
const built = [];
let logo, desk;

function seek(time) {
  const now = clamp(time, 0, TIMING.length - 1e-4), index = Math.max(0, TIMING.scenes.findLastIndex((s) => s.at <= now)), scene = TIMING.scenes[index], t = now - scene.at;
  built.forEach((b, n) => (b.group.visible = n === index));
  hits = [];
  built[index].update(t);
  // A hit shakes the table a little.
  for (const [at, strong] of hits) if (t >= at && t < at + 0.6) {
    const k = Math.exp(-(t - at) * 15) * strong;
    studio.look.from.y += k * Math.sin((t - at) * 75);
    studio.look.from.x += k * 0.5 * Math.sin((t - at) * 61 + 1);
  }
  // From one place of the table to the next.
  const leave = index < built.length - 1 ? into(part(t, scene.length - 0.24, scene.length)) : 0, come = index ? 1 - out(part(t, 0, 0.3)) : 0, away = leave * 9 - come * 9;
  for (const v of [studio.look.from, studio.look.to]) v.x += away;
}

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
const small = document.getElementById("small"), CAPTIONS = captions(), caption = document.getElementById("caption"), tag = document.getElementById("tag");

function draw(time, count = passes) {
  studio.lastPass.uniforms.fade.value = soft(part(time, 0, 0.5)) * soft(1 - part(time, TIMING.length - 0.5, TIMING.length - 0.05));
  studio.picture(seek, time, count, 0.55 / FPS);
  const now = CAPTIONS.find((x) => time >= x.from && time < x.to), scene = TIMING.scenes.findLast((s) => s.at <= time);
  caption.textContent = now?.text ?? "";
  caption.className = now?.who ?? "";
  if (scene?.id !== "end") small.textContent = "";
  const at = time - (scene?.at ?? 0), [, , , words] = TAGS.find(([id, from, to]) => id === scene?.id && at >= (from?.(scene.cues) ?? 0) && at < (to?.(scene.cues) ?? Infinity)) ?? [];
  tag.textContent = words ?? "";
}

async function start() {
  await Promise.all([...document.fonts].map((f) => f.load()));
  [logo, desk] = await Promise.all([picture(LOGO), picture("shots/desk.jpg")]);
  await Promise.all(["booking", "pincode", "stop", "english", "hindi", "tamil"].map(load));
  for (const scene of TIMING.scenes) {
    const group = new THREE.Group(), update = SCENES[scene.id](group, scene.cues, scene);
    studio.scene.add(group);
    built.push({ group, update });
  }
  window.seek = draw;
  if (window.isRendering) return;
  const begin = performance.now() - Number(location.hash.slice(1) || 0) * 1000;
  const loop = () => (draw(((performance.now() - begin) / 1000) % TIMING.length, 2), requestAnimationFrame(loop));
  location.hash.includes("!") ? draw(Number(location.hash.slice(2))) : loop();
}
start().catch((error) => ((window.failed = String(error.stack ?? error)), console.error(error)));
