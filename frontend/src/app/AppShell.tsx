import { type ReactNode, useRef } from "react";
import { Link, useRoute } from "wouter";
import { AccountBar } from "./Account";
import { Brand } from "./Brand";
import { NAV, type NavItem } from "./nav";
import { useKeepFocus } from "./useKeepFocus";
import { usePageTitle } from "./usePageTitle";

interface AppShellProps {
  title: string;
  subtitle?: string;
  /** Text of the browser tab, if it differs from the title. */
  tabTitle?: string;
  /** Buttons on the right of the page title. */
  actions?: ReactNode;
  /** The page is as tall as the window, and its parts scroll by themselves. */
  fill?: boolean;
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
export function AppShell({ title, subtitle, tabTitle = title, actions, fill = false, children }: AppShellProps) {
  usePageTitle(tabTitle);
  const main = useRef<HTMLElement>(null);
  useKeepFocus(main);
  return (
    <div className={fill ? "shell shell-fill" : "shell"}>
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
        <AccountBar />
      </aside>
      <header className="phone-top">
        <Brand />
        <AccountBar />
      </header>
      <main ref={main} id="main" tabIndex={-1}>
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
