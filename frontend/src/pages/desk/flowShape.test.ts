import { describe, expect, it } from "vitest";
import { flow } from "../../../e2e/mock/data";
import { flowShape, spread } from "./flowShape";

const HEIGHT = 320;
const week = flow({
  booked: [96, 0, 0],
  returned: [11, 0, 0],
  needs_person: [9, 10, 8],
  stopped: [0, 7, 0],
  open: [3, 14, 24],
});

/** The four corners of a band, from its path. */
function corners(path: string) {
  const numbers = path.match(/-?\d+(\.\d+)?/g)!.map(Number);
  return { left: [numbers[1]!, numbers.at(-1)!], right: [numbers[7]!, numbers[8]!] };
}
const thickness = ([top, bottom]: number[]) => bottom! - top!;

describe("the flow picture", () => {
  it("draws every group as thick as its number, from one side to the other", () => {
    const { bands } = flowShape(week, HEIGHT, 30);
    const whole = thickness(corners(bands[0]!.path).left) / week.answered;
    const silent = week.contacted - week.answered;
    const numbers: Record<string, number> = {
      answered: week.answered,
      agreed: week.agreed,
      only: week.answered - week.agreed,
      silent,
      "still-silent": silent,
    };
    for (const end of week.ends)
      for (const group of ["agreed", "answered", "silent"] as const) numbers[`${group}-${end.outcome}`] = end[group];
    for (const { id, path } of bands) {
      const { left, right } = corners(path);
      expect(thickness(left), id).toBeCloseTo(numbers[id]! * whole, 1);
      expect(thickness(right), id).toBeCloseTo(numbers[id]! * whole, 1);
    }
    // Nobody is missing: a band for each group that is not empty.
    expect(bands.map((b) => b.id).sort()).toEqual(
      Object.keys(numbers)
        .filter((id) => numbers[id])
        .sort(),
    );
  });

  it("stays inside, and no end lies on another", () => {
    const { ends, bands } = flowShape(week, HEIGHT, 30);
    expect(ends.map((end) => end.outcome)).toEqual(["booked", "returned", "needs_person", "stopped", "open"]);
    ends.forEach((end, i) => {
      expect(end.top).toBeGreaterThanOrEqual(i ? ends[i - 1]!.bottom + 10 : 0);
      expect(end.bottom).toBeLessThanOrEqual(HEIGHT + 0.01);
    });
    for (const { path } of bands)
      for (const y of Object.values(corners(path)).flat()) {
        expect(y).toBeGreaterThanOrEqual(0);
        expect(y).toBeLessThanOrEqual(HEIGHT + 0.01);
      }
  });

  it("works with one conversation, with one end and with none", () => {
    expect(flowShape(flow({ open: [0, 0, 1] }), HEIGHT, 30).bands.map((b) => b.id)).toEqual([
      "silent",
      "still-silent",
      "silent-open",
    ]);
    expect(flowShape(flow({ booked: [5, 0, 0] }), HEIGHT, 30).ends).toHaveLength(1);
    expect(flowShape(flow({}), HEIGHT, 30)).toEqual({ asides: [], bands: [], marks: [], ends: [] });
  });

  it("names those who did not answer or did not agree, if their band has room for a line", () => {
    const named = flowShape(week, HEIGHT, 30).asides.map(({ id, people }) => [id, people]);
    expect(named).toEqual([
      ["silent", week.contacted - week.answered],
      ["only", week.answered - week.agreed],
    ]);
    expect(flowShape(flow({ booked: [98, 0, 0], open: [0, 1, 1] }), HEIGHT, 30).asides).toEqual([]);
  });

  it("keeps room between the labels, also when thin bands are close together", () => {
    const placed = spread([10, 12, 14, 300, 301], 30, 320);
    placed.forEach((y, i) => i && expect(y - placed[i - 1]!).toBeGreaterThanOrEqual(30));
    expect(placed[0]).toBeGreaterThanOrEqual(0);
    expect(placed.at(-1)).toBeLessThanOrEqual(305);
    // Too many for the room: they share it.
    expect(spread(Array(20).fill(100), 30, 320).at(-1)).toBeLessThanOrEqual(320);
  });
});
