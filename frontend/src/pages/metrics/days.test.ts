import { describe, expect, it } from "vitest";
import { columnsOf, ticksOf } from "./days";

describe("the columns of the days", () => {
  it("leaves an empty place for a day on which nobody was contacted", () => {
    const rows = [
      { day: "2026-12-19", contacted: 5, rescue_booked: 2 },
      { day: "2026-12-21", contacted: 3, rescue_booked: 0 },
    ];
    expect(columnsOf(rows, { from: "2026-12-19", to: "2026-12-21" })).toEqual([
      { from: "2026-12-19", to: "2026-12-19", contacted: 5, booked: 2 },
      { from: "2026-12-20", to: "2026-12-20", contacted: 0, booked: 0 },
      { from: "2026-12-21", to: "2026-12-21", contacted: 3, booked: 0 },
    ]);
  });

  it("puts whole weeks together when the period is long, and loses nobody", () => {
    const rows = Array.from({ length: 365 }, (_, i) => ({
      day: new Date(Date.UTC(2026, 0, 1 + i)).toISOString().slice(0, 10),
      contacted: 2,
      rescue_booked: 1,
    }));
    const columns = columnsOf(rows, { from: "2026-01-01", to: "2026-12-31" });
    expect(columns).toHaveLength(53);
    expect(columns[0]).toEqual({ from: "2026-01-01", to: "2026-01-07", contacted: 14, booked: 7 });
    expect(columns.at(-1)).toEqual({ from: "2026-12-31", to: "2026-12-31", contacted: 2, booked: 1 });
    expect(columns.reduce((sum, c) => sum + c.contacted, 0)).toBe(730);
    // The longest period that the page accepts.
    expect(columnsOf([], { from: "2020-01-01", to: "2099-12-31" }).length).toBeLessThanOrEqual(62);
  });

  it.each([
    [0, [0, 1]],
    [2, [0, 1, 2]],
    [12, [0, 5, 10, 15]],
    [130, [0, 50, 100, 150]],
    [9000, [0, 5000, 10000]],
  ])("draws round lines up to %d", (highest, ticks) => expect(ticksOf(highest)).toEqual(ticks));
});
