import { useEffect, useRef } from "react";
import { useLocation } from "wouter";

/**
 * A browser scrolls up and tells screen readers about a new page by itself. An app that
 * swaps pages in place has to do both. The very start is left alone.
 */
export function useMoveFocus() {
  const [path] = useLocation();
  const previous = useRef(path);
  useEffect(() => {
    if (previous.current === path) return;
    previous.current = path;
    window.scrollTo(0, 0);
    document.getElementById("main")?.focus({ preventScroll: true });
  }, [path]);
}
