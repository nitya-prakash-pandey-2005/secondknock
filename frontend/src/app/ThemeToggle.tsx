import { Moon, Sun } from "lucide-react";
import type { MouseEvent } from "react";
import { wantsCalm } from "../lib/motion";
import { chooseTheme, useTheme } from "../lib/theme";

/** Turns the page light or dark. The new look opens as a circle from the button. */
export function ThemeToggle() {
  const isDark = useTheme() === "dark";
  const Icon = isDark ? Sun : Moon;

  const turn = (event: MouseEvent<HTMLButtonElement>) => {
    const change = () => chooseTheme(isDark ? "light" : "dark");
    if (wantsCalm() || !("startViewTransition" in document)) return change();
    const { left, top, width, height } = event.currentTarget.getBoundingClientRect();
    const [x, y] = [left + width / 2, top + height / 2];
    const reach = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
    const opening = document.startViewTransition(change);
    opening.ready
      .then(() =>
        document.documentElement.animate(
          { clipPath: [`circle(0 at ${x}px ${y}px)`, `circle(${reach}px at ${x}px ${y}px)`] },
          { duration: 480, easing: "ease-out", pseudoElement: "::view-transition-new(root)" },
        ),
      )
      .catch(() => undefined); // The page is hidden, so nothing has to move.
  };

  return (
    <button
      type="button"
      className="theme-toggle"
      aria-label={isDark ? "Switch to light mode" : "Switch to dark mode"}
      onClick={turn}
    >
      <Icon aria-hidden="true" />
      <span>{isDark ? "Light" : "Dark"}</span>
    </button>
  );
}
