import { describe, expect, it } from "vitest";
import { count, deliveryDay, duration, exactRupees, fullTime, indianDay, percent, rupees, shortTime } from "./format";

describe("numbers for Indian readers", () => {
  it("groups rupees in lakhs and drops paise", () => {
    expect(rupees(1_234_567.8)).toBe("₹12,34,568");
  });
  it("keeps the paise of small costs", () => {
    expect(exactRupees(1.4)).toBe("₹1.40");
  });
  it("shows at most one decimal for counts and shares", () => {
    expect(count(1800)).toBe("1,800");
    expect(count(3.33)).toBe("3.3");
    expect(percent(0.4167)).toBe("41.7%");
  });
});

describe("times", () => {
  // 19:00 in London on the 24th is already 00:30 on the 25th in India.
  const now = new Date("2026-12-24T19:00:00Z");
  it("are Indian times, whatever the computer thinks", () => {
    expect(indianDay(now)).toBe("2026-12-25");
    expect(shortTime("2026-12-24T18:45:00Z", now)).toBe("00:15");
  });
  it("name the day when it is not today", () => {
    expect(shortTime("2026-12-24T14:06:00+05:30", now)).toBe("24 Dec");
    expect(fullTime("2026-12-24T14:06:00+05:30", now)).toBe("24 Dec, 14:06");
  });
  it("name the weekday of a delivery without shifting it", () => {
    expect(deliveryDay("2026-12-26", "evening")).toBe("Sat 26 Dec, evening");
    expect(deliveryDay("2026-12-26")).toBe("Sat 26 Dec");
    expect(deliveryDay(null)).toBeNull();
    expect(deliveryDay("soon", "evening")).toBe("soon, evening");
  });
  it.each([
    [0, "a few seconds"],
    [0.4, "24 sec"],
    [0.999, "1 min"],
    [12.4, "12 min"],
    [59.7, "1 h"],
    [135, "2 h 15 min"],
  ])("say %d minutes as %j", (minutes, text) => expect(duration(minutes)).toBe(text));
});
