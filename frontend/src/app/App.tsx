import { lazy, Suspense } from "react";
import { Route, Switch } from "wouter";
import { Landing } from "../pages/landing/Landing";
import { ButtonLink, EmptyState, Skeleton, ToastProvider } from "../ui";
import { AppShell } from "./AppShell";
import { NotConnected } from "./NotConnected";
import { useMoveFocus } from "./useMoveFocus";

// The build replaces DEV with `false` and then drops the import, so the gallery never ships.
const Gallery = import.meta.env.DEV ? lazy(() => import("../pages/dev/Gallery")) : null;

export function App() {
  useMoveFocus();
  return (
    <ToastProvider>
      <Switch>
        <Route path="/">
          <Landing />
        </Route>
        <Route path="/try">
          <NotConnected
            title="Try as customer"
            will="You will pick a failed delivery and a language, chat as the customer, and watch the courier record change beside the chat."
          />
        </Route>
        <Route path="/desk/*?">
          <NotConnected
            title="Live desk"
            will="Your team will see every conversation here, filter the ones that need a person, and take over a chat."
          />
        </Route>
        <Route path="/metrics">
          <NotConnected
            title="Metrics"
            will="This will count customers contacted, cases resolved, deliveries booked again and the cost of each, with the formula beside every number."
          />
        </Route>
        <Route path="/quality">
          <NotConnected
            title="Quality"
            will="This will show how the assistant did on our test conversations, by language, with the size of each test."
          />
        </Route>
        <Route path="/settings">
          <NotConnected
            title="Settings"
            will="Each brand will choose its tone, its languages and which actions the assistant may take."
          />
        </Route>
        {Gallery && (
          <Route path="/dev/components">
            <Suspense fallback={<Skeleton />}>
              <Gallery />
            </Suspense>
          </Route>
        )}
        <Route>
          <AppShell title="Page not found">
            <EmptyState
              title="There is no page at this address"
              text="The link may be old or mistyped."
              action={<ButtonLink to="/">Go to the overview</ButtonLink>}
            />
          </AppShell>
        </Route>
      </Switch>
    </ToastProvider>
  );
}
