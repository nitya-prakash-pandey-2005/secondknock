import {
  BoxGeometry,
  type BufferGeometry,
  CatmullRomCurve3,
  Color,
  CylinderGeometry,
  DirectionalLight,
  ExtrudeGeometry,
  Group,
  HemisphereLight,
  Mesh,
  MeshBasicMaterial,
  MeshStandardMaterial,
  type Object3D,
  PCFShadowMap,
  PerspectiveCamera,
  PointLight,
  RingGeometry,
  Scene,
  Shape,
  SphereGeometry,
  SRGBColorSpace,
  Vector3,
  WebGLRenderer,
} from "three";
import { isTooSlow } from "./chooseView";
import { LOOP_SECONDS, stageAt } from "./stages";

export interface JourneyScene {
  play: () => void;
  pause: () => void;
  dispose: () => void;
  /** Draws one moment. Used to make the still picture. */
  drawAt: (seconds: number) => void;
}

interface Callbacks {
  onStage: (stage: number) => void;
  onTooSlow?: () => void;
}

/* ---------- small helpers ---------- */

/** 0 before `from`, 1 after `to`, and a soft curve in between. */
function ease(t: number, from: number, to: number): number {
  const x = Math.min(1, Math.max(0, (t - from) / (to - from)));
  return x * x * (3 - 2 * x);
}

/** Up between `from` and `to`, back down between `until` and `gone`. */
const during = (t: number, from: number, to: number, until: number, gone: number) =>
  ease(t, from, to) * (1 - ease(t, until, gone));

/** Two short knocks starting at `from`. */
function knock(t: number, from: number): number {
  const x = (t - from) / 0.8;
  return x > 0 && x < 1 ? Math.abs(Math.sin(x * Math.PI * 2)) : 0;
}

function roundedSlab(width: number, height: number, radius: number, depth: number): BufferGeometry {
  const w = width / 2;
  const h = height / 2;
  const shape = new Shape();
  shape.moveTo(-w + radius, -h);
  shape.lineTo(w - radius, -h).quadraticCurveTo(w, -h, w, -h + radius);
  shape.lineTo(w, h - radius).quadraticCurveTo(w, h, w - radius, h);
  shape.lineTo(-w + radius, h).quadraticCurveTo(-w, h, -w, h - radius);
  shape.lineTo(-w, -h + radius).quadraticCurveTo(-w, -h, -w + radius, -h);
  return new ExtrudeGeometry(shape, { depth, bevelEnabled: false, curveSegments: 6 });
}

const solid = (color: string) => new MeshStandardMaterial({ color, roughness: 0.85 });
const glow = (color: string) => new MeshBasicMaterial({ color });

function add(
  parent: Object3D,
  shape: BufferGeometry,
  material: Mesh["material"],
  x: number,
  y: number,
  z: number,
): Mesh {
  const mesh = new Mesh(shape, material);
  mesh.position.set(x, y, z);
  mesh.castShadow = mesh.receiveShadow = material instanceof MeshStandardMaterial;
  parent.add(mesh);
  return mesh;
}

/** The accent colours come from the page's tokens, so there is one place to change them. */
function token(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

/* ---------- things in the scene ---------- */

function buildHouse(scene: Scene) {
  const house = new Group();
  house.position.set(1.7, 0, -1.1);
  scene.add(house);
  const wall = solid("#343d78");
  const trim = solid("#4b5599");
  // The wall is built around the doorway, so that an open door shows a lit room.
  add(house, new BoxGeometry(1.25, 3.5, 1.5), wall, -1.375, 1.75, 0);
  add(house, new BoxGeometry(1.35, 3.5, 1.5), wall, 1.325, 1.75, 0);
  add(house, new BoxGeometry(1.4, 1.1, 1.5), wall, -0.05, 2.95, 0);
  add(house, new BoxGeometry(4.3, 0.2, 1.8), trim, 0, 3.6, 0.05);
  add(house, new BoxGeometry(1.9, 0.12, 0.7), trim, -0.05, 2.62, 1);
  add(house, new BoxGeometry(1.8, 0.16, 0.8), trim, -0.05, 0.08, 1.05);

  const room = new MeshBasicMaterial({ color: "#1a1430" });
  add(house, new BoxGeometry(1.4, 2.4, 0.1), room, -0.05, 1.2, 0.3);

  const windowPane = glow("#ffc879");
  add(house, new BoxGeometry(0.72, 0.9, 0.06), trim, 1.35, 1.75, 0.75);
  add(house, new BoxGeometry(0.26, 0.74, 0.08), windowPane, 1.2, 1.75, 0.76);
  add(house, new BoxGeometry(0.26, 0.74, 0.08), windowPane, 1.5, 1.75, 0.76);

  // The door turns on its left edge.
  const hinge = new Group();
  hinge.position.set(-0.75, 0.16, 0.7);
  house.add(hinge);
  add(hinge, new BoxGeometry(1.4, 2.24, 0.09), solid("#8a3b5e"), 0.7, 1.12, 0);
  add(hinge, new BoxGeometry(1.0, 0.8, 0.04), solid("#a34a70"), 0.7, 1.65, 0.05);
  add(hinge, new BoxGeometry(1.0, 0.8, 0.04), solid("#a34a70"), 0.7, 0.62, 0.05);
  add(hinge, new SphereGeometry(0.06, 12, 8), solid("#f5c469"), 1.27, 1.12, 0.1);

  // A marigold garland over the door, as on many Indian homes.
  const petal = new SphereGeometry(0.075, 10, 8);
  const marigold = [solid("#ff9f2e"), solid("#ffc531")];
  for (let i = 0; i < 13; i++) {
    const x = -0.72 + i * 0.112;
    const drop = (i % 3 === 0 ? 0.36 : 0.07) + 0.05;
    for (let y = 0; y < drop; y += 0.12) {
      add(house, petal, marigold[i % 2] as MeshStandardMaterial, x, 2.46 - y, 0.86);
    }
  }

  // A plant by the step.
  add(house, new CylinderGeometry(0.24, 0.17, 0.4, 14), solid("#b8573b"), 1.45, 0.2, 1.15);
  const leaf = solid("#2f9e6b");
  add(house, new SphereGeometry(0.27, 12, 10), leaf, 1.45, 0.62, 1.15);
  add(house, new SphereGeometry(0.19, 12, 10), leaf, 1.58, 0.84, 1.1);

  const light = new PointLight("#ffb865", 0, 7, 1.6);
  light.position.set(-0.05, 1.4, 0.9);
  house.add(light);
  return { hinge, room, light };
}

function buildParcel(scene: Scene) {
  const parcel = new Group();
  scene.add(parcel);
  add(parcel, new BoxGeometry(0.92, 0.72, 0.78), solid("#c98d52"), 0, 0.36, 0);
  add(parcel, new BoxGeometry(0.2, 0.735, 0.795), solid("#e9c795"), 0, 0.36, 0);
  add(parcel, new BoxGeometry(0.3, 0.22, 0.01), solid("#f6f1e6"), 0.26, 0.42, 0.395);
  return parcel;
}

/** A round sign over the parcel: a cross when nobody answers, a tick at the end. */
function buildSign(scene: Scene, color: string, strokes: [x: number, y: number, length: number, turn: number][]) {
  const sign = new Group();
  scene.add(sign);
  const disc = add(sign, new CylinderGeometry(0.34, 0.34, 0.07, 32), glow(color), 0, 0, 0);
  disc.rotation.x = Math.PI / 2;
  for (const [x, y, length, turn] of strokes) {
    add(sign, new BoxGeometry(length, 0.075, 0.03), glow("#0b0d1d"), x, y, 0.05).rotation.z = turn;
  }
  return sign;
}

function buildPhone(scene: Scene, bot: string, customer: string, good: string) {
  const phone = new Group();
  phone.rotation.y = 0.42;
  scene.add(phone);
  add(phone, roundedSlab(1.7, 2.9, 0.24, 0.12), solid("#59629b"), 0, 0, 0);
  add(phone, roundedSlab(1.54, 2.74, 0.18, 0.02), glow("#0c0f22"), 0, 0, 0.115);

  const bubble = (color: string, width: number, x: number, y: number, lines: number[]) => {
    const group = new Group();
    group.position.set(x, y, 0.15);
    phone.add(group);
    add(group, roundedSlab(width, 0.2 + lines.length * 0.15, 0.1, 0.05), glow(color), 0, 0, 0);
    lines.forEach((length, i) => {
      const line = add(group, new BoxGeometry(length, 0.05, 0.01), glow("#f3f4ff"), 0, 0, 0.06);
      line.position.set((length - width) / 2 + 0.12, ((lines.length - 1) / 2 - i) * 0.15, 0.06);
    });
    return group;
  };
  const bubbles = [
    bubble(bot, 1.08, -0.16, 0.95, [0.82, 0.5]),
    bubble(customer, 0.72, 0.34, 0.42, [0.46]),
    bubble(bot, 1.08, -0.16, -0.12, [0.8, 0.62]),
    bubble(customer, 0.46, 0.47, -0.64, [0.2]),
    bubble(good, 0.92, -0.24, -1.05, [0.6]),
  ];
  return { phone, bubbles };
}

function buildRings(scene: Scene, color: string) {
  return [0, 1].map(() => {
    const material = new MeshBasicMaterial({ color, transparent: true, depthWrite: false });
    const ring = new Mesh(new RingGeometry(0.4, 0.46, 40), material);
    ring.position.set(1.6, 1.35, -0.28);
    scene.add(ring);
    return { ring, material };
  });
}

/* ---------- the scene ---------- */

export function createScene(canvas: HTMLCanvasElement, { onStage, onTooSlow }: Callbacks): JourneyScene {
  const renderer = new WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: "low-power" });
  renderer.outputColorSpace = SRGBColorSpace;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = PCFShadowMap;
  // Sharp enough for a phone. More pixels would cost battery and show nothing.
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));

  const scene = new Scene();
  const camera = new PerspectiveCamera(30, 4 / 3, 0.1, 40);
  camera.position.set(-3.9, 5.1, 13.4);
  camera.lookAt(-0.05, 1.42, 0);

  scene.add(new HemisphereLight("#aab8ff", "#241a40", 1.9));
  const moon = new DirectionalLight("#dfe4ff", 2.3);
  moon.position.set(-4, 7, 6);
  moon.castShadow = true;
  moon.shadow.mapSize.set(1024, 1024);
  Object.assign(moon.shadow.camera, { left: -5, right: 5, top: 5, bottom: -5, far: 18 });
  moon.shadow.bias = -0.002;
  scene.add(moon);

  add(scene, new CylinderGeometry(4.15, 4.3, 0.3, 64), solid("#1b2147"), 0, -0.15, 0);
  for (let i = 0; i < 6; i++) {
    add(scene, new CylinderGeometry(0.36, 0.36, 0.05, 20), solid("#3a437c"), -3.05 + i * 0.84, 0.02, 1.95 - i * 0.24);
  }

  const { hinge, room, light } = buildHouse(scene);
  const parcel = buildParcel(scene);
  const cross = buildSign(scene, token("--rose"), [
    [0, 0, 0.36, Math.PI / 4],
    [0, 0, 0.36, -Math.PI / 4],
  ]);
  const tick = buildSign(scene, token("--green"), [
    [-0.09, -0.04, 0.17, -Math.PI / 4],
    [0.05, 0.02, 0.32, Math.PI / 4],
  ]);
  const { phone, bubbles } = buildPhone(scene, token("--violet"), "#c2327a", "#1f9d72");
  const rings = buildRings(scene, "#ffffff");
  const rose = new Color(token("--rose"));
  const green = new Color(token("--green"));
  const dark = new Color("#1a1430");
  const warm = new Color("#ffc168");

  const path = new CatmullRomCurve3([
    new Vector3(-3.3, 0, 2.05),
    new Vector3(-1.2, 0, 1.4),
    new Vector3(0.5, 0, 0.95),
    new Vector3(1.62, 0.16, 0.2),
  ]);
  const WAITING = 0.42; // where along the path the parcel waits during the chat
  const at = new Vector3();

  /** Places everything for one moment. It depends on `t` alone, so any moment can be drawn. */
  function pose(t: number) {
    const arrive = ease(t, 0.2, 2.4);
    const retreat = ease(t, 4.2, 5.6) * (1 - WAITING);
    const again = ease(t, 10.4, 11.8) * (1 - WAITING);
    path.getPoint(arrive - retreat + again, at);

    const moving = during(t, 0.2, 0.5, 2.1, 2.4) + during(t, 4.2, 4.5, 5.3, 5.6) + during(t, 10.4, 10.7, 11.5, 11.8);
    const knocking = knock(t, 2.5) + knock(t, 11.9);
    const enter = ease(t, 13.7, 14.5);
    parcel.position.set(at.x, at.y + Math.abs(Math.sin(t * 7)) * 0.22 * moving, at.z - knocking * 0.1 - enter * 1.35);
    parcel.rotation.set(-knocking * 0.16, 0.2 * (1 - knocking), Math.sin(t * 7) * 0.07 * moving);

    const door = during(t, 12.8, 13.5, 14.55, 14.95);
    hinge.rotation.y = -door * 1.75;
    room.color.lerpColors(dark, warm, door);
    light.intensity = door * 16;

    const second = t > 8;
    rings.forEach(({ ring, material }, i) => {
      const x = (t - (second ? 11.95 : 2.55) - i * 0.4) / 0.9;
      ring.visible = x > 0 && x < 1;
      ring.scale.setScalar(0.5 + x * 1.5);
      material.color = second ? green : rose;
      material.opacity = 1 - x;
    });

    for (const [sign, size] of [
      [cross, during(t, 3.6, 3.9, 5.4, 5.8)],
      [tick, during(t, 13.0, 13.3, 14.4, 14.7)],
    ] as const) {
      sign.visible = size > 0.01;
      sign.scale.setScalar(Math.max(size, 0.01));
      sign.position.set(parcel.position.x, 1.35, at.z + 0.1);
      sign.rotation.y = -0.28;
    }

    const shown = during(t, 5.7, 6.4, 13.9, 14.7);
    phone.visible = shown > 0.01;
    phone.position.set(-2.35, 1.75 - (1 - shown) * 0.9 + Math.sin(t * 1.3) * 0.04, 0.35);
    phone.scale.setScalar(Math.max(shown, 0.01));
    bubbles.forEach((b, i) => b.scale.setScalar(Math.max(ease(t, 6.4 + i * 0.75, 6.7 + i * 0.75), 0.001)));
  }

  function fit() {
    const { clientWidth, clientHeight } = canvas;
    if (!clientWidth || !clientHeight) return;
    renderer.setSize(clientWidth, clientHeight, false);
    camera.aspect = clientWidth / clientHeight;
    camera.updateProjectionMatrix();
  }
  const sizeWatcher = new ResizeObserver(() => {
    fit();
    draw(); // a resized canvas is blank, and nothing redraws it while paused
  });
  sizeWatcher.observe(canvas);
  fit();

  let time = 0;
  let last = 0;
  let stage = -1;
  let judged = !onTooSlow;
  const frameTimes: number[] = [];

  function draw() {
    pose(time);
    renderer.render(scene, camera);
  }

  function frame(now: number) {
    const passed = last ? now - last : 0;
    last = now;
    // After a pause or a slow frame, carry on from here instead of jumping ahead.
    time = (time + Math.min(passed, 100) / 1000) % LOOP_SECONDS;
    if (stageAt(time) !== stage) onStage((stage = stageAt(time)));
    draw();
    if (!judged && passed) {
      frameTimes.push(passed);
      if (isTooSlow(frameTimes)) onTooSlow?.();
      judged = frameTimes.length > 90;
    }
  }

  return {
    play() {
      last = 0;
      renderer.setAnimationLoop(frame);
    },
    pause() {
      renderer.setAnimationLoop(null);
    },
    drawAt(seconds) {
      time = seconds;
      draw();
    },
    dispose() {
      renderer.setAnimationLoop(null);
      sizeWatcher.disconnect();
      scene.traverse((thing) => {
        if (!(thing instanceof Mesh)) return;
        thing.geometry.dispose();
        (thing.material as MeshBasicMaterial | MeshStandardMaterial).dispose();
      });
      renderer.dispose();
    },
  };
}
