import { describe, expect, it } from "vitest";
import { count, rupees } from "./format";

describe("numbers for Indian readers", () => {
  it("groups rupees in lakhs and drops paise", () => {
    expect(rupees(1_234_567.8)).toBe("₹12,34,568");
  });
  it("shows at most one decimal for counts", () => {
    expect(count(1800)).toBe("1,800");
    expect(count(3.33)).toBe("3.3");
  });
});
