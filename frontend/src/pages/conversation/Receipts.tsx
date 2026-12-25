import { ReceiptText } from "lucide-react";
import type { Receipt } from "../../lib/contract";
import { fullTime } from "../../lib/format";
import { opLabel, UNDERSTOOD, writeState } from "../../lib/labels";
import { langOf } from "../../lib/script";
import { Badge, Card } from "../../ui";
import { courierText, problemText, wantedText } from "./caseState";
import { Pairs } from "./Facts";
import { basisLabel } from "./staffWords";

/** What the server writes instead of words that may hold an address or a name. */
const HIDDEN = "•••";

const PROOF: Record<string, string> = {
  answer: "Its answer to our request",
  read: "Read from its own record",
};

const triesText = (count: number) => (count === 0 ? "None" : count === 1 ? "1" : `${count}, all with the same key`);

/** Who has decided it: the customer with a yes, or somebody of the team. Never both. */
function Decided({ receipt }: { receipt: Receipt }) {
  const { staff, customer_words, customer_confirmed_at, spoken } = receipt;
  const wanted = wantedText(receipt);
  return (
    <div>
      <dt>{staff ? "Decided by your team" : "Customer agreed to"}</dt>
      <dd lang={langOf(wanted)}>{wanted}</dd>
      {staff && (
        <dd className="receipt-words">
          {staff.login}, {fullTime(staff.at)}. {basisLabel(staff.basis)}. The customer did not confirm it in the chat.
        </dd>
      )}
      {customer_words !== null && (
        <dd className="receipt-words">
          {customer_words === HIDDEN ? (
            `With ${spoken ? "spoken " : ""}words that are hidden here`
          ) : (
            <>
              {spoken ? "Said in the call:" : "With the words"} <q lang={langOf(customer_words)}>{customer_words}</q>
            </>
          )}
          {customer_confirmed_at && `, ${fullTime(customer_confirmed_at)}`}
        </dd>
      )}
    </div>
  );
}

function ReceiptCard({ receipt }: { receipt: Receipt }) {
  const state = writeState(receipt.state);
  const problem = problemText(receipt);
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
        <Decided receipt={receipt} />
        <div>
          <dt>Courier's record shows</dt>
          <dd>{courierText(receipt) ?? <span className="quiet">Not confirmed</span>}</dd>
          {receipt.courier_confirmed_at && (
            <dd className="receipt-words">Confirmed, {fullTime(receipt.courier_confirmed_at)}</dd>
          )}
        </div>
      </dl>
      {problem && <p className="receipt-note">{problem}.</p>}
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
            ["Tries", triesText(receipt.attempts)],
            ...(proof ? [["Proof", proof] as [string, string]] : []),
            ["Key", <code>{receipt.idempotency_key}</code>],
          ]}
        />
      </details>
    </li>
  );
}

/** One decision, at most one courier action, with proof. */
export function Receipts({ receipts }: { receipts: Receipt[] }) {
  return (
    <Card title="Decision receipts" icon={ReceiptText}>
      {receipts.length === 0 ? (
        <p className="quiet">
          No decision yet. A receipt appears here after the customer says yes, or when you act for them.
        </p>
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
