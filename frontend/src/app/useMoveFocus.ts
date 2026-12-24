import { useEffect, useRef } from "react";
import { useLocation } from "wouter";

const screenOf = (path: string) => path.split("/")[1];

/**
 * A browser scrolls up and tells screen readers about a new page by itself. An app that
 * swaps pages in place has to do both. The very start is left alone, and so is a move inside
 * one screen: the desk decides itself where the focus goes when a conversation opens.
 */
export function useMoveFocus() {
  const [path] = useLocation();
  const previous = useRef(path);
  useEffect(() => {
    const from = screenOf(previous.current);
    previous.current = path;
    if (from === screenOf(path)) return;
    window.scrollTo(0, 0);
    document.getElementById("main")?.focus({ preventScroll: true });
  }, [path]);
}
