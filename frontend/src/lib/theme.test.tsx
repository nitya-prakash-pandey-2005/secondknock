import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ThemeToggle } from "../app/ThemeToggle";

let system: { matches: boolean; tell: () => void };
const shown = () => document.documentElement.dataset.theme;

/** A fresh copy of the module is a fresh visit. */
async function visit() {
  vi.resetModules();
  const theme = await import("./theme");
  theme.followTheme();
  return theme;
}

beforeEach(() => {
  localStorage.clear();
  delete document.documentElement.dataset.theme;
  system = { matches: false, tell: () => undefined };
  vi.stubGlobal("matchMedia", (query: string) => ({
    get matches() {
      return query.includes("dark") ? system.matches : true; // less motion, so the change is at once
    },
    addEventListener: (_: string, tell: () => void) => (system.tell = tell),
  }));
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("light and dark", () => {
  it("follows the computer until somebody chooses", async () => {
    const { chooseTheme } = await visit();
    expect(shown()).toBe("light");
    system.matches = true;
    system.tell();
    expect(shown()).toBe("dark");
    chooseTheme("light");
    system.tell();
    expect(shown()).toBe("light");
  });

  it("keeps the choice for the next visit", async () => {
    (await visit()).chooseTheme("dark");
    delete document.documentElement.dataset.theme;
    await visit();
    expect(shown()).toBe("dark");
  });

  it("takes over a choice from another tab", async () => {
    await visit();
    localStorage.setItem("secondknock:theme", "dark");
    dispatchEvent(new StorageEvent("storage", { key: "secondknock:theme" }));
    expect(shown()).toBe("dark");
  });

  it("does not trust a stored value that it does not know", async () => {
    localStorage.setItem("secondknock:theme", "<script>");
    await visit();
    expect(shown()).toBe("light");
  });

  it("holds the choice for this visit where storage is blocked", async () => {
    const { chooseTheme } = await visit();
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    chooseTheme("dark");
    system.tell();
    expect(shown()).toBe("dark");
  });

  it("the button says what it will do, and does it", async () => {
    render(<ThemeToggle />);
    await act(() => userEvent.click(screen.getByRole("button", { name: "Switch to dark mode" })));
    expect(shown()).toBe("dark");
    await act(() => userEvent.click(screen.getByRole("button", { name: "Switch to light mode" })));
    expect(shown()).toBe("light");
  });
});
