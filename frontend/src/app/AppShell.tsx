import { type ReactNode, useRef } from "react";
import { LayoutDashboard } from "lucide-react";
import { Link, useRoute } from "wouter";
import { AccountBar } from "./Account";
import { Brand } from "./Brand";
import { NAV, type NavItem, TABS } from "./nav";
import { ThemeToggle } from "./ThemeToggle";
import { useKeepFocus } from "./useKeepFocus";
import { usePageTitle } from "./usePageTitle";
import { useSession } from "../lib/session";
import { ButtonLink } from "../ui";

interface AppShellProps {
  title: string;
  subtitle?: string;
  /** Text of the browser tab, if it differs from the title. */
  tabTitle?: string;
  /** Buttons on the right of the page title. */
  actions?: ReactNode;
  /** The page is as tall as the window, and its parts scroll by themselves. */
  fill?: boolean;
  /** Anyone may open the page. Without a sign-in there is no menu, because it leads to staff pages. */
  open?: boolean;
  children: ReactNode;
}

function NavLink({ item, text }: { item: NavItem; text: string }) {
  // `/desk` stays marked on `/desk/some-conversation` too.
  const [active] = useRoute(`${item.to}/*?`);
  const Icon = item.icon;
  return (
    <Link href={item.to} className={item.isMain ? "is-main" : undefined} aria-current={active ? "page" : undefined}>
      <span className="nav-icon">
        <Icon aria-hidden="true" />
      </span>
      <span>{text}</span>
    </Link>
  );
}

/** A coloured rail on a desktop, a floating bar at the bottom of a phone. CSS shows one of the two. */
export function AppShell({
  title,
  subtitle,
  tabTitle = title,
  actions,
  fill = false,
  open = false,
  children,
}: AppShellProps) {
  usePageTitle(tabTitle);
  const main = useRef<HTMLElement>(null);
  useKeepFocus(main);
  const isVisitor = useSession().status !== "in" && open;
  return (
    <div className={`shell${fill ? " shell-fill" : ""}${isVisitor ? " shell-open" : ""}`}>
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      {!isVisitor && (
        <aside className="rail">
          <Brand />
          <nav aria-label="Main">
            {NAV.map((item) => (
              <NavLink key={item.to} item={item} text={item.label} />
            ))}
          </nav>
          <ThemeToggle />
          <AccountBar />
        </aside>
      )}
      <header className="phone-top">
        <Brand />
        <ThemeToggle />
        {isVisitor ? (
          <ButtonLink to="/desk" size="sm" icon={LayoutDashboard}>
            View the console
          </ButtonLink>
        ) : (
          <AccountBar />
        )}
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
      {!isVisitor && (
        <nav className="tabbar" aria-label="Main">
          {TABS.map((item) => (
            <NavLink key={item.to} item={item} text={item.tab} />
          ))}
        </nav>
      )}
    </div>
  );
}
