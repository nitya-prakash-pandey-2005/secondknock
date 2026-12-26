import {
  ArrowLeft,
  Banknote,
  CalendarDays,
  ChevronRight,
  Hand,
  type LucideIcon,
  MapPin,
  MessageCircleOff,
  Undo2,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { Detail, Receipt, WriteOp } from "../../lib/contract";
import { fullTime } from "../../lib/format";
import { Button, Card } from "../../ui";
import { ActForm } from "./ActForm";
import { ORDER, outcomeOf, whyNot } from "./actions";
import { courierText, problemText, saidStop } from "./caseState";
import { ShowNumber } from "./ShowNumber";
import { ACTIONS } from "./staffWords";
import "./act.css";

interface ActPanelProps {
  detail: Detail;
  put: (detail: Detail) => void;
}

const PANEL = "act-for-the-customer";

/** On a phone the panel is not beside the chat. This button leads there. */
export function ToActPanel({ onOpen }: { onOpen: () => void }) {
  const open = () => {
    onOpen();
    requestAnimationFrame(() => document.getElementById(PANEL)?.focus());
  };
  return (
    <span className="act-open">
      <Button size="sm" onClick={open}>
        Act for the customer
      </Button>
    </span>
  );
}

type Step = { is: "choose" } | { is: "form"; op: WriteOp } | { is: "result"; op: WriteOp; decisionId: string };

const ICONS: Record<WriteOp, LucideIcon> = {
  reattempt: CalendarDays,
  address: MapPin,
  "payment-mode": Banknote,
  rto: Undo2,
  "opt-out": MessageCircleOff,
};

/** What the person who holds the conversation can do for the customer: choose, look, confirm. */
export function ActPanel({ detail, put }: ActPanelProps) {
  const [step, setStep] = useState<Step>({ is: "choose" });
  const place = useRef<HTMLDivElement>(null);
  const came = useRef<Step>(step);

  // The button that was pressed is gone, so the keyboard moves on with the panel.
  useEffect(() => {
    const before = came.current;
    came.current = step;
    if (before === step) return;
    const goal = step.is === "choose" && before.is !== "choose" ? `[data-op="${before.op}"]:enabled` : "[data-start]";
    (place.current?.querySelector<HTMLElement>(goal) ?? place.current)?.focus();
  }, [step]);

  const isStopped = saidStop(detail);
  if (isStopped && step.is !== "result") return null;
  const receipt = step.is === "result" && detail.receipts.find((r) => r.decision_id === step.decisionId);

  return (
    <Card title="Act for the customer" icon={Hand} hue="sun">
      <div className="act" id={PANEL} ref={place} tabIndex={-1}>
        {step.is === "choose" ? (
          <>
            <ul className="act-list">
              {ORDER.map((op) => (
                <Choice key={op} op={op} detail={detail} onChoose={() => setStep({ is: "form", op })} />
              ))}
            </ul>
            <ShowNumber refId={detail.ref} />
          </>
        ) : (
          <>
            <header className="act-head">
              <h3 data-start tabIndex={-1}>
                {ACTIONS[step.op]}
              </h3>
              {!isStopped && (
                <Button size="sm" variant="ghost" icon={ArrowLeft} onClick={() => setStep({ is: "choose" })}>
                  All actions
                </Button>
              )}
            </header>
            {step.is === "form" && (
              <ActForm
                op={step.op}
                detail={detail}
                put={put}
                onDone={(op, decisionId) => setStep({ is: "result", op, decisionId })}
              />
            )}
            {receipt && <Result receipt={receipt} />}
          </>
        )}
      </div>
    </Card>
  );
}

function Choice({ op, detail, onChoose }: { op: WriteOp; detail: Detail; onChoose: () => void }) {
  const Icon = ICONS[op];
  const reason = whyNot(op, detail);
  const isChange = op === "reattempt" && detail.shipment.next_attempt_date;
  return (
    <li>
      <button type="button" className="act-item" data-op={op} disabled={Boolean(reason)} onClick={onChoose}>
        <Icon aria-hidden="true" />
        <span>
          {isChange ? "Change the delivery day" : ACTIONS[op]}
          {reason && <small>{reason}</small>}
        </span>
        <ChevronRight aria-hidden="true" />
      </button>
    </li>
  );
}

/** Follows the receipt, so a late answer of the courier shows here by itself. */
function Result({ receipt }: { receipt: Receipt }) {
  const outcome = outcomeOf(receipt);
  const { title, text, tone } = RESULTS[outcome];
  const shows = courierText(receipt);
  const problem = outcome === "refused" && problemText(receipt);
  return (
    <div className={`act-result tone-${tone}`} role="status">
      <p className="act-result-title">{title}</p>
      {outcome === "confirmed" && shows && (
        <p>
          Its record shows: <strong>{shows}</strong>.
          {receipt.courier_confirmed_at && ` Confirmed at ${fullTime(receipt.courier_confirmed_at)}.`}
        </p>
      )}
      {problem && <p>{problem}.</p>}
      <p>
        {outcome === "confirmed" && receipt.op === "opt-out" ? "Nobody can write to this customer any more." : text}
      </p>
    </div>
  );
}

const RESULTS = {
  confirmed: { title: "The courier has confirmed it", text: "The customer has been told in the chat.", tone: "good" },
  waiting: {
    title: "The courier has not answered clearly yet",
    text: "We ask again with the same key, so nothing is done twice. The answer appears here by itself.",
    tone: "watch",
  },
  refused: {
    title: "The courier did not accept it",
    text: "Nothing was changed, and the customer was told nothing.",
    tone: "alert",
  },
  unclear: {
    title: "Nobody could confirm it",
    text: "The courier may or may not have done it. Check its record before you do anything else.",
    tone: "alert",
  },
} as const;
