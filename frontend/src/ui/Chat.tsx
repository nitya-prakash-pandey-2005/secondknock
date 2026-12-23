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
  status?: "sending" | "failed";
}

const SENDER = { customer: "Customer", bot: "Assistant", agent: "Your team" };

/** `text` is shown exactly as typed. React escapes it, so HTML from a customer stays plain letters. */
export function ChatBubble({ from, text, time, lang, status }: Omit<ChatMessage, "id">) {
  return (
    <div className={`bubble bubble-${from}`}>
      <span className="sr-only">{SENDER[from]}: </span>
      <p lang={lang ?? langOf(text)} dir="auto">
        {text}
      </p>
      {(time || status) && (
        <p className="bubble-meta">
          {time}
          {status === "sending" && " Sending"}
          {status === "failed" && <strong> Not sent</strong>}
        </p>
      )}
    </div>
  );
}

interface ChatThreadProps {
  label: string;
  messages: Async<ChatMessage[]>;
  empty?: { title: string; text?: string };
  /** Reads new messages aloud. Use it for a running chat, not for an old one. */
  live?: boolean;
}

export function ChatThread({ label, messages, empty = { title: "No messages yet" }, live = false }: ChatThreadProps) {
  return (
    <AsyncView value={messages} isEmpty={(data) => data.length === 0} empty={<EmptyState {...empty} />}>
      {(data) => (
        <ol className="chat" aria-label={label} role={live ? "log" : undefined}>
          {data.map(({ id, ...message }) => (
            <li key={id}>
              <ChatBubble {...message} />
            </li>
          ))}
        </ol>
      )}
    </AsyncView>
  );
}
