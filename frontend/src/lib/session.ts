import { useSyncExternalStore } from "react";
import { api, ApiError, forgetSession, messageOf, onSignedOut } from "./api";
import type { Me } from "./contract";
import { forgetQueues } from "./sendQueue";

/** `unknown` until a page of the desk asks: the public pages never call the server for this. */
export type Session =
  | { status: "unknown" | "loading" }
  | { status: "error"; message: string }
  | { status: "in"; me: Me }
  /** `ended`: the server closed a session that was open here. `left`: the person signed out. */
  | { status: "out"; why: "new" | "ended" | "left" };

let session: Session = { status: "unknown" };
const listeners = new Set<() => void>();

function set(next: Session) {
  session = next;
  for (const listener of listeners) listener();
}

const subscribe = (listener: () => void) => {
  listeners.add(listener);
  return () => listeners.delete(listener);
};

export const useSession = () => useSyncExternalStore(subscribe, () => session);

onSignedOut(() => {
  forgetSession();
  if (session.status !== "out") set({ status: "out", why: session.status === "in" ? "ended" : "new" });
});

/** Asks the server who is signed in. The cookie itself cannot be read by this page. */
export async function loadSession() {
  if (session.status === "loading" || session.status === "in") return;
  set({ status: "loading" });
  try {
    set({ status: "in", me: await api.me() });
  } catch (error) {
    if (!(error instanceof ApiError && error.status === 401)) set({ status: "error", message: messageOf(error) });
  }
}

export async function signIn(how: () => Promise<Me>) {
  set({ status: "in", me: await how() });
}

export async function signOut() {
  await api.logout();
  forgetSession();
  forgetQueues("desk:");
  set({ status: "out", why: "left" });
}

/** Where to go after signing in. An address on another site, or the sign-in page itself, is ignored. */
export function safeNext(next: string | null): string {
  const HOME = "/desk";
  if (!next?.startsWith("/")) return HOME;
  const url = new URL(next, "https://here.invalid");
  if (url.origin !== "https://here.invalid" || url.pathname.startsWith("/login")) return HOME;
  return url.pathname + url.search;
}

/** The sign-in page, with the way back to where the person is now. */
export const loginAddress = () =>
  `/login?next=${encodeURIComponent(window.location.pathname + window.location.search)}`;

export const mayAct = (me: Me) => me.role === "agent" || me.role === "admin";
export const mayChangeSettings = (me: Me) => me.role === "admin";
