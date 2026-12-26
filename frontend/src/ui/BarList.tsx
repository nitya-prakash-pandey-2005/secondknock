import type { ReactNode } from "react";

export interface BarRow {
  key: string;
  name: string;
  /** The same numbers in words, for example "12 of 21 booked". They stand beside the bar. */
  value: ReactNode;
  /** Length of the bar, as a share of the longest one that is possible. */
  length: number;
  /** The strong part of the bar, as a share of its length. */
  part: number;
}

interface BarListProps {
  label: string;
  rows: BarRow[];
  /** What the two parts of a bar mean: the strong one, then the rest. */
  parts: [strong: string, rest: string];
  /** `booked`: lime on green, as on the desk. `right`: green, and what is missing in amber. */
  look: "booked" | "right";
}

const width = (share: number) => ({ width: `${Math.min(1, Math.max(0, share)) * 100}%` });

/** Bars with their numbers beside them. The numbers are text, so nobody needs the picture. */
export function BarList({ label, rows, parts, look }: BarListProps) {
  return (
    <div className={`bars bars-${look}`}>
      <p className="bars-key" aria-hidden="true">
        <span>{parts[0]}</span>
        <span>{parts[1]}</span>
      </p>
      <ul aria-label={label}>
        {rows.map((row) => (
          <li key={row.key}>
            <span className="bars-name">{row.name}</span>
            <span className="bars-value">{row.value}</span>
            <span className="bars-track" aria-hidden="true">
              <span className="bars-bar" style={width(row.length)}>
                {row.part > 0 && <span className="bars-part" style={width(row.part)} />}
                {row.part < 1 && <span className="bars-rest" />}
              </span>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
