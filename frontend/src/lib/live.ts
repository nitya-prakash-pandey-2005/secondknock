import { useEffect, useRef, useState } from "react";
import { api, ApiError, EVENTS_URL } from "./api";

/** `crowded`: too many pages of the desk are open, so this one asks for news now and then. */
export type LiveState = "connecting" | "live" | "reconnecting" | "crowded";

/** What changed. `null` means that events may have been missed, so everything is read again. */
export type Change = { ref: string; kind: string } | null;

const LONGEST_PAUSE_MS = 30_000;
/** Reads again even while connected: a broken line can look healthy to the browser. */
const SAFETY_NET_MS = 60_000;
const WITHOUT_EVENTS_MS = 15_000;

function read(data: string): Change {
  try {
    const { ref, kind } = JSON.parse(data) as { ref: unknown; kind: unknown };
    return typeof ref === "string" ? { ref, kind: String(kind) } : null;
  } catch {
    return null;
  }
}

/**
 * Listens to the desk's event stream. The browser reconnects by itself after a short break and
 * asks for what it missed. After an answer such as 502 it gives up, so then a new stream is
 * opened here, with growing pauses.
 */
export function openStream(onChange: (change: Change) => void, onState: (state: LiveState) => void): () => void {
  let source: EventSource | null = null;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let failures = 0;
  let stopped = false;
  let wasLive = false;

  const connect = () => {
    if (stopped) return;
    source = new EventSource(EVENTS_URL);
    source.onopen = () => {
      failures = 0;
      onState("live");
      if (wasLive) onChange(null);
      wasLive = true;
    };
    source.onmessage = (event: MessageEvent<string>) => onChange(read(event.data));
    source.onerror = () => {
      onState("reconnecting");
      if (source?.readyState !== EventSource.CLOSED) return;
      failures += 1;
      timer = setTimeout(connect, Math.min(1_000 * 2 ** failures, LONGEST_PAUSE_MS));
      void explain();
    };
  };
  /** The stream cannot say why it was refused. This can. A 401 leads to the sign-in page. */
  const explain = async () => {
    try {
      await api.tryEvents();
    } catch (error) {
      if (stopped || !(error instanceof ApiError)) return;
      if (error.code === "too_many_streams") onState("crowded");
      if (!error.retryAfter) return;
      clearTimeout(timer);
      timer = setTimeout(connect, error.retryAfter * 1_000);
    }
  };
  connect();

  return () => {
    stopped = true;
    clearTimeout(timer);
    source?.close();
  };
}

export function useLive(onChange: (change: Change) => void): LiveState {
  const [state, setState] = useState<LiveState>("connecting");
  const latest = useRef(onChange);
  useEffect(() => {
    latest.current = onChange;
  });

  useEffect(() => openStream((change) => latest.current(change), setState), []);

  useEffect(() => {
    const again = () => document.visibilityState === "visible" && latest.current(null);
    const timer = setInterval(again, state === "live" ? SAFETY_NET_MS : WITHOUT_EVENTS_MS);
    document.addEventListener("visibilitychange", again);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", again);
    };
  }, [state]);

  return state;
}
