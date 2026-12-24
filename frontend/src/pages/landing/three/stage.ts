import {
  Mesh,
  type Material,
  NeutralToneMapping,
  PCFShadowMap,
  PerspectiveCamera,
  PMREMGenerator,
  Scene,
  WebGLRenderer,
} from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { isTooSlow } from "../journey/chooseView";

export interface Stage {
  scene: Scene;
  camera: PerspectiveCamera;
  play: () => void;
  pause: () => void;
  /** Draws one picture now. */
  draw: () => void;
  dispose: () => void;
}

interface Options {
  fov: number;
  exposure: number;
  /** Puts the camera where the whole subject fits into this many pixels. */
  place: (camera: PerspectiveCamera, width: number, height: number) => void;
  /** Moves things for one moment. */
  pose: (seconds: number) => void;
  onTooSlow?: () => void;
}

/** What every 3D picture on the page shares: light, size, speed check, pause and clean-up. */
export function createStage(canvas: HTMLCanvasElement, { fov, exposure, place, pose, onTooSlow }: Options): Stage {
  const renderer = new WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: "low-power" });
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = PCFShadowMap;
  renderer.toneMapping = NeutralToneMapping;
  renderer.toneMappingExposure = exposure;
  // Sharp enough for a phone. More pixels would cost battery and show nothing.
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));

  const scene = new Scene();
  const camera = new PerspectiveCamera(fov, 1, 0.1, 80);
  const light = new PMREMGenerator(renderer);
  const room = new RoomEnvironment();
  const surroundings = light.fromScene(room, 0.03);
  scene.environment = surroundings.texture;
  room.dispose();
  light.dispose();

  let time = 0;
  let last = 0;
  let judged = !onTooSlow;
  const frameTimes: number[] = [];

  function draw() {
    pose(time);
    renderer.render(scene, camera);
  }
  function fit() {
    const { clientWidth, clientHeight } = canvas;
    if (!clientWidth || !clientHeight) return;
    renderer.setSize(clientWidth, clientHeight, false);
    camera.aspect = clientWidth / clientHeight;
    place(camera, clientWidth, clientHeight);
    camera.updateProjectionMatrix();
    draw(); // a resized canvas is blank, and nothing redraws it while paused
  }
  const sizeWatcher = new ResizeObserver(fit);

  function frame(now: number) {
    const passed = last ? now - last : 0;
    last = now;
    // After a pause or a slow frame, carry on from here instead of jumping ahead.
    time += Math.min(passed, 100) / 1000;
    draw();
    if (judged || !passed) return;
    frameTimes.push(passed);
    if (isTooSlow(frameTimes)) onTooSlow?.();
    judged = frameTimes.length > 90;
  }

  sizeWatcher.observe(canvas);
  return {
    scene,
    camera,
    draw: () => {
      fit();
    },
    play() {
      last = 0;
      renderer.setAnimationLoop(frame);
    },
    pause: () => renderer.setAnimationLoop(null),
    dispose() {
      renderer.setAnimationLoop(null);
      sizeWatcher.disconnect();
      surroundings.dispose();
      scene.traverse((thing) => {
        if (!(thing instanceof Mesh)) return;
        (thing as Mesh).geometry.dispose();
        for (const material of [(thing as Mesh).material].flat() as Material[]) {
          (material as Material & { map?: { dispose: () => void } | null }).map?.dispose();
          material.dispose();
        }
      });
      renderer.dispose();
    },
  };
}

/** The colours come from the page's tokens, so there is one place to change them. */
export const token = (name: string) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
