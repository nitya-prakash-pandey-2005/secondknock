import { lazy, type ReactNode, Suspense } from "react";
import { Route, Switch } from "wouter";
import type { Me } from "../lib/contract";
import { Landing } from "../pages/landing/Landing";
import { ButtonLink, EmptyState, Skeleton, ToastProvider } from "../ui";
import { AppShell } from "./AppShell";
import { PageGuard } from "./PageGuard";
import { SignedIn } from "./SignedIn";
import { useMoveFocus } from "./useMoveFocus";

// Everything behind the landing page loads when it is opened.
const Login = lazy(() => import("../pages/login/Login"));
const Desk = lazy(() => import("../pages/desk/Desk"));
const Metrics = lazy(() => import("../pages/metrics/Metrics"));
const Quality = lazy(() => import("../pages/quality/Quality"));
const Settings = lazy(() => import("../pages/settings/Settings"));
const TryAsCustomer = lazy(() => import("../pages/try/TryAsCustomer"));
const TestChat = lazy(() => import("../pages/testchat/TestChat"));

// The build replaces DEV with `false` and then drops the import, so the gallery never ships.
const Gallery = import.meta.env.DEV ? lazy(() => import("../pages/dev/Gallery")) : null;

/**
 * The menu stays in place while the code of a screen arrives. The key makes React drop the screen
 * before: without it, that one waits hidden in the page and receives the focus meant for the new one.
 */
function Late({ title, open, children }: { title: string; open?: boolean; children: ReactNode }) {
  return (
    <Suspense
      key={title}
      fallback={
        <AppShell title={title} open={open}>
          <Skeleton lines={4} />
        </AppShell>
      }
    >
      {children}
    </Suspense>
  );
}

const desk = (title: string, page: (me: Me) => ReactNode) => (
  <SignedIn title={title}>{(me) => <Late title={title}>{page(me)}</Late>}</SignedIn>
);

export function App() {
  useMoveFocus();
  return (
    <ToastProvider>
      <PageGuard>
        <Switch>
          <Route path="/">
            <Landing />
          </Route>
          <Route path="/login">
            <Suspense fallback={<Skeleton />}>
              <Login />
            </Suspense>
          </Route>
          <Route path="/try">
            <Late title="Try as customer" open>
              <TryAsCustomer />
            </Late>
          </Route>
          <Route path="/test-chat/:id?">
            {({ id }) => (
              <Late title="Test chat" open>
                <TestChat id={id} />
              </Late>
            )}
          </Route>
          <Route path="/desk/:ref?">{({ ref }) => desk("Live desk", (me) => <Desk me={me} openRef={ref} />)}</Route>
          <Route path="/metrics">
            {desk("Metrics", (me) => (
              <Metrics me={me} />
            ))}
          </Route>
          <Route path="/quality">
            {desk("Quality", () => (
              <Quality />
            ))}
          </Route>
          <Route path="/settings">
            {desk("Settings", (me) => (
              <Settings me={me} />
            ))}
          </Route>
          {Gallery && (
            <Route path="/dev/components">
              <Suspense fallback={<Skeleton />}>
                <Gallery />
              </Suspense>
            </Route>
          )}
          <Route>
            <AppShell title="Page not found" open>
              <EmptyState
                title="There is no page at this address"
                text="The link may be old or mistyped."
                action={<ButtonLink to="/">Go to the overview</ButtonLink>}
              />
            </AppShell>
          </Route>
        </Switch>
      </PageGuard>
    </ToastProvider>
  );
}
