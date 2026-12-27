/*
 * The places of the film. Each one is built when the film comes to it, and is then a function of the
 * time in its scene: the same time always gives the same picture.
 *
 *   PLACES[name](cues, scene, shots) -> { place, update(t) }
 */
import {
  GOLD, GREEN, INK, LIME, Place, RED, RoundedBoxGeometry, SANS, SKIN, THREE, TYPE, WHITE,
  beam, both, box, canvas, chance, clamp, flare, gift, into, letters, lit, many, MARK, mark, mat, mesh, mix, out, panel, part, phone, sign, slab, soft, spring, text, texture, trolley, tube, van,
} from "./world.js";

/** 0, then 1 between two moments, then 0 again, with soft edges. */
const during = (t, from, to, edge = 0.25) => soft(part(t, from - edge, from)) * (1 - soft(part(t, to, to + edge)));
/** A lamp that starts: it blinks twice before it stays on. */
const start = (t, at) => (t < at ? 0 : t < at + 0.05 ? 0.7 : t < at + 0.11 ? 0.1 : t < at + 0.15 ? 0.8 : t < at + 0.2 ? 0.3 : 1);

// --- The corridor with the door ----------------------------------------------------------------

function tiles() {
  const c = canvas(1024, 1024), g = c.getContext("2d");
  g.drawImage(SKIN.stone, 0, 0);
  g.globalCompositeOperation = "multiply";
  for (const [x, y] of [[0, 0], [1, 1], [0, 1], [1, 0]]) {
    g.fillStyle = x === y ? "#e6d8b8" : "#2f6b53";
    g.fillRect(x * 512, y * 512, 512, 512);
  }
  g.globalCompositeOperation = "source-over";
  g.fillStyle = "rgba(20,18,12,.8)";
  for (const k of [0, 512]) (g.fillRect(k - 2, 0, 4, 1024), g.fillRect(0, k - 2, 1024, 4));
  return c;
}
function rangoli() {
  const c = canvas(1024, 1024), g = c.getContext("2d");
  g.translate(512, 512);
  const petals = (count, far, long, wide, color, turn = 0) => {
    for (let n = 0; n < count; n++) {
      g.save();
      g.rotate((n / count + turn / count) * Math.PI * 2);
      g.fillStyle = color;
      g.beginPath();
      g.moveTo(0, far);
      g.quadraticCurveTo(wide, far + long * 0.55, 0, far + long);
      g.quadraticCurveTo(-wide, far + long * 0.55, 0, far);
      g.fill();
      g.strokeStyle = "rgba(255,250,235,.95)";
      g.lineWidth = 5;
      g.stroke();
      g.restore();
    }
  };
  petals(16, 330, 150, 80, "#e2472c");
  petals(16, 350, 110, 50, "#ffb224", 0.5);
  petals(16, 215, 140, 74, "#1f8f63");
  petals(8, 90, 170, 110, "#ffb224");
  petals(8, 80, 130, 70, "#d8347c", 0.5);
  g.fillStyle = "#fff4dc";
  g.beginPath();
  g.arc(0, 0, 60, 0, 7);
  g.fill();
  for (let n = 0; n < 48; n++) (g.beginPath(), g.arc(Math.cos((n / 48) * 6.2832) * 495, Math.sin((n / 48) * 6.2832) * 495, 9, 0, 7), g.fill());
  // Powder: it does not cover evenly.
  g.globalCompositeOperation = "destination-out";
  const random = chance(12);
  for (let n = 0; n < 5200; n++) ((g.globalAlpha = 0.25 + random() * 0.6), g.fillRect(random() * 1024 - 512, random() * 1024 - 512, 1 + random() * 3, 1 + random() * 3));
  return texture(c);
}
function screenWall(w, h) {
  const s = new THREE.Shape().moveTo(0, 0).lineTo(w, 0).lineTo(w, h).lineTo(0, h).lineTo(0, 0), step = 0.235, across = Math.floor((w - 0.05) / step), down = Math.floor((h - 0.05) / step);
  for (let a = 0; a < across; a++) for (let b = 0; b < down; b++) {
    const x = (w - across * step) / 2 + (a + 0.5) * step, y = (h - down * step) / 2 + (b + 0.5) * step, r = step * 0.43, k = r * 0.42, hole = new THREE.Path().moveTo(x + r, y);
    for (let q = 0; q < 4; q++) {
      const u = (q * Math.PI) / 2 + Math.PI / 4, v = ((q + 1) * Math.PI) / 2;
      hole.quadraticCurveTo(x + Math.cos(u - 0.4) * r * 1.05, y + Math.sin(u - 0.4) * r * 1.05, x + Math.cos(u) * k * 1.4, y + Math.sin(u) * k * 1.4);
      hole.quadraticCurveTo(x + Math.cos(u + 0.4) * r * 1.05, y + Math.sin(u + 0.4) * r * 1.05, x + Math.cos(v) * r, y + Math.sin(v) * r);
    }
    s.holes.push(hole);
  }
  return new THREE.ExtrudeGeometry(s, { depth: 0.07, bevelEnabled: false, curveSegments: 5 });
}
function plant(seed, size = 1) {
  const group = new THREE.Group(), random = chance(seed);
  const pot = [[0, 0], [0.13, 0], [0.19, 0.27], [0.215, 0.28], [0.215, 0.33], [0.18, 0.33], [0.17, 0.29], [0, 0.29]].map(([x, y]) => new THREE.Vector2(x, y));
  group.add(mesh(new THREE.LatheGeometry(pot, 40), mat("#b4573a", { rough: 0.5, skin: SKIN.plaster, repeat: [2, 1] })));
  const leaf = new THREE.PlaneGeometry(0.15, 0.62, 4, 10).translate(0, 0.31, 0), at = leaf.attributes.position;
  for (let n = 0; n < at.count; n++) {
    const y = at.getY(n) / 0.62;
    at.setXYZ(n, at.getX(n) * Math.sin(Math.min(1, y * 1.02 + 0.05) * Math.PI) ** 0.8, at.getY(n) * (1 - 0.18 * y), -0.42 * y * y + Math.abs(at.getX(n)) * 0.5);
  }
  leaf.computeVertexNormals();
  const count = 26, green = new THREE.MeshStandardMaterial({ color: "#fff", roughness: 0.38, side: THREE.DoubleSide }), leaves = new THREE.InstancedMesh(leaf, green, count), dummy = new THREE.Object3D();
  for (let n = 0; n < count; n++) {
    const long = 0.75 + random() * 0.75;
    dummy.position.set((random() - 0.5) * 0.1, 0.27, (random() - 0.5) * 0.1);
    dummy.rotation.set(-0.05 - random() * 0.75, n * 2.4, 0, "YXZ");
    dummy.scale.set(long, long, long);
    dummy.updateMatrix();
    leaves.setMatrixAt(n, dummy.matrix);
    leaves.setColorAt(n, new THREE.Color().setHSL(0.36 + random() * 0.05, 0.55, 0.13 + random() * 0.13));
  }
  leaves.castShadow = leaves.receiveShadow = true;
  group.add(leaves);
  group.scale.setScalar(size);
  return group;
}
/** Marigolds on a string over the door. */
function garland(wide, high) {
  const group = new THREE.Group(), points = [], random = chance(44), arcs = 5;
  for (let a = 0; a < arcs; a++) for (let n = 0; n < 15; n++) {
    const u = n / 15;
    points.push([(-0.5 + (a + u) / arcs) * wide, high - Math.sin(u * Math.PI) * 0.17, 0.03]);
  }
  for (const side of [-1, 1]) for (let n = 0; n < 17; n++) points.push([(side * wide) / 2, high - n * 0.043, 0.03]);
  const flower = new THREE.IcosahedronGeometry(0.034, 2), at = flower.attributes.position;
  for (let n = 0; n < at.count; n++) {
    const v = new THREE.Vector3().fromBufferAttribute(at, n), k = 1 + 0.2 * Math.sin(v.x * 260) * Math.sin(v.y * 260 + 1) * Math.sin(v.z * 260 + 2);
    at.setXYZ(n, v.x * k, v.y * k, v.z * k);
  }
  flower.computeVertexNormals();
  const flowers = many(flower, new THREE.MeshStandardMaterial({ roughness: 0.8 }), points.length);
  points.forEach(([x, y, z], n) => flowers.userData.set(n, x, y, z + random() * 0.012, 0.92 + random() * 0.35, undefined, undefined, random() * 6, n % 5 < 3 ? "#ff7a08" : "#ffc21a"));
  group.add(flowers);
  const leaf = new THREE.ConeGeometry(0.036, 0.17, 4).scale(1, -1, 0.18), leaves = many(leaf, new THREE.MeshStandardMaterial({ roughness: 0.45 }), arcs + 1);
  for (let n = 0; n <= arcs; n++) leaves.userData.set(n, (-0.5 + n / arcs) * wide, high - 0.1, 0.045, 1, 1, 1, 0, "#1c6b39");
  group.add(leaves);
  return group;
}

function corridor(morning) {
  const place = new Place(morning
    ? { room: "morning", shine: 0.42, fog: "#d9b98a", thick: 0.012, expose: 0.98, bloom: 1.25, shade: "#3a2a12", light: "#fff1d8" }
    : { room: "night", shine: 0.3, fog: "#04070e", thick: 0.03, expose: 1.3, bloom: 1.15, shade: "#0a2d5a", light: "#fff0da" });
  const cream = (repeat) => mat("#d8c9a8", { rough: 0.6, skin: SKIN.plaster, repeat, bump: 1.4 }), green = (repeat) => mat("#2a7a5d", { rough: 0.24, skin: SKIN.plaster, repeat, bump: 0.7 }), teak = mat("#6d3a1c", { rough: 0.36, skin: SKIN.wood, bump: 1.2 }), brass = mat("#e0a63c", { rough: 0.2, metal: 1 });
  const long = 19, map = texture(tiles(), true, [3, long / 1.133]);
  place.floor(3.4, long, new THREE.MeshStandardMaterial({ map, roughness: 0.3, roughnessMap: texture(SKIN.stone, false, [2, 9]) }), { strong: 0.95, blur: 0.012, least: 0.2, at: [0, 0, long / 2] });
  // Left: a wall with the doors of the neighbours. Right: openings with a stone screen.
  const add = (...things) => place.add(...things);
  add(box(0.2, 1.75, long, cream([6, 1]), [-1.8, 2.12, long / 2], 0), box(0.21, 1.25, long, green([6, 1]), [-1.8, 0.62, long / 2], 0), box(0.24, 0.05, long, teak, [-1.79, 1.27, long / 2], 0));
  add(box(0.2, 0.98, long, green([6, 1]), [1.8, 0.49, long / 2], 0), box(0.2, 0.55, long, cream([6, 0.4]), [1.8, 2.73, long / 2], 0), box(0.3, 0.05, long, mat("#cbbd9c", { rough: 0.4 }), [1.78, 1, long / 2], 0.01));
  const stone = mat("#cdbb95", { rough: 0.7, skin: SKIN.plaster, bump: 1 });
  for (let n = 0; n < 5; n++) {
    const z = 0.9 + n * 3.7;
    add(box(0.26, 1.6, 0.7, cream([0.4, 0.8]), [1.8, 1.72, z + 3.35], 0.01));
    const lace = mesh(screenWall(3, 1.46), stone, [1.76, 1.0, z + 3]);
    lace.rotation.y = Math.PI / 2;
    add(lace);
  }
  add(box(0.26, 1.6, 0.9, cream([0.4, 0.8]), [1.8, 1.72, 0.45], 0.01));
  add(box(3.8, 0.2, long, mat("#c9bb9b", { rough: 0.8 }), [0, 3.1, long / 2], 0));
  for (let n = 0; n < 6; n++) add(box(3.6, 0.2, 0.24, cream([2, 0.2]), [0, 2.92, 0.6 + n * 3.5], 0.01));
  for (const z of [5.2, 11.4]) {
    add(box(0.1, 2.2, 1.24, mat("#3c1f10", { rough: 0.4 }), [-1.7, 1.1, z], 0.01), box(0.08, 2.05, 1.02, mat("#4d2914", { rough: 0.35, skin: SKIN.wood }), [-1.66, 1.03, z], 0.01), mesh(new THREE.SphereGeometry(0.035, 20, 16), brass, [-1.59, 1.02, z + 0.38]));
    add(box(0.5, 0.02, 0.8, mat("#4b3b2a", { rough: 1 }), [-1.35, 0.012, z], 0.01));
  }
  // The wall at the end, around the door.
  const dw = 1.16, dh = 2.18, end = new THREE.Shape().moveTo(-1.9, 0).lineTo(-dw / 2, 0).lineTo(-dw / 2, dh).lineTo(dw / 2, dh).lineTo(dw / 2, 0).lineTo(1.9, 0).lineTo(1.9, 3.1).lineTo(-1.9, 3.1).lineTo(-1.9, 0);
  add(mesh(new THREE.ExtrudeGeometry(end, { depth: 0.2, bevelEnabled: false }), cream([0.5, 0.5]), [0, 0, -0.2]));
  for (const s of [-1, 1]) add(box(1.1, 1.25, 0.03, green([1, 1]), [s * 1.24, 0.62, 0.01], 0), box(1.05, 0.05, 0.06, teak, [s * 1.22, 1.27, 0.02], 0.01), box(0.12, dh + 0.1, 0.32, teak, [s * (dw / 2 + 0.05), (dh + 0.1) / 2, -0.04], 0.015));
  add(box(dw + 0.34, 0.14, 0.34, teak, [0, dh + 0.09, -0.04], 0.015), box(dw + 0.1, 0.03, 0.36, mat("#8f8a80", { rough: 0.35, skin: SKIN.stone }), [0, 0.012, -0.05], 0.005));
  const hinge = new THREE.Group(), leafWide = dw - 0.02;
  hinge.position.set(-dw / 2 + 0.01, 0.035, -0.1);
  hinge.add(box(leafWide, dh - 0.05, 0.06, teak, [leafWide / 2, (dh - 0.05) / 2, 0], 0.008));
  for (const [y, h] of [[0.16, 0.72], [1.02, 0.98]]) for (const s of [0, 1]) {
    hinge.add(box(leafWide / 2 - 0.13, h, 0.03, mat("#582c14", { rough: 0.36, skin: SKIN.wood }), [leafWide * (0.27 + 0.46 * s), y + h / 2, 0.025], 0.012));
    hinge.add(box(leafWide / 2 - 0.23, h - 0.1, 0.03, teak, [leafWide * (0.27 + 0.46 * s), y + h / 2, 0.042], 0.014));
  }
  // The knocker: a brass plate and a ring that swings.
  const plate = mesh(new THREE.CylinderGeometry(0.07, 0.078, 0.03, 36).rotateX(Math.PI / 2), brass, [leafWide / 2, 1.5, 0.045]), swing = new THREE.Group();
  swing.position.set(leafWide / 2, 1.5, 0.075);
  swing.add(mesh(new THREE.TorusGeometry(0.078, 0.013, 14, 40), brass, [0, -0.078, 0]), mesh(new THREE.SphereGeometry(0.026, 20, 16), brass, [0, -0.158, 0]));
  hinge.add(plate, swing, mesh(new THREE.SphereGeometry(0.024, 20, 16), brass, [leafWide / 2, 1.5, 0.075]));
  hinge.add(box(0.04, 0.2, 0.02, brass, [leafWide - 0.075, 1.02, 0.045], 0.008), mesh(new THREE.CapsuleGeometry(0.012, 0.1, 6, 14).rotateZ(Math.PI / 2), brass, [leafWide - 0.115, 1.05, 0.085]));
  const number = letters("302", 0.085, brass, { depth: 0.16, bevel: 0.03 });
  number.position.set(leafWide / 2, 1.72, 0.045);
  hinge.add(number);
  add(hinge);
  const flowers = garland(dw + 0.22, dh + 0.06);
  flowers.position.z = 0.15;
  add(flowers);
  const carpet = new THREE.Mesh(new THREE.PlaneGeometry(1.75, 1.75).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial({ map: rangoli(), transparent: true, roughness: 0.95, polygonOffset: true, polygonOffsetFactor: -2 }));
  carpet.position.set(0, 0.004, 1.25);
  carpet.receiveShadow = true;
  add(carpet);
  for (const [s, seed] of [[-1, 5], [1, 9]]) {
    const p = plant(seed, 1.15);
    p.position.set(s * 1.22, 0, 0.42);
    add(p);
  }
  const lamps = [2.3, 5.9, 9.5, 13.1].map((z) => {
    const globe = mesh(new THREE.SphereGeometry(0.13, 32, 24), lit("#ffd9a0", 1), [0, 2.62, z], false), light = place.glow([0, 2.45, z], "#ffb766", 1), halo = flare("#ffc987", 1.3, 0);
    add(mesh(new THREE.CylinderGeometry(0.02, 0.05, 0.28, 16), brass, [0, 2.86, z]), globe, halo);
    halo.position.set(0, 2.62, z);
    return (p) => (globe.material.userData.power(0.03 + p * 5), (light.intensity = p * 3.4), halo.userData.power(p * 0.42));
  });
  const parcel = gift(), cart = trolley(), ride = new THREE.Group();
  parcel.position.y = 0.193;
  ride.add(parcel, cart);
  add(ride);
  const knocks = (t, times) => {
    let a = 0;
    for (const at of times) if (at !== undefined) a = Math.max(a, t < at ? soft(part(t, at - 0.2, at - 0.07)) * (1 - into(part(t, at - 0.07, at))) : 0.14 * Math.exp(-(t - at) * 14) * Math.abs(Math.sin((t - at) * 30)));
    swing.rotation.x = -a * 0.95;
  };
  return { place, hinge, ride, lamps, knocks };
}

// --- Glass, keys and other small things ---------------------------------------------------------

const glassy = (color = "#0c1a15", opacity = 0.55) => new THREE.MeshPhysicalMaterial({ color: "#000", roughness: 0.04, transparent: true, opacity, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending, clearcoat: 1, clearcoatRoughness: 0.02, envMapIntensity: 1.5, specularColor: new THREE.Color(color).lerp(new THREE.Color("#fff"), 0.75) });
/** The key of one booking, in a glass capsule. */
function keyCapsule(color = "#ffb224") {
  const group = new THREE.Group(), gold = mat(color, { rough: 0.22, metal: 0.85, glow: color, glowing: 0.55 }), key = new THREE.Group();
  key.scale.setScalar(1.18);
  key.add(mesh(new THREE.TorusGeometry(0.085, 0.024, 14, 36), gold, [-0.15, 0, 0]), mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.3, 16).rotateZ(Math.PI / 2), gold, [0.07, 0, 0]), box(0.032, 0.09, 0.03, gold, [0.19, -0.05, 0], 0.005), box(0.032, 0.065, 0.03, gold, [0.13, -0.04, 0], 0.005));
  const shell = mesh(new THREE.CapsuleGeometry(0.17, 0.36, 12, 32).rotateZ(Math.PI / 2), glassy("#fff3d6", 0.6), [0, 0, 0], false), halo = flare(color, 1.7, 0.4);
  for (const s of [-1, 1]) group.add(mesh(new THREE.TorusGeometry(0.172, 0.016, 10, 36).rotateY(Math.PI / 2), mat("#d9dfdc", { rough: 0.2, metal: 1 }), [s * 0.17, 0, 0]));
  group.add(key, shell, halo);
  group.userData = { key, halo: halo.userData.power, gold };
  return group;
}
function glassTube(from, to, radius, rings) {
  const group = new THREE.Group(), a = new THREE.Vector3(...from), b = new THREE.Vector3(...to), long = a.distanceTo(b), pipe = mesh(new THREE.CylinderGeometry(radius, radius, long, 48, 1, true), glassy("#d5f5e6", 0.5), a.clone().lerp(b, 0.5).toArray(), false);
  pipe.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), b.clone().sub(a).normalize());
  group.add(pipe);
  const hoops = [];
  for (let n = 0; n <= rings; n++) {
    const steel = mat("#b9c3bf", { rough: 0.22, metal: 1, glow: LIME, glowing: 0 }), hoop = mesh(new THREE.TorusGeometry(radius * 1.02, radius * 0.085, 14, 48), steel, a.clone().lerp(b, n / rings).toArray());
    hoop.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), b.clone().sub(a).normalize());
    group.add(hoop);
    hoops.push(steel);
  }
  group.userData = { hoops };
  return group;
}
/** Sparks from one point, `t` seconds after the hit. */
function sparks(count, color, seed = 3) {
  const random = chance(seed), geometry = new THREE.BufferGeometry(), at = new Float32Array(count * 3), way = Array.from({ length: count }, () => {
    const a = random() * 6.283, b = Math.acos(2 * random() - 1), v = 0.6 + random() ** 2 * 3.4;
    return [Math.sin(b) * Math.cos(a) * v, Math.cos(b) * v + 0.6, Math.sin(b) * Math.sin(a) * v];
  });
  geometry.setAttribute("position", new THREE.BufferAttribute(at, 3));
  const points = new THREE.Points(geometry, new THREE.PointsMaterial({ color, size: 0.05, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false })), base = new THREE.Color(color);
  points.frustumCulled = false;
  points.userData.fly = (t) => {
    points.visible = t > 0 && t < 1.8;
    if (!points.visible) return;
    points.material.color.copy(base).multiplyScalar(5 * (1 - t / 1.8) ** 2);
    way.forEach(([x, y, z], n) => at.set([(x * (1 - Math.exp(-2.4 * t))) / 2.4, (y * (1 - Math.exp(-2.4 * t))) / 2.4 - 1.5 * t * t, (z * (1 - Math.exp(-2.4 * t))) / 2.4], n * 3));
    geometry.attributes.position.needsUpdate = true;
  };
  return points;
}
/** A dark hall with a floor like still water. */
function hall({ fog = "#030a07", thick = 0.035, tone = "#0c1713", strong = 0.8, size = 80, line = "#2bbf86", reach = 0, ...more } = {}) {
  const place = new Place({ room: "steel", shine: 0.5, fog, thick, expose: 1.2, ...more });
  // Far away: pillars with a line of light, so that the hall has an end.
  const far = many(new THREE.BoxGeometry(1, 1, 1), mat("#0e1a17", { rough: 0.5, metal: 0.4 }), 64), light = lit(line, 0.75), lines = many(new THREE.BoxGeometry(1, 1, 1), light, 64, false);
  for (let n = 0; n < 64; n++) {
    const x = ((n % 32) - 15.5) * 3.6 + (reach ? reach / 2 : 0), z = n < 32 ? -11 : -17;
    far.userData.set(n, x, 5, z, 0.7, 10, 0.7);
    lines.userData.set(n, x + 0.42, 4.2, z + 0.36, 0.045, 7.4, 0.045);
  }
  const air = flare(line, 30, 0.16);
  air.position.set(0, 3.4, -13);
  place.add(far, lines, air);
  place.air = air;
  place.tint = (color) => ((light.userData.color.set(color), light.userData.power(0.75)), air.material.userData.color.set(color), air.userData.power(0.12));
  place.tint(line);
  place.floor(size, size, new THREE.MeshPhysicalMaterial({ color: tone, roughness: 0.42, metalness: 0, specularIntensity: 0.12, roughnessMap: texture(SKIN.stone, false, [size / 7, size / 7]) }), { strong, blur: 0.016, least: 0.22, top: 0.35 });
  return place;
}

export const PLACES = {
  corridor(c) {
    const { place, ride, lamps, knocks } = corridor(false);
    const moon = place.lamp([9, 6.4, 8], [-1, 0.4, 6.4], { power: 700, color: "#6f9dff", wide: 0.62, size: 0.1, edge: 0.4, far: 30 }), hero = place.lamp([0.55, 2.8, 3.1], [0, 0.4, 0.9], { power: 1, color: "#ffc27a", wide: 0.95, size: 0.1, near: 0.2, far: 12 });
    const sky = place.sky("#4a68a8", "#1a120a", 0.22), dust = place.dust(260, [3, 2.6, 12], [0, 0.1, 6], { size: 0.02, power: 0.35, color: "#ffdcae" });
    return { place, update(t) {
      const gone = part(t, c.dark, c.dark + 0.05);
      let near = 0;
      lamps.forEach((set, n) => {
        // The lights go on when somebody knocks, and off again from the door to the camera.
        const on = start(t, c.light + (3 - n) * 0.16) * (t > (n ? c.away + 0.55 + n * 0.62 : c.dark) ? 0 : 1);
        set(on);
        if (!n) near = on;
      });
      hero.intensity = near * 26;
      moon.intensity = 700;
      sky.intensity = 0.34 + 0.1 * gone;
      const away = into(part(t, c.away, c.away + 5.2)) * 24;
      ride.position.set(0, 0, 1.25 + away);
      ride.children[1].children.forEach((w) => w.geometry.type === "CylinderGeometry" && (w.rotation.x = away / 0.062));
      ride.rotation.y = 0.32 * (1 - part(t, c.away, c.away + 1));
      knocks(t, [c.k1, c.k2, c.k3, c.k4]);
      dust.userData.move(t);
      place.shot(t, [
        [0, [0, 1.2, 0], [0, 1.35, 14.2], 0.02, 34],
        [4.3, [0, 0.95, 0.4], [0.1, 0.95, 5.4], 0.022, 36],
        [7.4, [0, 0.5, 1.2], [0.75, 0.62, 3.05], 0.018, 36],
        [10.6, [0, 0.62, 1.1], [-0.7, 0.5, 3.1], 0.018, 36],
        [12.6, [0, 1.12, 0], [-0.15, 0.62, 3.9], 0.02, 40],
        [15.2, [0, 1.12, 0], [0, 0.66, 4.3], 0.02, 40],
        [19.2, [0, 0.75, 2], [0, 0.8, 12.6], 0.03, 36],
      ]);
      place.look.sharp = new THREE.Vector3(0, 0.45, ride.position.z + 0.2);
      for (const k of [c.k1, c.k2, c.k3, c.k4]) place.shake(t, k, 0.012);
    } };
  },

  morning(c) {
    const { place, hinge, ride, lamps, knocks } = corridor(true);
    place.lamp([10, 6.2, 9.5], [-0.6, 0.2, 5.6], { power: 2600, color: "#ffc67e", wide: 0.72, size: 0.1, edge: 0.4, far: 34 });
    const spill = place.lamp([0.1, 2.3, -3.2], [0, 0, 2.4], { power: 0, color: "#ffc268", wide: 0.7, size: 0.18, near: 0.3, far: 14 });
    place.sky("#ffe9c8", "#a88456", 1.25);
    lamps.forEach((set) => set(0));
    // The room behind the door: a birthday.
    const wall = mat("#e8b56a", { rough: 0.9 }), room = new THREE.Group();
    room.add(box(6, 0.05, 5, mat("#8a5a34", { rough: 0.4, skin: SKIN.wood, repeat: [4, 3] }), [0, 0.005, -2.75], 0), box(6, 3.2, 0.1, wall, [0, 1.6, -5.2], 0), box(0.1, 3.2, 5, wall, [-3, 1.6, -2.7], 0), box(0.1, 3.2, 5, wall, [3, 1.6, -2.7], 0), box(6, 0.1, 5, mat("#f3dcae", { rough: 0.9 }), [0, 3.2, -2.7], 0));
    const cloth = mat("#f7efdc", { rough: 0.8 }), table = mesh(new THREE.CylinderGeometry(0.62, 0.66, 0.78, 48), cloth, [0, 0.42, -3.6]), cream = mat("#fff3e0", { rough: 0.35 }), rose = mat("#e8547c", { rough: 0.4 });
    room.add(table, mesh(new THREE.CylinderGeometry(0.31, 0.31, 0.2, 48), rose, [0, 0.92, -3.6]), mesh(new THREE.CylinderGeometry(0.315, 0.315, 0.045, 48), cream, [0, 1.02, -3.6]), mesh(new THREE.CylinderGeometry(0.2, 0.2, 0.17, 48), rose, [0, 1.12, -3.6]), mesh(new THREE.CylinderGeometry(0.205, 0.205, 0.04, 48), cream, [0, 1.21, -3.6]));
    const flames = [];
    for (let n = 0; n < 7; n++) {
      const a = (n / 7) * 6.283, x = Math.cos(a) * 0.13, z = -3.6 + Math.sin(a) * 0.13, flame = flare("#ffc25a", 0.2, 2);
      flame.position.set(x, 1.4, z);
      room.add(mesh(new THREE.CylinderGeometry(0.009, 0.009, 0.14, 10), mat(n % 2 ? "#2f9d6e" : "#ffb224"), [x, 1.3, z]), mesh(new THREE.SphereGeometry(0.014, 12, 10).scale(1, 1.9, 1), lit("#ffd27a", 9), [x, 1.395, z], false), flame);
      flames.push(flame.userData);
    }
    const balloons = [[-1.15, 1.95, -3.2, "#e2472c"], [-0.72, 2.32, -3.9, "#ffb224"], [-1.5, 2.45, -4.1, "#1f8f63"], [1.12, 2.02, -3.3, "#ffb224"], [0.74, 2.38, -4, "#d8347c"], [1.55, 2.4, -4.2, "#2f7fd0"], [-0.4, 2.7, -4.6, "#d8347c"], [0.42, 2.62, -4.7, "#1f8f63"]].map(([x, y, z, color]) => {
      const ball = new THREE.Group();
      ball.add(mesh(new THREE.SphereGeometry(0.23, 40, 30).scale(1, 1.18, 1), new THREE.MeshPhysicalMaterial({ color, roughness: 0.16, clearcoat: 1, clearcoatRoughness: 0.06 })), mesh(new THREE.ConeGeometry(0.03, 0.05, 14), mat(color), [0, -0.29, 0]), tube([[0, -0.3, 0], [0.03, -0.75, 0.02], [-0.02, -1.3, 0]], 0.003, mat("#f7efdc"), 20));
      ball.position.set(x, y, z);
      room.add(ball);
      return ball;
    });
    for (let n = 0; n < 34; n++) {
      const x = -2.6 + (n / 33) * 5.2, bulb = flare(n % 3 ? "#ffd58a" : "#ff9f5a", 0.2, 2.2);
      bulb.position.set(x, 2.95 - Math.abs(Math.sin((n / 33) * Math.PI * 3)) * 0.35, -5.05);
      room.add(bulb);
    }
    place.add(room);
    const inside = place.glow([0, 2.5, -2.6], "#ffb75e", 14), under = mesh(new THREE.PlaneGeometry(1.1, 0.035), lit("#ffc76e", 5), [0, 0.035, 0.01], false);
    place.add(under);
    const rays = [0, 1, 2, 3].map((n) => {
      const ray = beam([2.6, 2.7, 3.3 + n * 3.7], [-2.2, -0.4, 1.9 + n * 3.7], 1.5, "#ffd9a0", 0.05, 0.9);
      place.hidden.push(ray);
      return place.add(ray);
    });
    const dust = place.dust(420, [3.2, 2.7, 13], [0, 0.1, 6], { size: 0.022, power: 0.9, color: "#ffdf9e" });
    return { place, update(t) {
      const open = spring(part(t, c.open, c.open + 1.9)), go = soft(part(t, c.take, c.take + 3.4));
      hinge.rotation.y = open * 1.75;
      spill.intensity = 70 * clamp(open * 1.3);
      inside.intensity = 14;
      under.visible = t < c.open;
      ride.position.set(0, 0, mix(1.25, -1.75, go));
      ride.rotation.y = 0.32 * (1 - soft(part(t, c.take - 0.6, c.take + 0.3)));
      ride.children[1].children.forEach((w) => w.geometry.type === "CylinderGeometry" && (w.rotation.x = (go * -3) / 0.062));
      balloons.forEach((b, n) => ((b.position.y += Math.sin(t * 1.1 + n * 1.9) * 0.0006), (b.rotation.z = Math.sin(t * 0.9 + n) * 0.05)));
      flames.forEach((f, n) => f.power(1.8 + 0.5 * Math.sin(t * 17 + n * 2.1)));
      rays.forEach((r, n) => r.userData.power(0.045 + 0.012 * Math.sin(t * 0.7 + n)));
      knocks(t, [c.k1, c.k2]);
      dust.userData.move(t);
      place.shot(t, [
        [0, [0, 1.15, 0], [0.5, 1.5, 11.6], 0.02, 34],
        [4.6, [0, 0.95, 0.4], [0.45, 0.85, 4.6], 0.02, 36],
        [6.1, [0, 1.1, 0], [0.25, 0.9, 4.3], 0.02, 37],
        [9.4, [0, 1.1, -1.4], [0.05, 0.95, 3.5], 0.016, 37],
        [13.2, [0, 1.12, -2.6], [0, 1.02, 1.55], 0.014, 38],
      ]);
      place.look.sharp = new THREE.Vector3(0, 0.5, Math.max(-3.4, ride.position.z));
      for (const k of [c.k1, c.k2]) place.shake(t, k, 0.012);
    } };
  },

  warehouse(c, scene) {
    const place = new Place({ room: "steel", shine: 0.4, fog: "#0b1614", thick: 0.021, expose: 1.25, bloom: 1.2, shade: "#083a44", light: "#ffeccd", wide: 42 }), random = chance(71), speed = 2.7;
    place.floor(60, 170, mat("#5b615c", { rough: 0.35, skin: SKIN.stone, repeat: [8, 24], bump: 0.6 }), { strong: 0.5, blur: 0.02, least: 0.12, at: [0, 0, -65] });
    // The skin of all boxes: tape and a label on cardboard.
    const c2 = canvas(512, 512), g = c2.getContext("2d");
    g.drawImage(SKIN.card, 0, 0);
    g.fillStyle = "rgba(255,240,205,.55)";
    g.fillRect(222, 0, 68, 512);
    g.fillStyle = "rgba(0,0,0,.35)";
    (g.fillRect(221, 0, 2, 512), g.fillRect(289, 0, 2, 512));
    g.fillStyle = "#fbfaf4";
    g.fillRect(318, 60, 150, 116);
    g.fillStyle = "#333";
    for (let x = 330; x < 456; x += 3 + random() * 7) g.fillRect(x, 122, 1.5 + random() * 3, 40);
    for (let n = 0; n < 4; n++) g.fillRect(330, 74 + n * 11, 60 + random() * 60, 5);
    const skin = texture(c2), card = new THREE.MeshStandardMaterial({ map: skin, roughness: 0.82, bumpMap: texture(SKIN.card, false), bumpScale: 0.8 });
    const cube = new THREE.BoxGeometry(1, 1, 1), rows = [-15.4, -10.2, -5, 5, 10.2, 15.4], levels = [0.25, 2.25, 4.25, 6.25, 8.25], spots = [];
    for (const x of rows) for (const y of levels) for (let z = 12; z > -104; z -= 1.32) if (random() > 0.09) spots.push([x + (random() - 0.5) * 0.3, y, z, 0.75 + random() * 0.45, 0.6 + random() * 0.95, 0.8 + random() * 0.4, (random() - 0.5) * 0.16]);
    const goods = many(cube, card, spots.length);
    spots.forEach(([x, y, z, w, h, d, turn], n) => goods.userData.set(n, x, y + h / 2, z, w, h, d, turn, new THREE.Color().setHSL(0.075 + random() * 0.03, 0.42 + random() * 0.2, 0.42 + random() * 0.2)));
    const steel = mat("#d4591a", { rough: 0.4, metal: 0.4 }), blue = mat("#26476a", { rough: 0.4, metal: 0.5 }), posts = many(cube, blue, rows.length * 2 * 45), beams = many(cube, steel, rows.length * levels.length * 2);
    let n = 0, b = 0;
    for (const x of rows) for (const s of [-0.68, 0.68]) {
      for (let z = 12.5; z > -106; z -= 2.66) posts.userData.set(n++, x + s, 5.2, z, 0.09, 10.4, 0.09);
      for (const y of levels) beams.userData.set(b++, x + s, y - 0.07, -46, 0.06, 0.13, 118);
    }
    posts.count = n;
    place.add(goods, posts, beams);
    // The belt, and what lies on it.
    const metal = mat("#9aa5a3", { rough: 0.28, metal: 1 }), rubber = mat("#15191a", { rough: 0.7 });
    place.add(box(1.16, 0.1, 128, rubber, [0, 0.92, -50], 0), box(0.09, 0.26, 128, metal, [-0.64, 0.92, -50], 0.02), box(0.09, 0.26, 128, metal, [0.64, 0.92, -50], 0.02));
    const legs = many(cube, metal, 90), slats = many(cube, mat("#2a3031", { rough: 0.5, metal: 0.4 }), 220, false);
    for (let k = 0; k < 90; k++) legs.userData.set(k, k % 2 ? 0.55 : -0.55, 0.42, 12 - (k >> 1) * 2.8, 0.07, 0.86, 0.07);
    place.add(legs, slats);
    const moving = many(cube, card, 66), others = Array.from({ length: 66 }, (_, k) => [(random() - 0.5) * 0.24, 0.46 + random() * 0.3, 0.3 + random() * 0.4, 0.46 + random() * 0.3, (random() - 0.5) * 0.7, k]);
    place.add(moving);
    const hero = gift(1.25);
    place.add(hero);
    // Light from the roof.
    const strips = many(cube, lit("#fff0d0", 5), 66, false), cones = [];
    let s = 0;
    for (const x of [-7.6, 0, 7.6]) for (let z = 8; z > -100; z -= 5.2) strips.userData.set(s++, x, 11.2, z, 0.3, 0.08, 2.4);
    strips.count = s;
    place.add(strips, box(60, 0.2, 170, mat("#141d1c", { rough: 0.9 }), [0, 12.4, -65], 0));
    for (let z = 4; z > -96; z -= 10.4) for (const x of [-7.6, 0, 7.6]) {
      const cone = beam([x, 11.1, z], [x, 0.4, z], 3, "#ffe6b8", x ? 0.05 : 0.035, 0.7);
      cones.push(cone);
      place.hidden.push(cone);
      place.add(cone);
    }
    place.sky("#c9d8d4", "#2c211a", 0.55);
    const key = place.lamp([3, 10.5, 0], [0, 0.8, 0], { power: 640, color: "#ffe2b0", wide: 0.7, size: 0.5, far: 26, near: 2 }), follow = place.glow([0, 3, 0], "#ffcf94", 14), dust = place.dust(500, [18, 9, 60], [0, 0.4, -30], { size: 0.05, power: 0.55 });
    const at = (cue) => -speed * cue - 8.4;
    const signs = [[c.b1, "18 in 100", "fail at the first knock", GOLD, 1.35], [c.b2, "Up to 200 rupees", "lost on every return", GOLD, 0.95], [c.b3, "1 in 3", "can be reached by phone", GOLD, 1.45], [c.b4, "Too late.", "", RED, 1.45]].map(([cue, words, less, color, size]) => {
      const group = new THREE.Group(), big = sign(words, size, color, { power: 0 });
      big.position.y = less ? 0.62 : 0.2;
      group.add(big);
      let small;
      if (less) ((small = sign(less, 0.42, "#fff6e4", { power: 0, depth: 0.12 })), group.add(small));
      for (const x of [-1, 1]) group.add(mesh(new THREE.CylinderGeometry(0.018, 0.018, 7, 8), metal, [(x * big.userData.wide) / 2.4, 4.6, 0]));
      group.add(box(big.userData.wide + 0.4, 0.07, 0.1, metal, [0, big.position.y - 0.12, -0.02], 0.02));
      group.position.set(0, 3.5, at(cue));
      place.add(group);
      const wash = place.glow([0, 3.9, at(cue) + 1.6], color, 0);
      return (t) => {
        const on = start(t, cue);
        big.userData.power(0.04 + on * 2.6);
        small?.userData.power(0.03 + on * 1.7);
        wash.intensity = on * 26;
        group.rotation.x = Math.sin(t * 0.8 + cue) * 0.012;
      };
    });
    return { place, update(t) {
      const z = -speed * t;
      hero.position.set(0, 0.97, z);
      hero.rotation.y = 0.35;
      others.forEach(([x, w, h, d, turn, k]) => moving.userData.set(k, x, 0.97 + h / 2, z + (k - 14 + (k >= 14 ? 1 : 0)) * -1.75, w, h, d, turn, "#c08f5c"));
      moving.userData.done();
      for (let k = 0; k < 220; k++) slats.userData.set(k, 0, 0.973, z + 12 - k * 0.5, 1.1, 0.008, 0.035);
      slats.userData.done();
      key.userData.from.set(3.4, 10.6, z + 1.5);
      key.userData.to.set(0, 0.8, z - 0.6);
      follow.position.set(-1.6, 2.6, z + 2.2);
      signs.forEach((f) => f(t));
      dust.position.z = z;
      dust.userData.move(t);
      const high = soft(part(t, 13.5, scene.length));
      place.shot(t, [
        [0, [0, 1.25, z - 0.4], [1.5, 1.75, z + 2.7], 0.03, 40],
        [2.6, [0, 2.5, z - 5], [1.7, 2.05, z + 4.4], 0.03, 44],
        [13.5, [0, 2.7, z - 5], [-1.5, 2.1, z + 4.6], 0.03, 44],
        [scene.length, [0, 3.2, z - 7], [-2.1, 6.4, z + 8.6], 0.03, 46],
      ]);
      place.look.sharp = new THREE.Vector3(0, 1.3, z - high * 3);
    } };
  },

  city(c) {
    const place = new Place({ room: "night", shine: 0.35, fog: "#0d0f24", thick: 0.0066, expose: 1.3, bloom: 1.5, shade: "#101c66", light: "#ffeed6", near: 0.5 }), random = chance(303);
    const home = new THREE.Vector3(7.5, 25.5, -18);
    const material = new THREE.MeshStandardMaterial({ color: "#fff", roughness: 0.62, metalness: 0.25 });
    material.onBeforeCompile = (shader) => {
      shader.vertexShader = shader.vertexShader.replace("#include <common>", "#include <common>\nvarying vec3 vAt, vWay; varying float vId;")
        .replace("#include <project_vertex>", "#include <project_vertex>\nvAt = (instanceMatrix * vec4(position, 1.)).xyz; vWay = normal; vId = fract(sin(dot(instanceMatrix[3].xz, vec2(12.9, 78.2))) * 4375.5);");
      shader.fragmentShader = shader.fragmentShader.replace("#include <common>", "#include <common>\nvarying vec3 vAt, vWay; varying float vId; float dice(vec3 p) { return fract(sin(dot(p, vec3(12.9898, 78.233, 37.719))) * 43758.5453); }")
        .replace("#include <emissivemap_fragment>", `
          if (abs(vWay.y) < .5) {
            vec2 q = (abs(vWay.x) > .5 ? vAt.zy : vAt.xy) / vec2(.98 + vId * .5, 1.5), cell = floor(q), f = fract(q);
            float face = vWay.x * 3. + vWay.z * 7., thin = .24 + .1 * fract(vId * 7.), open = smoothstep(thin - .03, thin, f.x) * smoothstep(1. - thin + .03, 1. - thin, f.x) * smoothstep(.24, .28, f.y) * smoothstep(.76, .72, f.y), r = dice(vec3(cell, vId * 50. + face));
            float on = step(.63 + vId * .2, r), k = dice(vec3(cell.yx, vId * 9. + face)), m = dice(vec3(cell, k));
            vec3 tone = k < .8 ? mix(vec3(1., .42, .12), vec3(1., .74, .4), m) : vec3(.62, .8, 1.);
            // Brighter under the ceiling, a curtain here and there.
            totalEmissiveRadiance += open * on * tone * (.12 + 3.2 * m * m * m) * (.45 + .9 * f.y) * (m > .6 && f.x < .45 ? .45 : 1.);
            // The streets light the houses from below.
            totalEmissiveRadiance += vec3(1., .5, .18) * .075 * exp(-vAt.y / 5.) + vec3(.2, .3, .9) * .008;
            diffuseColor.rgb *= mix(1., .25, open);
          }`);
    };
    const spots = [];
    for (let a = -24; a <= 24; a++) for (let b = -34; b <= 7; b++) {
      if (a % 5 === 0 || b % 6 === 0) continue;
      const x = a * 9.5, z = b * 9.5, far = Math.hypot(x, z + 60);
      if (Math.abs(x - home.x) < 11 && Math.abs(z - home.z) < 11) continue;
      const near = z > 0 ? 0.42 : 1, high = (7 + random() ** 2.4 * 44 * Math.exp(-far / 170) + random() * 9) * near;
      spots.push([x + (random() - 0.5) * 1.6, high, z + (random() - 0.5) * 1.6, 5.4 + random() * 2.6, 5.4 + random() * 2.6]);
    }
    spots.push([home.x, 34, home.z - 4.2, 11, 8.4]);
    const towers = many(new THREE.BoxGeometry(1, 1, 1), material, spots.length, false);
    spots.forEach(([x, h, z, w, d], n) => towers.userData.set(n, x, h / 2, z, w, h, d, 0, new THREE.Color().setHSL(random() > 0.4 ? 0.62 : 0.07, 0.18, 0.09 + random() * 0.1)));
    // Tanks and lamps on the roofs.
    const tanks = many(new THREE.CylinderGeometry(0.5, 0.5, 1, 18), mat("#1c2233", { rough: 0.6 }), 620, false), lamps = [];
    for (let n = 0; n < 620; n++) {
      const [x, h, z] = spots[Math.floor(random() * (spots.length - 1))];
      tanks.userData.set(n, x + (random() - 0.5) * 3, h + 0.7, z + (random() - 0.5) * 3, 1.3 + random(), 1.4, 1.3 + random());
      if (n % 9 === 0 && h > 26) lamps.push([x, h + 2, z]);
    }
    place.add(towers, tanks);
    const dome = new THREE.Mesh(new THREE.SphereGeometry(620, 40, 24), new THREE.ShaderMaterial({
      side: THREE.BackSide, depthWrite: false, vertexShader: "varying vec3 way; void main() { way = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }",
      fragmentShader: "varying vec3 way; float dice(vec2 p) { return fract(sin(dot(p, vec2(12.9, 78.2))) * 43758.5); } void main() { float h = max(way.y, 0.); vec3 c = mix(vec3(.105, .05, .055), vec3(.016, .02, .075), smoothstep(0., .2, h)); c = mix(c, vec3(.004, .007, .035), smoothstep(.15, .7, h)); vec2 q = way.xz / (h + .25) * 90.; float s = dice(floor(q)); c += step(.996, s) * smoothstep(.22, .02, length(fract(q) - .5)) * smoothstep(.16, .5, h) * vec3(.8, .9, 1.) * fract(s * 977.) * 1.1; gl_FragColor = vec4(c, 1.); }",
    }));
    place.add(dome);
    const roads = new THREE.Mesh(new THREE.PlaneGeometry(900, 900).rotateX(-Math.PI / 2), mat("#120e10", { rough: 0.45, glow: "#ff8a38", glowing: 0.022 }));
    place.add(roads);
    // Cars: white towards us, red away from us.
    const cars = [], where = [];
    for (let a = -20; a <= 20; a += 5) for (let k = 0; k < 90; k++) where.push([a * 9.5, k * 4.6 + random() * 3, 1, random() > 0.5 ? 1 : -1, 5 + random() * 5]);
    for (let b = -30; b <= 6; b += 6) for (let k = 0; k < 110; k++) where.push([b * 9.5, k * 4.2 + random() * 3 - 230, 0, random() > 0.5 ? 1 : -1, 5 + random() * 5]);
    for (const way of [1, -1]) {
      const list = where.filter((w) => w[3] === way), geometry = new THREE.BufferGeometry().setAttribute("position", new THREE.BufferAttribute(new Float32Array(list.length * 3), 3));
      const points = place.add(new THREE.Points(geometry, new THREE.PointsMaterial({ color: new THREE.Color(way > 0 ? "#ffe2b0" : "#ff3a22").multiplyScalar(3.4), size: 1.5, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending })));
      points.frustumCulled = false;
      cars.push((t) => {
        list.forEach(([line, at, along, dir, v], n) => {
          const p = ((((at + t * v * dir) % 420) + 420) % 420) - 340;
          geometry.attributes.position.setXYZ(n, along ? line + dir * 1.4 : p + 130, 0.8, along ? p : line + dir * 1.4);
        });
        geometry.attributes.position.needsUpdate = true;
      });
    }
    // The one window. Somebody lives here.
    const flat = new THREE.Group(), pane = panel(2.5, 2.5, (d, W, H) => {
      const glow = d.createRadialGradient(W * 0.5, H * 0.3, 10, W / 2, H / 2, W * 0.8);
      glow.addColorStop(0, "#ffe9b0");
      glow.addColorStop(0.5, "#ffb03a");
      glow.addColorStop(1, "#b04a08");
      d.fillStyle = glow;
      d.fillRect(0, 0, W, H);
      // Curtains, a lamp, a plant.
      for (const side of [0, 1]) for (let n = 0; n < 6; n++) {
        d.fillStyle = `rgba(${150 + n * 12},${42 + n * 6},20,.92)`;
        d.fillRect(side ? W - 9 - n * 9 : n * 9, 0, 9.5, H);
      }
      d.fillStyle = "#4a1c08";
      (d.fillRect(148, 150, 4, 100), d.beginPath(), d.moveTo(128, 152), d.lineTo(172, 152), d.lineTo(162, 118), d.lineTo(138, 118), d.fill());
      d.fillStyle = "#26440f";
      for (let n = 0; n < 9; n++) (d.beginPath(), d.ellipse(88 + Math.cos(n) * 13, 205 + Math.sin(n * 2) * 16, 5, 17, n, 0, 7), d.fill());
      d.fillRect(79, 222, 20, 28);
    }, { sharp: 220, light: 1.6 });
    const frame = mat("#d8cbb0", { rough: 0.6 });
    flat.add(pane, box(2.9, 0.22, 0.5, frame, [0, -1.36, 0.1]), box(2.9, 0.22, 0.4, frame, [0, 1.36, 0.06]), box(0.2, 2.9, 0.4, frame, [-1.36, 0, 0.06]), box(0.2, 2.9, 0.4, frame, [1.36, 0, 0.06]), box(0.07, 2.5, 0.12, frame, [0, 0, 0.06], 0.01), box(2.5, 0.07, 0.12, frame, [0, 0.4, 0.06], 0.01));
    flat.position.copy(home);
    const halo = flare("#ffb648", 9, 0), lamp = place.glow([home.x, home.y, home.z + 3], "#ffb648", 0);
    halo.position.set(home.x, home.y, home.z + 0.6);
    place.add(flat, halo);
    const rings = [0, 1, 2].map((n) => {
      const hoop = mesh(new THREE.TorusGeometry(1, 0.035, 10, 80), lit(LIME, 3, { transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }), [home.x, home.y, home.z + 0.9], false);
      place.add(hoop);
      return (t) => {
        const p = part(t, c.arc + 1.25 + n * 0.32, c.arc + 2.9 + n * 0.32);
        hoop.visible = p > 0 && p < 1;
        hoop.scale.setScalar(0.4 + out(p) * 5);
        hoop.material.userData.power(3 * (1 - p) ** 2);
      };
    });
    const title = letters("SecondKnock", 13, [lit("#fff6e2", 1), mat("#0f7a50", { rough: 0.3, metal: 0.5, glow: "#0c9a62", glowing: 0.6 })], { depth: 0.22 });
    title.position.set(0, 55, -78);
    const crown = mark(17, { power: 0.55 });
    crown.position.set(0, 72, -78);
    place.add(title, crown);
    const wash = place.glow([0, 60, -60], "#58ffb0", 0, 1.5), path = new THREE.CatmullRomCurve3([[30, 56, -74], [40, 62, -58], [33, 50, -36], [16, 32, -14], [home.x, home.y, home.z + 0.8]].map((p) => new THREE.Vector3(...p)));
    const line = mesh(new THREE.TubeGeometry(path, 160, 0.13, 8), lit(LIME, 3.4, { transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }), [0, 0, 0], false), head = flare(LIME, 6, 2.4);
    place.add(line, head);
    place.sky("#4c62b8", "#7a4a2a", 0.32);
    const moonlight = new THREE.DirectionalLight("#8fa8ff", 0.7);
    moonlight.position.set(-60, 80, 40);
    place.add(moonlight);
    return { place, update(t) {
      cars.forEach((f) => f(t));
      const known = t < c.window ? 0 : 0.55 + 0.45 * Math.exp(-(t - c.window) * 1.3) * Math.cos((t - c.window) * 9);
      pane.userData.power(0.5 + known * 1.9);
      halo.userData.power(known * 0.8 * (1 - 0.6 * part(t, c.arc + 0.4, c.arc + 2.2)));
      lamp.intensity = known * 60;
      const up = t >= c.title ? 1 : 0, knock = t >= c.k1 ? 0.35 : 0, bright = up ? 1 + 1.6 * Math.exp(-(t - c.title) * 4) : knock * Math.exp(-(t - c.k1) * 5);
      title.visible = crown.visible = bright > 0.01;
      title.material[0].userData.power(bright * 1.5);
      title.material[1].emissiveIntensity = bright * 0.7;
      crown.scale.setScalar(up ? spring(part(t, c.title, c.title + 0.9)) : 0.001);
      wash.intensity = bright * 900;
      const p = soft(part(t, c.arc, c.arc + 1.35)), tail = soft(part(t, c.arc + 0.5, c.arc + 2.1));
      line.visible = head.visible = p > 0 && tail < 1;
      const first = Math.floor(tail * 160) * 48;
      line.geometry.setDrawRange(first, Math.max(0, Math.floor(p * 160) * 48 - first));
      head.position.copy(path.getPoint(p));
      head.userData.power(p < 1 ? 2.4 : 2.4 * (1 - part(t, c.arc + 1.35, c.arc + 1.8)));
      rings.forEach((f) => f(t));
      place.shot(t, [
        [0, [0, 12, -80], [-34, 92, 74], 0.1, 44],
        [3.6, [6, 24, -24], [2, 47, 38], 0.1, 40],
        [5.4, [7, 24.6, -20], [6, 38, 28], 0.1, 38],
        [7.4, [0, 56, -78], [-4, 27, 44], 0.1, 46],
        [c.arc, [0, 55, -78], [-2, 28, 38], 0.1, 45],
        [12.6, [home.x, home.y, home.z], [11.5, 28.5, 5.5], 0.05, 36],
        [16, [home.x, home.y, home.z], [9.5, 26.8, -3], 0.05, 36],
      ]);
      place.shake(t, c.title, 0.8);
    } };
  },

  phone(c, scene, { shot, through }) {
    const place = hall({ fog: "#03110b", thick: 0.05, tone: "#0a1a13", room: "studio", shine: 0.75, expose: 1.15 });
    const set = phone(2.7);
    set.position.set(-1.55, 0, 0);
    place.add(set);
    const slabs = [["kal", "Tomorrow", 0.86, c.w1], ["subah", "Morning", 0.12, c.w2], ["bhej do", "Send it", -0.62, c.w3]].map(([own, words, y, cue]) => {
      const s = slab(1.95, 0.6, (g, W) => {
        text(g, own, 14, 24, 17, { color: "#ffcf6b", weight: 600 });
        text(g, words, 14, 50, 26, { color: "#fff", weight: 800 });
        g.strokeStyle = LIME;
        g.lineWidth = 5;
        g.lineCap = g.lineJoin = "round";
        g.beginPath();
        g.moveTo(W - 40, 32), g.lineTo(W - 31, 41), g.lineTo(W - 14, 19);
        g.stroke();
      }, { edge: GOLD, rim: 1.4 });
      place.add(s);
      return [s, y, cue];
    });
    const waiting = (g, W, H, key) => {
      const done = key === "booked";
      text(g, "NEW DELIVERY", 24, 40, 15, { font: TYPE, color: done ? LIME : "#ffcf6b" });
      text(g, "Monday,\n28 December", 24, 86, 37, { weight: 800, line: 1.1 });
      text(g, "Morning", 24, 172, 30, { weight: 600, color: "#cfe6d8" });
      g.fillStyle = done ? LIME : "rgba(255,178,36,.16)";
      g.beginPath();
      g.roundRect(20, H - 62, W - 40, 42, 14);
      g.fill();
      text(g, done ? "Booked" : "Waiting for her yes", W / 2, H - 33, 23, { align: "center", color: done ? "#0b1f08" : "#ffcf6b", weight: 800 });
    };
    const ticket = slab(2.75, 2.62, waiting, { edge: GOLD, rim: 1.6, depth: 0.12 }), yes = slab(1.15, 0.52, (g, W) => text(g, "haan", W / 2, 37, 32, { align: "center", weight: 800, color: "#08210f" }), { body: LIME, edge: "#fff", rim: 1.2 });
    place.add(ticket, yes);
    const back = mesh(new THREE.TorusGeometry(2.5, 0.035, 12, 120), lit("#1fc07f", 1.6), [0.2, 1.7, -3.4], false);
    place.add(back);
    place.lamp([3.5, 5.5, 4], [0, 0.9, 0], { power: 150, color: "#fff2dc", wide: 0.55, size: 0.6 });
    place.glow([-4, 2.4, -1.5], "#28e08f", 22);
    place.glow([4.2, 1.2, -1.2], "#ffa53a", 12);
    const dust = place.dust(240, [9, 4, 7], [0, 0.1, 0], { size: 0.022, power: 0.6, color: "#bfffe0" });
    return { place, update(t) {
      set.userData.show(shot("booking", through(t, [[0, 0], [c.me - 0.7, 0.85], [c.me + 1.1, 2.46], [c.me + 1.35, 2.5], [c.echo, 2.63], [c.yes - 1, 4.05], [c.yes, 4.72], [c.ok, 5.05], [c.ok + 1.2, 6.46]])));
      set.rotation.set(0, 0.42 + Math.sin(t * 0.5) * 0.05, 0);
      slabs.forEach(([s, y, cue], n) => {
        const p = out(part(t, cue - 0.12, cue + 0.55)), join = both(part(t, c.echo - 0.35 + n * 0.07, c.echo + 0.4 + n * 0.07));
        s.visible = p > 0 && join < 1;
        const from = [-1.25, 1.35, 0.35], stay = [1.35, 1.72 + y, 0.5 + n * 0.12], last = [1.45, 1.75, 0.1];
        s.position.set(...stay.map((v, k) => mix(mix(from[k], v, p), last[k], join)));
        s.scale.setScalar((0.25 + 0.75 * p) * (1 - 0.65 * join));
        s.rotation.set(0, mix(1.2, -0.24, p), (1 - p) * 0.4);
      });
      const come = spring(part(t, c.echo + 0.12, c.echo + 1.3)), done = t >= c.ok;
      ticket.visible = come > 0;
      ticket.position.set(1.5, 1.72, 0.1);
      ticket.scale.setScalar(Math.max(0.001, come));
      ticket.rotation.set(0, -0.3 + (1 - come) * 1.4 + Math.sin(t * 0.6) * 0.03, 0);
      ticket.userData.paint(done ? "booked" : "waiting", waiting);
      ticket.userData.edge(done ? LIME : GOLD, done ? 2 + 5 * Math.exp(-(t - c.ok) * 4) : 1.3 + 0.5 * Math.sin(t * 5));
      const fly = both(part(t, c.yes + 0.1, c.ok));
      yes.visible = fly > 0 && !done;
      yes.position.set(mix(-1.05, 1.5, fly), mix(0.95, 0.85, fly) + Math.sin(fly * Math.PI) * 0.75, mix(0.35, 0.5, fly) + Math.sin(fly * Math.PI) * 0.9);
      yes.rotation.y = mix(0.4, -0.3, fly);
      yes.scale.setScalar(0.5 + 0.5 * out(part(t, c.yes + 0.1, c.yes + 0.4)));
      back.rotation.z = t * 0.1;
      dust.userData.move(t);
      place.shot(t, [
        [0, [-1.5, 1.7, 0], [-3.4, 0.9, 3.4], 0.03, 38],
        [2.6, [-1.5, 1.35, 0], [-0.75, 1.5, 4], 0.025, 38],
        [5.2, [-1, 1.4, 0], [-0.4, 1.55, 4.4], 0.025, 38],
        [7, [0, 1.6, 0], [0.45, 1.75, 6.4], 0.03, 38],
        [12, [0, 1.55, 0], [-0.55, 1.6, 6.5], 0.03, 38],
        [c.ok + 0.3, [0.3, 1.55, 0], [0.7, 1.6, 5.9], 0.03, 38],
        [scene.length, [0.3, 1.55, 0], [1.1, 1.8, 6.6], 0.03, 38],
      ]);
      place.look.sharp = new THREE.Vector3(mix(-1.5, 0.2, part(t, 5.5, 7)), 1.5, 0.15);
      place.shake(t, c.ok, 0.03);
    } };
  },

  langs(c, scene, { shot, marks }) {
    const place = hall({ fog: "#020806", thick: 0.045, room: "studio", shine: 0.6, expose: 1.15 }), list = [["English", "english", c.p1], ["हिन्दी", "hindi", c.p2], ["Hinglish", "booking", c.p3], ["தமிழ்", "tamil", c.p4]];
    const sets = list.map(([words, name, cue], n) => {
      const x = (n - 1.5) * 2.05, set = phone(2.3), over = panel(2.2, 0.8, (g, W) => text(g, words, W / 2, 55, 50, { align: "center", weight: 800, color: "#fff" }), { clear: true, light: 0 }), lamp = place.glow([x, 3.4, 1.7], n % 2 ? "#ffd08a" : "#a9ffd4", 0), cone = beam([x, 6.4, -0.2], [x, 0, 0], 1.5, n % 2 ? "#ffd08a" : "#a9ffd4", 0, 0.16);
      set.position.set(x, 0, 0);
      over.position.set(x, 2.86, 0);
      place.add(set, over, cone);
      place.hidden.push(cone);
      const { sent1 = 2.4 } = marks(name);
      return (t) => {
        const on = start(t, cue), p = out(part(t, cue - 0.1, cue + 0.7));
        set.userData.power(0.02 + on * 0.9);
        set.userData.show(shot(name, Math.min(sent1 + 1.25, sent1 - 1 + Math.max(0, t - cue) * 1.05)));
        set.rotation.y = mix(-1.5, (1.5 - n) * 0.13 + Math.sin(t * 0.7 + n) * 0.04, p);
        set.position.z = mix(-2, 0, p);
        over.visible = on > 0;
        over.userData.power(on * (1.7 + 2 * Math.exp(-Math.max(0, t - cue) * 5)));
        lamp.intensity = on * 13;
        cone.userData.power(on * 0.2);
      };
    });
    place.lamp([2, 7, 6], [0, 1, 0], { power: 150, color: "#fff2dc", wide: 0.7, size: 0.7 });
    const dust = place.dust(320, [12, 5, 7], [0, 0.1, 0], { size: 0.024, power: 0.5, color: "#d8ffec" });
    return { place, update(t) {
      sets.forEach((f) => f(t));
      dust.userData.move(t);
      place.shot(t, [[0, [-2.4, 1.6, 0], [-4.4, 1.1, 4.4], 0.03, 40], [3.4, [0.5, 1.62, 0], [1.6, 1.35, 7.4], 0.03, 40], [scene.length, [0, 1.62, 0], [-0.5, 1.7, 8], 0.03, 40]]);
    } };
  },

  machine(c, scene, { shot }) {
    const place = hall({ fog: "#030b0a", thick: 0.024, strong: 0.85, tone: "#0d1a17", shade: "#06303a", bloom: 1.2 }), high = 2.4, low = 1.3;
    const upper = glassTube([-4.4, high, 0], [3.75, high, 0], 0.3, 7), lower = glassTube([-4.4, low, 0], [3.75, low, 0], 0.22, 7);
    place.add(upper, lower);
    const steel = mat("#8f9c98", { rough: 0.34, metal: 0.55, skin: SKIN.stone, bump: 0.35 }), dark = mat("#26332f", { rough: 0.32, metal: 0.6 });
    for (const x of [-3.2, -0.3, 2.6]) place.add(mesh(new THREE.CylinderGeometry(0.045, 0.06, high - 0.3, 20), steel, [x, (high - 0.3) / 2, -0.42]), box(0.1, 0.07, 0.5, steel, [x, high - 0.32, -0.2], 0.02), mesh(new THREE.CylinderGeometry(0.22, 0.26, 0.06, 32), dark, [x, 0.03, -0.42]));
    // Her side.
    const set = phone(2.5);
    set.position.set(-5.7, 0.18, 0.2);
    set.rotation.y = 0.5;
    place.add(set, mesh(new THREE.CylinderGeometry(1, 1.08, 0.16, 64), dark, [-5.7, 0.08, 0.2]), mesh(new THREE.TorusGeometry(1.02, 0.02, 10, 90).rotateX(Math.PI / 2), lit("#1fc07f", 2.4), [-5.7, 0.165, 0.2], false));
    const mine = sign("SecondKnock", 0.3, "#d9ffe9", { power: 1.5 });
    mine.position.set(-5.7, 3.05, 0.1);
    place.add(mine);
    // The courier's side: a strong box with a record that everybody can read.
    const vault = new THREE.Group();
    vault.add(box(3.4, 4.1, 2.5, steel, [0, 2.05, 0], 0.09), box(3.6, 0.28, 2.7, dark, [0, 0.14, 0], 0.05), box(3.6, 0.22, 2.7, dark, [0, 4.1, 0], 0.05));
    for (const x of [-1.6, 1.6]) for (let n = 0; n < 9; n++) vault.add(mesh(new THREE.SphereGeometry(0.055, 16, 12), steel, [x, 0.55 + n * 0.41, 1.26]));
    for (const [y, r] of [[high, 0.42], [low, 0.32]]) vault.add(mesh(new THREE.TorusGeometry(r, 0.09, 18, 60).rotateY(Math.PI / 2), mat("#c7d0cd", { rough: 0.18, metal: 1 }), [-1.72, y, 0]));
    const slot = lit(LIME, 0), slotRing = mesh(new THREE.TorusGeometry(0.42, 0.035, 12, 60).rotateY(Math.PI / 2), slot, [-1.83, high, 0], false), slotLight = place.glow([3.4, high, 0.9], LIME, 0);
    vault.add(slotRing);
    const record = (g, W, H, key) => {
      const rows = { none: [], one: [LIME], two: [LIME, RED], same: [LIME], ok: [LIME] }[key] ?? [];
      text(g, "THE COURIER'S RECORD", 18, 32, 14.5, { font: TYPE, color: "#9fd8bd" });
      g.fillStyle = "rgba(159,216,189,.35)";
      g.fillRect(18, 44, W - 36, 1.5);
      if (!rows.length) text(g, "No new delivery yet", 18, 92, 22, { weight: 600, color: "rgba(255,255,255,.5)" });
      rows.forEach((color, n) => {
        const y = 60 + n * 84;
        g.fillStyle = color === LIME ? "rgba(166,224,46,.13)" : "rgba(255,59,38,.2)";
        g.beginPath();
        g.roundRect(14, y, W - 28, 74, 10);
        g.fill();
        g.fillStyle = color;
        g.fillRect(14, y + 8, 5, 58);
        text(g, "Mon 28 Dec, morning", 32, y + 33, 21.5, { weight: 800 });
        text(g, n ? "a second van" : "one van", 32, y + 60, 18, { weight: 600, color });
      });
      if (key === "same") text(g, "Same key. Nothing new to do.", 18, 172, 18, { weight: 700, color: "#ffcf6b" });
      if (key === "ok") text(g, "Read back, and it matches.", 18, 172, 18, { weight: 700, color: LIME });
    };
    const screen = slab(2.75, 2.35, record, { edge: "#5fe0a8", rim: 1.1, depth: 0.1, body: "#06100d", light: 1.25 });
    screen.position.set(0, 2.25, 1.3);
    const ray = mesh(new THREE.PlaneGeometry(2.7, 0.05), lit(LIME, 5, { transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }), [0, 2, 1.4], false);
    vault.add(screen, ray);
    vault.position.set(5.6, 0, 0);
    const theirs = sign("Courier", 0.42, "#fff1d2", { power: 1.5 });
    theirs.position.set(5.6, 4.35, 0.8);
    place.add(vault, theirs);
    const key = keyCapsule(), other = keyCapsule("#ff4a30"), answer = flare("#8dffbf", 1.1, 2), core = mesh(new THREE.SphereGeometry(0.09, 24, 18), lit("#b9ffd8", 5), [0, 0, 0], false), burst = sparks(160, "#ff8a4a");
    place.add(key, other, answer, core, burst);
    burst.position.set(-0.6, low, 0);
    const vans = [van(), van("#e9e6dc", "#a3271a")];
    vans.forEach((v, n) => (v.scale.setScalar(0.62), place.add(v), (v.position.z = 2.3 + n * 1.75)));
    vans.forEach((v) => place.hidden.push(...v.userData.light));
    const wrong = sign("Two vans", 0.85, RED, { power: 2.4 }), right = sign("Booked", 1, LIME, { power: 2.2 });
    wrong.position.set(-0.6, 3.25, 1.2);
    right.position.set(-0.7, 2.75, 1.6);
    place.add(wrong, right);
    place.lamp([-2.5, 8, 6.5], [0.5, 1, 0], { power: 420, color: "#fff0d8", wide: 0.85, size: 0.8, far: 24 });
    const sky = place.sky("#9fd6c4", "#0c1412", 0.4), red = place.glow([0, 4.2, 5], "#ff2a14", 0), fill = place.glow([5.2, 3, 4.6], "#bfffe2", 12), hers = place.glow([-5.2, 2, 2.6], "#2fe39a", 9), dust = place.dust(420, [16, 6, 9], [0, 0.1, 1], { size: 0.026, power: 0.5, color: "#ccffe8" });
    const travel = (t, from, to) => mix(-4.6, 3.9, both(part(t, from, to)));
    return { place, update(t) {
      const bad = during(t, c.red, c.calm, 0.18), said = t < c.book ? "none" : t >= c.red + 1.75 && t < c.calm ? "two" : t < c.same ? "one" : t < c.scan + 1.2 ? "same" : "ok";
      set.userData.show(shot("booking", t < 3.4 ? 4.4 : 4.8));
      screen.userData.paint(said, record);
      screen.userData.edge(said === "two" ? RED : said === "ok" ? LIME : "#5fe0a8", 1.1 + (t > c.ok ? 4 * Math.exp(-(t - c.ok) * 3) + 1 : 0));
      // The first try, and the second one with the same key.
      const second = t >= c.calm, x = second ? travel(t, c.again, c.same) : travel(t, c.go, c.book), born = second ? spring(part(t, c.calm + 0.1, c.calm + 0.8)) : spring(part(t, c.key, c.key + 0.8));
      const load = second ? 1 : soft(part(t, c.key + 0.75, c.go));
      key.visible = born > 0 && x < 3.85;
      key.scale.setScalar(Math.max(0.001, born * mix(1.8, 1, load)));
      key.position.set(mix(-3.75, x, load), mix(2.75, high, load), mix(1.2, 0, load));
      key.userData.key.rotation.x = t * 2.2;
      key.rotation.y = (1 - load) * Math.sin(t * 1.6) * 0.5;
      other.visible = bad > 0 && t > c.red + 0.15 && t < c.red + 1.75;
      other.position.set(mix(-4.4, 3.9, into(part(t, c.red + 0.15, c.red + 1.75)) * 0.4 + part(t, c.red + 0.15, c.red + 1.75) * 0.6), high, 0);
      other.userData.key.rotation.x = -t * 3;
      let ring = 0;
      for (const at of [c.book, c.same]) if (t >= at) ring = Math.max(ring, Math.exp(-(t - at) * 1.6));
      slot.userData.color.set(t >= c.same ? GOLD : LIME);
      slot.userData.power(0.15 + ring * 6);
      slotLight.color.set(t >= c.same ? GOLD : LIME);
      slotLight.intensity = ring * 30;
      // The answer that never arrives.
      const back = both(part(t, c.back, c.lost + 0.35)), alive = t > c.back && t < c.lost;
      answer.visible = core.visible = alive || (t > c.scan + 0.6 && t < c.ok - 0.4);
      const read = both(part(t, c.scan + 0.9, c.ok - 0.5));
      answer.position.set(t < c.scan ? mix(3.7, -1.1, back) : mix(3.7, -4.3, read), low, 0);
      core.position.copy(answer.position);
      burst.userData.fly(t - c.lost);
      upper.userData.hoops.forEach((h, n) => (h.emissiveIntensity = 1.8 * Math.exp(-Math.abs((n / 7) * 8.15 - 4.4 - x) * 2.2) * (key.visible ? 1 : 0)));
      lower.userData.hoops.forEach((h, n) => (h.emissive.set(t > c.lost && t < c.calm ? RED : LIME), (h.emissiveIntensity = t > c.lost && t < c.calm ? 1.6 * Math.exp(-(t - c.lost) * 1.2) * (Math.sin(t * 40 + n) > 0 ? 1 : 0.3) : answer.visible ? 1.6 * Math.exp(-Math.abs((n / 7) * 8.15 - 4.4 - answer.position.x) * 2) : 0)));
      // What a simple system does: two vans for one parcel.
      const drive = out(part(t, c.two - 1.25, c.two + 0.35)), last = out(part(t, c.ok - 0.5, c.ok + 2.6));
      vans.forEach((v, n) => {
        const good = t > c.scan && n === 0;
        v.visible = good ? last > 0 : bad > 0 && drive > 0;
        v.position.x = good ? mix(-14, 1.2, last) : mix(-15, -0.4 - n * 1.5, drive);
        v.userData.roll(v.position.x / 0.62);
      });
      wrong.visible = t >= c.two && bad > 0.5;
      wrong.userData.power(2.6 * start(t, c.two));
      right.visible = t >= c.ok;
      right.scale.setScalar(Math.max(0.001, spring(part(t, c.ok, c.ok + 0.8))));
      right.userData.power(1.7 + 3 * Math.exp(-Math.max(0, t - c.ok) * 4));
      red.intensity = bad * 200;
      place.tint(bad > 0.5 ? "#c22a1d" : "#2bbf86");
      sky.intensity = 0.4 - bad * 0.25;
      fill.intensity = 12 - bad * 9;
      hers.intensity = 9 - bad * 7;
      const scan = part(t, c.scan, c.scan + 1.7);
      ray.visible = scan > 0 && scan < 1;
      ray.position.y = mix(3.35, 1.15, soft(scan));
      dust.userData.move(t);
      place.shot(t, [
        [0, [0, 1.9, 0], [-4.5, 3.4, 13.4], 0.03, 40],
        [5.2, [-4.7, 2.1, 0.4], [-3.3, 2.3, 6], 0.03, 38],
        [c.go, [-4, 2.3, 0.2], [-2.6, 2.45, 6], 0.03, 38],
        [c.book, [4.3, 2.4, 0], [1.6, 2.9, 7.4], 0.03, 38],
        [c.back, [4.2, 2.2, 0], [1.7, 2.7, 7.3], 0.03, 38],
        [c.lost + 0.1, [-0.4, 1.5, 0], [-0.9, 1.75, 6.2], 0.03, 38],
        [c.red + 0.2, [-0.4, 1.6, 0], [-1, 2, 7], 0.03, 38],
        [c.two, [0, 1.6, 1.4], [-2.4, 2.9, 14], 0.03, 38],
        [c.calm + 0.2, [-1, 1.8, 0.4], [-3, 2.7, 12], 0.03, 38],
        [c.again, [-2.6, 2.2, 0], [-2.6, 2.5, 8], 0.03, 38],
        [c.same, [4.4, 2.35, 0], [2, 2.7, 7.4], 0.03, 38],
        [c.same + 1.4, [4.8, 2.3, 0.4], [2.8, 2.6, 7.2], 0.03, 38],
        [c.scan + 0.3, [5.6, 2.2, 1.3], [4.7, 2.35, 6.1], 0.025, 38],
        [c.ok - 1, [5.6, 2.2, 1.3], [5.9, 2.3, 5.7], 0.025, 38],
        [c.ok + 0.5, [0.7, 1.9, 0.6], [-1, 2.4, 13.6], 0.03, 38],
        [scene.length, [0.7, 1.9, 0.6], [0.2, 2.3, 12.6], 0.03, 38],
      ]);
      for (const [at, strong] of [[c.book, 0.03], [c.lost, 0.05], [c.two, 0.08], [c.same, 0.03], [c.ok, 0.06]]) place.shake(t, at, strong);
    } };
  },

  crash(c, scene) {
    const place = new Place({ room: "steel", shine: 0.35, fog: "#02070a", thick: 0.05, expose: 1.25, bloom: 1.3, shade: "#04283a", light: "#f2fff6" }), random = chance(88), count = 15, step = 0.86;
    place.floor(8, 26, mat("#2a3234", { rough: 0.3, skin: SKIN.stone, repeat: [3, 10], bump: 0.3 }), { strong: 0.85, blur: 0.01, least: 0.25, at: [0, 0, -5] });
    const shell = mat("#11181a", { rough: 0.35, metal: 0.7 }), cube = new THREE.BoxGeometry(1, 1, 1), face = many(cube, mat("#1b2427", { rough: 0.45, metal: 0.8 }), count * 2 * 20), leds = many(cube, new THREE.MeshBasicMaterial(), count * 2 * 20 * 5, false), lights = [];
    let f = 0;
    for (let n = 0; n < count; n++) for (const s of [-1, 1]) {
      const z = 2.6 - n * step;
      place.add(box(1.1, 2.5, step - 0.05, shell, [s * 1.98, 1.25, z], 0.02));
      for (let k = 0; k < 20; k++) {
        face.userData.set(f++, s * 1.425, 0.24 + k * 0.112, z, 0.03, 0.092, step - 0.16);
        for (let q = 0; q < 5; q++) lights.push([s * 1.4, 0.24 + k * 0.112 + (q === 4 ? 0.018 : 0), z - 0.28 + q * 0.055 + (q === 4 ? 0.27 : 0), q === 4 ? 0.16 : 0.018, n, random(), random()]);
      }
    }
    place.add(face, leds, box(5, 0.1, 26, shell, [0, 2.95, -5], 0));
    const strips = Array.from({ length: 7 }, (_, n) => {
      const strip = mesh(new THREE.BoxGeometry(0.16, 0.03, 1.2), lit("#dffcff", 0), [0, 2.88, 2 - n * 1.9], false), lamp = n % 2 ? null : place.glow([0, 2.6, 2 - n * 1.9], "#cfefff", 0);
      place.add(strip);
      return (p) => (strip.material.userData.power(p * 5), lamp && (lamp.intensity = p * 5));
    });
    const pipe = glassTube([0, 1.62, -11], [0, 1.62, 2.4], 0.2, 12), capsule = keyCapsule(), glow = place.glow([0, 1.7, 0], "#ffb648", 0);
    capsule.rotation.y = -Math.PI / 2;
    capsule.scale.setScalar(0.92);
    place.add(pipe, capsule);
    const alarm = place.glow([0, 2.5, -9.5], "#ff2412", 0), once = sign("Once.", 0.42, LIME, { power: 0 }), safe = panel(3, 0.4, (g, W) => text(g, "the yes was saved first", W / 2, 26, 15, { align: "center", weight: 700, color: "#fff" }), { clear: true, light: 0 });
    once.position.set(0, 2.02, 1.1);
    safe.position.set(0, 1.08, 1.1);
    place.add(once, safe);
    const key = place.lamp([0.6, 2.8, 3], [0, 0.4, -1.5], { power: 0, color: "#e6fbff", wide: 0.9, size: 0.2, near: 0.2, far: 14 }), sky = place.sky("#8fc6d8", "#0a1012", 0.2), tone = new THREE.Color();
    return { place, update(t) {
      const back = (n) => start(t, c.wake + (count - n) * 0.09), up = (n) => (t < c.cut ? 1 : back(n)), dark = t >= c.cut && t < c.wake;
      lights.forEach(([x, y, z, w, n, a, b], k) => {
        const blink = w > 0.1 ? 0.8 : Math.sin(t * (3 + a * 16) + b * 40) > -0.2 ? 1 : 0.12, p = up(n) * blink * (w > 0.1 ? 1.1 : 3.4);
        leds.userData.set(k, x, y, z, 0.012, w > 0.1 ? 0.012 : 0.018, w, 0, tone.set(w > 0.1 ? "#1fb7c9" : a > 0.82 ? "#ffa21f" : "#56ff9a").multiplyScalar(p));
      });
      leds.userData.done();
      strips.forEach((set, n) => set(up(n * 2)));
      key.intensity = up(4) * 34;
      sky.intensity = dark ? 0.05 : 0.2;
      alarm.intensity = dark ? 26 * (0.35 + 0.65 * Math.max(0, Math.sin((t - c.cut) * 5.2))) : 0;
      // The key moves while there is power, waits in the dark, and goes on.
      const z = t < c.wake ? mix(-10.6, -4.2, part(t, 0, c.cut)) : mix(-4.2, 0.2, both(part(t, c.wake + 0.5, c.ok)));
      capsule.position.set(0, 1.62, z);
      capsule.userData.key.rotation.x = t < c.cut ? t * 2 : t < c.wake ? c.cut * 2 : t * 2;
      capsule.userData.halo(dark ? 0.12 : 0.4);
      capsule.userData.gold.emissiveIntensity = dark ? 0.35 : 0.7;
      glow.position.set(0, 1.75, z + 0.5);
      glow.intensity = dark ? 0.9 : 3;
      // One failure after another: before and after each step.
      pipe.userData.hoops.forEach((h, n) => {
        const at = c.cut + 1.5 + n * 0.27, hit = t >= at && t < c.wake ? Math.exp(-(t - at) * 4.5) : 0;
        h.emissive.set(hit > 0.02 ? RED : LIME);
        h.emissiveIntensity = hit > 0.02 ? hit * 9 : dark ? 0 : 1.6 * Math.exp(-Math.abs(-11 + n * 1.1167 - z) * 1.6);
      });
      once.userData.power(start(t, c.ok) * (1.8 + 3 * Math.exp(-Math.max(0, t - c.ok) * 4)));
      once.visible = t >= c.ok;
      safe.visible = t > c.ok + 0.35;
      safe.userData.power(start(t, c.ok + 0.35) * 1.2);
      place.shot(t, [
        [0, [0, 1.55, -7], [-0.75, 1.5, -1.2], 0.02, 46],
        [c.cut, [0, 1.6, -4.6], [-0.5, 1.45, 0.6], 0.02, 44],
        [c.wake, [0, 1.6, -5], [0.5, 1.6, 1.6], 0.02, 44],
        [c.ok, [0, 1.65, -1], [0.1, 1.55, 3.6], 0.018, 44],
        [scene.length, [0, 1.65, -1], [0, 1.6, 4.1], 0.018, 44],
      ]);
      place.shake(t, c.cut, 0.05);
      place.look.sharp = new THREE.Vector3(0, 1.62, z);
    } };
  },

  call(c, scene, { loud }) {
    const place = hall({ fog: "#020907", thick: 0.05, room: "studio", shine: 0.6 }), set = phone(1.9), rings = [[1.55, 90, 0.035], [2.25, 132, 0.03], [3.05, 176, 0.025]];
    set.position.y = 0.34;
    place.add(set, mesh(new THREE.CylinderGeometry(0.8, 0.88, 0.3, 64), mat("#121b18", { rough: 0.3, metal: 0.8 }), [0, 0.15, 0]));
    const bars = rings.map(([, count]) => place.add(many(new RoundedBoxGeometry(1, 1, 1, 2, 0.3), new THREE.MeshBasicMaterial(), count, false)));
    const lamp = place.glow([0, 4.2, 1.4], "#8dffc4", 14), back = place.glow([0, 2, -2.6], "#8dffc4", 14), dust = place.dust(260, [10, 4, 10], [0, 0.1, 0], { size: 0.022, power: 0.5, color: "#ccffe4" });
    place.lamp([2.5, 6, 4.5], [0, 0.8, 0], { power: 120, color: "#fff2dc", wide: 0.6, size: 0.5 });
    const bot = new THREE.Color("#3dffa0"), her = new THREE.Color("#ffb224"), tone = new THREE.Color(), now = new THREE.Color();
    const face = (g, W, H, key) => {
      const [state, clock] = String(key).split("|"), sky = g.createLinearGradient(0, 0, 0, H);
      sky.addColorStop(0, "#0a5a3c");
      sky.addColorStop(1, "#02130c");
      g.fillStyle = sky;
      g.fillRect(0, 0, W, H);
      text(g, "SecondKnock", W / 2, 150, 42, { align: "center", weight: 800 });
      text(g, state, W / 2, 196, 24, { align: "center", weight: 500, color: "#bfe6cd" });
      text(g, clock, W / 2, 246, 30, { align: "center", font: TYPE, color: "#fff" });
      g.fillStyle = "rgba(255,255,255,.1)";
      (g.beginPath(), g.arc(W / 2, 420, 92, 0, 7), g.fill());
      for (const [points, color] of [[MARK.first, "#f2f8f4"], [MARK.second, "#f2f8f4"], [MARK.parcel, GOLD]]) {
        g.fillStyle = color;
        g.beginPath();
        for (const [x, y] of points) g.lineTo(W / 2 + (x - 32) * 1.7, 420 + (y - 32) * 1.7);
        g.fill();
      }
      for (const [x, color] of state === "Automated call" ? [[W / 2, "#e2372a"]] : [[W / 2 - 80, "#e2372a"], [W / 2 + 80, "#27c06b"]]) ((g.fillStyle = color), g.beginPath(), g.arc(x, 665, 44, 0, 7), g.fill());
    };
    return { place, update(t) {
      const line = scene.lines.find((l) => t >= l.from - 0.1 && t < l.to + 0.15), customer = line?.who === "customer", live = t > c.up && t < c.down, level = live ? loud(t) : 0;
      now.copy(customer ? her : bot);
      const seconds = Math.max(0, Math.floor(t - c.up));
      set.userData.paint(live ? `Automated call|0:${String(seconds).padStart(2, "0")}` : t < c.up ? "is calling|" : "Call ended|", face);
      const shiver = t > c.ring && t < c.ring + 0.95 ? Math.sin(t * 95) * 0.02 : 0;
      set.rotation.set(0, Math.sin(t * 0.4) * 0.12, shiver);
      rings.forEach(([far, count, thick], r) => {
        for (let n = 0; n < count; n++) {
          const a = (n / count) * Math.PI * 2, side = Math.abs(((n / count) * 2) % 1 - 0.5) * 2, wave = live ? loud(t - 0.05 * r - side * 0.32) : 0, ripple = 0.5 + 0.5 * Math.sin(n * 1.7 + r * 2 + t * 6), h = 0.03 + wave * (0.35 + 0.65 * ripple) * (1.5 - r * 0.34) + 0.02 * Math.sin(t * 2 + n * 0.3) ** 2;
          bars[r].userData.set(n, Math.cos(a) * far, 0.02 + h / 2, Math.sin(a) * far, thick, h, thick * 1.7, -a, tone.copy(now).multiplyScalar((0.25 + wave * 2.6) * (1 - r * 0.2)));
        }
        bars[r].userData.done();
      });
      lamp.color.copy(now);
      back.color.copy(now);
      lamp.intensity = 5 + level * 22;
      back.intensity = 8 + level * 30;
      dust.userData.move(t);
      place.shot(t, [[0, [0, 1.2, 0], [0.9, 1.3, 4.2], 0.03, 38], [3.4, [0, 1.15, 0], [-0.8, 1.45, 5.6], 0.03, 38], [12, [0, 1, 0], [2.4, 2.5, 6.4], 0.03, 38], [scene.length, [0, 1.05, 0], [-1.6, 1.6, 5.8], 0.03, 38]], { ease: soft });
      place.look.sharp = new THREE.Vector3(0, 1.2, 0.1);
    } };
  },

  rules(c, scene) {
    const place = hall({ fog: "#040807", thick: 0.03, strong: 0.85, bloom: 1.1, reach: 52, size: 140 }), wide = 26;
    const stone = () => mat("#f0eadb", { rough: 0.35, skin: SKIN.stone, bump: 0.5 }), steel = mat("#39423f", { rough: 0.28, metal: 1, skin: SKIN.stone, bump: 0.3 });
    // One: a promise that is not made.
    const refund = letters("Refund", 1.6, stone(), { depth: 0.32 }), bar = box(7.4, 0.42, 0.5, mat("#d92a1a", { rough: 0.28, metal: 0.4, glow: RED, glowing: 0.25 }), [0, 0.85, 0.55], 0.05);
    place.add(refund, bar);
    // Two: messages that fly, until she says stop.
    const eight = new THREE.Shape();
    for (let n = 0; n < 8; n++) eight[n ? "lineTo" : "moveTo"](Math.cos((n + 0.5) * (Math.PI / 4)) * 1.75, Math.sin((n + 0.5) * (Math.PI / 4)) * 1.75);
    eight.closePath();
    const board = new THREE.Group(), white = mat("#fbf6ea", { rough: 0.4 }), say = letters("STOP", 0.95, lit("#fff", 1.5), { depth: 0.1 });
    say.position.set(0, -0.35, 0.3);
    board.add(mesh(new THREE.ExtrudeGeometry(eight, { depth: 0.18, bevelEnabled: true, bevelSize: 0.05, bevelThickness: 0.05, bevelSegments: 4 }), mat("#d61f12", { rough: 0.3, glow: RED, glowing: 0.5 })), say);
    const rim = mesh(new THREE.ExtrudeGeometry(eight, { depth: 0.1, bevelEnabled: false }), white, [0, 0, -0.06]);
    rim.scale.set(1.09, 1.09, 1);
    board.add(rim);
    board.position.set(wide, 1.85, 0);
    place.add(board);
    const random = chance(19), notes = Array.from({ length: 16 }, () => {
      const note = slab(0.9, 0.5, (g, W) => ((g.fillStyle = "#d9ffe9"), g.fillRect(12, 14, W - 34, 6), g.fillRect(12, 27, W - 48, 6)), { body: "#0a5a3c", edge: "#28d68c", rim: 1.1 });
      place.add(note);
      return [note, 0.6 + random() * 2.7, -1.6 - random() * 2.6, random() * 16, 0.6 + random()];
    });
    // Three: a number that the model does not get.
    const shade = mat("#4d6a5f", { rough: 0.4, metal: 0.25, skin: SKIN.stone, bump: 0.3 }), digits = "9000000001", tokens = [...digits].map((d, n) => {
      const x = wide * 2 + (n - 4.5) * 0.86 + (n > 4 ? 0.3 : -0.1), digit = letters(d, 1.15, lit("#ffe2ad", 1.6), { depth: 0.2 }), shutter = new THREE.Group().add(box(0.84, 1.55, 0.3, shade, [0, 0, 0], 0.05), mesh(new THREE.SphereGeometry(0.11, 24, 18), lit("#ffb224", 1.6), [0, 0, 0.17], false));
      shutter.position.set(x, 0, 0.32);
      digit.position.set(x, 0.55, 0);
      place.add(digit, shutter);
      return [digit, shutter];
    });
    const frame = box(9.7, 0.14, 0.9, steel, [wide * 2, 0.36, 0.1], 0.04), hidden = panel(7, 0.7, (g, W) => text(g, "hidden before the model reads it", W / 2, 45, 40, { align: "center", weight: 700, color: "#fff" }), { clear: true, light: 0 });
    hidden.position.set(wide * 2, 2.75, 0.3);
    place.add(frame, hidden);
    const lamp = place.lamp([-3, 7.5, 6], [0, 0.8, 0], { power: 420, color: "#fff0d6", wide: 0.6, size: 0.6 }), rimLight = place.glow([3.5, 2.5, -3], "#2fe39a", 26), warm = place.glow([-4, 1.5, -2], "#ff8a3a", 18), dust = place.dust(260, [10, 5, 8], [0, 0.1, 0], { size: 0.024, power: 0.5 });
    return { place, update(t) {
      const n = t < c.stop - 0.35 ? 0 : t < c.mask - 0.25 ? 1 : 2, x = n * wide;
      lamp.userData.from.set(x - 3, 7.5, 6);
      lamp.userData.to.set(x, 0.8, 0);
      rimLight.position.x = x + 3.5;
      place.air.position.x = x;
      warm.position.x = x - 4;
      rimLight.color.set(n === 1 ? "#ff3a22" : "#2fe39a");
      place.tint(n === 1 || (n === 0 && t > c.no) ? "#c22a1d" : "#2bbf86");
      dust.position.x = x;
      dust.userData.move(t);
      const rise = spring(part(t, c.refund - 0.5, c.refund + 0.5)), down = into(part(t, c.no - 0.22, c.no));
      refund.position.y = mix(-1.9, 0.02, rise);
      refund.rotation.z = t > c.no ? -0.035 * (1 - Math.exp(-(t - c.no) * 8)) : 0;
      bar.visible = t > c.no - 0.22;
      bar.position.y = mix(6, 0.86, down);
      bar.rotation.z = 0.13;
      const stop = t >= c.stop;
      board.scale.setScalar(stop ? Math.max(0.001, 1 + 0.35 * Math.exp(-(t - c.stop) * 9) * Math.cos((t - c.stop) * 24)) : 0.001);
      notes.forEach(([note, y, z, first, v]) => {
        const run = Math.min(t, c.stop) * 5.2 * v, fall = Math.max(0, t - c.stop - 0.12);
        note.position.set(wide - 8 + ((first + run) % 16), Math.max(0.05, y - 4.6 * fall * fall), z);
        note.rotation.set(-Math.min(1.5, fall * 2.4), 0, Math.min(0.5, fall) * (v - 1));
        note.userData.power(stop ? 0.12 : 1.1);
        note.userData.edge(stop ? "#7a1f14" : "#28d68c", stop ? 0.3 : 1.1);
      });
      tokens.forEach(([digit, shutter], k) => {
        const p = part(t, c.tape + k * 0.045 - 0.16, c.tape + k * 0.045);
        digit.scale.setScalar(Math.max(0.001, spring(part(t, c.mask - 0.2 + k * 0.05, c.mask + 0.6 + k * 0.05))));
        shutter.visible = p > 0;
        shutter.position.y = mix(4.2, 1.18, into(p));
      });
      hidden.visible = t > c.tape + 0.75;
      hidden.userData.power(1.2 * start(t, c.tape + 0.75));
      place.shot(t, n === 0 ? [[0, [0, 0.9, 0], [-2.4, 0.8, 6.6], 0.03, 38], [3.7, [0, 0.95, 0], [1, 1.4, 7.4], 0.03, 38]]
        : n === 1 ? [[c.stop - 0.4, [x, 1.7, 0], [x + 1.6, 1.3, 8], 0.03, 38], [c.mask, [x, 1.7, 0], [x + 0.2, 1.5, 6.7], 0.03, 38]]
          : [[c.mask - 0.3, [x, 1.4, 0], [x - 2.6, 1.1, 7.6], 0.03, 38], [scene.length, [x, 1.55, 0], [x + 1.1, 1.8, 9.6], 0.03, 38]]);
      for (const [at, strong] of [[c.no, 0.09], [c.stop, 0.09], [c.tape + 0.2, 0.05]]) place.shake(t, at, strong);
    } };
  },

  desk(c, scene, { desk }) {
    const place = hall({ fog: "#02100b", thick: 0.032, strong: 0.7, room: "studio", shine: 0.45 }), W = 7.2, H = W * (1640 / 2560);
    // The real page on a screen that bends around the person who works with it.
    const bend = (w, h, off) => {
      const g = new THREE.PlaneGeometry(w, h, 48, 1), at = g.attributes.position, r = 9;
      for (let n = 0; n < at.count; n++) (at.setZ(n, r - Math.cos(at.getX(n) / r) * r + off), at.setX(n, Math.sin(at.getX(n) / r) * r));
      g.computeVertexNormals();
      return g;
    };
    const map = texture(desk), screen = new THREE.Mesh(bend(W, H, 0), lit("#fff", 0.62, { map })), wall = new THREE.Group();
    wall.add(screen, mesh(bend(W + 0.22, H + 0.22, -0.05), mat("#0a100e", { rough: 0.3, metal: 0.8, side: THREE.DoubleSide })), new THREE.Mesh(bend(W + 0.3, H + 0.3, -0.09), lit("#1fc07f", 1.8, { side: THREE.DoubleSide })));
    wall.position.set(0, 2.75, 0);
    place.add(wall, mesh(new THREE.CylinderGeometry(0.1, 0.14, 0.6, 24), mat("#59625f", { rough: 0.3, metal: 1 }), [0, 0.3, -0.2]));
    // Where the button is on the page, from the picture.
    const u = 1074 / 2404, v = 415 / 1540, ring = mesh(new THREE.TorusGeometry(0.5, 0.022, 12, 80), lit(GOLD, 3), [(u - 0.5) * W, (0.5 - v) * H, 0.12], false), halo = flare(GOLD, 2.2, 0);
    ring.scale.set(1.1, 0.42, 1);
    halo.position.copy(ring.position);
    wall.add(ring, halo);
    const receipts = [["HER WORDS", "“kal subah bhej do”", c.r1], ["HER YES", "“haan”", c.r1 + 0.75], ["THE COURIER'S RECORD", "Mon 28 Dec, morning", c.r2 + 0.75]].map(([top, words, cue], n) => {
      const s = slab(3.3, 0.95, (g, w) => {
        text(g, top, 22, 33, 15, { font: TYPE, color: n === 2 ? LIME : "#ffcf6b" });
        text(g, words, 22, 72, 25, { weight: 800 });
        ((g.strokeStyle = LIME), (g.lineWidth = 7), (g.lineCap = g.lineJoin = "round"), g.beginPath(), g.moveTo(w - 58, 48), g.lineTo(w - 44, 62), g.lineTo(w - 20, 30), g.stroke());
      }, { edge: n === 2 ? LIME : GOLD, rim: 1.5, depth: 0.1 });
      place.add(s);
      return [s, n, cue];
    });
    place.lamp([-3, 7, 7], [0, 1, 1], { power: 200, color: "#fff2dc", wide: 0.7, size: 0.6 });
    place.glow([0, 2.6, 2.6], "#d8ffe9", 9);
    place.glow([5, 2, -2], "#2fe39a", 20);
    const dust = place.dust(260, [12, 5, 8], [0, 0.1, 1], { size: 0.024, power: 0.4, color: "#d8ffec" });
    return { place, update(t) {
      const near = during(t, c.take, c.take + 2.1, 0.3);
      ring.visible = near > 0;
      ring.material.userData.power(3.4 * near);
      ring.scale.set(1.1 + 0.08 * Math.sin(t * 6), 0.42 + 0.03 * Math.sin(t * 6), 1);
      halo.userData.power(near * 0.16);
      receipts.forEach(([s, n, cue]) => {
        const p = spring(part(t, cue - 0.1, cue + 0.9));
        s.visible = p > 0;
        s.position.set(mix(4.6, 2.35, p), 3.62 - n * 1.13, mix(0.5, 2.35, p));
        s.rotation.set(0, mix(-1.4, -0.36, p), 0);
      });
      screen.material.userData.power(mix(0.62, 0.34, soft(part(t, c.r1 - 0.3, c.r1 + 0.5))));
      dust.userData.move(t);
      place.shot(t, [[0, [0, 2.6, 0], [-3.4, 1.7, 8.6], 0.03, 38], [c.take, [-0.2, 3, 0], [-0.6, 2.9, 5.8], 0.02, 38], [c.take + 1.7, [-0.2, 3, 0], [-0.3, 2.9, 5.4], 0.02, 38], [c.r1, [0.75, 2.55, 0.6], [0.2, 2.5, 8.6], 0.03, 38], [scene.length, [0.85, 2.55, 0.6], [1, 2.6, 8.2], 0.03, 38]]);
      place.look.sharp = new THREE.Vector3(0, 2.6, mix(0, 2, part(t, c.r1 - 0.2, c.r1 + 0.4)));
    } };
  },

  numbers(c, scene) {
    const place = hall({ fog: "#020a07", thick: 0.026, strong: 0.95, size: 160, bloom: 1.2, reach: 68 }), wide = 34, cube = new RoundedBoxGeometry(1, 1, 1, 2, 0.12), tone = new THREE.Color();
    // One small tower for each conversation. All of them are here: count them.
    const field = (x, columns, count, good, cue, seed) => {
      const all = many(cube, new THREE.MeshStandardMaterial({ roughness: 0.3, metalness: 0.2 }), count), light = many(cube, new THREE.MeshBasicMaterial(), count, false), random = chance(seed), order = Array.from({ length: count }, (_, n) => n);
      for (let n = count - 1; n > 0; n--) {
        const k = Math.floor(random() * (n + 1));
        [order[n], order[k]] = [order[k], order[n]];
      }
      const bad = new Set(order.slice(good)), high = order.map(() => 0.35 + random() * 0.75);
      place.add(all, light);
      return (t, miss = Infinity) => {
        for (let n = 0; n < count; n++) {
          const a = n % columns, b = Math.floor(n / columns), at = cue + (a / columns) * 1.25 + b * 0.03, p = spring(part(t, at, at + 0.7)), wrong = bad.has(n), h = Math.max(0.001, high[n] * p * (wrong && t > miss ? 1 - 0.55 * soft(part(t, miss, miss + 0.5)) : 1)), px = x + (a - (columns - 1) / 2) * 0.36, pz = 1.7 - b * 0.4;
          const flash = 1 + 3 * Math.exp(-Math.max(0, t - at) * 5);
          all.userData.set(n, px, h / 2, pz, 0.24, h, 0.24, 0, wrong ? "#2a1512" : "#0c3a24");
          light.userData.set(n, px, h + 0.012, pz, 0.24, 0.03, 0.24, 0, tone.set(wrong ? (t > miss ? RED : "#57332a") : LIME).multiplyScalar(p > 0 ? (wrong ? (t > miss ? 2.2 : 0.4) : 1.15 * flash) : 0));
        }
        all.userData.done();
        light.userData.done();
      };
    };
    const first = field(0, 31, 279, 279, c.a, 5), second = field(wide, 37, 296, 216, c.b, 6);
    const board = (x, big, small, color, size = 2) => {
      const one = sign(big, size, color, { power: 0 }), two = panel(11, 0.9, (g, W) => text(g, small, W / 2, 60, 52, { align: "center", weight: 700, color: "#fff" }), { clear: true, light: 0, sharp: 180 });
      one.position.set(x, 2.15, -3.6);
      two.position.set(x, 1.5, -3.4);
      place.add(one, two);
      const wash = place.glow([x, 3.4, -1.6], color, 0);
      return (t, at) => {
        const on = start(t, at);
        one.visible = two.visible = on > 0;
        one.userData.power(on * (1.7 + 2.4 * Math.exp(-Math.max(0, t - at) * 3)));
        two.userData.power(on * 1.1);
        wash.intensity = on * 34;
      };
    };
    const a = board(0, "279 of 279", "the client's own conversations", LIME), b = board(wide, "216 of 296", "a hard set, locked away before we tuned", GOLD);
    // Nothing, as large as it should be.
    const zero = new THREE.Group(), hoop = mesh(new THREE.TorusGeometry(1.55, 0.36, 40, 120).scale(0.8, 1, 1), new THREE.MeshPhysicalMaterial({ color: "#0e7a4e", roughness: 0.16, metalness: 0.4, clearcoat: 1 })), inner = mesh(new THREE.TorusGeometry(1.55, 0.05, 14, 120).scale(0.8, 1, 1), lit(LIME, 0), [0, 0, 0.36], false), none = panel(9, 0.9, (g, W) => text(g, "parcels booked twice", W / 2, 60, 56, { align: "center", weight: 800, color: "#fff" }), { clear: true, light: 0, sharp: 180 });
    none.position.y = 4.6;
    zero.add(hoop, inner);
    zero.position.set(wide * 2, 1.95, 0);
    none.position.set(wide * 2, 4.35, 0);
    place.add(zero, none);
    const wash = place.glow([wide * 2, 2.6, 2.4], LIME, 0), lamp = place.lamp([-4, 9, 7], [0, 0.5, 0], { power: 420, color: "#fff0d6", wide: 0.75, size: 0.7 }), rim = place.glow([5, 6, -7], "#2fe39a", 40), dust = place.dust(320, [14, 6, 10], [0, 0.1, 0], { size: 0.026, power: 0.5, color: "#d8ffec" });
    return { place, update(t) {
      const n = t < c.b - 0.25 ? 0 : t < c.c - 0.3 ? 1 : 2, x = n * wide;
      first(t);
      second(t, c.miss);
      a(t, c.a + 1.35);
      b(t, c.b + 1.35);
      lamp.userData.from.set(x - 4, 9, 7);
      lamp.userData.to.set(x, 0.5, 0);
      rim.position.x = x + 5;
      place.air.position.x = x;
      dust.position.x = x;
      dust.userData.move(t);
      const p = spring(part(t, c.c, c.c + 1)), on = start(t, c.zero);
      zero.scale.setScalar(Math.max(0.001, p));
      zero.rotation.y = (1 - p) * 2.6 + Math.sin(t * 0.7) * 0.16;
      inner.material.userData.power(on * (3 + 6 * Math.exp(-Math.max(0, t - c.zero) * 3)));
      wash.intensity = on * 40;
      none.visible = t > c.c + 0.5;
      none.userData.power(1.2 * start(t, c.c + 0.5));
      place.shot(t, n === 0 ? [[0, [0, 0.4, 0.5], [-5.4, 0.75, 5.4], 0.03, 40], [c.a + 1.3, [0, 1.35, -1.2], [-1.4, 2.2, 9.6], 0.03, 40], [c.b, [0, 1.5, -1.6], [1.1, 2.6, 10.6], 0.03, 40]]
        : n === 1 ? [[c.b - 0.3, [x, 0.6, 0.4], [x + 5.6, 1, 6], 0.03, 40], [c.b + 1.4, [x, 1.35, -1.2], [x + 1.2, 2.3, 10.4], 0.03, 40], [c.miss + 0.6, [x, 0.9, 0], [x - 1.4, 3.6, 8.8], 0.03, 40], [c.c, [x, 1.35, -1.2], [x - 1, 3, 11], 0.03, 40]]
          : [[c.c - 0.3, [x, 2.35, 0], [x - 2.6, 1.3, 10.6], 0.03, 38], [scene.length, [x, 2.3, 0], [x + 0.7, 1.7, 9], 0.03, 38]]);
      for (const [at, strong] of [[c.a, 0.03], [c.b, 0.03], [c.zero, 0.07]]) place.shake(t, at, strong);
    } };
  },

  end(c, scene) {
    const place = hall({ fog: "#02120b", thick: 0.03, strong: 0.9, tone: "#0a1c14", room: "studio", shine: 0.8, bloom: 1.2 }), logo = mark(2, { power: 0.06 }), name = letters("SecondKnock", 0.86, [lit("#fff8e8", 1.35), mat("#0f7a50", { rough: 0.25, metal: 0.5 })], { depth: 0.24 });
    logo.position.set(0, 2.42, 0);
    name.position.set(0, 1.42, 0.1);
    const line = panel(8, 0.6, (g, W) => text(g, "Every failed delivery deserves a second knock.", W / 2, 41, 34, { align: "center", weight: 600, color: "#e9fff3" }), { clear: true, light: 0 });
    line.position.set(0, 0.92, 0.5);
    const url = slab(7.3, 0.6, (g, W) => text(g, "secondknock.indiasouthcentral.cloudapp.azure.com/try", W / 2, 39, 25, { align: "center", weight: 700, color: "#141005" }), { body: GOLD, edge: "#fff", rim: 1, light: 1 });
    const box1 = gift(1.5);
    box1.position.set(6.3, 0, -2.4);
    box1.rotation.y = -0.5;
    place.add(logo, name, line, url, box1);
    const halo = mesh(new THREE.TorusGeometry(3.1, 0.022, 12, 140), lit("#2bbf86", 1.2), [0, 2.6, -5], false);
    place.add(halo);
    place.lamp([-3.5, 6.5, 6], [0, 1, 0], { power: 260, color: "#fff2dc", wide: 0.65, size: 0.6 });
    place.glow([0, 3.4, -1.6], "#2fe39a", 30);
    place.glow([4.5, 1.4, 3], "#ffb24a", 14);
    const dust = place.dust(420, [13, 6, 9], [0, 0.1, 0], { size: 0.028, power: 0.7, color: "#ffe9b8" });
    return { place, update(t) {
      const q = spring(part(t, c.k2, c.k2 + 0.8));
      // The first visit, the second visit, and the parcel is home.
      logo.userData.come(out(part(t, c.k1 - 0.4, c.k1)), out(part(t, c.k2 - 0.4, c.k2)), out(part(t, c.k2 - 0.05, c.k2 + 0.6)));
      logo.rotation.y = -0.42 + 0.3 * soft(part(t, 0, scene.length)) + Math.sin(t * 0.8) * 0.06;
      name.visible = t >= c.k2;
      name.scale.setScalar(Math.max(0.001, 0.8 + 0.2 * q));
      name.material[0].userData.power(1.3 + 3 * Math.exp(-Math.max(0, t - c.k2) * 5));
      line.visible = t > c.line;
      line.userData.power(soft(part(t, c.line, c.line + 0.4)) * 1.15);
      const u = out(part(t, c.url - 0.1, c.url + 0.5));
      url.visible = u > 0;
      url.position.set(0, mix(-0.5, 0.42, u), 1.1);
      halo.rotation.z = t * 0.2;
      dust.userData.move(t);
      place.shot(t, [[0, [0, 2.35, 0], [0, 1.5, 8.4], 0.02, 38], [2.6, [0, 2.1, 0], [0.5, 1.7, 9.4], 0.02, 38], [scene.length, [0, 2.1, 0], [-0.4, 1.8, 8.8], 0.02, 38]]);
      place.shake(t, c.k1, 0.03);
      place.shake(t, c.k2, 0.06);
    } };
  },
};
export { GREEN, INK, SANS, WHITE };
