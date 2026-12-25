import { Archive, BellOff, Bot, BotOff, Hourglass } from "lucide-react";
import type { ReactNode } from "react";
import type { Detail } from "../../lib/contract";
import { shortTime } from "../../lib/format";
import { handover, holderName, opLabel, writeState } from "../../lib/labels";
import { Badge } from "../../ui";
import { type Turn, turnOf, unfinished, wantedText } from "./caseState";

const BANDS: Record<Turn, { icon: typeof Bot; title: string; text: string }> = {
  // The name comes from the conversation.
  colleague: {
    icon: BotOff,
    title: "has this conversation. The assistant is silent.",
    text: "The person who took it over, or an admin, can return it to the assistant.",
  },
  closed: {
    icon: Archive,
    title: "This conversation is closed",
    text: "A newer one about the same parcel has replaced it, so nobody writes here any more.",
  },
  assistant: {
    icon: Bot,
    title: "The assistant is answering",
    text: "Take over to write to the customer yourself.",
  },
  waiting: {
    icon: Hourglass,
    title: "Waiting for a person",
    text: "Nobody from your team has it yet. Take over to write to the customer.",
  },
  flagged: {
    icon: Hourglass,
    title: "A person is needed, although the assistant is answering again",
    text: "The case stays open until your team has looked at it.",
  },
  check: {
    icon: BellOff,
    title: "The customer said STOP, but the case is still open",
    text: "Take over, check the courier's record, and return the conversation. That closes the case.",
  },
  mine: {
    icon: BotOff,
    title: "You have this conversation. The assistant is silent.",
    text: "It writes nothing until you return the conversation.",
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
  const isHeld = turn === "mine" || turn === "colleague";
  const isWaiting = turn === "waiting" || turn === "flagged" || turn === "check";
  const look = isHeld ? "person" : isWaiting ? (reason?.now ? "now" : "waiting") : turn;
  // The reason and its advice say more than the general sentence.
  const isTold = Boolean(reason) && (turn === "waiting" || turn === "flagged");
  return (
    <section className={`band band-${look}`} aria-label="Who is answering">
      <Icon aria-hidden="true" />
      <div className="band-words">
        <div role="status">
          <p className="band-title">
            {turn === "colleague" && `${holderName(detail)} `}
            {title}
            {turn === "waiting" && detail.waiting_since && ` since ${shortTime(detail.waiting_since)}`}
          </p>
          {!isTold && <p className="band-text">{text}</p>}
        </div>
        {reason && (
          <p>
            <strong>{reason.title}.</strong> <span className="band-advice">{reason.advice}</span>{" "}
            {reason.urgent && isWaiting && <Badge tone={reason.now ? "alert" : "watch"}>High priority</Badge>}
          </p>
        )}
        {open.map((r) => (
          <p key={r.idempotency_key}>
            <strong>Not finished with the courier.</strong> {opLabel(r.op)}, {wantedText(r)}:{" "}
            {writeState(r.state).label.toLowerCase()}.
          </p>
        ))}
      </div>
      {action && <div className="band-action">{action}</div>}
    </section>
  );
}
