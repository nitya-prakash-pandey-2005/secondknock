import { type ReactNode, useEffect } from "react";
import { Redirect } from "wouter";
import type { Me } from "../lib/contract";
import { loadSession, loginAddress, useSession } from "../lib/session";
import { ErrorState, Skeleton } from "../ui";
import { AppShell } from "./AppShell";

/** Shows a page of the desk to people who are signed in. The others come back to it after signing in. */
export function SignedIn({ title, children }: { title: string; children: (me: Me) => ReactNode }) {
  const session = useSession();
  useEffect(() => {
    if (session.status === "unknown") void loadSession();
  }, [session.status]);

  if (session.status === "in") return <>{children(session.me)}</>;
  if (session.status === "out") {
    return <Redirect to={session.why === "left" ? "/login" : loginAddress()} replace />;
  }
  return (
    <AppShell title={title}>
      {session.status === "error" ? (
        <ErrorState message={session.message} retry={() => void loadSession()} />
      ) : (
        <Skeleton lines={4} />
      )}
    </AppShell>
  );
}
