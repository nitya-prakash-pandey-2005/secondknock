import type { Flow, Outcome } from "../../lib/contract";

/**
 * Where every band of the flow picture runs. Heights are true to the numbers: one conversation is
 * as thick at the start as at the end. The width is in units and gets stretched on the page.
 */
export interface Band {
  id: string;
  path: string;
  /** Where it leads. Without one it is on the way to the next step. */
  end?: Outcome;
  /** On the way to a yes, or beside it. */
  main: boolean;
}

export interface Mark {
  x: number;
  top: number;
  bottom: number;
}

export interface EndSpot {
  outcome: Outcome;
  total: number;
  top: number;
  bottom: number;
  /** Middle of its label. Labels need more room than a thin band, so they may stand beside it. */
  label: number;
}

/** The band of those who stopped at a step. It has a name of its own if there is room for one. */
export interface Aside {
  id: "silent" | "only";
  people: number;
  x: number;
  y: number;
}

export interface FlowShape {
  asides: Aside[];
  bands: Band[];
  marks: Mark[];
  ends: EndSpot[];
}

/** Contacted, answered, agreed, and the end, in units of the width. */
export const STEPS = [0, 360, 700, 1000] as const;
/** The rest is room for the thin lines that lead to the labels. */
export const WIDTH = 1050;
/** From what the desk hopes for down to what is still open. Bands cross least in this order. */
const ORDER: Outcome[] = ["booked", "returned", "online_payment", "needs_person", "stopped", "open", "closed"];
const GAP = 12;
const SPLIT = 18;
const LINE = 20;

function ribbon(x0: number, top0: number, x1: number, top1: number, thick: number): string {
  const middle = (x0 + x1) / 2;
  const [low0, low1] = [top0 + thick, top1 + thick];
  const n = (value: number) => Number(value.toFixed(2));
  return [
    `M${x0} ${n(top0)}`,
    `C${middle} ${n(top0)} ${middle} ${n(top1)} ${x1} ${n(top1)}`,
    `V${n(low1)}`,
    `C${middle} ${n(low1)} ${middle} ${n(low0)} ${x0} ${n(low0)}`,
    "Z",
  ].join("");
}

/** Moves labels apart until each has its room, and keeps all of them inside. */
export function spread(wanted: number[], room: number, height: number): number[] {
  const step = Math.min(room, height / Math.max(1, wanted.length));
  const placed: number[] = [];
  wanted.forEach((y, i) => placed.push(Math.max(y, i ? (placed[i - 1] ?? 0) + step : step / 2)));
  for (let i = placed.length - 1; i >= 0; i -= 1) {
    const limit = i === placed.length - 1 ? height - step / 2 : (placed[i + 1] ?? height) - step;
    placed[i] = Math.min(placed[i] ?? 0, limit);
  }
  return placed;
}

export function flowShape(flow: Flow, height: number, labelRoom: number): FlowShape {
  const ends = ORDER.flatMap((outcome) => flow.ends.filter((end) => end.outcome === outcome && end.total > 0));
  if (flow.contacted === 0 || ends.length === 0) return { asides: [], bands: [], marks: [], ends: [] };

  const one = (height - Math.max(GAP * (ends.length - 1), 2 * SPLIT)) / flow.contacted;
  const { contacted, answered, agreed } = flow;
  const only = answered - agreed;
  const silent = contacted - answered;
  /** Stacks groups of people with a gap between them, in the middle of the picture. */
  const stack = (groups: number[]) => {
    const shown = groups.filter((n) => n > 0).length;
    let y = (height - contacted * one - SPLIT * Math.max(0, shown - 1)) / 2;
    return groups.map((n) => {
      const top = y;
      if (n > 0) y += n * one + SPLIT;
      return top;
    });
  };
  const start = stack([contacted])[0] ?? 0;
  const [answeredTop = 0, silentTop = 0] = stack([answered, silent]);
  const [agreedTop = 0, onlyTop = 0, stillSilentTop = 0] = stack([agreed, only, silent]);
  const [x0, x1, x2, x3] = STEPS;

  const bands: Band[] = [];
  const add = (id: string, people: number, path: () => string, main: boolean, end?: Outcome) => {
    if (people > 0) bands.push({ id, path: path(), main, end });
  };
  add("answered", answered, () => ribbon(x0, start, x1, answeredTop, answered * one), true);
  add("silent", silent, () => ribbon(x0, start + answered * one, x1, silentTop, silent * one), false);
  add("agreed", agreed, () => ribbon(x1, answeredTop, x2, agreedTop, agreed * one), true);
  add("only", only, () => ribbon(x1, answeredTop + agreed * one, x2, onlyTop, only * one), false);
  add("still-silent", silent, () => ribbon(x1, silentTop, x2, stillSilentTop, silent * one), false);

  const from = { agreed: agreedTop, answered: onlyTop, silent: stillSilentTop };
  const used = contacted * one + GAP * (ends.length - 1);
  let y = (height - used) / 2;
  const spots = ends.map((end) => {
    const top = y;
    for (const group of ["agreed", "answered", "silent"] as const) {
      const thick = end[group] * one;
      const [left, right] = [from[group], y];
      add(
        `${group}-${end.outcome}`,
        end[group],
        () => ribbon(x2, left, x3, right, thick),
        group === "agreed",
        end.outcome,
      );
      from[group] += thick;
      y += thick;
    }
    const bottom = y;
    y += GAP;
    return { outcome: end.outcome, total: end.total, top, bottom };
  });
  const labels = spread(
    spots.map((spot) => (spot.top + spot.bottom) / 2),
    labelRoom,
    height,
  );
  const marks = [
    { x: x0, top: start, bottom: start + contacted * one },
    { x: x1, top: answeredTop, bottom: answeredTop + answered * one },
    { x: x2, top: agreedTop, bottom: agreedTop + agreed * one },
  ].filter((mark) => mark.bottom > mark.top);
  const asides = [
    { id: "silent" as const, people: silent, x: x1, y: silentTop + (silent * one) / 2 },
    { id: "only" as const, people: only, x: x2, y: onlyTop + (only * one) / 2 },
  ].filter((aside) => aside.people * one >= LINE);
  return { asides, bands, marks, ends: spots.map((spot, i) => ({ ...spot, label: labels[i] ?? 0 })) };
}
