import { ReceiptText } from "lucide-react";
import type { Receipt } from "../../lib/contract";
import { fullTime } from "../../lib/format";
import { errorLabel, opLabel, UNDERSTOOD, writeState } from "../../lib/labels";
import { langOf } from "../../lib/script";
import { Badge, Card } from "../../ui";
import { courierText, wantedText } from "./caseState";
import { Pairs } from "./Facts";

const PROOF: Record<string, string> = {
  answer: "Its answer to our request",
  read: "Read back from its record afterwards",
};

function ReceiptCard({ receipt }: { receipt: Receipt }) {
  const state = writeState(receipt.state);
  const wanted = wantedText(receipt);
  const proof = PROOF[String(receipt.confirmation?.proof)];
  return (
    <li className={`receipt tone-${state.tone}`}>
      <header>
        <h3>{opLabel(receipt.op)}</h3>
        <Badge tone={state.tone} dot>
          {state.label}
        </Badge>
      </header>
      <dl className="receipt-match">
        <div>
          <dt>Customer agreed to</dt>
          <dd lang={langOf(wanted)}>{wanted}</dd>
        </div>
        <div>
          <dt>Courier's record shows</dt>
          <dd>{courierText(receipt) ?? <span className="quiet">Not confirmed</span>}</dd>
        </div>
      </dl>
      {receipt.error_code && <p className="receipt-note">{errorLabel(receipt.error_code)}.</p>}
      {receipt.replayed && (
        <p className="receipt-note">
          We asked again after a lost answer. The courier knew the key and repeated its earlier answer, so nothing was
          booked twice.
        </p>
      )}
      <details>
        <summary>Evidence</summary>
        <Pairs
          rows={[
            ["Understood by", UNDERSTOOD[receipt.understood_by] ?? receipt.understood_by],
            ["Tries", receipt.attempts === 1 ? "1" : `${receipt.attempts}, all with the same key`],
            ...(proof ? [["Proof", proof] as [string, string]] : []),
            ...(receipt.confirmed_at ? [["Confirmed", fullTime(receipt.confirmed_at)] as [string, string]] : []),
            ["Key", <code>{receipt.idempotency_key}</code>],
          ]}
        />
      </details>
    </li>
  );
}

/** One customer decision, at most one courier action, with proof. */
export function Receipts({ receipts }: { receipts: Receipt[] }) {
  return (
    <Card title="Decision receipts" icon={ReceiptText}>
      {receipts.length === 0 ? (
        <p className="quiet">No decision yet. A receipt appears here after the customer says yes.</p>
      ) : (
        <ul className="receipts">
          {receipts.map((r) => (
            <ReceiptCard key={r.idempotency_key} receipt={r} />
          ))}
        </ul>
      )}
    </Card>
  );
}
