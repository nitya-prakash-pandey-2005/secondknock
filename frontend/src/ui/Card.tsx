import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { Disc, type Hue } from "./Disc";

interface CardProps {
  title?: string;
  icon?: LucideIcon;
  hue?: Hue;
  /** Buttons or badges on the right of the title. */
  actions?: ReactNode;
  tone?: "plain" | "good" | "watch" | "alert";
  /** Removes the inner space, for tables that reach the edges. */
  flush?: boolean;
  children: ReactNode;
}

export function Card({ title, icon, hue, actions, tone = "plain", flush = false, children }: CardProps) {
  return (
    <section className={`card card-${tone}${flush ? " card-flush" : ""}`}>
      {(title || actions) && (
        <header className="card-head">
          {icon && <Disc icon={icon} hue={hue} small />}
          {title && <h2>{title}</h2>}
          {actions && <div className="card-actions">{actions}</div>}
        </header>
      )}
      {children}
    </section>
  );
}
