import {
  BoxGeometry,
  CanvasTexture,
  DirectionalLight,
  Group,
  HemisphereLight,
  Mesh,
  MeshBasicMaterial,
  MeshPhysicalMaterial,
  MeshStandardMaterial,
  PlaneGeometry,
  ShadowMaterial,
  SRGBColorSpace,
} from "three";
import { createStage, type Stage } from "../three/stage";

export interface ParcelScene extends Pick<Stage, "play" | "pause" | "dispose"> {
  /** Draws the parcel as it stands in the middle of the window. Used to make the still picture. */
  drawFinished: () => void;
}

const FONT = '"Hanken Grotesk Variable"';
const FRONT = 0.62; // how far it has turned when the label faces the reader

function paint(width: number, height: number, draw: (pen: CanvasRenderingContext2D) => void) {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const texture = new CanvasTexture(canvas);
  texture.colorSpace = SRGBColorSpace;
  texture.anisotropy = 8;
  const redraw = () => {
    const pen = canvas.getContext("2d");
    if (pen) draw(pen);
    texture.needsUpdate = true;
  };
  redraw();
  return { texture, redraw };
}

function cardboard(pen: CanvasRenderingContext2D) {
  const { width, height } = pen.canvas;
  pen.fillStyle = "#b98d61";
  pen.fillRect(0, 0, width, height);
  for (let y = 0; y < height; y += 7) {
    pen.fillStyle = `rgb(90 55 20 / ${0.03 + Math.random() * 0.035})`;
    pen.fillRect(0, y, width, 3);
  }
  for (let i = 0; i < 5200; i++) {
    pen.fillStyle = Math.random() > 0.5 ? "rgb(255 226 180 / 0.13)" : "rgb(70 40 12 / 0.12)";
    pen.fillRect(Math.random() * width, Math.random() * height, 2 + Math.random() * 9, 1);
  }
}

/** Two arrows: this side up. */
function sideUp(pen: CanvasRenderingContext2D) {
  cardboard(pen);
  const base = pen.canvas.height;
  pen.strokeStyle = pen.fillStyle = "rgb(38 24 12 / 0.8)";
  pen.lineWidth = 7;
  for (const x of [105, 205]) {
    pen.beginPath();
    pen.moveTo(x, base - 60);
    pen.lineTo(x, base - 150);
    pen.moveTo(x - 27, base - 122);
    pen.lineTo(x, base - 152);
    pen.lineTo(x + 27, base - 122);
    pen.stroke();
  }
  pen.fillRect(70, base - 48, 162, 7);
}

function lid(pen: CanvasRenderingContext2D) {
  cardboard(pen);
  pen.fillStyle = "rgb(50 28 8 / 0.55)";
  pen.fillRect(0, pen.canvas.height / 2 - 2, pen.canvas.width, 4);
}

function label(pen: CanvasRenderingContext2D) {
  const { width, height } = pen.canvas;
  const write = (text: string, x: number, y: number, size: number, weight: number, color: string) => {
    pen.fillStyle = color;
    pen.font = `${weight} ${size}px ${FONT}, sans-serif`;
    pen.fillText(text, x, y);
  };
  const [ink, soft] = ["#0b1733", "#3d4a66"];
  pen.fillStyle = "#fdfdfb";
  pen.fillRect(0, 0, width, height);
  pen.fillStyle = ink;
  pen.fillRect(0, 0, width, 118);
  write("Neem & Co", 44, 78, 56, 600, "#ffffff");
  write("Second attempt", 780, 74, 38, 500, "#ffffff");
  write("Deliver to", 44, 182, 34, 500, soft);
  write("Collect", 700, 182, 34, 500, soft);
  write("Sunita Devi", 44, 242, 50, 600, ink);
  write("₹649.50", 700, 242, 50, 600, ink);
  write("Patna, Bihar", 44, 296, 38, 400, ink);
  write("Cash", 700, 296, 38, 400, ink);
  pen.fillRect(44, 340, width - 88, 3);
  write("New time agreed", 44, 398, 34, 500, soft);
  write("Sat 9 Jan, evening", 44, 462, 54, 600, ink);
  // Bars that look right and say nothing.
  let bar = 7;
  for (let x = 44; x < width - 60;) {
    bar = (bar * 16807) % 2147483647;
    const thick = 3 + (bar % 4) * 4;
    pen.fillRect(x, 520, thick, 190);
    x += thick + 4 + ((bar >> 4) % 3) * 4;
  }
  write("EXAMPLE", 44, 762, 32, 500, ink);
}

function softShadow(pen: CanvasRenderingContext2D) {
  const fade = pen.createRadialGradient(128, 128, 30, 128, 128, 128);
  fade.addColorStop(0, "rgb(20 28 60 / 0.62)");
  fade.addColorStop(0.55, "rgb(20 34 90 / 0.22)");
  fade.addColorStop(1, "rgb(20 40 110 / 0)");
  pen.fillStyle = fade;
  pen.fillRect(0, 0, 256, 256);
}

export function createParcel(canvas: HTMLCanvasElement, onTooSlow?: () => void): ParcelScene {
  const parcel = new Group();
  let turned = FRONT;
  let fixed = false;

  const stage = createStage(canvas, {
    fov: 28,
    exposure: 0.95,
    onTooSlow,
    place(camera, width, height) {
      const distance = Math.max(8.2, 8.2 / Math.min(1.05, width / height));
      camera.position.set(0, distance * 0.36, distance);
      camera.lookAt(0, -0.05, 0);
    },
    // It turns with the reader's scrolling, a little behind it.
    pose() {
      const box = canvas.getBoundingClientRect();
      const way = Math.min(1, Math.max(0, (innerHeight - box.top) / (innerHeight + box.height)));
      const wanted = 0.12 + way * 0.9;
      turned = fixed ? FRONT : turned + (wanted - turned) * 0.12;
      parcel.rotation.y = -1.5 + turned * 1.98;
    },
  });
  const { scene } = stage;
  scene.environmentIntensity = 0.38;
  scene.add(parcel);

  const paper = (draw: typeof cardboard, height = 768) =>
    new MeshStandardMaterial({ map: paint(1024, height, draw).texture, roughness: 0.86 });
  const [marked, plain, top] = [paper(sideUp), paper(cardboard), paper(lid, 1024)];
  const box = new Mesh(new BoxGeometry(2.3, 1.5, 1.8), [marked, marked, top, plain, plain, marked]);
  box.castShadow = box.receiveShadow = true;
  parcel.add(box);

  const tape = { color: "#e2c794", roughness: 0.22, clearcoat: 1, transparent: true, opacity: 0.78 };
  for (const [w, h, x, y] of [
    [2.31, 0.006, 0, 0.752],
    [0.006, 0.42, 1.152, 0.545],
    [0.006, 0.42, -1.152, 0.545],
  ] as const) {
    const strip = new Mesh(new BoxGeometry(w, h, 0.3), new MeshPhysicalMaterial(tape));
    strip.position.set(x, y, 0);
    parcel.add(strip);
  }

  const print = paint(1100, 800, label);
  const paperLabel = new MeshPhysicalMaterial({ roughness: 0.38, clearcoat: 0.35, map: print.texture });
  const sticker = new Mesh(new PlaneGeometry(1.32, 0.96), paperLabel);
  sticker.position.set(0.28, 0.06, 0.904);
  parcel.add(sticker);
  // A canvas does not wait for fonts, so the label is printed again when they are here.
  void document.fonts.load(`600 40px ${FONT}`, "Neem ₹").then(print.redraw, () => undefined);

  const under = new MeshBasicMaterial({
    map: paint(256, 256, softShadow).texture,
    transparent: true,
    depthWrite: false,
    toneMapped: false,
  });
  const contact = new Mesh(new PlaneGeometry(4.3, 3.7), under);
  contact.rotation.x = -Math.PI / 2;
  contact.position.y = -0.752;
  parcel.add(contact);

  const floor = new Mesh(new PlaneGeometry(30, 30), new ShadowMaterial({ opacity: 0.12, color: "#132c74" }));
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -0.755;
  floor.receiveShadow = true;
  const sun = new DirectionalLight("#fff6ea", 2.2);
  sun.position.set(1.4, 5.4, 6);
  sun.castShadow = true;
  sun.shadow.mapSize.set(1024, 1024);
  Object.assign(sun.shadow.camera, { left: -4, right: 4, top: 4, bottom: -4 });
  sun.shadow.radius = 8;
  const back = new DirectionalLight("#6e9bff", 1.1);
  back.position.set(-5, 2, -3);
  scene.add(floor, sun, back, new HemisphereLight("#ffffff", "#a59cae", 0.95));

  return {
    play: stage.play,
    pause: stage.pause,
    dispose: stage.dispose,
    drawFinished() {
      fixed = true;
      stage.draw();
    },
  };
}
