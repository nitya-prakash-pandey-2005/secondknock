import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import { Link } from "wouter";
import { Disc, type Hue } from "./Disc";

export interface Fact {
  label: string;
  /** Already formatted. `null` means that there is no number yet, which is not the same as zero. */
  value: string | null;
  note: ReactNode;
  icon: LucideIcon;
  hue: Hue;
  /** Makes the card a link, and the one that stands out. */
  href?: string;
}

/** The key numbers of a page. The round icon helps to find the same one again. */
export function Facts({ facts }: { facts: Fact[] }) {
  return (
    <dl className="facts">
      {facts.map(({ label, value, note, icon, hue, href }) => {
        const content = (
          <>
            <span className="fact-value">{value ?? <span className="quiet">No data yet</span>}</span>
            <span className="fact-note">{note}</span>
          </>
        );
        return (
          <div key={label} className={href ? "fact fact-link" : "fact"}>
            <dt>
              {label} <Disc icon={icon} hue={hue} small />
            </dt>
            <dd>{href ? <Link href={href}>{content}</Link> : content}</dd>
          </div>
        );
      })}
    </dl>
  );
}
