/*
 * The table of the film: wood, a lamp, paper, stamps, twine, parcels, a phone. Everything is made
 * here, no model and no photo is loaded. One unit is about four centimetres.
 */
import * as THREE from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";

export { THREE };
export const INK = "#0b2318", RED = "#c22a1d", GREEN = "#00663f", LIME = "#8dbd2a", GOLD = "#f2a516", CREAM = "#efe6d2", WHITE = "#f5f2ea", KRAFT = "#b98a58";
export const HEAD = '"Anton"', HAND = '"Kalam","Noto Sans Devanagari","Kavivanar"', TYPE = '"IBM Plex Mono"', SANS = '"Hanken Grotesk","Noto Sans Devanagari"';

// --- Small mathematics ---------------------------------------------------------------------

export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const mix = (a, b, p) => a + (b - a) * p;
export const part = (t, from, to) => clamp((t - from) / (to - from));
export const soft = (p) => p * p * (3 - 2 * p);
export const out = (p) => 1 - (1 - p) ** 3;
export const into = (p) => p ** 3;
export const both = (p) => (p < 0.5 ? 4 * p ** 3 : 1 - (-2 * p + 2) ** 3 / 2);
export function chance(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// --- Pictures drawn by hand ----------------------------------------------------------------

export function canvas(w, h) {
  const c = document.createElement("canvas");
  c.width = Math.round(w);
  c.height = Math.round(h);
  return c;
}

export function texture(c, color = true) {
  const t = new THREE.CanvasTexture(c);
  if (color) t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

function noiseTile(size, seed, low, high, grain = 1) {
  const c = canvas(size, size), g = c.getContext("2d"), random = chance(seed), data = g.createImageData(size, size);
  for (let i = 0; i < size * size; i++) {
    const v = mix(low, high, grain === 1 ? random() : (random() + random() + random()) / 3);
    data.data.set([v, v, v, 255], i * 4);
  }
  g.putImageData(data, 0, 0);
  return c;
}

const fibre = (() => {
  const c = noiseTile(512, 5, 110, 150), g = c.getContext("2d"), random = chance(9);
  for (let n = 0; n < 900; n++) {
    g.strokeStyle = `rgba(${random() > 0.5 ? "255,255,255" : "0,0,0"},${0.05 + random() * 0.1})`;
    g.lineWidth = 0.6 + random();
    const x = random() * 512, y = random() * 512, a = random() * 6.3, l = 6 + random() * 26;
    g.beginPath();
    g.moveTo(x, y);
    g.quadraticCurveTo(x + Math.cos(a) * l * 0.5 + random() * 6, y + Math.sin(a) * l * 0.5, x + Math.cos(a) * l, y + Math.sin(a) * l);
    g.stroke();
  }
  // Soft hills, so that light slides over a sheet unevenly.
  for (let n = 0; n < 40; n++) {
    const x = random() * 512, y = random() * 512, r = 40 + random() * 90, glow = g.createRadialGradient(x, y, 0, x, y, r);
    glow.addColorStop(0, `rgba(${random() > 0.5 ? "255,255,255" : "0,0,0"},.09)`);
    glow.addColorStop(1, "rgba(0,0,0,0)");
    g.fillStyle = glow;
    g.fillRect(0, 0, 512, 512);
  }
  const t = texture(c, false);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  return t;
})();

/** A table top of planks: long grain, a few knots, thin joints. Its colour comes from the material. */
function wood() {
  const w = 2048, h = 1024, c = canvas(w, h), g = c.getContext("2d"), random = chance(31);
  g.fillStyle = "#8a8a8a";
  g.fillRect(0, 0, w, h);
  const planks = 4, high = h / planks;
  for (let p = 0; p < planks; p++) {
    const tone = 120 + random() * 34;
    g.save();
    g.beginPath();
    g.rect(0, p * high, w, high);
    g.clip();
    g.fillStyle = `rgb(${tone},${tone},${tone})`;
    g.fillRect(0, p * high, w, high);
    for (let n = 0; n < 420; n++) {
      const y = p * high + random() * high, dark = random() > 0.42;
      g.strokeStyle = `rgba(${dark ? "20,20,20" : "230,230,230"},${0.03 + random() * 0.13})`;
      g.lineWidth = 0.5 + random() * 2.4;
      const bend = (random() - 0.5) * 26, x = random() * w * 0.7 - 200, l = 500 + random() * 1900;
      g.beginPath();
      g.moveTo(x, y);
      g.bezierCurveTo(x + l * 0.3, y + bend, x + l * 0.6, y - bend, x + l, y + bend * 0.4);
      g.stroke();
    }
    for (let n = 0; n < 2600; n++) {
      g.fillStyle = `rgba(10,10,10,${0.05 + random() * 0.16})`;
      g.fillRect(random() * w, p * high + random() * high, 6 + random() * 34, 1);
    }
    g.fillStyle = "rgba(0,0,0,.75)";
    g.fillRect(0, p * high, w, 3);
    g.fillStyle = "rgba(255,255,255,.14)";
    g.fillRect(0, p * high + 3, w, 2);
    g.fillRect((0.2 + random() * 0.6) * w, p * high, 3, high);
    g.restore();
  }
  return c;
}

// --- The camera, the lamp, the picture -------------------------------------------------------

export class Studio {
  constructor(width, height) {
    this.renderer = new THREE.WebGLRenderer({ antialias: false, preserveDrawingBuffer: true, powerPreference: "high-performance" });
    this.renderer.setSize(width, height, false);
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFShadowMap;
    this.renderer.toneMapping = THREE.NoToneMapping;
    this.renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
    this.width = width;
    this.height = height;
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(39, width / height, 0.5, 80);

    const grain = wood(), map = texture(grain), bump = texture(grain, false);
    for (const t of [map, bump]) {
      // Mirrored along the grain, or a line shows where the picture starts again.
      t.wrapS = THREE.MirroredRepeatWrapping;
      t.wrapT = THREE.RepeatWrapping;
      t.repeat.set(4, 6);
    }
    this.wood = new THREE.MeshStandardMaterial({ map, bumpMap: bump, bumpScale: 1.6, roughnessMap: bump, roughness: 0.92, color: "#9c6c45" });
    const top = new THREE.Mesh(new THREE.PlaneGeometry(80, 60), this.wood);
    top.rotation.x = -Math.PI / 2;
    top.receiveShadow = true;
    this.scene.add(top);

    this.sky = new THREE.HemisphereLight("#a9b9d6", "#2c1a0c", 0.35);
    this.lamp = new THREE.SpotLight("#ffd9a8", 1, 0, 0.62, 0.95, 0);
    this.lamp.castShadow = true;
    this.lamp.shadow.mapSize.set(2048, 2048);
    this.lamp.shadow.camera.near = 3;
    this.lamp.shadow.camera.far = 40;
    this.lamp.shadow.bias = -0.0004;
    this.lamp.shadow.normalBias = 0.012;
    this.scene.add(this.sky, this.lamp, this.lamp.target);

    const target = { type: THREE.HalfFloatType, format: THREE.RGBAFormat, colorSpace: THREE.LinearSRGBColorSpace };
    this.once = new THREE.WebGLRenderTarget(width, height, { ...target, samples: 0 });
    this.sum = new THREE.WebGLRenderTarget(width, height, { ...target, type: THREE.FloatType, depthBuffer: false });
    this.small = [2, 3].map((n) => new THREE.WebGLRenderTarget(width >> n, height >> n, { ...target, depthBuffer: false }));
    this.flat = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    this.quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2));
    this.flatScene = new THREE.Scene().add(this.quad);
    const vertexShader = "varying vec2 at; void main() { at = uv; gl_Position = vec4(position.xy, 0., 1.); }";
    this.addPass = new THREE.ShaderMaterial({
      vertexShader, uniforms: { map: { value: null }, part: { value: 1 } }, transparent: true, depthTest: false, depthWrite: false,
      blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendEquation: THREE.AddEquation,
      fragmentShader: "varying vec2 at; uniform sampler2D map; uniform float part; void main() { gl_FragColor = vec4(min(texture2D(map, at).rgb, vec3(6.)) * part, 1.); }",
    });
    this.blurPass = new THREE.ShaderMaterial({
      vertexShader, uniforms: { map: { value: null }, step: { value: new THREE.Vector2() }, floor: { value: 0 } }, depthTest: false, depthWrite: false,
      fragmentShader: `varying vec2 at; uniform sampler2D map; uniform vec2 step; uniform float floor;
        void main() { vec3 c = vec3(0.); float all = 0.;
          for (int n = -12; n <= 12; n++) { float k = exp(-float(n * n) / 60.); vec3 s = texture2D(map, at + step * float(n)).rgb; c += max(s - floor, 0.) * k; all += k; }
          gl_FragColor = vec4(c / all, 1.); }`,
    });
    this.lastPass = new THREE.ShaderMaterial({
      vertexShader, depthTest: false, depthWrite: false,
      uniforms: { map: { value: null }, glow: { value: null }, seed: { value: 0 }, fade: { value: 1 }, warm: { value: new THREE.Vector3(1, 1, 1) } },
      fragmentShader: `varying vec2 at; uniform sampler2D map, glow; uniform float seed, fade; uniform vec3 warm;
        float dust(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233)) + seed) * 43758.5453); }
        vec3 film(vec3 x) { return clamp((x * (2.51 * x + .03)) / (x * (2.43 * x + .59) + .14), 0., 1.); }
        void main() {
          vec3 c = texture2D(map, at).rgb + texture2D(glow, at).rgb * .22;
          vec2 off = (at - .5) * vec2(1.05, .95);
          c *= mix(1., .34, smoothstep(.18, .78, length(off) * 1.12));
          c = film(c * warm * fade * 1.12);
          c = mix(c * 12.92, 1.055 * pow(max(c, vec3(1e-5)), vec3(1. / 2.4)) - .055, step(.0031308, c));
          c += (dust(gl_FragCoord.xy) - .5) * .022;
          gl_FragColor = vec4(c, 1.);
        }`,
    });
    this.look = { from: new THREE.Vector3(0, 9, 5), to: new THREE.Vector3(), lens: 0.03, roll: 0 };
    this.light = { from: new THREE.Vector3(-6, 12, -5), to: new THREE.Vector3(), power: 3, size: 0.5, wide: 0.62, sky: 0.35, color: "#ffd9a8" };
  }

  flatRender(material, target) {
    this.quad.material = material;
    this.renderer.setRenderTarget(target);
    this.renderer.render(this.flatScene, this.flat);
  }

  /** The mean of several pictures: other moments of one shutter, other points of the lens and of the lamp. */
  picture(seek, time, passes, shutter) {
    const { renderer, camera, lamp, look, light } = this;
    renderer.setRenderTarget(this.sum);
    renderer.setClearColor(0x000000, 0);
    renderer.clear();
    const right = new THREE.Vector3(), up = new THREE.Vector3(), ahead = new THREE.Vector3();
    for (let n = 0; n < passes; n++) {
      seek(time + ((n + 0.5) / passes - 0.5) * shutter);
      const turn = n * 2.399963, far = Math.sqrt((n + 0.5) / passes);
      camera.up.set(Math.sin(look.roll), Math.cos(look.roll), 0);
      camera.position.copy(look.from);
      camera.lookAt(look.to);
      camera.updateMatrixWorld();
      camera.matrixWorld.extractBasis(right, up, ahead);
      camera.position.addScaledVector(right, Math.cos(turn) * far * look.lens).addScaledVector(up, Math.sin(turn) * far * look.lens);
      camera.lookAt(look.to);
      camera.setViewOffset(this.width, this.height, ((n * 0.7548777) % 1) - 0.5, ((n * 0.5698403) % 1) - 0.5, this.width, this.height);
      const other = turn * 1.7 + 0.6;
      lamp.position.copy(light.from);
      lamp.position.x += Math.cos(other) * far * light.size;
      lamp.position.z += Math.sin(other) * far * light.size;
      lamp.target.position.copy(light.to);
      lamp.target.updateMatrixWorld();
      lamp.intensity = light.power;
      lamp.angle = light.wide;
      lamp.color.set(light.color);
      this.sky.intensity = light.sky;
      renderer.setRenderTarget(this.once);
      renderer.setClearColor(0x050403, 1);
      renderer.clear();
      renderer.render(this.scene, camera);
      this.addPass.uniforms.map.value = this.once.texture;
      this.addPass.uniforms.part.value = 1 / passes;
      renderer.autoClear = false;
      this.flatRender(this.addPass, this.sum);
      renderer.autoClear = true;
    }
    const blur = (map, target, x, y, floor) => {
      this.blurPass.uniforms.map.value = map;
      this.blurPass.uniforms.step.value.set(x / this.width, y / this.height);
      this.blurPass.uniforms.floor.value = floor;
      this.flatRender(this.blurPass, target);
    };
    blur(this.sum.texture, this.small[0], 5, 0, 0.7);
    blur(this.small[0].texture, this.small[1], 0, 7, 0);
    this.lastPass.uniforms.map.value = this.sum.texture;
    this.lastPass.uniforms.glow.value = this.small[1].texture;
    this.lastPass.uniforms.seed.value = (time * 24) % 97;
    this.flatRender(this.lastPass, null);
  }
}

// --- Things on the table -------------------------------------------------------------------

/** A sheet: size in units, and a function that draws on it with 100 steps for each unit. */
export function paper(w, h, draw, { tone = CREAM, curl = 0.1, seed = 1, sharp = 200, cut, glow = 0 } = {}) {
  const random = chance(seed * 7919), c = canvas(w * sharp, h * sharp), g = c.getContext("2d");
  const paint = (now) => {
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.clearRect(0, 0, c.width, c.height);
    g.setTransform(sharp / 100, 0, 0, sharp / 100, 0, 0);
    g.fillStyle = tone;
    g.fillRect(0, 0, w * 100, h * 100);
    const edge = g.createRadialGradient(w * 50, h * 50, Math.min(w, h) * 30, w * 50, h * 50, Math.hypot(w, h) * 56);
    edge.addColorStop(0, "rgba(120,80,30,0)");
    edge.addColorStop(1, "rgba(120,80,30,.13)");
    g.fillStyle = edge;
    g.fillRect(0, 0, w * 100, h * 100);
    draw?.(g, w * 100, h * 100, now);
    for (const ink of inks) if (ink.on) {
      g.save();
      g.globalCompositeOperation = "multiply";
      g.translate((w / 2 + ink.u) * 100, (h / 2 + ink.v) * 100);
      g.rotate(-ink.turn);
      g.drawImage(ink.picture, -ink.w * 50, -ink.h * 50, ink.w * 100, ink.h * 100);
      g.restore();
    }
  };
  const inks = [];
  let last = 0;
  paint(0);
  const map = texture(c), bump = fibre.clone();
  bump.repeat.set(w / 2.6, h / 2.6);
  bump.needsUpdate = true;
  const across = Math.max(8, Math.round(w * 5)), down = Math.max(8, Math.round(h * 5));
  const geometry = new THREE.PlaneGeometry(w, h, across, down).rotateX(-Math.PI / 2), at = geometry.attributes.position;
  const corners = [0, 1, 2, 3].map(() => curl * (0.35 + random() * 1.1)), wave = random() * 6;
  for (let n = 0; n < at.count; n++) {
    const x = at.getX(n) / w + 0.5, z = at.getZ(n) / h + 0.5;
    const near = (a, b) => Math.max(0, 1 - Math.hypot((x - a) * w, (z - b) * h) / (0.42 * Math.min(w, h) + 0.5)) ** 2;
    const lift = corners[0] * near(0, 0) + corners[1] * near(1, 0) + corners[2] * near(0, 1) + corners[3] * near(1, 1);
    at.setY(n, 0.014 + lift + curl * 0.05 * (1 + Math.sin(x * 4 + wave) * Math.cos(z * 3 + wave)));
  }
  geometry.computeVertexNormals();
  const material = new THREE.MeshStandardMaterial({ map, bumpMap: bump, bumpScale: 0.55, roughness: 0.94, side: THREE.DoubleSide });
  if (cut) Object.assign(material, { alphaTest: 0.5 });
  if (glow) Object.assign(material, { emissive: new THREE.Color("#fff"), emissiveMap: map, emissiveIntensity: glow });
  const mesh = new THREE.Mesh(geometry, material);
  mesh.castShadow = mesh.receiveShadow = true;
  mesh.userData = { w, h, inks, repaint: (now = last) => (paint((last = now)), (map.needsUpdate = true)) };
  return mesh;
}

export function text(g, words, x, y, size, { font = SANS, weight = 700, color = INK, align = "left", spread = 0, line = 1.16, alpha = 1 } = {}) {
  g.save();
  g.globalAlpha *= alpha;
  g.fillStyle = color;
  g.textAlign = align;
  g.textBaseline = "alphabetic";
  g.font = `${weight} ${size}px ${font}`;
  g.letterSpacing = `${spread}px`;
  words.split("\n").forEach((row, n) => g.fillText(row, x, y + n * size * line));
  g.restore();
}

/** Ink of a rubber stamp: uneven, with holes, and only as wide as its words. Size in units. */
export function stampInk(words, { color = RED, size = 60, small, font = HEAD, seed = 3, sharp = 2.4 } = {}) {
  const probe = canvas(8, 8).getContext("2d");
  probe.font = `400 ${size}px ${font}`;
  probe.letterSpacing = `${size * 0.05}px`;
  const rows = words.split("\n"), w = Math.max(...rows.map((r) => probe.measureText(r).width)) + size * 0.9, h = rows.length * size * 1.14 + size * (small ? 0.95 : 0.55);
  const c = canvas(w * sharp, h * sharp), g = c.getContext("2d"), random = chance(seed * 101);
  g.scale(sharp, sharp);
  g.strokeStyle = g.fillStyle = color;
  g.lineWidth = size * 0.1;
  g.beginPath();
  g.roundRect(g.lineWidth * 0.7, g.lineWidth * 0.7, w - g.lineWidth * 1.4, h - g.lineWidth * 1.4, size * 0.14);
  g.stroke();
  const tall = probe.measureText("H").actualBoundingBoxAscent, first = small ? size * 1.18 : (h - (rows.length - 1) * size * 1.14 + tall) / 2;
  rows.forEach((row, n) => text(g, row, w / 2 + size * 0.025, first + n * size * 1.14, size, { font, weight: 400, color, align: "center", spread: size * 0.05 }));
  if (small) text(g, small, w / 2, h - size * 0.27, size * 0.3, { font: TYPE, weight: 700, color, align: "center" });
  g.globalCompositeOperation = "destination-out";
  for (let n = 0; n < w * h * 0.045; n++) {
    g.globalAlpha = 0.15 + random() * 0.75;
    g.beginPath();
    g.arc(random() * w, random() * h, random() ** 3 * Math.min(size, 60) * 0.05 + 0.25, 0, 7);
    g.fill();
  }
  for (let n = 0; n < 5; n++) {
    const x = random() * w, y = random() * h, r = size * (0.5 + random()), pale = g.createRadialGradient(x, y, 0, x, y, r);
    pale.addColorStop(0, "rgba(0,0,0,.3)");
    pale.addColorStop(1, "rgba(0,0,0,0)");
    g.globalAlpha = 1;
    g.fillStyle = pale;
    g.fillRect(0, 0, w, h);
  }
  return { picture: c, w: w / 100, h: h / 100 };
}

/** Something flat and see-through on top of paper. */
export function decal(c, w, h, options = {}) {
  const map = texture(c);
  const mesh = new THREE.Mesh(
    new THREE.PlaneGeometry(w, h).rotateX(-Math.PI / 2),
    new THREE.MeshStandardMaterial({ map, transparent: true, roughness: 0.85, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4, ...options }),
  );
  mesh.receiveShadow = true;
  mesh.renderOrder = 2;
  mesh.userData = { map };
  return mesh;
}

/** The wooden block that prints it. */
export function stamper([w, h]) {
  const group = new THREE.Group();
  const block = new THREE.Mesh(new RoundedBoxGeometry(w * 1.02, 0.34, h * 1.02, 3, 0.05), new THREE.MeshStandardMaterial({ color: "#7a4a26", roughness: 0.5 }));
  block.position.y = 0.24;
  const rubber = new THREE.Mesh(new THREE.BoxGeometry(w * 0.99, 0.08, h * 0.98), new THREE.MeshStandardMaterial({ color: "#3b1512", roughness: 0.8 }));
  rubber.position.y = 0.05;
  const shape = [[0, 0], [0.24, 0], [0.26, 0.1], [0.14, 0.34], [0.13, 0.7], [0.25, 0.98], [0.3, 1.2], [0.24, 1.42], [0, 1.52]].map(([x, y]) => new THREE.Vector2(x, y));
  const grip = new THREE.Mesh(new THREE.LatheGeometry(new THREE.SplineCurve(shape).getPoints(40), 40), new THREE.MeshStandardMaterial({ color: "#17332a", roughness: 0.28, metalness: 0.05 }));
  grip.position.y = 0.4;
  group.add(block, rubber, grip);
  group.traverse((o) => (o.castShadow = o.receiveShadow = true));
  return group;
}

/** Twine of two colours along points on the table. `grow(0..1)` pulls it out. */
export function twine(points, { color = "#1d7a50", other = "#e9e2cc", thick = 0.045 } = {}) {
  const c = canvas(64, 64), g = c.getContext("2d");
  g.fillStyle = other;
  g.fillRect(0, 0, 64, 64);
  g.strokeStyle = color;
  g.lineWidth = 26;
  for (const x of [-64, 0, 64]) {
    g.beginPath();
    g.moveTo(x, 80);
    g.lineTo(x + 80, -16);
    g.stroke();
  }
  const map = texture(c), curve = new THREE.CatmullRomCurve3(points.map((p) => new THREE.Vector3(...p)), false, "centripetal"), long = curve.getLength();
  map.wrapS = map.wrapT = THREE.RepeatWrapping;
  map.repeat.set(long * 4, 1);
  const across = Math.max(24, Math.round(long * 16)), geometry = new THREE.TubeGeometry(curve, across, thick, 8);
  const mesh = new THREE.Mesh(geometry, new THREE.MeshStandardMaterial({ map, roughness: 0.9 }));
  mesh.castShadow = mesh.receiveShadow = true;
  mesh.userData.grow = (p) => {
    mesh.visible = p > 0.002;
    geometry.setDrawRange(0, Math.floor(across * clamp(p)) * 48);
  };
  return mesh;
}

/** A line of a marker pen, drawn step by step: "ring" around a place, or "line" under it. */
export function marker(w, h, kind = "ring", color = "rgba(200,34,22,.92)", thick = 7) {
  const c = canvas(w * 170, h * 170), g = c.getContext("2d");
  const mesh = decal(c, w, h);
  let last = -1;
  mesh.userData.grow = (p) => {
    mesh.visible = p > 0;
    if (p === last) return;
    last = p;
    g.setTransform(1.7, 0, 0, 1.7, 0, 0);
    g.clearRect(0, 0, w * 100, h * 100);
    if (kind === "fill") {
      g.fillStyle = color;
      g.beginPath();
      g.roundRect(4, 5 + 2 * Math.sin(3), (w * 100 - 8) * p, h * 100 - 10, 7);
      g.fill();
    } else {
      g.strokeStyle = color;
      g.lineCap = g.lineJoin = "round";
      g.lineWidth = thick;
      g.beginPath();
      for (let n = 0; n <= 90 * p; n++) {
        const a = kind === "ring" ? -2.5 + (n / 90) * 6.9 : 0, far = 1 - n * 0.0007;
        const x = kind === "ring" ? w * 50 + Math.cos(a) * (w * 50 - 12) * far : 8 + (w * 100 - 16) * (n / 90);
        const y = kind === "ring" ? h * 50 + Math.sin(a) * (h * 50 - 11) * (0.92 + n * 0.0008) : h * 50 + Math.sin(n / 14) * 2.4;
        n ? g.lineTo(x, y) : g.moveTo(x, y);
      }
      g.stroke();
    }
    mesh.userData.map.needsUpdate = true;
  };
  return mesh;
}

const card = (() => {
  const c = noiseTile(512, 77, 150, 205, 3), g = c.getContext("2d"), random = chance(4);
  for (let n = 0; n < 512; n += 8) {
    g.fillStyle = `rgba(0,0,0,${0.02 + random() * 0.05})`;
    g.fillRect(0, n, 512, 3);
  }
  for (let n = 0; n < 500; n++) {
    g.fillStyle = `rgba(${random() > 0.6 ? "255,240,220" : "30,15,0"},${0.06 + random() * 0.14})`;
    g.fillRect(random() * 512, random() * 512, 2 + random() * 9, 1);
  }
  const map = texture(c);
  map.wrapS = map.wrapT = THREE.RepeatWrapping;
  return map;
})();

export function parcel(w = 1.7, h = 1, d = 1.3, { label = true, seed = 2 } = {}) {
  const group = new THREE.Group(), map = card.clone();
  map.needsUpdate = true;
  const box = new THREE.Mesh(new RoundedBoxGeometry(w, h, d, 4, 0.045), new THREE.MeshStandardMaterial({ map, color: "#c99560", roughness: 0.88, bumpMap: map, bumpScale: 0.7 }));
  box.position.y = h / 2;
  const tape = new THREE.MeshStandardMaterial({ color: "#d8b47c", roughness: 0.32, transparent: true, opacity: 0.86 });
  const strip = new THREE.Mesh(new THREE.BoxGeometry(w * 0.17, h + 0.012, d + 0.012), tape);
  strip.position.set(-w * 0.16, h / 2, 0);
  group.add(box, strip);
  if (label) {
    const slip = paper(w * 0.46, d * 0.62, (g, W, H) => {
      g.fillStyle = "#111";
      g.fillRect(4, 4, W - 8, 9);
      text(g, "CASH ON DELIVERY", 5, 23, 7.4, { font: SANS, weight: 800 });
      const random = chance(seed);
      for (let x = 5; x < W - 8; ) {
        const wide = 0.6 + random() * 1.8;
        g.fillRect(x, H - 26, wide, 18);
        x += wide + 0.7 + random() * 1.6;
      }
      for (let n = 0; n < 4; n++) g.fillRect(5, 30 + n * 6, (W - 10) * (0.55 + random() * 0.4), 2.4);
    }, { tone: "#f3f1ea", curl: 0, seed, sharp: 420 });
    slip.position.set(w * 0.22, h + 0.002, d * 0.04);
    group.add(slip);
  }
  group.traverse((o) => (o.castShadow = o.receiveShadow = true));
  return group;
}

/** A phone or a tablet that lies on the table. `show(picture)` puts something on its screen. */
export function device(w, h, { bezel = 0.09, round = 0.3, thick = 0.2, pixels = 340 } = {}) {
  const group = new THREE.Group();
  const shape = (width, height, r) => {
    const s = new THREE.Shape(), x = width / 2, y = height / 2;
    s.moveTo(-x + r, -y).lineTo(x - r, -y).quadraticCurveTo(x, -y, x, -y + r).lineTo(x, y - r).quadraticCurveTo(x, y, x - r, y);
    s.lineTo(-x + r, y).quadraticCurveTo(-x, y, -x, y - r).lineTo(-x, -y + r).quadraticCurveTo(-x, -y, -x + r, -y);
    return s;
  };
  const body = new THREE.Mesh(
    new THREE.ExtrudeGeometry(shape(w + bezel * 2, h + bezel * 2, round + bezel), { depth: thick, bevelEnabled: true, bevelSize: 0.03, bevelThickness: 0.03, bevelSegments: 4, curveSegments: 14 }).rotateX(-Math.PI / 2),
    new THREE.MeshStandardMaterial({ color: "#0c0f0e", roughness: 0.32, metalness: 0.55 }),
  );
  body.position.y = 0.03;
  const c = canvas(w * pixels, h * pixels), g = c.getContext("2d"), map = texture(c);
  g.fillStyle = "#0a0d0b";
  g.fillRect(0, 0, c.width, c.height);
  const flat = new THREE.ShapeGeometry(shape(w, h, round), 14).rotateX(-Math.PI / 2), at = flat.attributes.position, uv = flat.attributes.uv;
  for (let n = 0; n < at.count; n++) uv.setXY(n, at.getX(n) / w + 0.5, 0.5 - at.getZ(n) / h);
  const glass = new THREE.MeshBasicMaterial({ map, color: new THREE.Color(0.66, 0.66, 0.66) });
  const screen = new THREE.Mesh(flat, glass);
  screen.position.y = thick + 0.064;
  screen.receiveShadow = false;
  body.castShadow = body.receiveShadow = true;
  group.add(body, screen);
  let last;
  group.userData = {
    glass,
    /** `crop` is the part of the picture to show, in shares: x, y, width, height. */
    show(picture, crop = [0, 0, 1, 1], key = picture) {
      const now = `${key?.src ?? key}|${crop}`;
      if (!picture || now === last) return;
      last = now;
      const W = picture.naturalWidth ?? picture.width, H = picture.naturalHeight ?? picture.height;
      g.drawImage(picture, crop[0] * W, crop[1] * H, crop[2] * W, crop[3] * H, 0, 0, c.width, c.height);
      map.needsUpdate = true;
    },
    paint(draw, key) {
      if (key === last) return;
      last = key;
      g.save();
      g.scale(pixels / 100, pixels / 100);
      draw(g, w * 100, h * 100);
      g.restore();
      map.needsUpdate = true;
    },
  };
  return group;
}

/** A paper house front that stands on the table, with a door that opens. */
export function doorway() {
  const group = new THREE.Group(), w = 7.4, h = 4.9, dw = 1.9, dh = 3.3;
  const front = new THREE.Shape();
  front.moveTo(-w / 2, 0).lineTo(-dw / 2, 0).lineTo(-dw / 2, dh).lineTo(dw / 2, dh).lineTo(dw / 2, 0).lineTo(w / 2, 0).lineTo(w / 2, h).lineTo(-w / 2, h).lineTo(-w / 2, 0);
  const windows = [[-3.1, 1.75, 1.1, 1.35], [2, 1.75, 1.1, 1.35]];
  for (const [x, y, a, b] of windows) front.holes.push(new THREE.Path().moveTo(x, y).lineTo(x + a, y).lineTo(x + a, y + b).lineTo(x, y + b).lineTo(x, y));
  const stock = (color) => new THREE.MeshStandardMaterial({ color, roughness: 0.95, bumpMap: fibre, bumpScale: 0.7, side: THREE.DoubleSide });
  const wall = new THREE.Mesh(new THREE.ExtrudeGeometry(front, { depth: 0.09, bevelEnabled: false }), stock("#dccfae"));
  const add = (geometry, color, x, y, z, more = {}) => {
    const mesh = new THREE.Mesh(geometry, Object.assign(stock(color), more));
    mesh.position.set(x, y, z);
    group.add(mesh);
    return mesh;
  };
  group.add(wall);
  // The frame, a step, and a strip of tiles, each a piece of card.
  for (const x of [-1, 1]) add(new THREE.BoxGeometry(0.2, dh + 0.12, 0.2), "#0f4a33", x * (dw / 2 + 0.08), dh / 2 + 0.05, 0.12);
  add(new THREE.BoxGeometry(dw + 0.56, 0.22, 0.24), "#0f4a33", 0, dh + 0.12, 0.13);
  add(new THREE.BoxGeometry(dw + 1.1, 0.12, 0.8), "#b9ab8b", 0, 0.06, 0.46);
  add(new THREE.BoxGeometry(w, 0.34, 0.04), "#b5552c", 0, 0.17, 0.11).scale.set(1, 1, 1);
  const panes = [];
  for (const [x, y, a, b] of windows) {
    panes.push(add(new THREE.PlaneGeometry(a, b), "#10201a", x + a / 2, y + b / 2, 0.01, { emissive: new THREE.Color("#ffc878"), emissiveIntensity: 0 }));
    for (const k of [0.5]) add(new THREE.BoxGeometry(0.05, b, 0.05), "#0f4a33", x + a * k, y + b / 2, 0.08);
    add(new THREE.BoxGeometry(a, 0.05, 0.05), "#0f4a33", x + a / 2, y + b * 0.6, 0.08);
    add(new THREE.BoxGeometry(a + 0.24, 0.1, 0.24), "#0f4a33", x + a / 2, y - 0.05, 0.13);
  }
  const plate = paper(0.62, 0.36, (g, W, H) => {
    g.fillStyle = INK;
    g.fillRect(0, 0, W, H);
    text(g, "302", W / 2, 28, 28, { font: HEAD, weight: 400, color: "#ffcf6b", align: "center", spread: 2 });
  }, { curl: 0, sharp: 420 });
  plate.rotation.x = Math.PI / 2;
  plate.position.set(dw / 2 + 0.6, 2.62, 0.11);
  group.add(plate);
  const hinge = new THREE.Group();
  hinge.position.set(-dw / 2 + 0.02, 0.12, 0.05);
  const leaf = new THREE.Mesh(new THREE.BoxGeometry(dw - 0.05, dh - 0.14, 0.08), stock("#13694a"));
  leaf.position.set((dw - 0.05) / 2, (dh - 0.14) / 2, 0);
  hinge.add(leaf);
  for (const [y, tall] of [[0.42, 0.95], [1.75, 1.1]]) {
    const panel = new THREE.Mesh(new RoundedBoxGeometry(dw - 0.62, tall, 0.05, 2, 0.02), stock("#0d5539"));
    panel.position.set((dw - 0.05) / 2, y + tall / 2, 0.045);
    hinge.add(panel);
  }
  const knob = new THREE.Mesh(new THREE.SphereGeometry(0.1, 24, 18), new THREE.MeshStandardMaterial({ color: "#e8a925", roughness: 0.25, metalness: 0.7 }));
  knob.position.set(dw - 0.27, 1.55, 0.13);
  hinge.add(knob);
  group.add(hinge);
  const inside = new THREE.Mesh(new THREE.PlaneGeometry(dw, dh), new THREE.MeshBasicMaterial({ color: "#000000" }));
  inside.position.set(0, dh / 2, -0.35);
  const glow = new THREE.SpotLight("#ffc06a", 0, 0, 0.75, 0.6, 0);
  glow.position.set(0, 2.6, -4.2);
  glow.target.position.set(0, 0, 3.4);
  glow.castShadow = true;
  glow.shadow.mapSize.set(1024, 1024);
  glow.shadow.bias = -0.0006;
  // Somebody who is home: cut from dark paper, against the light.
  const c = canvas(520, 860), g = c.getContext("2d");
  g.fillStyle = "#0c2c1f";
  const shape = (...points) => {
    g.beginPath();
    g.moveTo(...points[0]);
    for (const p of points.slice(1)) g.bezierCurveTo(...p);
    g.fill();
  };
  g.beginPath();
  g.ellipse(262, 150, 58, 70, 0, 0, 7);
  g.ellipse(262, 70, 38, 34, 0, 0, 7);
  g.fill();
  g.fillRect(238, 200, 48, 60);
  shape([262, 236], [330, 240, 372, 262, 380, 330], [392, 450, 420, 700, 432, 860], [300, 860, 220, 860, 96, 860], [110, 700, 134, 450, 146, 330], [152, 262, 196, 240, 262, 236]);
  shape([366, 286], [420, 330, 442, 300, 452, 214], [456, 180, 470, 150, 484, 158], [500, 168, 492, 214, 488, 246], [476, 350, 440, 416, 372, 402], [360, 380, 356, 320, 366, 286]);
  const person = new THREE.Mesh(new THREE.PlaneGeometry(1.72, 2.85), new THREE.MeshBasicMaterial({ map: texture(c), transparent: true, alphaTest: 0.5 }));
  person.position.set(-0.2, 1.5, -0.3);
  group.add(inside, person, glow, glow.target);
  group.traverse((o) => o.isMesh && o !== inside && o !== person && (o.castShadow = o.receiveShadow = true));
  inside.castShadow = false;
  group.userData = { hinge, inside, person, glow, panes };
  return group;
}

/** The mark of the product, in relief. */
export const LOGO = "../frontend/public/favicon.svg";
