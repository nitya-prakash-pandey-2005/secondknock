import { animate, stagger } from "animejs";
import {
  CylinderGeometry,
  DirectionalLight,
  ExtrudeGeometry,
  Group,
  HemisphereLight,
  InstancedMesh,
  Matrix4,
  Mesh,
  MeshBasicMaterial,
  MeshPhysicalMaterial,
  MeshStandardMaterial,
  PlaneGeometry,
  QuadraticBezierCurve3,
  RingGeometry,
  ShadowMaterial,
  Shape,
  TubeGeometry,
  Vector2,
  Vector3,
} from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
import { createStage, type Stage } from "../three/stage";
import { token } from "../../../lib/theme";
import { INDIA } from "./india";

export interface JourneyScene extends Pick<Stage, "play" | "pause" | "dispose"> {
  /** Turns the marked city from failed to booked, or back. */
  setBooked: (booked: boolean) => void;
  /** Draws the finished picture. Used to make the still one. */
  drawFinished: () => void;
}
interface Callbacks {
  onTooSlow?: () => void;
  /** Where the marked city is, in pixels of the canvas. */
  onPin?: (x: number, y: number) => void;
}

const SCALE = 0.3; // one degree on the map
const DEPTH = 0.42;
const TOP = DEPTH + 0.021;
const HUBS = ["Delhi", "Mumbai", "Bengaluru", "Kolkata"];
const MARKED = "Patna";

/** Longitude, latitude and the height of the column. Decoration, not data. */
const CITIES: Record<string, [number, number, number]> = {
  Delhi: [77.21, 28.61, 0.95],
  Mumbai: [72.98, 19.2, 1.1],
  Bengaluru: [77.59, 12.97, 0.9],
  Kolkata: [88.3, 22.8, 0.72],
  Patna: [85.14, 25.59, 0.62],
  Chennai: [80.1, 13.08, 0.6],
  Hyderabad: [78.49, 17.39, 0.66],
  Ahmedabad: [72.6, 23.05, 0.5],
  Lucknow: [80.95, 26.85, 0.46],
  Guwahati: [91.74, 26.14, 0.32],
  Kochi: [76.4, 10, 0.36],
  Jaipur: [75.79, 26.91, 0.4],
  Nagpur: [79.09, 21.15, 0.34],
  Srinagar: [74.8, 34.08, 0.24],
  Bhubaneswar: [85.6, 20.35, 0.36],
};
const ROUTES: [string, string][] = [
  ["Delhi", "Jaipur"],
  ["Delhi", "Lucknow"],
  ["Delhi", "Srinagar"],
  ["Mumbai", "Ahmedabad"],
  ["Mumbai", "Nagpur"],
  ["Mumbai", "Hyderabad"],
  ["Bengaluru", "Kochi"],
  ["Bengaluru", "Chennai"],
  ["Kolkata", "Guwahati"],
  ["Kolkata", "Bhubaneswar"],
  ["Delhi", "Mumbai"],
  ["Bengaluru", "Hyderabad"],
];

function cityAt(name: string): Vector3 {
  const [longitude, latitude] = CITIES[name] ?? [82.5, 22.5];
  const x = (longitude - 82.5) * Math.cos((22.5 * Math.PI) / 180) * SCALE;
  return new Vector3(x, TOP, -(latitude - 22.5) * SCALE);
}

function isInside(x: number, y: number): boolean {
  return INDIA.some((ring) => {
    let inside = false;
    ring.forEach(([ax, ay], i) => {
      const [bx, by] = ring.at(i - 1) ?? [0, 0];
      if (ay > y !== by > y && x < ((bx - ax) * (y - ay)) / (by - ay) + ax) inside = !inside;
    });
    return inside;
  });
}

function buildLand(map: Group) {
  const shapes = INDIA.map((ring) => new Shape(ring.map(([x, y]) => new Vector2(x * SCALE, y * SCALE))));
  const top = new MeshPhysicalMaterial({
    color: token("--map-top"),
    roughness: 0.5,
    clearcoat: 0.5,
    clearcoatRoughness: 0.35,
  });
  const side = new MeshPhysicalMaterial({ color: token("--map-side"), roughness: 0.34, clearcoat: 0.7 });
  const bevel = { bevelEnabled: true, bevelSize: 0.02, bevelThickness: 0.02, bevelSegments: 3 };
  const land = new Mesh(new ExtrudeGeometry(shapes, { depth: DEPTH, ...bevel }), [top, side]);
  land.rotation.x = -Math.PI / 2;
  land.castShadow = land.receiveShadow = true;
  map.add(land);

  const spots: Matrix4[] = [];
  const EDGE = 0.22;
  for (let row = -32; row <= 30; row++) {
    for (let column = -28; column <= 28; column++) {
      const x = (column + (row & 1) * 0.5) * 0.5;
      const y = row * 0.5;
      const around = [[0, 0], [EDGE, 0], [-EDGE, 0], [0, EDGE], [0, -EDGE]] as const; // prettier-ignore
      if (around.every(([dx, dy]) => isInside(x + dx, y + dy)))
        spots.push(new Matrix4().makeTranslation(x * SCALE, TOP, -y * SCALE));
    }
  }
  const dots = new InstancedMesh(
    new CylinderGeometry(0.021, 0.021, 0.012, 10),
    new MeshStandardMaterial({ color: token("--map-dot"), roughness: 0.7 }),
    spots.length,
  );
  spots.forEach((spot, i) => dots.setMatrixAt(i, spot));
  map.add(dots);
}

/** A line that can be drawn from its start, with a parcel travelling on it. */
function buildRoute(map: Group, from: string, to: string, color: string, lift: number) {
  const a = cityAt(from);
  const b = cityAt(to);
  const middle = a.clone().lerp(b, 0.5);
  middle.y += a.distanceTo(b) * 0.42 * lift + 0.25;
  const curve = new QuadraticBezierCurve3(a, middle, b);
  const shape = new TubeGeometry(curve, 64, 0.013, 8);
  const paint = new MeshStandardMaterial({ color, roughness: 0.4, emissive: color, emissiveIntensity: 0.25 });
  map.add(new Mesh(shape, paint));
  const parcel = new Mesh(
    new RoundedBoxGeometry(0.11, 0.085, 0.1, 3, 0.012),
    new MeshStandardMaterial({ color: token("--map-parcel"), roughness: 0.7 }),
  );
  parcel.castShadow = true;
  map.add(parcel);
  const total = shape.index?.count ?? 0;
  return {
    drawn: 0,
    offset: Math.random(),
    speed: 0.144 / Math.max(0.6, a.distanceTo(b)),
    pose(seconds: number) {
      shape.setDrawRange(0, Math.floor((total * this.drawn) / 3) * 3);
      parcel.visible = this.drawn >= 1;
      if (!parcel.visible) return;
      const way = (seconds * this.speed + this.offset) % 1;
      curve.getPoint(way, parcel.position);
      parcel.position.y += 0.05;
      parcel.rotation.y = way * 2;
      parcel.scale.setScalar(Math.max(0.001, Math.min(1, way * 9, (1 - way) * 9)));
    },
  };
}

export function createScene(canvas: HTMLCanvasElement, { onTooSlow, onPin }: Callbacks = {}): JourneyScene {
  const map = new Group();
  const view = { turn: -0.5, rise: -1.2 };
  const pin = new Vector3();
  const mark = cityAt(MARKED);

  const stage = createStage(canvas, {
    fov: 24,
    exposure: 1.02,
    onTooSlow,
    place(camera, width, height) {
      const distance = (8.9 * height) / (2 * Math.tan((12 * Math.PI) / 180) * width * 0.84);
      camera.position.set(0, distance * 0.77, distance * 0.64);
      camera.lookAt(0.12, 0, 0.1);
    },
    pose(seconds) {
      map.rotation.y = view.turn + Math.sin(seconds * 0.25) * 0.035;
      map.position.y = view.rise;
      for (const route of routes) route.pose(seconds);
      const beat = (seconds * 0.7) % 1;
      ring.scale.setScalar(1 + beat * 2.4);
      ringPaint.opacity = 1 - beat;
      if (!onPin) return;
      map.updateMatrixWorld();
      pin.copy(mark).setY(mark.y + 0.74);
      map.localToWorld(pin).project(stage.camera);
      onPin(((pin.x + 1) / 2) * canvas.clientWidth, ((1 - pin.y) / 2) * canvas.clientHeight);
    },
  });
  const { scene } = stage;
  scene.environmentIntensity = 0.42;
  scene.add(map);
  buildLand(map);

  const failed = token("--map-failed");
  const good = token("--map-booked");
  const marked = new MeshPhysicalMaterial({ color: failed, roughness: 0.35, clearcoat: 0.6 });
  const hub = new MeshPhysicalMaterial({ color: token("--map-hub"), roughness: 0.3, clearcoat: 0.8 });
  const plain = new MeshPhysicalMaterial({ color: token("--map-city"), roughness: 0.3, clearcoat: 0.8 });
  const columns = Object.entries(CITIES).map(([name, [, , height]]) => {
    const shape = new RoundedBoxGeometry(0.15, height, 0.15, 4, 0.03).translate(0, height / 2, 0);
    const column = new Mesh(shape, name === MARKED ? marked : HUBS.includes(name) ? hub : plain);
    column.position.copy(cityAt(name));
    column.castShadow = true;
    column.scale.y = 0.001;
    map.add(column);
    return column;
  });

  const lines = [token("--map-route-2"), token("--map-route")] as const;
  const others = ROUTES.map(([a, b], i) => buildRoute(map, a, b, lines[i % 2 ? 1 : 0], 1));
  const rescue = buildRoute(map, "Kolkata", MARKED, good, 1.5);
  const routes = [...others, rescue];

  const ringPaint = new MeshBasicMaterial({ color: failed, transparent: true, depthWrite: false, toneMapped: false });
  const ring = new Mesh(new RingGeometry(0.13, 0.155, 48), ringPaint);
  ring.rotation.x = -Math.PI / 2;
  ring.position.copy(mark).setY(mark.y + 0.012);
  map.add(ring);

  const floor = new Mesh(
    new PlaneGeometry(60, 60),
    new ShadowMaterial({ opacity: 0.17, color: token("--map-shadow") }),
  );
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -0.34;
  floor.receiveShadow = true;
  scene.add(floor, new HemisphereLight("#ffffff", token("--map-sky"), 0.8));
  const sun = new DirectionalLight("#fff1de", 2.7);
  sun.position.set(-6, 9, 3.5);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -6, right: 6, top: 6, bottom: -6 });
  sun.shadow.radius = 6;
  sun.shadow.bias = -0.0005;
  scene.add(sun);

  const intro = [
    animate(view, { turn: -0.05, rise: 0, duration: 1900, ease: "out(4)", autoplay: false }),
    animate(
      columns.map((c) => c.scale),
      { y: 1, duration: 1100, delay: stagger(55, { start: 500 }), ease: "out(4)", autoplay: false },
    ),
    animate(others, {
      drawn: 1,
      duration: 1100,
      delay: stagger(80, { start: 1000 }),
      ease: "inOut(3)",
      autoplay: false,
    }),
  ];
  let arrival: { cancel: () => unknown } | undefined;
  const paint = (color: string) => {
    marked.color.set(color);
    ringPaint.color.set(color);
  };

  return {
    play() {
      for (const part of intro) if (!part.completed) part.play();
      stage.play();
    },
    pause() {
      for (const part of intro) part.pause();
      stage.pause();
    },
    setBooked(booked) {
      arrival?.cancel();
      if (!booked) {
        rescue.drawn = 0;
        paint(failed);
        return;
      }
      arrival = animate(rescue, { drawn: 1, duration: 1100, ease: "inOut(3)", onComplete: () => paint(good) });
    },
    drawFinished() {
      Object.assign(view, { turn: -0.05, rise: 0 });
      for (const column of columns) column.scale.y = 1;
      for (const route of routes) Object.assign(route, { drawn: 1, offset: 0.5 });
      paint(good);
      stage.draw();
    },
    dispose() {
      for (const part of intro) part.cancel();
      arrival?.cancel();
      stage.dispose();
    },
  };
}
