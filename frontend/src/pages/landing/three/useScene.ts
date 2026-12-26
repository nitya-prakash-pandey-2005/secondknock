import { type RefObject, useEffect, useRef, useState } from "react";
import { useTheme } from "../../../lib/theme";
import { useOnScreen } from "../../../lib/useOnScreen";
import { chooseView } from "../journey/chooseView";
import { readDevice } from "../journey/readDevice";

export interface Playable {
  play: () => void;
  pause: () => void;
  dispose: () => void;
}
export type Mode =
  | "waiting" // the device has not been looked at yet
  | "still" // the picture, instead of the 3D part
  | "playing"
  | "paused";

/** One look at the device serves every 3D part of the page. */
let looked: Promise<{ canPlay: boolean; canDraw: boolean; fits: boolean }> | undefined;
/** Waits until the page has loaded and gone quiet, so this never slows it down. */
function lookAtDevice() {
  looked ??= new Promise((resolve) => {
    const decide = () => {
      const device = readDevice();
      resolve({
        canPlay: device.webgl !== "none",
        canDraw: device.webgl === "fast",
        fits: chooseView(device) === "3d",
      });
    };
    const whenQuiet = () =>
      "requestIdleCallback" in window ? requestIdleCallback(decide, { timeout: 3000 }) : setTimeout(decide, 600);
    if (document.readyState === "complete") whenQuiet();
    else window.addEventListener("load", whenQuiet, { once: true });
  });
  return looked;
}

/** `load` fetches the 3D code. It is called the moment the part is on screen and not before. */
export function useScene<S extends Playable>(
  frame: RefObject<HTMLElement | null>,
  load: (onTooSlow: (() => void) | undefined) => Promise<S | null>,
) {
  const [mode, setMode] = useState<Mode>("waiting");
  const [canPlay, setCanPlay] = useState(false);
  // Without a graphics chip one picture can take seconds. Then the page plays without the 3D part.
  const [canDraw, setCanDraw] = useState(false);
  const onScreen = useOnScreen(frame, 0.15);
  const [scene, setScene] = useState<S | null>(null);
  // The colours are in the scene, so the other theme needs a new one. It gets a new canvas too.
  const theme = useTheme();
  useEffect(() => () => setScene(null), [theme]);
  // Someone who pressed Play gets the animation even on a slow device.
  const asked = useRef(false);
  const fetchScene = useRef(load);

  useEffect(() => {
    let gone = false;
    void lookAtDevice().then((device) => {
      if (gone) return;
      setCanPlay(device.canPlay);
      setCanDraw(device.canDraw);
      setMode((now) => (now === "waiting" ? (device.fits ? "playing" : "still") : now));
    });
    return () => {
      gone = true;
    };
  }, []);

  const running = mode === "playing" && onScreen;
  useEffect(() => {
    if (!running || !canDraw) {
      scene?.pause();
      return;
    }
    if (scene) {
      scene.play();
      return;
    }
    let cancelled = false;
    const giveUp = () => {
      setScene(null);
      setMode("still");
    };
    fetchScene
      .current(asked.current ? undefined : giveUp)
      .then((made) => {
        if (cancelled) made?.dispose();
        else setScene(made);
      })
      .catch(() => cancelled || giveUp());
    return () => {
      cancelled = true;
    };
  }, [running, canDraw, scene, theme]);

  useEffect(() => () => scene?.dispose(), [scene]);

  const toggle = () => {
    asked.current = mode !== "playing";
    setMode(mode === "playing" ? "paused" : "playing");
  };
  return { mode, canPlay, scene, theme, toggle };
}
