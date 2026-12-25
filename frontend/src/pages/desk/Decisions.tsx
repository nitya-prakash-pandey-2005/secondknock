import { ArrowUpRight, Check, MessageSquareText } from "lucide-react";
import { Link } from "wouter";
import type { LatestDecision, Receipt } from "../../lib/contract";
import { shortTime } from "../../lib/format";
import { languageLabel, opLabel } from "../../lib/labels";
import { langOf } from "../../lib/script";
import { courierText, wantedText } from "../conversation/caseState";

/** What the server writes instead of words that may hold an address or a name. */
const HIDDEN = "•••";

const Words = ({ text }: { text: string }) => <q lang={langOf(text)}>{text}</q>;

function Said({ decision }: { decision: LatestDecision }) {
  const yes = decision.receipts[0];
  const { asked } = decision;
  const wish = asked && asked !== HIDDEN ? asked : null;
  return (
    <div className="proof-step">
      <p className="proof-words">
        {wish ? (
          <Words text={wish} />
        ) : asked ? (
          "Private words, hidden here"
        ) : (
          yes && <Words text={yes.customer_words} />
        )}
      </p>
      <p className="proof-small">
        {asked && yes && yes.customer_words !== HIDDEN && (
          <>
            then <Words text={yes.customer_words} />,{" "}
          </>
        )}
        {yes && shortTime(yes.customer_confirmed_at)}
        {yes?.spoken && ", in a call"}
      </p>
    </div>
  );
}

const joined = (parts: (string | null)[]) => parts.filter(Boolean).join("; ");

/** "3 sec after the yes". Nothing if a clock was wrong. */
function delay({ customer_confirmed_at, courier_confirmed_at }: Receipt): string | null {
  if (!courier_confirmed_at) return null;
  const seconds = Math.round((Date.parse(courier_confirmed_at) - Date.parse(customer_confirmed_at)) / 1000);
  if (seconds < 0) return null;
  if (seconds < 1) return "at once";
  if (seconds < 120) return `${seconds} sec after the yes`;
  return seconds < 7200 ? `${Math.round(seconds / 60)} min after the yes` : null;
}

function Row({ decision }: { decision: LatestDecision }) {
  const { ref, awb, customer_name, language, simulated, receipts } = decision;
  const proof = receipts.at(-1);
  return (
    <li>
      <p className="proof-who">
        <Link href={`/desk/${ref}`}>
          <span lang={langOf(customer_name ?? "")}>{customer_name ?? awb}</span>
          <ArrowUpRight aria-hidden="true" />
        </Link>
        <span>
          {languageLabel(language)}
          {simulated && ", simulated"}
        </span>
      </p>
      <ol className="proof-route">
        <li className="proof-said">
          <span className="proof-label">The customer wrote</span>
          <Said decision={decision} />
        </li>
        <li className="proof-agreed">
          <span className="proof-label">Agreed</span>
          <div className="proof-step">
            <p>{joined(receipts.map(wantedText))}</p>
            <p className="proof-small">{joined(receipts.map((r) => opLabel(r.op)))}</p>
          </div>
        </li>
        <li className="proof-done">
          <Check aria-hidden="true" />
          <span className="proof-label">The courier's record shows</span>
          <div className="proof-step">
            <p>{joined(receipts.map(courierText)) || "Confirmed"}</p>
            <p className="proof-small">
              {proof?.courier_confirmed_at &&
                [shortTime(proof.courier_confirmed_at), delay(proof)].filter(Boolean).join(", ")}
            </p>
          </div>
        </li>
      </ol>
    </li>
  );
}

/** The newest decisions, each from the customer's own words to the proof of the courier. */
export function Decisions({ decisions }: { decisions: LatestDecision[] }) {
  return (
    <section className="decisions" aria-labelledby="decisions-title">
      <h2 id="decisions-title">Latest decisions</h2>
      {decisions.length === 0 ? (
        <p className="quiet decisions-empty">
          <MessageSquareText aria-hidden="true" />
          No decision yet. One appears here when a customer has agreed and the courier has confirmed it.
        </p>
      ) : (
        <>
          <p className="decisions-head" aria-hidden="true">
            <span>The customer wrote</span>
            <span>Agreed</span>
            <span>The courier's record shows</span>
          </p>
          <ul>
            {decisions.map((decision) => (
              <Row key={decision.receipts[0]?.decision_id ?? decision.ref} decision={decision} />
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
