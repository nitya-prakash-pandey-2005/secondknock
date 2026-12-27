import type { Message } from "../../lib/contract";
import { fullTime } from "../../lib/format";
import { AUTHORS } from "../../lib/labels";
import type { ChatMessage } from "../../ui";

const FROM = { customer: "customer", bot: "bot", human: "agent" } as const;

/** The stored messages, and below them those that are still on their way. */
export function toBubbles(messages: readonly Message[], waiting: ChatMessage[] = []): ChatMessage[] {
  const lastOurs = messages.findLast((m) => m.author === "human")?.seq;
  const stored = messages.map((m, i): ChatMessage => ({
    id: String(m.seq),
    from: FROM[m.author],
    text: m.text,
    time: m.spoken ? `${fullTime(m.at)}, in the call` : fullTime(m.at),
    status: m.seq === lastOurs ? "sent" : undefined,
    name: messages[i - 1]?.author === m.author ? undefined : AUTHORS[m.author],
  }));
  return [...stored, ...waiting];
}
