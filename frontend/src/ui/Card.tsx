import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

interface CardProps {
  title?: string;
  icon?: LucideIcon;
  /** Buttons or badges on the right of the title. */
  actions?: ReactNode;
  tone?: "plain" | "good" | "watch" | "alert";
  /** Removes the inner space, for tables that reach the edges. */
  flush?: boolean;
  children: ReactNode;
}

export function Card({ title, icon: Icon, actions, tone = "plain", flush = false, children }: CardProps) {
  return (
    <section className={`card card-${tone}${flush ? " card-flush" : ""}`}>
      {(title || actions) && (
        <header className="card-head">
          {Icon && <Icon aria-hidden="true" />}
          {title && <h2>{title}</h2>}
          {actions && <div className="card-actions">{actions}</div>}
        </header>
      )}
      {children}
    </section>
  );
}
