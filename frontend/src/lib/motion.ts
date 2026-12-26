import { type RefObject, useEffect, useRef } from "react";

export type Anime = typeof import("animejs");

export const wantsCalm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

/**
 * Plays `setup` once, when the element comes into view. The library loads then and not before.
 * Without it, or for people who asked for less motion, everything is simply there.
 * Parts marked `data-reveal` wait unseen, but only while they are below the window, and only after
 * somebody has started to scroll. So a print or a picture of the whole page has every part.
 */
export function useMotion(target: RefObject<HTMLElement | null>, setup: (anime: Anime, element: HTMLElement) => void) {
  const play = useRef(setup);
  useEffect(() => {
    const element = target.current;
    if (!element || wantsCalm() || !("IntersectionObserver" in window)) return;
    let scope: { revert: () => unknown } | undefined;
    let gone = false;
    const show = () => element.removeAttribute("data-wait");
    const wait = () => {
      if (element.getBoundingClientRect().top > window.innerHeight) element.setAttribute("data-wait", "");
    };
    addEventListener("scroll", wait, { once: true, passive: true });
    const watcher = new IntersectionObserver(
      ([entry]) => {
        if (!entry?.isIntersecting) return;
        watcher.disconnect();
        removeEventListener("scroll", wait);
        import("animejs")
          .then((anime) => {
            if (gone) return;
            scope = anime.createScope({ root: element }).add(() => play.current(anime, element));
          })
          .catch(() => undefined)
          .finally(show);
      },
      { rootMargin: "0px 0px -18% 0px" },
    );
    watcher.observe(element);
    return () => {
      gone = true;
      removeEventListener("scroll", wait);
      watcher.disconnect();
      scope?.revert();
      show();
    };
  }, [target]);
}
