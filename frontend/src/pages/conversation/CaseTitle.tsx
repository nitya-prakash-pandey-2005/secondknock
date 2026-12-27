import type { Detail } from "../../lib/contract";
import { languageLabel, lifecycleLabel, reasonLabel } from "../../lib/labels";
import { Badge } from "../../ui";

/** Who and what a conversation is about. `alone`: no band below says that a person is needed. */
export function CaseTitle({ detail, alone = false }: { detail: Detail; alone?: boolean }) {
  const state = lifecycleLabel(detail.lifecycle);
  return (
    <>
      <h2>
        {detail.customer_name ?? detail.awb}{" "}
        {(alone || detail.lifecycle !== "handed_over") && <Badge tone={state.tone}>{state.label}</Badge>}
      </h2>
      <p>
        {[
          reasonLabel(detail.reason),
          detail.city,
          detail.brand,
          languageLabel(detail.language),
          detail.simulated && "simulated customer",
        ]
          .filter(Boolean)
          .join(", ")}{" "}
        <code>{detail.awb}</code>
      </p>
    </>
  );
}
