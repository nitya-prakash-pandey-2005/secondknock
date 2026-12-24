import { Check, CircleAlert, Clock } from "lucide-react";
import type { ReactNode } from "react";
import { langOf } from "../lib/script";
import { type Async, AsyncView, EmptyState } from "./async";

export interface ChatMessage {
  id: string;
  from: "customer" | "bot" | "agent";
  text: string;
  /** Already formatted, for example "14:03". */
  time?: string;
  /** Language tag. Without it, Hindi and Tamil letters are recognised from the text. */
  lang?: string;
  status?: "sending" | "sent" | "failed";
  /** Why it was not sent. */
  problem?: string;
  /** Buttons below the text, such as "Send again". */
  actions?: ReactNode;
  /** Who wrote it, in visible words. Without it, screen readers alone are told. */
  name?: string;
}

const SENDER = { customer: "Customer", bot: "Assistant", agent: "Your team" };
const STATUS = {
  sending: { icon: Clock, text: "Sending" },
  sent: { icon: Check, text: "Sent" },
  failed: { icon: CircleAlert, text: "Not sent" },
};

/** `text` is shown exactly as typed. React escapes it, so HTML from a customer stays plain letters. */
export function ChatBubble({ from, text, time, lang, status, problem, actions, name }: Omit<ChatMessage, "id">) {
  const state = status && STATUS[status];
  return (
    <div className={`bubble bubble-${from}${status === "failed" ? " bubble-failed" : ""}`}>
      {!name && <span className="sr-only">{SENDER[from]}: </span>}
      {name && <p className="bubble-name">{name}</p>}
      <p lang={lang ?? langOf(text)} dir="auto">
        {text}
      </p>
      {(time || state) && (
        <p className="bubble-meta">
          {time && <span>{time}</span>}
          {state && (
            <span className={`bubble-status status-${status}`}>
              <state.icon aria-hidden="true" />
              {state.text}
            </span>
          )}
        </p>
      )}
      {problem && <p className="bubble-problem">{problem}</p>}
      {actions && <div className="bubble-actions">{actions}</div>}
    </div>
  );
}

interface ChatThreadProps {
  label: string;
  messages: Async<ChatMessage[]>;
  empty?: { title: string; text?: string };
}

/** A conversation that is over, or an example. For one that is running, use LiveChat. */
export function ChatThread({ label, messages, empty = { title: "No messages yet" } }: ChatThreadProps) {
  return (
    <AsyncView value={messages} isEmpty={(data) => data.length === 0} empty={<EmptyState {...empty} />}>
      {(data) => <ChatList label={label} messages={data} />}
    </AsyncView>
  );
}

export function ChatList({ label, messages }: { label?: string; messages: ChatMessage[] }) {
  return (
    <ol className="chat" aria-label={label}>
      {messages.map(({ id, ...message }) => (
        <li key={id}>
          <ChatBubble {...message} />
        </li>
      ))}
    </ol>
  );
}
