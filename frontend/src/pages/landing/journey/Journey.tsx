import { Check, Package, PackageX, Pause, Play, RotateCcw } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { wantsCalm } from "../../../lib/motion";
import { useOnScreen } from "../../../lib/useOnScreen";
import { Button } from "../../../ui";
import { useScene } from "../three/useScene";
import type { JourneyScene } from "./scene";
import dark from "./still-dark.webp";
import light from "./still.webp";
import { END, momentAt, STAGES, STORY, STORY_LANGUAGES, type StoryLanguage, YES_AT } from "./story";

const TICK_MS = 100;

/** The example case beside the headline: a map, the chat, and what the courier has at the end. */
export function Journey() {
  const frame = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const pin = useRef<HTMLParagraphElement>(null);
  const chat = useRef<HTMLDivElement>(null);
  const { mode, canPlay, scene, theme, toggle } = useScene<JourneyScene>(frame, async (onTooSlow) => {
    const { createScene } = await import("./scene");
    if (!canvas.current) return null;
    return createScene(canvas.current, {
      onTooSlow,
      onPin: (x, y) => {
        if (pin.current) pin.current.style.transform = `translate(${x}px, ${y}px) translate(-50%, -100%)`;
      },
    });
  });

  const [language, setLanguage] = useState<StoryLanguage>("hi");
  // People who asked for less motion see the finished case at once.
  const [time, setTime] = useState(() => (wantsCalm() ? END : 0));
  const told = mode === "still" ? END : time;
  const moment = momentAt(told);

  // On a phone the chat is below the map, so the story waits until the chat is there to read.
  const isRunning = useOnScreen(chat, 0.3) && mode === "playing";
  useEffect(() => {
    if (!isRunning) return;
    let last = performance.now();
    // Measured, not counted: a busy page skips ticks, and the story would crawl.
    const clock = setInterval(() => {
      const now = performance.now();
      const passed = Math.min(1000, now - last) / 1000;
      last = now;
      setTime((t) => Math.min(END, t + passed));
    }, TICK_MS);
    return () => clearInterval(clock);
  }, [isRunning]);
  useEffect(() => scene?.setBooked(moment.booked), [scene, moment.booked]);

  const isPlaying = mode === "playing";
  const isOver = time >= END;
  const press = () => {
    if (mode === "still") setTime(0);
    toggle();
  };
  const lines = STORY[language];

  return (
    <figure className="journey" data-mode={mode}>
      <div className="journey-map" ref={frame}>
        <img
          src={theme === "dark" ? dark : light}
          width="1120"
          height="1120"
          alt="Map of India with parcels travelling between cities. The delivery in Patna is booked again."
          data-hidden={scene !== null || undefined}
        />
        <canvas key={theme} ref={canvas} aria-hidden="true" data-hidden={scene === null || undefined} />
        <p
          className="map-pin"
          ref={pin}
          data-good={moment.booked || undefined}
          data-loose={scene === null || undefined}
        >
          {moment.booked ? "Patna, Saturday evening" : "Patna, delivery failed"}
        </p>
      </div>

      <div className="story" ref={chat}>
        <div className="story-phone">
          <div className="story-head">
            <span className="story-face">
              <Package aria-hidden="true" />
            </span>
            <p>
              <strong>Neem &amp; Co delivery</strong>
              Automated assistant, example chat
            </p>
          </div>
          <div className="story-languages" role="group" aria-label="Language of this example">
            {STORY_LANGUAGES.map(({ id, name }) => (
              <button
                key={id}
                type="button"
                lang={id}
                aria-pressed={id === language}
                onClick={() => {
                  setLanguage(id);
                  if (mode !== "still") setTime(0);
                }}
              >
                {name}
              </button>
            ))}
          </div>
          <ol className="story-chat">
            <li className="story-report">
              <PackageX aria-hidden="true" />
              Delivery failed, cash not ready
            </li>
            {lines.slice(0, moment.messages).map((text, i) => (
              <li key={i} lang={language} data-from={i % 2 ? "customer" : "assistant"}>
                <span className="sr-only">{i % 2 ? "Customer: " : "Assistant: "}</span>
                {text}
              </li>
            ))}
            {moment.isWriting && (
              <li className="story-writing" aria-hidden="true">
                <i />
                <i />
                <i />
              </li>
            )}
            {moment.asks && (
              <li className="story-answer">
                <button type="button" lang={language} onClick={() => setTime(YES_AT)}>
                  {lines[3]}
                </button>
              </li>
            )}
          </ol>
        </div>
        <div className="story-result" data-shown={moment.booked || undefined} aria-hidden={!moment.booked}>
          <p>
            <Check aria-hidden="true" />
            Booked and checked
          </p>
          <dl>
            <div>
              <dt>Customer</dt>
              <dd>Sat 9 Jan, evening</dd>
            </div>
            <div>
              <dt>Courier</dt>
              <dd>Sat 9 Jan, evening</dd>
            </div>
          </dl>
        </div>
      </div>

      <figcaption>
        <ol className="journey-steps">
          {STAGES.map((stage, i) => (
            <li key={stage} data-on={i === moment.stage || undefined} data-done={i < moment.stage || undefined}>
              {stage}
            </li>
          ))}
        </ol>
        {canPlay && (
          <div className="journey-buttons">
            {isOver && isPlaying && (
              <Button size="sm" variant="ghost" icon={RotateCcw} onClick={() => setTime(0)}>
                Again
              </Button>
            )}
            <Button size="sm" variant="ghost" icon={isPlaying ? Pause : Play} onClick={press}>
              {isPlaying ? "Pause" : "Play"}
            </Button>
          </div>
        )}
      </figcaption>
    </figure>
  );
}
