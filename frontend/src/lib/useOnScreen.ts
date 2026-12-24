import { type RefObject, useEffect, useState } from "react";

/** Is at least this share of the element in the window? */
export function useOnScreen(element: RefObject<HTMLElement | null>, share: number): boolean {
  const [onScreen, setOnScreen] = useState(false);
  useEffect(() => {
    if (!element.current) return;
    const watcher = new IntersectionObserver((entries) => setOnScreen(entries.at(-1)?.isIntersecting ?? false), {
      threshold: share,
    });
    watcher.observe(element.current);
    return () => watcher.disconnect();
  }, [element, share]);
  return onScreen;
}
