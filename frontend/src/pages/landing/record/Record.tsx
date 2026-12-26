import { useRef } from "react";
import { useMotion } from "../../../lib/motion";
import { useScene } from "../three/useScene";
import type { ParcelScene } from "./parcel";
import still from "./parcel.webp";

const EVENTS = [
  { time: "Fri 8 Jan, 11:42", title: "Delivery failed", text: "The courier reports that the cash was not ready." },
  { time: "11:43", title: "Message sent in Hindi", text: "The assistant offers to come back on another day." },
  { time: "11:51", title: "Customer said yes", text: "“हाँ” to Saturday 9 January, evening." },
  { time: "11:51", title: "Courier updated", text: "One instruction sent, and confirmed by the courier." },
];

export function Record() {
  const frame = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const events = useRef<HTMLOListElement>(null);
  const { scene, theme } = useScene<ParcelScene>(frame, async (onTooSlow) => {
    const { createParcel } = await import("./parcel");
    return canvas.current && createParcel(canvas.current, onTooSlow);
  });
  useMotion(events, ({ animate, stagger }, list) => {
    animate(list.querySelectorAll("li"), {
      opacity: [0, 1],
      x: [22, 0],
      duration: 700,
      delay: stagger(170),
      ease: "out(3)",
    });
  });

  return (
    <section id="record" className="record">
      <div className="record-picture" ref={frame}>
        <img
          src={still}
          width="1000"
          height="860"
          fetchPriority="low"
          alt="A parcel whose label shows the new time: Saturday 9 January, evening"
          data-hidden={scene !== null || undefined}
        />
        <canvas key={theme} ref={canvas} aria-hidden="true" data-hidden={scene === null || undefined} />
      </div>
      <div>
        <h2>Every parcel keeps its own record</h2>
        <p className="section-lead">
          If a customer says “I never agreed to that”, your team opens the parcel and sees who said what, and when.
          Example record shown.
        </p>
        <ol className="record-events" ref={events}>
          {EVENTS.map(({ time, title, text }) => (
            <li key={title} data-reveal>
              <time>{time}</time>
              <h3>{title}</h3>
              <p>{text}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
