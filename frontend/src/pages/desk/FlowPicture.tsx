import { useId, useState } from "react";
import { Link } from "wouter";
import type { Flow, Outcome } from "../../lib/contract";
import { count } from "../../lib/format";
import { OUTCOMES } from "../../lib/labels";
import { type Band, type EndSpot, flowShape, STEPS, WIDTH } from "./flowShape";

const HEIGHT = 276;
const LABEL_ROOM = 36;
const across = (x: number) => `${(x / WIDTH) * 100}%`;

const times = (n: number, word: string) => `${count(n)} ${word}`;

/** Where the people of one end came from, in a sentence. */
function origin(flow: Flow, outcome: Outcome): string {
  const end = flow.ends.find((e) => e.outcome === outcome);
  if (!end) return "";
  const parts = [
    end.agreed > 0 && times(end.agreed, "said yes to a change"),
    end.answered > 0 && times(end.answered, "answered without a yes"),
    end.silent > 0 && times(end.silent, "never answered"),
  ].filter(Boolean);
  return `${OUTCOMES[outcome].label}: ${parts.join(", ")}.`;
}

/** Whether people who ended there came through this band. */
function leadsTo(band: Band, flow: Flow, outcome: Outcome): boolean {
  if (band.end) return band.end === outcome;
  const end = flow.ends.find((e) => e.outcome === outcome);
  if (!end) return false;
  if (band.id === "answered") return end.agreed + end.answered > 0;
  if (band.id === "agreed") return end.agreed > 0;
  return (band.id === "only" ? end.answered : end.silent) > 0;
}

interface FlowPictureProps {
  flow: Flow;
  /** Leads to the conversations of one end. */
  hrefOf: (outcome: Outcome) => string;
  /** The end whose conversations are in the list now. */
  chosen?: string;
}

/** What became of everybody who was contacted. The texts are the picture's own text alternative. */
export function FlowPicture({ flow, hrefOf, chosen }: FlowPictureProps) {
  const id = useId();
  const [pointed, setPointed] = useState<Outcome | null>(null);
  const { asides, bands, marks, ends } = flowShape(flow, HEIGHT, LABEL_ROOM);
  const active = pointed ?? ends.find((end) => end.outcome === chosen)?.outcome ?? null;
  const steps = [
    ["Contacted", flow.contacted],
    ["Answered", flow.answered],
    ["Said yes", flow.agreed],
  ] as const;

  const end = ({ outcome, total, label }: EndSpot) => (
    <li key={outcome} style={{ top: label }}>
      <Link
        href={hrefOf(outcome)}
        className={`flow-end flow-to-${outcome}`}
        aria-current={outcome === chosen ? "true" : undefined}
        onPointerEnter={() => setPointed(outcome)}
        onPointerLeave={() => setPointed(null)}
        onFocus={() => setPointed(outcome)}
        onBlur={() => setPointed(null)}
      >
        <strong>{count(total)}</strong> <span>{OUTCOMES[outcome].label}</span>
      </Link>
    </li>
  );

  return (
    <div className="flow-picture">
      <dl className="flow-steps">
        {steps.map(([name, total], i) => (
          <div key={name} style={{ left: across(STEPS[i] ?? 0) }}>
            <dt>{name}</dt>
            <dd>{count(total)}</dd>
          </div>
        ))}
      </dl>
      <div className="flow-body" style={{ height: HEIGHT }}>
        <div className="flow-canvas">
          <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} preserveAspectRatio="none" aria-hidden="true">
            <defs>
              {(["booked", "needs_person"] as const).map((outcome) => (
                <linearGradient key={outcome} id={`${id}-${outcome}`} className={`flow-to-${outcome}`}>
                  <stop offset="0" className="flow-stop-start" />
                  <stop offset="0.75" className="flow-stop-end" />
                </linearGradient>
              ))}
            </defs>
            {bands.map((band) => {
              const colour = band.end === "booked" || band.end === "needs_person" ? band.end : undefined;
              const isDim = active !== null && !leadsTo(band, flow, active);
              return (
                <path
                  key={band.id}
                  d={band.path}
                  className={`flow-band${band.main && !band.end ? " is-main" : ""}${isDim ? " is-dim" : ""}`}
                  style={colour && { fill: `url(#${id}-${colour})` }}
                />
              );
            })}
            {marks.map(({ x, top, bottom }) => (
              <line key={x} x1={x} x2={x} y1={top} y2={bottom} className="flow-mark" />
            ))}
            {ends.map(({ outcome, top, bottom, label }) => (
              <g key={outcome} className={`flow-to-${outcome}${active && active !== outcome ? " is-dim" : ""}`}>
                <line x1={1000} x2={1000} y1={top} y2={Math.max(bottom, top + 2)} className="flow-mark" />
                <path d={`M1006 ${(top + bottom) / 2}C1034 ${(top + bottom) / 2} 1026 ${label} ${WIDTH} ${label}`} />
              </g>
            ))}
          </svg>
          {asides.map(({ id: aside, people, x, y }) => (
            <p key={aside} className="flow-aside" style={{ right: across(WIDTH - x), top: y }}>
              {times(people, aside === "silent" ? "did not answer" : "without a yes")}
            </p>
          ))}
        </div>
        <ul className="flow-ends">{ends.map(end)}</ul>
      </div>
      <p className="flow-note">
        {active ? origin(flow, active) : "Each band is as wide as its number. Open an end to list its conversations."}
      </p>
    </div>
  );
}
