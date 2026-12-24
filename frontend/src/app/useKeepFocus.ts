import { type RefObject, useLayoutEffect } from "react";

let wasInside = false;

/**
 * While the code or the data of a screen arrives, another page frame stands in for it. When the
 * real one replaces it, the focus would fall back to the top of the document. This hands it on.
 */
export function useKeepFocus(main: RefObject<HTMLElement | null>) {
  useLayoutEffect(() => {
    const element = main.current;
    if (wasInside) element?.focus({ preventScroll: true });
    wasInside = false;
    return () => {
      wasInside = document.activeElement === element;
    };
  }, [main]);
}
