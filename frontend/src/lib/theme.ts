import { useSyncExternalStore } from "react";

export type Theme = "light" | "dark";

/** Also read by public/theme.js, which sets the theme before the page is drawn. */
const KEY = "secondknock:theme";
const listeners = new Set<() => void>();
/** For a browser that refuses storage: the choice holds until the page is closed. */
let inMemory: Theme | null = null;

/** The value of a setting from tokens.css, for what is drawn by code. */
export const token = (name: string) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

export const currentTheme = (): Theme => (document.documentElement.dataset.theme === "dark" ? "dark" : "light");

function chosen(): Theme | null {
  try {
    const stored = localStorage.getItem(KEY);
    return stored === "light" || stored === "dark" ? stored : inMemory;
  } catch {
    return inMemory;
  }
}

function show(theme: Theme) {
  document.documentElement.dataset.theme = theme;
  // The bar of a phone's browser takes the colour of the page.
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", token("--bg"));
  for (const tell of listeners) tell();
}

export function chooseTheme(theme: Theme) {
  inMemory = theme;
  try {
    localStorage.setItem(KEY, theme);
  } catch {
    // The copy in memory is enough for this visit.
  }
  show(theme);
}

/** Until somebody chooses, the page follows the computer. A choice in another tab counts here too. */
export function followTheme() {
  const system = matchMedia("(prefers-color-scheme: dark)");
  const follow = () => show(chosen() ?? (system.matches ? "dark" : "light"));
  system.addEventListener("change", follow);
  addEventListener("storage", (event) => event.key === KEY && follow());
  follow();
}

export const useTheme = () =>
  useSyncExternalStore((tell) => {
    listeners.add(tell);
    return () => listeners.delete(tell);
  }, currentTheme);
