import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ThemeToggle } from "../app/ThemeToggle";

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
  // A computer set to dark, and to less motion, so that the change is at once.
  vi.stubGlobal("matchMedia", () => ({ matches: true, addEventListener: () => undefined }));
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("light and dark", () => {
  it("is light on a first visit, also on a computer set to dark", async () => {
    await visit();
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
    dispatchEvent(new StorageEvent("storage", { key: "secondknock:theme" }));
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
