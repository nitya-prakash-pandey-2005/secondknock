import { Component, type ReactNode } from "react";
import { Button, EmptyState } from "../ui";

/**
 * Catches a page that breaks. The usual cause is a desk that was open during a release: the files
 * of its other screens have new names, so a reload fixes it.
 */
export class PageGuard extends Component<{ children: ReactNode }, { broken: boolean }> {
  override state = { broken: false };

  static getDerivedStateFromError() {
    return { broken: true };
  }

  override render() {
    if (!this.state.broken) return this.props.children;
    return (
      <main id="main" tabIndex={-1} role="alert" className="page-broken">
        <EmptyState
          title="This page could not be opened"
          text="SecondKnock may have been updated while it was open. Reload to get the new version."
          action={
            <Button variant="primary" onClick={() => window.location.reload()}>
              Reload the page
            </Button>
          }
        />
      </main>
    );
  }
}
