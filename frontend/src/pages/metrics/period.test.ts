import { expect, it } from "vitest";
import { periodOf, periodProblem } from "./period";

it("counts days in Indian time", () => {
  const lateEvening = new Date("2026-12-31T20:00:00Z"); // 1 January, 01:30 in India
  expect(periodOf("today", lateEvening)).toEqual({ from: "2027-01-01", to: "2027-01-01" });
  expect(periodOf("week", lateEvening)).toEqual({ from: "2026-12-26", to: "2027-01-01" });
  expect(periodOf("month", lateEvening)).toEqual({ from: "2026-12-03", to: "2027-01-01" });
});

it("explains dates that cannot work", () => {
  expect(periodProblem({ from: "2026-12-02", to: "2026-12-01" })).toBe("The start is after the end.");
  expect(periodProblem({ from: "", to: "2026-12-01" })).toBe("Choose both dates.");
  expect(periodProblem({ from: "0002-12-01", to: "2026-12-01" })).toBe("Choose dates from 2020 on.");
  expect(periodProblem({ from: "2026-12-01", to: "2026-12-01" })).toBeUndefined();
});
