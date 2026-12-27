/*
 * What the film is built from: a camera with a lens, light with soft shadows, floors that reflect,
 * and things such as parcels, phones, doors and vans. No model and no photo is loaded. One unit is
 * one metre, or it feels like one.
 */
import * as THREE from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
import { TextGeometry } from "three/addons/geometries/TextGeometry.js";
import { FontLoader } from "three/addons/loaders/FontLoader.js";

export { RoundedBoxGeometry, THREE };
export const LIME = "#a6e02e", GOLD = "#ffb224", GREEN = "#00663f", RED = "#ff3b26", WHITE = "#f4f1e8", INK = "#06140d", KRAFT = "#b98753";
export const SANS = '"Hanken Grotesk","Noto Sans Devanagari","Kavivanar"', TYPE = '"IBM Plex Mono"';

// --- Small mathematics ---------------------------------------------------------------------

export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const mix = (a, b, p) => a + (b - a) * p;
export const part = (t, from, to) => clamp((t - from) / (to - from));
export const soft = (p) => p * p * (3 - 2 * p);
export const out = (p) => 1 - (1 - p) ** 3;
export const into = (p) => p ** 3;
export const both = (p) => (p < 0.5 ? 4 * p ** 3 : 1 - (-2 * p + 2) ** 3 / 2);
/** Goes a little too far and comes back. */
export const spring = (p) => (p <= 0 ? 0 : p >= 1 ? 1 : 1 - Math.exp(-6 * p) * Math.cos(9 * p));
export function chance(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// --- Pictures drawn by code ----------------------------------------------------------------

export function canvas(w, h) {
  const c = document.createElement("canvas");
  c.width = Math.round(w);
  c.height = Math.round(h);
  return c;
}
export function texture(c, color = true, repeat) {
  const t = new THREE.CanvasTexture(c);
  if (color) t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  if (repeat) ((t.wrapS = t.wrapT = THREE.RepeatWrapping), t.repeat.set(...repeat));
  return t;
}
export function text(g, words, x, y, size, { font = SANS, weight = 700, color = "#fff", align = "left", spread = 0, line = 1.16, alpha = 1 } = {}) {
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
/** Grey clouds of many sizes: the unevenness of plaster, concrete and polished stone. */
function clouds(size, seed, { low = 90, high = 165, fine = 14, spots = 260 } = {}) {
  const c = canvas(size, size), g = c.getContext("2d"), random = chance(seed), middle = (low + high) / 2;
  g.fillStyle = `rgb(${middle},${middle},${middle})`;
  g.fillRect(0, 0, size, size);
  for (let n = 0; n < spots; n++) {
    const x = random() * size, y = random() * size, r = size * (0.02 + random() ** 2 * 0.22), v = random() > 0.5 ? high : low;
    for (const dx of [-size, 0, size]) for (const dy of [-size, 0, size]) {
      if (x + dx + r < 0 || x + dx - r > size || y + dy + r < 0 || y + dy - r > size) continue;
      const glow = g.createRadialGradient(x + dx, y + dy, 0, x + dx, y + dy, r);
      glow.addColorStop(0, `rgba(${v},${v},${v},.16)`);
      glow.addColorStop(1, `rgba(${v},${v},${v},0)`);
      g.fillStyle = glow;
      g.fillRect(x + dx - r, y + dy - r, r * 2, r * 2);
    }
  }
  const data = g.getImageData(0, 0, size, size);
  for (let i = 0; i < data.data.length; i += 4) {
    const v = (random() - 0.5) * fine;
    for (let k = 0; k < 3; k++) data.data[i + k] += v;
  }
  g.putImageData(data, 0, 0);
  return c;
}
const PLASTER = clouds(512, 3), STONE = clouds(1024, 8, { low: 60, high: 190, fine: 8, spots: 420 });
const CARD = (() => {
  const c = clouds(512, 21, { low: 150, high: 215, fine: 22, spots: 120 }), g = c.getContext("2d"), random = chance(4);
  for (let n = 0; n < 512; n += 8) ((g.fillStyle = `rgba(0,0,0,${0.02 + random() * 0.05})`), g.fillRect(0, n, 512, 3));
  for (let n = 0; n < 700; n++) {
    g.fillStyle = `rgba(${random() > 0.6 ? "255,240,220" : "30,15,0"},${0.06 + random() * 0.16})`;
    g.fillRect(random() * 512, random() * 512, 2 + random() * 9, 1);
  }
  return c;
})();
const WOOD = (() => {
  const c = canvas(512, 1024), g = c.getContext("2d"), random = chance(31);
  g.fillStyle = "#9a9a9a";
  g.fillRect(0, 0, 512, 1024);
  for (let n = 0; n < 900; n++) {
    const x = random() * 512, bend = (random() - 0.5) * 22, y = random() * 900 - 200, l = 200 + random() * 900;
    g.strokeStyle = `rgba(${random() > 0.45 ? "20,20,20" : "240,240,240"},${0.04 + random() * 0.12})`;
    g.lineWidth = 0.5 + random() * 2.2;
    g.beginPath();
    g.moveTo(x, y);
    g.bezierCurveTo(x + bend, y + l * 0.3, x - bend, y + l * 0.6, x + bend * 0.4, y + l);
    g.stroke();
  }
  return c;
})();

/** A material. `skin` gives it the unevenness of a real surface. */
export function mat(color, { rough = 0.6, metal = 0, skin, repeat = [1, 1], bump = 1, glow, glowing = 1, ...more } = {}) {
  const m = new THREE.MeshStandardMaterial({ color, roughness: rough, metalness: metal, ...more });
  if (skin) {
    const map = texture(skin, true, repeat), other = texture(skin, false, repeat);
    Object.assign(m, { map, bumpMap: other, bumpScale: bump, roughnessMap: other });
    m.roughness = Math.min(1, rough * 1.7);
  }
  if (glow) ((m.emissive = new THREE.Color(glow)), (m.emissiveIntensity = glowing));
  return m;
}
export const SKIN = { plaster: PLASTER, stone: STONE, card: CARD, wood: WOOD };
/** Light itself: a colour that can be brighter than white. */
export const lit = (color, power = 1, more = {}) => {
  const m = new THREE.MeshBasicMaterial({ color, ...more });
  m.userData.color = m.color.clone();
  m.userData.power = (p) => m.color.copy(m.userData.color).multiplyScalar(p);
  m.userData.power(power);
  return m;
};
export function mesh(geometry, material, [x, y, z] = [0, 0, 0], shadow = true) {
  const m = new THREE.Mesh(geometry, material);
  m.position.set(x, y, z);
  m.castShadow = m.receiveShadow = shadow;
  return m;
}
export const box = (w, h, d, material, at, r = 0.02) => mesh(r ? new RoundedBoxGeometry(w, h, d, 3, Math.min(r, w / 2.01, h / 2.01, d / 2.01)) : new THREE.BoxGeometry(w, h, d), material, at);
export const tube = (points, radius, material, steps = 60) => mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(points.map((p) => new THREE.Vector3(...p))), steps, radius, 14), material);

// --- What shiny things see around them -------------------------------------------------------

const rooms = {
  studio: { wall: "#0a0f0d", panels: [["#ffffff", 9, [3, 4.5, 0], [4, 3]], ["#cfe6ff", 5, [-5, 2, 1], [1.2, 5]], ["#ffdfae", 6, [5, 1, -2], [0.9, 5]], ["#ffffff", 2, [0, 1.5, 5.8], [6, 1]]] },
  night: { wall: "#070b12", panels: [["#ffcf8a", 6, [0, 4.9, 0], [0.7, 8]], ["#7ea6ff", 3.5, [-5.6, 2, 0], [1.4, 4]], ["#ff9a4a", 2.4, [5.6, 1, -3], [0.8, 3]]] },
  morning: { wall: "#6e5a45", panels: [["#fff0cf", 9, [5.5, 3, 1], [5, 4]], ["#bcd8ff", 2.2, [0, 5, 0], [8, 8]], ["#ffd59a", 3, [-5.6, 1, 0], [4, 3]]] },
  steel: { wall: "#060908", panels: [["#dff6ff", 8, [0, 5, 0], [9, 0.8]], ["#dff6ff", 5, [0, 5, 3], [9, 0.4]], ["#a6ff6a", 2, [-5.7, 1.5, 0], [0.7, 6]], ["#ffb24a", 4, [5.7, 1.5, 1], [0.9, 5]]] },
};
const around = {};
function environment(renderer, name) {
  if (around[name]) return around[name];
  const { wall, panels } = rooms[name], room = new THREE.Scene();
  room.add(new THREE.Mesh(new THREE.BoxGeometry(12, 11, 12), new THREE.MeshBasicMaterial({ color: wall, side: THREE.BackSide })));
  for (const [color, power, at, [w, h]] of panels) {
    const panel = new THREE.Mesh(new THREE.PlaneGeometry(w, h), lit(color, power, { side: THREE.DoubleSide }));
    panel.position.set(...at);
    panel.lookAt(0, 0, 0);
    room.add(panel);
  }
  const maker = new THREE.PMREMGenerator(renderer);
  around[name] = maker.fromScene(room, 0.03).texture;
  return around[name];
}

// --- The camera and the picture --------------------------------------------------------------

const ABOVE = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0.02);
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
    this.camera = new THREE.PerspectiveCamera(38, width / height, 0.08, 900);
    this.below = this.camera.clone();
    const target = { type: THREE.HalfFloatType, format: THREE.RGBAFormat, colorSpace: THREE.LinearSRGBColorSpace };
    this.once = new THREE.WebGLRenderTarget(width, height, target);
    this.sum = new THREE.WebGLRenderTarget(width, height, { ...target, type: THREE.FloatType, depthBuffer: false });
    this.under = new THREE.WebGLRenderTarget(width >> 1, height >> 1, { ...target, samples: 4 });
    this.glow = [2, 2, 4, 4].map((n) => new THREE.WebGLRenderTarget(width >> n, height >> n, { ...target, depthBuffer: false }));
    this.flat = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    this.quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2));
    this.flatScene = new THREE.Scene().add(this.quad);
    const vertexShader = "varying vec2 at; void main() { at = uv; gl_Position = vec4(position.xy, 0., 1.); }", plain = { vertexShader, depthTest: false, depthWrite: false };
    this.addPass = new THREE.ShaderMaterial({
      ...plain, uniforms: { map: { value: null }, part: { value: 1 } }, transparent: true,
      blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendEquation: THREE.AddEquation,
      fragmentShader: "varying vec2 at; uniform sampler2D map; uniform float part; void main() { gl_FragColor = vec4(min(texture2D(map, at).rgb, vec3(14.)) * part, 1.); }",
    });
    this.blurPass = new THREE.ShaderMaterial({
      ...plain, uniforms: { map: { value: null }, step: { value: new THREE.Vector2() }, floor: { value: 0 } },
      fragmentShader: `varying vec2 at; uniform sampler2D map; uniform vec2 step; uniform float floor;
        void main() { vec3 c = vec3(0.); float all = 0.;
          for (int n = -10; n <= 10; n++) { float k = exp(-float(n * n) / 40.); vec3 s = texture2D(map, at + step * float(n)).rgb; c += max(s - floor, 0.) * k; all += k; }
          gl_FragColor = vec4(c / all, 1.); }`,
    });
    this.lastPass = new THREE.ShaderMaterial({
      ...plain,
      uniforms: Object.fromEntries(Object.entries({ map: null, near: null, far: null, seed: 0, fade: 1, expose: 1, bloom: 1, shade: new THREE.Color(), light: new THREE.Color(), rich: 1.08 }).map(([k, value]) => [k, { value }])),
      fragmentShader: `varying vec2 at; uniform sampler2D map, near, far; uniform float seed, fade, expose, bloom, rich; uniform vec3 shade, light;
        float dust(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233)) + seed) * 43758.5453); }
        vec3 film(vec3 x) { return clamp((x * (2.51 * x + .03)) / (x * (2.43 * x + .59) + .14), 0., 1.); }
        void main() {
          vec3 c = texture2D(map, at).rgb + (texture2D(near, at).rgb * .3 + texture2D(far, at).rgb * .34) * bloom;
          vec2 off = (at - .5) * vec2(1.08, .92);
          c *= mix(1., .42, smoothstep(.22, .8, length(off) * 1.12));
          c = film(c * expose * fade);
          float y = dot(c, vec3(.2126, .7152, .0722));
          c = mix(vec3(y), c, rich);
          // Cool in the dark, warm in the light: the colours of cinema.
          c = c * mix(vec3(1.), light, smoothstep(.2, .9, y)) + shade * (1. - smoothstep(0., .5, y)) * fade * .05;
          c = clamp(c, 0., 1.);
          c = mix(c * 12.92, 1.055 * pow(max(c, vec3(1e-5)), vec3(1. / 2.4)) - .055, step(.0031308, c));
          c += (dust(gl_FragCoord.xy) - .5) * .018;
          gl_FragColor = vec4(c, 1.);
        }`,
    });
  }

  flatRender(material, target) {
    this.quad.material = material;
    this.renderer.setRenderTarget(target);
    this.renderer.render(this.flatScene, this.flat);
  }

  /** The mean of several pictures: other moments of one shutter, other points of the lens and of the lamp. */
  picture(place, seek, time, passes, shutter) {
    const { renderer, camera } = this, { scene, look } = place, clear = scene.fog?.color ?? new THREE.Color(0);
    scene.environment ??= environment(renderer, place.room);
    scene.environmentIntensity = place.shine;
    const right = new THREE.Vector3(), up = new THREE.Vector3(), ahead = new THREE.Vector3();
    seek(time);
    camera.fov = look.wide;
    camera.near = place.near ?? 0.08;
    camera.updateProjectionMatrix();
    if (place.mirrors.length) {
      // The world as the floor sees it, once for each picture.
      this.below.copy(camera, false);
      this.below.clearViewOffset();
      this.below.position.set(look.from.x, -look.from.y, look.from.z);
      this.below.up.set(-Math.sin(look.roll), Math.cos(look.roll), 0);
      this.below.lookAt(look.to.x, -look.to.y, look.to.z);
      this.below.updateMatrixWorld();
      for (const m of place.mirrors) m.visible = false;
      for (const m of place.hidden) m.visible = false;
      renderer.setRenderTarget(this.under);
      renderer.setClearColor(clear, 1);
      renderer.clear();
      // What waits under the floor for its turn must not be seen in it.
      renderer.clippingPlanes = [ABOVE];
      renderer.render(scene, this.below);
      renderer.clippingPlanes = [];
      for (const m of place.mirrors) {
        m.visible = true;
        const u = m.material.userData.mirror;
        u.under.value = this.under.texture;
        u.fromWorld.value.set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1).multiply(this.below.projectionMatrix).multiply(this.below.matrixWorldInverse);
      }
      for (const m of place.hidden) m.visible = true;
    }
    renderer.setRenderTarget(this.sum);
    renderer.setClearColor(0x000000, 0);
    renderer.clear();
    for (let n = 0; n < passes; n++) {
      seek(time + ((n + 0.5) / passes - 0.5) * shutter);
      const turn = n * 2.399963, far = Math.sqrt((n + 0.5) / passes);
      camera.up.set(Math.sin(look.roll), Math.cos(look.roll), 0);
      camera.position.copy(look.from);
      camera.lookAt(look.to);
      camera.updateMatrixWorld();
      camera.matrixWorld.extractBasis(right, up, ahead);
      // The lens moves around the point that is sharp.
      const sharp = look.sharp ?? look.to;
      const dx = Math.cos(turn) * far * look.lens, dy = Math.sin(turn) * far * look.lens, deep = Math.max(0.1, -ahead.dot(new THREE.Vector3().subVectors(sharp, look.from)));
      camera.position.addScaledVector(right, dx).addScaledVector(up, dy);
      const high = 2 * deep * Math.tan((camera.fov * Math.PI) / 360), px = this.height / high;
      camera.setViewOffset(this.width, this.height, ((n * 0.7548777) % 1) - 0.5 - dx * px, ((n * 0.5698403) % 1) - 0.5 + dy * px, this.width, this.height);
      const other = turn * 1.7 + 0.6;
      for (const lamp of place.lamps) {
        const { from, to, size } = lamp.userData;
        lamp.position.set(from.x + Math.cos(other) * far * size, from.y + Math.sin(other * 1.3) * far * size * 0.5, from.z + Math.sin(other) * far * size);
        lamp.target.position.copy(to);
        lamp.target.updateMatrixWorld();
      }
      for (const m of place.mirrors) m.material.userData.mirror.turn.value = n * 1.618;
      renderer.setRenderTarget(this.once);
      renderer.setClearColor(clear, 1);
      renderer.clear();
      renderer.render(scene, camera);
      this.addPass.uniforms.map.value = this.once.texture;
      this.addPass.uniforms.part.value = 1 / passes;
      renderer.autoClear = false;
      this.flatRender(this.addPass, this.sum);
      renderer.autoClear = true;
    }
    camera.clearViewOffset();
    const blur = (map, target, x, y, floor) => {
      this.blurPass.uniforms.map.value = map;
      this.blurPass.uniforms.step.value.set(x / this.width, y / this.height);
      this.blurPass.uniforms.floor.value = floor;
      this.flatRender(this.blurPass, target);
    };
    blur(this.sum.texture, this.glow[0], 3, 0, 0.9);
    blur(this.glow[0].texture, this.glow[1], 0, 3, 0);
    blur(this.glow[1].texture, this.glow[2], 26, 0, 0);
    blur(this.glow[2].texture, this.glow[3], 0, 15, 0);
    const u = this.lastPass.uniforms;
    u.map.value = this.sum.texture;
    u.near.value = this.glow[1].texture;
    u.far.value = this.glow[3].texture;
    u.seed.value = (time * 24) % 97;
    u.expose.value = place.expose;
    u.bloom.value = place.bloom;
    u.shade.value.set(place.shade);
    u.light.value.set(place.light);
    this.flatRender(this.lastPass, null);
  }
}

/** One place of the film, with its own air and light. */
export class Place {
  constructor({ room = "studio", shine = 0.6, fog = "#050807", thick = 0.02, expose = 1.1, bloom = 1, shade = "#0a3a4a", light = "#fff4e2", wide = 38, near } = {}) {
    this.scene = new THREE.Scene();
    this.scene.fog = new THREE.FogExp2(fog, thick);
    Object.assign(this, { room, shine, expose, bloom, shade, light, near, mirrors: [], hidden: [], lamps: [] });
    this.look = { from: new THREE.Vector3(0, 1.5, 6), to: new THREE.Vector3(), lens: 0.02, roll: 0, wide, sharp: null };
  }
  add(...things) {
    this.scene.add(...things);
    return things[0];
  }
  /** A lamp with shadows. `size` makes them soft. */
  lamp(from, to, { power = 40, color = "#fff", wide = 0.6, size = 0.3, edge = 0.7, fade = 2, map = 2048, far = 60, near = 0.5 } = {}) {
    const lamp = new THREE.SpotLight(color, power, 0, wide, edge, fade);
    lamp.castShadow = true;
    lamp.shadow.mapSize.set(map, map);
    lamp.shadow.camera.near = near;
    lamp.shadow.camera.far = far;
    lamp.shadow.bias = -0.0005;
    lamp.shadow.normalBias = 0.02;
    lamp.userData = { from: new THREE.Vector3(...from), to: new THREE.Vector3(...to), size };
    this.lamps.push(lamp);
    this.scene.add(lamp, lamp.target);
    return lamp;
  }
  /** Light without a shadow. */
  glow(at, color, power, fade = 2) {
    const lamp = new THREE.PointLight(color, power, 0, fade);
    lamp.position.set(...at);
    return this.add(lamp);
  }
  sky(above, below, power) {
    return this.add(new THREE.HemisphereLight(above, below, power));
  }
  /** A floor that shows what stands on it, a little blurred, more at a flat angle. */
  floor(w, d, material, { strong = 0.6, blur = 0.012, least = 0.18, top = 40, at = [0, 0, 0] } = {}) {
    const mirror = (material.userData.mirror = { under: { value: null }, fromWorld: { value: new THREE.Matrix4() }, turn: { value: 0 }, strong: { value: strong }, spread: { value: blur }, least: { value: least }, top: { value: top } });
    material.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, mirror);
      shader.vertexShader = shader.vertexShader.replace("#include <common>", "#include <common>\nvarying vec4 vUnder; uniform mat4 fromWorld;").replace("#include <project_vertex>", "#include <project_vertex>\nvUnder = fromWorld * modelMatrix * vec4(transformed, 1.);");
      shader.fragmentShader = shader.fragmentShader.replace("#include <common>", "#include <common>\nvarying vec4 vUnder; uniform sampler2D under; uniform float turn, strong, spread, least, top;")
        .replace("#include <opaque_fragment>", `
          vec2 seen = vUnder.xy / vUnder.w; vec3 back = vec3(0.);
          float grain = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233)) + turn) * 43758.5453) * 6.2832, flatness = 1. - clamp(dot(normalize(vViewPosition), normal), 0., 1.);
          for (int n = 0; n < 5; n++) { float a = grain + float(n) * 2.4, r = sqrt((float(n) + .5) / 5.) * spread * (.35 + roughnessFactor); back += min(texture2D(under, seen + vec2(cos(a) * .6, sin(a) * 1.9) * r).rgb, vec3(6.)); }
          outgoingLight = min(outgoingLight, vec3(top)) + back / 5. * strong * mix(least, 1., pow(flatness, 3.)) * (1.25 - .6 * roughnessFactor);
          #include <opaque_fragment>`);
    };
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(w, d).rotateX(-Math.PI / 2), material);
    floor.position.set(...at);
    floor.receiveShadow = true;
    this.mirrors.push(floor);
    return this.add(floor);
  }
  /** Where the camera is: keys of [time, to, from, lens, wide]. */
  shot(t, keys, { ease = both, hand = 1 } = {}) {
    let n = 0;
    while (n + 2 < keys.length && t >= keys[n + 1][0]) n++;
    const [a, b] = [keys[n], keys[n + 1] ?? keys[n]], p = ease(part(t, a[0], b[0])), { look } = this;
    for (const [k, name] of [[1, "to"], [2, "from"]]) look[name].set(...[0, 1, 2].map((i) => mix(a[k][i], b[k][i], p)));
    look.lens = mix(a[3] ?? 0.02, b[3] ?? 0.02, p);
    look.wide = mix(a[4] ?? 38, b[4] ?? 38, p);
    look.roll = 0;
    // Nobody holds a camera quite still.
    const far = look.from.distanceTo(look.to) * 0.0035 * hand;
    look.from.x += Math.sin(t * 0.9) * far;
    look.from.y += Math.sin(t * 0.67 + 1) * far * 0.8;
    look.to.x += Math.sin(t * 0.53 + 2) * far * 0.6;
  }
  /** A hit shakes the camera. */
  shake(t, at, strong) {
    if (t < at || t > at + 0.8) return;
    const k = Math.exp(-(t - at) * 9) * strong;
    this.look.from.y += k * Math.sin((t - at) * 70);
    this.look.from.x += k * 0.6 * Math.sin((t - at) * 57 + 1);
  }
  /** Dust in the light. */
  dust(count, [w, h, d], [x, y, z], { color = "#ffe9c4", size = 0.03, power = 0.5, drift = 0.06, seed = 5 } = {}) {
    const random = chance(seed), at = new Float32Array(count * 3), first = new Float32Array(count * 3);
    for (let n = 0; n < count; n++) first.set([x + (random() - 0.5) * w, y + random() * h, z + (random() - 0.5) * d], n * 3);
    const geometry = new THREE.BufferGeometry().setAttribute("position", new THREE.BufferAttribute(at, 3));
    const points = new THREE.Points(geometry, new THREE.PointsMaterial({ map: SPOT, color: new THREE.Color(color).multiplyScalar(power * 2), size: size * 1.6, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
    points.frustumCulled = false;
    // A grain right in front of the lens would draw the way of the lens.
    points.material.onBeforeCompile = (shader) => (shader.vertexShader = shader.vertexShader.replace("#include <fog_vertex>", "#include <fog_vertex>\ngl_PointSize *= smoothstep(1.6, 3.6, -mvPosition.z);"));
    this.hidden.push(points);
    points.userData.move = (t) => {
      for (let n = 0; n < count; n++) {
        at[n * 3] = first[n * 3] + Math.sin(t * 0.3 + n) * drift * 4;
        at[n * 3 + 1] = first[n * 3 + 1] + Math.sin(t * 0.23 + n * 1.7) * drift * 3;
        at[n * 3 + 2] = first[n * 3 + 2] + Math.cos(t * 0.27 + n * 0.6) * drift * 4;
      }
      geometry.attributes.position.needsUpdate = true;
    };
    points.userData.move(0);
    return this.add(points);
  }
}
const SPOT = (() => {
  const c = canvas(64, 64), g = c.getContext("2d"), glow = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  for (let n = 0; n <= 16; n++) glow.addColorStop(n / 16, `rgba(255,255,255,${((1 - n / 16) ** 3.2).toFixed(4)})`);
  g.fillStyle = glow;
  g.fillRect(0, 0, 64, 64);
  return texture(c);
})();
/** A soft ball of light that always looks at the camera. */
export function flare(color, size, power = 1) {
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: SPOT, color, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, fog: false }));
  s.scale.setScalar(size);
  s.material.userData.color = s.material.color.clone();
  s.userData.power = (p) => ((s.material.color.copy(s.material.userData.color).multiplyScalar(p)), (s.visible = p > 0.001));
  s.userData.power(power);
  return s;
}
/** Light that can be seen in the air: from a point, down or to a side. */
export function beam(from, to, wide, color, power = 0.35, start = 0.08) {
  const a = new THREE.Vector3(...from), b = new THREE.Vector3(...to), long = a.distanceTo(b);
  const geometry = new THREE.CylinderGeometry(start, wide, long, 48, 1, true).translate(0, -long / 2, 0);
  const material = new THREE.ShaderMaterial({
    uniforms: { color: { value: new THREE.Color(color) }, power: { value: power } }, transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
    vertexShader: "varying vec3 n, v; varying float down; void main() { down = 1. - uv.y; n = normalMatrix * normal; vec4 p = modelViewMatrix * vec4(position, 1.); v = -p.xyz; gl_Position = projectionMatrix * p; }",
    fragmentShader: "uniform vec3 color; uniform float power; varying vec3 n, v; varying float down; void main() { float edge = pow(abs(dot(normalize(n), normalize(v))), 2.2); gl_FragColor = vec4(color * power * edge * pow(1. - down, 1.6) * smoothstep(0., .04, down), 1.); }",
  });
  const cone = new THREE.Mesh(geometry, material);
  cone.position.copy(a);
  cone.quaternion.setFromUnitVectors(new THREE.Vector3(0, -1, 0), b.clone().sub(a).normalize());
  cone.userData.power = (p) => ((material.uniforms.power.value = p), (cone.visible = p > 0.001));
  return cone;
}

// --- Letters -------------------------------------------------------------------------------

let font;
export const loadFont = async () => (font = new FontLoader().parse(await (await fetch("fonts/hanken-grotesk-800.json")).json()));
/** Words as solid things. They stand on y = 0 with their middle at x = 0. */
export function letters(words, size, material, { depth = 0.22, bevel = 0.018, align = "center" } = {}) {
  const geometry = new TextGeometry(words, { font, size, depth: size * depth, curveSegments: 7, bevelEnabled: true, bevelThickness: size * bevel, bevelSize: size * bevel * 0.7, bevelSegments: 3 });
  geometry.computeBoundingBox();
  const { min, max } = geometry.boundingBox;
  geometry.translate(align === "center" ? -(min.x + max.x) / 2 : -min.x, 0, (-size * depth) / 2);
  const m = mesh(geometry, material);
  m.userData = { wide: max.x - min.x, high: max.y - min.y };
  return m;
}
/** Words as light: a bright front and dark sides, like the sign of a shop. */
export function sign(words, size, color, { depth = 0.18, power = 2.2, side = "#15201b", align } = {}) {
  const front = lit(color, power), m = letters(words, size, [front, mat(side, { rough: 0.35, metal: 0.6 })], { depth, align });
  m.userData.power = front.userData.power;
  return m;
}

// --- Things --------------------------------------------------------------------------------

/** A flat picture in the world. `paint(key, draw)` draws it again when the key is new. */
export function panel(w, h, draw, { sharp = 260, light = 1, clear = false, ...more } = {}) {
  const c = canvas(w * sharp, h * sharp), g = c.getContext("2d"), map = texture(c);
  let last;
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), lit("#fff", light, { map, transparent: clear, depthWrite: !clear, ...more }));
  m.userData.paint = (key, how = draw) => {
    if (key === last) return;
    last = key;
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.clearRect(0, 0, c.width, c.height);
    g.setTransform(sharp / 100, 0, 0, sharp / 100, 0, 0);
    how(g, w * 100, h * 100, key);
    map.needsUpdate = true;
  };
  m.userData.power = m.material.userData.power;
  m.userData.paint("first");
  return m;
}
/** A slab of dark glass with a lit picture on its front. */
export function slab(w, h, draw, { depth = 0.08, edge = LIME, body = "#0b1512", light = 1.1, sharp = 260, rim = 1.6 } = {}) {
  const group = new THREE.Group(), front = panel(w, h, draw, { light, clear: true, sharp });
  front.position.z = depth / 2 + 0.004;
  const line = box(w + 0.035, h + 0.035, depth * 0.35, lit(edge, rim), [0, 0, -depth * 0.12], 0.03);
  line.castShadow = false;
  group.add(box(w, h, depth, mat(body, { rough: 0.14, metal: 0.3 }), [0, 0, 0], 0.04), line, front);
  group.userData = { ...front.userData, rim: line.material.userData.power, edge: (color, p = rim) => (line.material.userData.color.set(color), line.material.userData.power(p)) };
  return group;
}

/** The hero: a parcel with a marigold ribbon, so that everybody knows it again. */
export function gift(size = 1) {
  const group = new THREE.Group(), w = 0.66, h = 0.44, d = 0.52, card = mat(KRAFT, { rough: 0.62, skin: CARD, bump: 1.6 });
  const silk = new THREE.MeshPhysicalMaterial({ color: "#ff9d0a", roughness: 0.32, sheen: 1, sheenColor: new THREE.Color("#ffd98a"), sheenRoughness: 0.3, side: THREE.DoubleSide });
  group.add(box(w, h, d, card, [0, h / 2, 0], 0.018));
  group.add(box(0.085, h + 0.008, d + 0.008, silk, [-0.06, h / 2, 0], 0.012), box(w + 0.008, h + 0.008, 0.085, silk, [0, h / 2, 0], 0.012));
  // The bow: four loops, two tails and a knot.
  for (const [turn, wide, lean] of [[0.35, 0.15, 0.55], [Math.PI - 0.35, 0.15, 0.55], [1.25, 0.11, 0.9], [Math.PI + 1.25, 0.11, 0.9]]) {
    const loop = new THREE.Shape().moveTo(0, 0).bezierCurveTo(wide * 0.7, wide * 1.25, wide * 1.9, wide * 0.9, wide * 1.55, wide * 0.12).bezierCurveTo(wide * 1.2, -wide * 0.3, wide * 0.4, -0.01, 0, 0);
    const points = loop.getPoints(26), geometry = new THREE.BufferGeometry(), at = [], index = [];
    points.forEach((p, n) => at.push(p.x, p.y, -0.042, p.x, p.y, 0.042) && n && index.push(2 * n - 2, 2 * n - 1, 2 * n, 2 * n - 1, 2 * n + 1, 2 * n));
    geometry.setAttribute("position", new THREE.Float32BufferAttribute(at, 3));
    geometry.setIndex(index);
    geometry.computeVertexNormals();
    const m = mesh(geometry, silk, [-0.06, h + 0.006, 0]);
    m.rotation.set(0, turn, lean * 0.3);
    group.add(m);
  }
  for (const [a, l] of [[2.3, 0.3], [-0.5, 0.27]]) {
    const tail = mesh(new THREE.PlaneGeometry(l, 0.07, 14, 1), silk, [0, 0, 0]), at = tail.geometry.attributes.position;
    for (let n = 0; n < at.count; n++) at.setXYZ(n, at.getX(n) + l / 2, 0.012 + Math.sin((at.getX(n) / l + 0.5) * 7) * 0.012, at.getY(n));
    tail.geometry.computeVertexNormals();
    tail.position.set(-0.06, h + 0.008, 0);
    tail.rotation.y = a;
    group.add(tail);
  }
  group.add(box(0.075, 0.055, 0.085, silk, [-0.06, h + 0.03, 0], 0.025));
  const slip = panel(0.25, 0.19, (g, W, H) => {
    g.fillStyle = "#efece2";
    g.fillRect(0, 0, W, H);
    text(g, "CASH ON DELIVERY", 1.5, 3.6, 2.35, { color: "#111", weight: 800 });
    const random = chance(6);
    g.fillStyle = "#111";
    for (let x = 1.5; x < W - 2; ) {
      const wide = 0.15 + random() * 0.45;
      g.fillRect(x, H - 6.4, wide, 5);
      x += wide + 0.15 + random() * 0.4;
    }
    for (let n = 0; n < 4; n++) g.fillRect(1.5, 5.6 + n * 1.6, (W - 4) * (0.5 + random() * 0.4), 0.6);
  }, { sharp: 2200 });
  slip.material = new THREE.MeshStandardMaterial({ map: slip.material.map, roughness: 0.7 });
  slip.position.set(0.165, h * 0.5 + 0.105, d / 2 + 0.0035);
  slip.receiveShadow = true;
  group.add(slip);
  group.scale.setScalar(size);
  return group;
}
/** A low trolley. `wheels` turn. */
export function trolley() {
  const group = new THREE.Group(), steel = mat("#c8d0cf", { rough: 0.25, metal: 0.9 }), rubber = mat("#0d0f0e", { rough: 0.75 }), wheels = [];
  group.add(box(0.98, 0.045, 0.78, mat("#0f4f38", { rough: 0.42, metal: 0.15 }), [0, 0.17, 0], 0.02), box(1.02, 0.03, 0.82, steel, [0, 0.145, 0], 0.012));
  for (const x of [-0.38, 0.38]) for (const z of [-0.29, 0.29]) {
    const wheel = mesh(new THREE.CylinderGeometry(0.062, 0.062, 0.04, 24).rotateZ(Math.PI / 2), rubber, [x, 0.062, z]);
    group.add(wheel, mesh(new THREE.CylinderGeometry(0.026, 0.026, 0.05, 16).rotateZ(Math.PI / 2), steel, [x, 0.062, z]), box(0.07, 0.05, 0.05, steel, [x, 0.115, z], 0.01));
    wheels.push(wheel);
  }
  return group;
}

const shape = (w, h, r) => {
  const s = new THREE.Shape(), x = w / 2, y = h / 2;
  return s.moveTo(-x + r, -y).lineTo(x - r, -y).quadraticCurveTo(x, -y, x, -y + r).lineTo(x, y - r).quadraticCurveTo(x, y, x - r, y).lineTo(-x + r, y).quadraticCurveTo(-x, y, -x, y - r).lineTo(-x, -y + r).quadraticCurveTo(-x, -y, -x + r, -y);
};
/** A phone that stands on y = 0 and looks to +z. `show(picture)` puts something on its screen. */
export function phone(h = 2, { light = 0.92 } = {}) {
  const group = new THREE.Group(), w = h * 0.4875, round = h * 0.055, edge = h * 0.014, thick = h * 0.038, k = 420 * (2 / h);
  const metal = mat("#a9b2ae", { rough: 0.2, metal: 1 }), black = new THREE.MeshPhysicalMaterial({ color: "#050706", roughness: 0.12, metalness: 0.2, clearcoat: 1, clearcoatRoughness: 0.05 });
  const plate = (extra, deep, z, material, bevel) => {
    const g = new THREE.ExtrudeGeometry(shape(w + extra * 2, h + extra * 2, round + extra), { depth: deep, bevelEnabled: true, bevelSize: bevel, bevelThickness: bevel, bevelSegments: 5, curveSegments: 18 });
    return mesh(g, material, [0, h / 2 + edge * 2, z]);
  };
  group.add(plate(edge, thick, -thick / 2, metal, edge * 0.7), plate(edge * 0.55, thick, -thick / 2 + edge * 0.75, black, edge * 0.3));
  const c = canvas(w * k, h * k), g = c.getContext("2d"), map = texture(c), flat = new THREE.ShapeGeometry(shape(w, h, round), 18), at = flat.attributes.position, uv = flat.attributes.uv;
  g.fillStyle = "#050806";
  g.fillRect(0, 0, c.width, c.height);
  for (let n = 0; n < at.count; n++) uv.setXY(n, at.getX(n) / w + 0.5, at.getY(n) / h + 0.5);
  const glass = lit("#fff", light, { map }), screen = new THREE.Mesh(flat, glass);
  screen.position.set(0, h / 2 + edge * 2, thick / 2 + edge * 1.1 + 0.002);
  group.add(screen);
  // The glass over the screen: only what it reflects.
  const shine = new THREE.Mesh(flat, new THREE.MeshPhysicalMaterial({ color: "#000", roughness: 0.06, transparent: true, opacity: 0.5, blending: THREE.AdditiveBlending, depthWrite: false }));
  shine.position.copy(screen.position).z += 0.003;
  group.add(shine);
  for (const [y, l] of [[0.72, 0.11], [0.6, 0.06]]) group.add(box(edge * 1.2, h * l, thick * 0.4, metal, [w / 2 + edge * 1.9, h * y, 0], edge * 0.4));
  let last;
  group.userData = {
    w, h, power: glass.userData.power,
    show(picture, key = picture) {
      if (!picture || (key?.src ?? key) === last) return;
      last = key?.src ?? key;
      g.drawImage(picture, 0, 0, c.width, c.height);
      map.needsUpdate = true;
    },
    paint(key, draw) {
      if (key === last) return;
      last = key;
      g.save();
      g.scale(c.width / 390, c.height / 800);
      draw(g, 390, 800, key);
      g.restore();
      map.needsUpdate = true;
    },
  };
  return group;
}

/** A delivery van. It looks to +x and stands on y = 0. */
export function van(color = "#e9e6dc", stripe = GREEN) {
  const group = new THREE.Group(), paint = new THREE.MeshPhysicalMaterial({ color, roughness: 0.34, metalness: 0.1, clearcoat: 1, clearcoatRoughness: 0.12 }), dark = mat("#07090a", { rough: 0.08, metal: 0.6 }), rubber = mat("#0b0c0c", { rough: 0.8 }), steel = mat("#aeb6b5", { rough: 0.25, metal: 1 });
  const side = (points) => points.slice(1).reduce((s, p) => (p.length === 2 ? s.lineTo(...p) : s.quadraticCurveTo(...p)), new THREE.Shape().moveTo(...points[0]));
  const solid = (points, deep, material, bevel = 0.05) => mesh(new THREE.ExtrudeGeometry(side(points), { depth: deep, bevelEnabled: true, bevelSize: bevel, bevelThickness: bevel, bevelSegments: 4, curveSegments: 16 }).translate(0, 0, -deep / 2), material);
  group.add(solid([[-2.3, 0.42], [-2.36, 1.9], [-2.36, 2.2, -2.06, 2.2], [0.78, 2.2], [1.1, 2.18, 1.3, 1.9], [1.82, 1.22], [2.3, 1.08], [2.52, 1, 2.52, 0.74], [2.52, 0.42], [-2.3, 0.42]], 1.72, paint));
  // Windows: slightly outside the body, so that they shine on their own.
  group.add(solid([[0.5, 1.24], [0.5, 1.94], [0.84, 1.94], [1.02, 1.9, 1.14, 1.76], [1.52, 1.24], [0.5, 1.24]], 1.82, dark, 0.012));
  const front = box(0.03, 0.86, 1.56, dark, [1.6, 1.6, 0], 0.01);
  front.rotation.z = 0.68;
  group.add(front, box(4.4, 0.16, 1.86, mat(stripe, { rough: 0.4 }), [-0.1, 0.94, 0], 0.02), box(4.86, 0.2, 1.84, mat("#141817", { rough: 0.7 }), [0.08, 0.38, 0], 0.05));
  // Seams of the doors, handles, arches, mirrors, a grille and rails on the roof.
  const seam = mat("#5d615d", { rough: 0.6 }), black = mat("#101312", { rough: 0.55 });
  for (const z of [-0.915, 0.915]) {
    for (const [x, h] of [[0.42, 1.5], [-0.75, 1.5], [1.42, 0.62]]) group.add(box(0.014, h, 0.012, seam, [x, 0.5 + h / 2, z], 0));
    group.add(box(1.17, 0.014, 0.012, seam, [-0.165, 2.0, z], 0), box(1.5, 0.014, 0.012, seam, [-1.55, 1.62, z], 0));
    for (const x of [-0.6, 0.58]) group.add(box(0.17, 0.04, 0.035, black, [x, 1.16, z * 1.005], 0.012));
    for (const x of [-1.5, 1.58]) group.add(mesh(new THREE.TorusGeometry(0.47, 0.05, 12, 40, Math.PI), black, [x, 0.4, z * 0.995]));
    group.add(box(0.1, 0.24, 0.16, black, [1.46, 1.36, z * 1.13], 0.04), box(3, 0.035, 0.035, steel, [-0.85, 2.31, z * 0.8], 0.012));
    for (const x of [-2.1, -0.85, 0.4]) group.add(box(0.05, 0.1, 0.05, steel, [x, 2.26, z * 0.8], 0.01));
  }
  for (const [y, h] of [[0.86, 0.05], [0.77, 0.03], [0.7, 0.03]]) group.add(box(0.03, h, 0.86, black, [2.555, y, 0], 0.008));
  group.add(box(0.16, 0.22, 1.9, black, [2.5, 0.46, 0], 0.06), box(0.02, 0.13, 0.5, mat("#f4f1e8", { rough: 0.5 }), [2.59, 0.47, 0], 0.005), box(0.1, 0.18, 1.88, black, [-2.4, 0.46, 0], 0.05));
  const wheels = [];
  for (const x of [-1.5, 1.58]) for (const z of [-0.88, 0.88]) {
    const wheel = new THREE.Group();
    wheel.add(mesh(new THREE.TorusGeometry(0.29, 0.115, 16, 36), rubber), mesh(new THREE.CylinderGeometry(0.21, 0.21, 0.13, 28).rotateX(Math.PI / 2), steel));
    for (let n = 0; n < 5; n++) {
      const spoke = box(0.05, 0.34, 0.15, dark, [0, 0, 0], 0.01);
      spoke.rotation.z = (n * Math.PI) / 5;
      wheel.add(spoke);
    }
    wheel.position.set(x, 0.4, z);
    group.add(wheel);
    wheels.push(wheel);
  }
  const lights = [];
  for (const z of [-0.7, 0.7]) {
    const head = box(0.06, 0.15, 0.32, lit("#fff3d6", 4), [2.55, 0.86, z], 0.03), back = box(0.05, 0.34, 0.12, lit("#ff2a18", 2.4), [-2.4, 1.1, z * 1.12], 0.02), halo = flare("#ffeec8", 1.9, 0.9), cone = beam([2.6, 0.86, z], [8.6, 0.12, z * 1.3], 1.25, "#fff0cc", 0.13, 0.09);
    halo.position.set(2.7, 0.86, z);
    group.add(head, back, halo, cone);
    lights.push(halo, cone);
  }
  group.userData = { light: lights, roll: (x) => wheels.forEach((w) => (w.rotation.z = -x / 0.4)) };
  return group;
}

/** The mark of the product as a solid thing: two visits, the same frame turned around, and the parcel between them. */
export const MARK = { first: [[22, 4], [56, 4], [56, 16], [27, 16], [20, 23], [20, 40], [8, 40], [8, 18]], second: [[42, 60], [8, 60], [8, 48], [37, 48], [44, 41], [44, 24], [56, 24], [56, 46]], parcel: [[24, 24], [40, 24], [40, 40], [24, 40]] };
export function mark(size = 1, { frames = "#f2f8f4", power = 0 } = {}) {
  const group = new THREE.Group(), inner = new THREE.Group(), k = size / 56;
  const satin = new THREE.MeshPhysicalMaterial({ color: frames, roughness: 0.28, clearcoat: 1, clearcoatRoughness: 0.1, emissive: frames, emissiveIntensity: power }), gold = new THREE.MeshPhysicalMaterial({ color: "#ffb224", roughness: 0.2, clearcoat: 1, clearcoatRoughness: 0.05, emissive: "#ff9a00", emissiveIntensity: 0.3 + power });
  const solid = (points, deep, material) => {
    const shape = new THREE.Shape(points.map(([x, y]) => new THREE.Vector2((x - 32) * k, (32 - y) * k)));
    return mesh(new THREE.ExtrudeGeometry(shape, { depth: (deep - 1.2) * k, bevelEnabled: true, bevelSize: 0.6 * k, bevelOffset: -0.6 * k, bevelThickness: 0.6 * k, bevelSegments: 3 }).translate(0, 0, -4.4 * k), material);
  };
  const first = solid(MARK.first, 10, satin), second = solid(MARK.second, 10, satin), parcel = solid(MARK.parcel, 16, gold);
  inner.add(first, second, parcel);
  inner.position.y = size / 2;
  group.add(inner);
  // Each part comes from its own side: 0 is away, 1 is in its place.
  const come = (n1, n2, n3) => {
    first.position.set(-size * 0.7 * (1 - n1), size * 0.35 * (1 - n1), 0);
    second.position.set(size * 0.7 * (1 - n2), -size * 0.35 * (1 - n2), 0);
    parcel.position.set(0, 0, size * 1.6 * (1 - n3));
    first.visible = n1 > 0;
    second.visible = n2 > 0;
    parcel.visible = n3 > 0;
    parcel.rotation.set((1 - n3) * 1.4, (1 - n3) * 1.9, 0);
  };
  group.userData = { first, second, parcel, satin, gold, come };
  return group;
}

/** Many equal things at once. `set(n, x, y, z, w, h, d, turn, color)`, then `done()`. */
export function many(geometry, material, count, shadow = true) {
  const m = new THREE.InstancedMesh(geometry, material, count), dummy = new THREE.Object3D(), color = new THREE.Color();
  m.castShadow = m.receiveShadow = shadow;
  m.frustumCulled = false;
  m.userData = {
    set(n, x, y, z, w = 1, h = w, d = w, turn = 0, tone) {
      dummy.position.set(x, y, z);
      dummy.scale.set(w, h, d);
      dummy.rotation.set(0, turn, 0);
      dummy.updateMatrix();
      m.setMatrixAt(n, dummy.matrix);
      if (tone !== undefined) m.setColorAt(n, tone.isColor ? tone : color.set(tone));
    },
    done() {
      m.instanceMatrix.needsUpdate = true;
      if (m.instanceColor) m.instanceColor.needsUpdate = true;
    },
  };
  return m;
}
