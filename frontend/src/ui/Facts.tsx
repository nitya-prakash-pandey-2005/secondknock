import type { ReactNode } from "react";
import { Link } from "wouter";

export interface Fact {
  label: string;
  /** Already formatted. `null` means that there is no number yet, which is not the same as zero. */
  value: string | null;
  note: ReactNode;
  /** Makes the cell a link, and the one that stands out. */
  href?: string;
}

/** The key numbers of a page in one strip, not in a box each. */
export function Facts({ facts }: { facts: Fact[] }) {
  return (
    <dl className="facts">
      {facts.map(({ label, value, note, href }) => {
        const content = (
          <>
            <span className="fact-value">{value ?? <span className="quiet">No data yet</span>}</span>
            <span className="fact-note">{note}</span>
          </>
        );
        return (
          <div key={label} className={href ? "fact fact-link" : "fact"}>
            <dt>{label}</dt>
            <dd>{href ? <Link href={href}>{content}</Link> : content}</dd>
          </div>
        );
      })}
    </dl>
  );
}
