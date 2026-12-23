import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it } from "vitest";
import { Calculator } from "./Calculator";
import { ExampleChat } from "./ExampleChat";
import { LiveNumbers } from "./LiveNumbers";

afterEach(cleanup);

describe("savings calculator", () => {
  it("starts empty and shows no saving", () => {
    render(<Calculator />);
    for (const box of screen.getAllByRole("textbox")) expect((box as HTMLInputElement).value).toBe("");
    expect(screen.queryByText(/₹\d/)).toBeNull();
    expect(screen.getByText("Fill in all four boxes to see the estimate.")).toBeTruthy();
  });

  it("shows the saving, the sum behind it and what it is worth", async () => {
    render(<Calculator />);
    // 20,000 x 15% = 3,000. 3,000 x 20% = 600. 600 x 150 = 90,000.
    await userEvent.type(screen.getByLabelText("Orders per month"), "20,000");
    await userEvent.type(screen.getByLabelText("Failed deliveries"), "15");
    await userEvent.type(screen.getByLabelText("Cost of one returned parcel"), "150");
    expect(screen.queryByText("Estimated saving")).toBeNull();
    await userEvent.type(screen.getByLabelText("Failed deliveries you assume are rescued"), "20");

    const result = screen.getByRole("status").textContent;
    expect(result).toContain("₹90,000");
    expect(result).toContain("20,000 orders × 15% = 3,000");
    expect(result).toContain("3,000 × 20% = 600");
    expect(result).toContain("600 × ₹150 = ₹90,000");
    expect(result).toContain("an estimate from the numbers you entered, not a result we measured");
  });

  it("explains a wrong number and hides the saving until it is fixed", async () => {
    render(<Calculator />);
    await userEvent.click(screen.getByRole("button", { name: "Fill in round numbers" }));
    expect(screen.getByText("Estimated saving")).toBeTruthy();
    const failed = screen.getByLabelText("Failed deliveries");
    await userEvent.clear(failed);
    await userEvent.type(failed, "120");
    expect(screen.getByRole("alert").textContent).toBe("Enter 100 or less.");
    expect(screen.queryByText("Estimated saving")).toBeNull();
  });
});

describe("example chat", () => {
  it("switches every message to the chosen language", async () => {
    render(<ExampleChat />);
    expect(screen.getByText("Tomorrow evening")).toBeTruthy();
    await userEvent.click(screen.getByRole("radio", { name: "தமிழ்" }));
    expect(screen.queryByText("Tomorrow evening")).toBeNull();
    expect(screen.getByText("நாளை மாலை").getAttribute("lang")).toBe("ta");
  });
});

describe("live numbers", () => {
  it("shows nothing until the backend has numbers", () => {
    const { container } = render(<LiveNumbers numbers={null} />);
    expect(container.childElementCount).toBe(0);
  });

  it("labels simulated numbers", () => {
    render(<LiveNumbers numbers={[{ label: "Contacted", value: "12", hint: "Since Monday", simulated: true }]} />);
    expect(screen.getByText("12")).toBeTruthy();
    expect(screen.getByText("Simulated")).toBeTruthy();
  });
});
