import { BellOff, Bot, BotOff, Hourglass } from "lucide-react";
import type { ReactNode } from "react";
import type { Detail } from "../../lib/contract";
import { handover, opLabel, writeState } from "../../lib/labels";
import { Badge } from "../../ui";
import { type Turn, turnOf, unfinished, wantedText } from "./caseState";

const BANDS: Record<Turn, { icon: typeof Bot; title: string; text: string }> = {
  assistant: {
    icon: Bot,
    title: "The assistant is answering",
    text: "Take over to write to the customer yourself.",
  },
  waiting: {
    icon: Hourglass,
    title: "Waiting for a person",
    text: "The assistant has stopped. The customer gets no answer until you take over.",
  },
  person: {
    icon: BotOff,
    title: "The assistant is silent",
    text: "A person holds this conversation. The assistant writes nothing until it is returned.",
  },
  stopped: {
    icon: BellOff,
    title: "The customer said STOP",
    text: "Nobody may write any more: not the assistant, not a reminder, not your team.",
  },
};

/** Says at a glance who is answering this customer, and why a person is needed. */
export function HolderBand({ detail, action }: { detail: Detail; action?: ReactNode }) {
  const turn = turnOf(detail);
  const { icon: Icon, title, text } = BANDS[turn];
  const reason = detail.handover_reason ? handover(detail.handover_reason) : null;
  const open = unfinished(detail.receipts);
  return (
    <section className={`band band-${turn}`} aria-label="Who is answering">
      <div className="band-main">
        <Icon aria-hidden="true" />
        <div role="status">
          <p className="band-title">{title}</p>
          <p>{text}</p>
        </div>
        {action && turn !== "stopped" && <div className="band-action">{action}</div>}
      </div>
      {reason && (
        <p className="band-reason">
          <strong>{reason.title}.</strong> <span className="band-advice">{reason.advice}</span>{" "}
          {reason.urgent && turn === "waiting" && <Badge tone="alert">High priority</Badge>}
        </p>
      )}
      {open.map((r) => (
        <p key={r.idempotency_key} className="band-reason">
          <strong>Not finished with the courier.</strong> {opLabel(r.op)}, {wantedText(r)}:{" "}
          {writeState(r.state).label.toLowerCase()}.
        </p>
      ))}
    </section>
  );
}
