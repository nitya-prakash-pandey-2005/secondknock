import { useSyncExternalStore } from "react";

const query = () => matchMedia("(min-width: 1280px)");

const listen = (changed: () => void) => {
  const media = query();
  media.addEventListener("change", changed);
  return () => media.removeEventListener("change", changed);
};

/** True where the desk has room for the list and something beside it. The same width as in desk.css. */
export const useWide = () => useSyncExternalStore(listen, () => query().matches);
