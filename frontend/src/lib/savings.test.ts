import { describe, expect, it } from "vitest";
import { estimateSavings, readNumber } from "./savings";

describe("estimateSavings", () => {
  it("multiplies orders, failed share, rescued share and return cost", () => {
    // Worked by hand: 10,000 x 18% = 1,800 failed. 25% of them = 450. 450 x 175 = 78,750.
    const result = estimateSavings({ orders: 10_000, failedPercent: 18, returnCost: 175, rescuePercent: 25 });
    expect(result).toEqual({ failed: 1800, rescued: 450, saved: 78_750 });
  });

  it("keeps part parcels in the sum instead of rounding too early", () => {
    // 333 x 10% = 33.3 failed. 10% of them = 3.33. 3.33 x 100 = 333.
    const result = estimateSavings({ orders: 333, failedPercent: 10, returnCost: 100, rescuePercent: 10 });
    expect(result.failed).toBeCloseTo(33.3, 6);
    expect(result.rescued).toBeCloseTo(3.33, 6);
    expect(result.saved).toBeCloseTo(333, 6);
  });

  it.each(["orders", "failedPercent", "returnCost", "rescuePercent"] as const)(
    "saves nothing when %s is zero",
    (name) => {
      const input = { orders: 500, failedPercent: 20, returnCost: 150, rescuePercent: 30, [name]: 0 };
      expect(estimateSavings(input).saved).toBe(0);
    },
  );
});

describe("readNumber", () => {
  const percent = { max: 100, whole: false };

  it.each([
    ["18", 18],
    [" 7.5 ", 7.5],
    ["0", 0],
    ["100", 100],
  ])("reads %j", (text, value) => {
    expect(readNumber(text, percent)).toEqual({ value });
  });

  it.each(["10,000", "10000", "10 000"])("reads %j however it is grouped", (text) => {
    expect(readNumber(text, { max: 1_00_00_000, whole: true })).toEqual({ value: 10_000 });
  });

  it("treats an empty box as not filled in yet, not as a mistake", () => {
    expect(readNumber("  ", percent)).toEqual({});
  });

  it.each([
    ["abc", "Enter a number, like 12 or 12.5."],
    ["-5", "Enter a number, like 12 or 12.5."],
    ["1e3", "Enter a number, like 12 or 12.5."],
    ["1.2.3", "Enter a number, like 12 or 12.5."],
    ["101", "Enter 100 or less."],
  ])("explains what is wrong with %j", (text, error) => {
    expect(readNumber(text, percent)).toEqual({ error });
  });

  it("asks for a whole number of orders", () => {
    expect(readNumber("10.5", { max: 1000, whole: true })).toEqual({ error: "Enter a whole number." });
  });
});
