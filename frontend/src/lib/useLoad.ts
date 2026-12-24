import { useCallback, useEffect, useRef, useState } from "react";
import type { Async } from "../ui/async";
import { messageOf } from "./api";

interface Loaded<T> {
  value: Async<T>;
  /** Reads again and keeps the old data on screen meanwhile. */
  refresh: () => void;
  /** Takes data that came with another answer. */
  put: (data: T) => void;
  refreshing: boolean;
  /** Why the last refresh failed. What is on screen may be old. */
  stale: string | null;
}

interface State<T> {
  key: string;
  value: Async<T>;
  stale: string | null;
}

const keepFresh = <T>(_old: T, fresh: T) => fresh;

/**
 * Loads data for a screen. A new `key` starts from nothing. Two answers can overtake each other,
 * so `merge` says which one to keep.
 */
export function useLoad<T>(
  key: string,
  read: (signal: AbortSignal) => Promise<T>,
  merge: (old: T, fresh: T) => T = keepFresh,
): Loaded<T> {
  const [state, setState] = useState<State<T>>({ key, value: { status: "loading" }, stale: null });
  const [refreshing, setRefreshing] = useState(false);
  const latest = useRef({ read, merge });
  useEffect(() => {
    latest.current = { read, merge };
  });
  const run = useRef<{ busy: boolean; again: boolean; go: () => void }>({ busy: false, again: false, go: () => {} });

  const put = useCallback(
    (fresh: T) =>
      setState((old) => {
        const before = old.key === key && old.value.status === "ready" ? old.value : null;
        const data = before ? latest.current.merge(before.data, fresh) : fresh;
        return { key, value: { status: "ready", data }, stale: null };
      }),
    [key],
  );

  useEffect(() => {
    const control = new AbortController();
    const mine = { busy: false, again: false, go: () => void load() };
    run.current = mine;

    async function load() {
      // One question at a time. A change during the question leads to one more afterwards, so a
      // busy desk neither piles up questions nor keeps cancelling them.
      if (mine.busy) {
        mine.again = true;
        return;
      }
      mine.busy = true;
      setRefreshing(true);
      try {
        const data = await latest.current.read(control.signal);
        if (!control.signal.aborted) put(data);
      } catch (error) {
        if (!control.signal.aborted) {
          const message = messageOf(error);
          const retry = () => {
            setState({ key, value: { status: "loading" }, stale: null });
            mine.go();
          };
          setState((old) =>
            old.key === key && old.value.status === "ready"
              ? { ...old, stale: message }
              : { key, value: { status: "error", message, retry }, stale: null },
          );
        }
      }
      mine.busy = false;
      if (control.signal.aborted) return;
      setRefreshing(false);
      if (mine.again) {
        mine.again = false;
        void load();
      }
    }
    void load();
    return () => control.abort();
  }, [key, put]);

  const refresh = useCallback(() => run.current.go(), []);
  const isCurrent = state.key === key;
  return {
    value: isCurrent ? state.value : { status: "loading" },
    stale: isCurrent ? state.stale : null,
    refresh,
    put,
    refreshing,
  };
}
