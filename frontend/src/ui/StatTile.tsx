import type { Async } from "./async";
import { Badge } from "./Badge";

interface StatTileProps {
  label: string;
  /** Already formatted. `null` means there is no number yet, which is not the same as zero. */
  value: Async<string | null>;
  /** How the number is worked out, or what it covers. */
  hint?: string;
  /** Marks numbers that come from simulated customers. */
  simulated?: boolean;
}

export function StatTile({ label, value, hint, simulated = false }: StatTileProps) {
  return (
    <div className="stat">
      <p className="stat-label">
        {label} {simulated && <Badge tone="watch">Simulated</Badge>}
      </p>
      {value.status === "loading" && (
        <p className="stat-value" role="status">
          <span className="sr-only">Loading {label}</span>
          <span className="skeleton-line" />
        </p>
      )}
      {value.status === "error" && (
        <p className="stat-problem" role="alert">
          {value.message}
        </p>
      )}
      {value.status === "ready" && (
        <p className="stat-value">{value.data ?? <span className="muted">No data yet</span>}</p>
      )}
      {hint && <p className="stat-hint">{hint}</p>}
    </div>
  );
}
