import { Pause, Play } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button } from "../../../ui";
import { chooseView } from "./chooseView";
import { readDevice } from "./readDevice";
import type { JourneyScene } from "./scene";
import { STAGES } from "./stages";
import still from "./still.webp";

type Mode =
  | "still" // the picture, before the 3D part is loaded or instead of it
  | "playing"
  | "paused";

export function Journey() {
  const frame = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const scene = useRef<JourneyScene | null>(null);
  const [mode, setMode] = useState<Mode>("still");
  const [stage, setStage] = useState<number | null>(null);
  const [canPlay, setCanPlay] = useState(false);
  const [onScreen, setOnScreen] = useState(false);
  // Someone who pressed Play gets the animation even on a slow device.
  const asked = useRef(false);

  // Look at the device after the page has loaded and gone quiet, so this never slows it down.
  useEffect(() => {
    let cancelled = false;
    const decide = () => {
      if (cancelled) return;
      const device = readDevice();
      setCanPlay(device.webgl !== "none");
      if (chooseView(device) === "3d") setMode("playing");
    };
    const whenQuiet = () =>
      "requestIdleCallback" in window ? requestIdleCallback(decide, { timeout: 3000 }) : setTimeout(decide, 600);
    if (document.readyState === "complete") whenQuiet();
    else window.addEventListener("load", whenQuiet, { once: true });
    return () => {
      cancelled = true;
      window.removeEventListener("load", whenQuiet);
    };
  }, []);

  useEffect(() => {
    if (!frame.current) return;
    const watcher = new IntersectionObserver(([entry]) => setOnScreen(entry?.isIntersecting ?? false), {
      threshold: 0.15,
    });
    watcher.observe(frame.current);
    return () => watcher.disconnect();
  }, []);

  const running = mode === "playing" && onScreen;

  // Fetch three.js the moment it is needed and not before.
  useEffect(() => {
    if (!running) {
      scene.current?.pause();
      return;
    }
    if (scene.current) {
      scene.current.play();
      return;
    }
    let cancelled = false;
    const giveUp = () => {
      scene.current?.dispose();
      scene.current = null;
      setStage(null);
      setMode("still");
    };
    import("./scene")
      .then(({ createScene }) => {
        if (cancelled || !canvas.current) return;
        scene.current = createScene(canvas.current, {
          onStage: setStage,
          onTooSlow: asked.current ? undefined : giveUp,
        });
        scene.current.play();
      })
      .catch(giveUp);
    return () => {
      cancelled = true;
    };
  }, [running]);

  useEffect(
    () => () => {
      scene.current?.dispose();
      scene.current = null;
    },
    [],
  );

  const playing = mode === "playing";
  const toggle = () => {
    asked.current = !playing;
    setMode(playing ? "paused" : "playing");
  };
  return (
    <figure className="journey" data-mode={mode}>
      <div className="journey-frame" ref={frame}>
        <img
          src={still}
          width="960"
          height="720"
          alt="A parcel on a doorstep at night. The door is open and a phone beside it shows a short chat."
          data-hidden={stage !== null || undefined}
        />
        <canvas ref={canvas} aria-hidden="true" data-hidden={stage === null || undefined} />
        {canPlay && (
          <Button size="sm" icon={playing ? Pause : Play} onClick={toggle}>
            {playing ? "Pause" : "Play"}
          </Button>
        )}
      </div>
      <figcaption>
        <ol className="journey-steps">
          {STAGES.map((s, i) => (
            <li key={s.id} data-on={i === stage || undefined}>
              {s.caption}
            </li>
          ))}
        </ol>
      </figcaption>
    </figure>
  );
}
