import type { ReactNode } from "react";
import { Link, useRoute } from "wouter";
import { Brand } from "./Brand";
import { NAV, type NavItem } from "./nav";
import { usePageTitle } from "./usePageTitle";

interface AppShellProps {
  title: string;
  subtitle?: string;
  /** Buttons on the right of the page title. */
  actions?: ReactNode;
  children: ReactNode;
}

function NavLink({ item, text }: { item: NavItem; text: string }) {
  // `/desk` stays marked on `/desk/some-conversation` too.
  const [active] = useRoute(`${item.to}/*?`);
  const Icon = item.icon;
  return (
    <Link href={item.to} aria-current={active ? "page" : undefined}>
      <Icon aria-hidden="true" />
      <span>{text}</span>
    </Link>
  );
}

/** Sidebar on a desktop, tab bar at the bottom on a phone. CSS shows one of the two. */
export function AppShell({ title, subtitle, actions, children }: AppShellProps) {
  usePageTitle(title);
  return (
    <div className="shell">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <aside className="sidebar">
        <Brand />
        <nav aria-label="Main">
          {NAV.map((item) => (
            <NavLink key={item.to} item={item} text={item.label} />
          ))}
        </nav>
      </aside>
      <header className="phone-top">
        <Brand />
      </header>
      <main id="main" tabIndex={-1}>
        <header className="page-head">
          <div>
            <h1>{title}</h1>
            {subtitle && <p>{subtitle}</p>}
          </div>
          {actions && <div className="page-actions">{actions}</div>}
        </header>
        {children}
      </main>
      <nav className="tabbar" aria-label="Main">
        {NAV.map((item) => (
          <NavLink key={item.to} item={item} text={item.tab} />
        ))}
      </nav>
    </div>
  );
}
