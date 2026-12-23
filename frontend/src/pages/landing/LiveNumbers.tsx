import { ready, StatTile } from "../../ui";

export interface LiveNumber {
  label: string;
  value: string;
  /** What is counted, and over which period. */
  hint: string;
  simulated: boolean;
}

/** Nothing at all is shown until real numbers arrive: no zeros, no placeholders. */
export function LiveNumbers({ numbers }: { numbers: LiveNumber[] | null }) {
  if (!numbers || numbers.length === 0) return null;
  return (
    <section className="live-numbers" aria-label="Live numbers">
      {numbers.map((n) => (
        <StatTile key={n.label} label={n.label} value={ready(n.value)} hint={n.hint} simulated={n.simulated} />
      ))}
    </section>
  );
}
