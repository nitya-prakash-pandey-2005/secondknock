import { LayoutDashboard, Package, RotateCcw } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api } from "../../lib/api";
import type { Chat, Courier, Language } from "../../lib/contract";
import { deliveryDay, fullTime } from "../../lib/format";
import { shipmentStatus } from "../../lib/labels";
import { notYetShown, queueFor } from "../../lib/sendQueue";
import { useDraft } from "../../lib/useDraft";
import { useLoad } from "../../lib/useLoad";
import { useQueue } from "../../lib/useQueue";
import { AsyncView, Badge, Button, ButtonLink, type ChatMessage, Composer, EmptyState, LiveChat } from "../../ui";
import { changedParts, newerChat, WORDS_TO_TRY } from "./chatState";

/** A person at the desk may write at any time, and nothing announces it to the customer's page. */
const LOOK_AGAIN_MS = 4_000;
const SLOW_AFTER_MS = 5_000;
const LONG_TEXT = 500;

const NAMES = { customer: undefined, bot: "Automated assistant", human: "Person from the delivery team" };
const FROM = { customer: "customer", bot: "bot", human: "agent" } as const;

interface CustomerChatProps {
  id: string;
  language: Language;
  /** The answer that started the conversation. Missing after a reload. */
  start: Chat | null;
  onStartOver: () => void;
}

export function CustomerChat({ id, language, start, onStartOver }: CustomerChatProps) {
  const first = useRef(start);
  const { value, refresh, put, stale } = useLoad<Chat>(
    id,
    async (signal) => {
      const known = first.current;
      first.current = null;
      return known ?? api.chat(id, signal);
    },
    newerChat,
  );

  useEffect(() => {
    const timer = setInterval(() => document.visibilityState === "visible" && refresh(), LOOK_AGAIN_MS);
    return () => clearInterval(timer);
  }, [refresh]);

  if (value.status === "error")
    return (
      <EmptyState
        title="This conversation could not be opened"
        text={value.message}
        action={
          <div className="try-actions">
            <Button onClick={value.retry}>Try again</Button>
            <Button variant="primary" onClick={onStartOver}>
              Start a new one
            </Button>
          </div>
        }
      />
    );
  return (
    <AsyncView value={value} lines={5}>
      {(chat) => <OpenChat chat={chat} language={language} put={put} stale={stale} onStartOver={onStartOver} />}
    </AsyncView>
  );
}

interface OpenChatProps {
  chat: Chat;
  language: Language;
  put: (chat: Chat) => void;
  stale: string | null;
  onStartOver: () => void;
}

function OpenChat({ chat, language, put, stale, onStartOver }: OpenChatProps) {
  const [draft, setDraft] = useDraft(`try:draft:${chat.id}`);
  const queue = queueFor<Chat>(`try:${chat.id}`, (text, id) => api.say(chat.id, text, id));
  const outgoing = useQueue(queue, put);
  const isSending = outgoing.some((m) => m.state === "sending");
  const [slowSince, setSlowSince] = useState(false);
  useEffect(() => {
    if (!isSending) return;
    const timer = setTimeout(() => setSlowSince(true), SLOW_AFTER_MS);
    return () => {
      clearTimeout(timer);
      setSlowSince(false);
    };
  }, [isSending]);

  const lastMine = chat.messages.findLast((m) => m.author === "customer")?.seq;
  const messages: ChatMessage[] = [
    ...chat.messages.map((m, i): ChatMessage => ({
      id: String(m.seq),
      from: FROM[m.author],
      text: m.text,
      time: fullTime(m.at),
      status: m.seq === lastMine ? "sent" : undefined,
      name: chat.messages[i - 1]?.author === m.author ? undefined : NAMES[m.author],
    })),
    ...notYetShown(outgoing, chat.messages, "customer").map((m): ChatMessage => ({
      id: m.id,
      from: "customer",
      text: m.text,
      status: m.state === "sending" ? "sending" : "failed",
      problem: m.problem,
      actions: m.state !== "sending" && (
        <>
          {m.state === "failed" && (
            <Button size="sm" onClick={() => queue.retry()}>
              Send again
            </Button>
          )}
          <Button size="sm" variant="ghost" onClick={() => queue.remove(m.id)}>
            Remove
          </Button>
        </>
      ),
    })),
  ];

  return (
    <div className="try">
      <section className="phone" aria-label="Your chat">
        <header className="phone-head">
          <span className="phone-face" aria-hidden="true">
            <Package />
          </span>
          <div>
            <h2>Your parcel</h2>
            <p>Automated assistant</p>
          </div>
          <Button size="sm" variant="ghost" icon={RotateCcw} onClick={onStartOver}>
            Start over
          </Button>
        </header>
        <LiveChat label="Your chat" messages={messages}>
          {isSending && (
            <p className="writing" role="status">
              <span className="dots" aria-hidden="true">
                <i />
                <i />
                <i />
              </span>
              {slowSince ? "The answer comes after the courier has replied" : "Waiting for an answer"}
            </p>
          )}
        </LiveChat>
        {stale && !isSending && (
          <p className="field-error" role="status">
            No connection. New messages appear when it is back.
          </p>
        )}
        {chat.ended ? (
          <div className="ended">
            <p>This conversation has ended. No more messages will be sent.</p>
            <Button size="sm" variant="primary" onClick={onStartOver}>
              Start another one
            </Button>
          </div>
        ) : (
          <>
            <div className="ideas" role="group" aria-label="Ideas for an answer">
              {WORDS_TO_TRY[language].map((words) => (
                <button key={words} type="button" onClick={() => setDraft(words)}>
                  {words}
                </button>
              ))}
            </div>
            <Composer
              label="Your message"
              placeholder="Write a message"
              value={draft}
              onChange={setDraft}
              onSend={(text) => queue.add(text, chat.messages.at(-1)?.seq ?? 0)}
              hint={draft.length > LONG_TEXT ? "This is long. The assistant may ask for a shorter message." : undefined}
            />
          </>
        )}
      </section>
      <CourierView awb={chat.awb} courier={chat.courier} />
    </div>
  );
}

/** The other side of the same moment: what the courier's system says about this parcel. */
function CourierView({ awb, courier }: { awb: string; courier: Courier }) {
  const [shown, setShown] = useState(courier);
  const [changed, setChanged] = useState<ReadonlySet<string>>(new Set());
  if (shown !== courier) {
    const parts = changedParts(shown, courier);
    setShown(courier);
    if (parts.length) setChanged(new Set(parts));
  }
  const status = shipmentStatus(courier.status);
  const day = deliveryDay(courier.next_attempt_date, courier.next_attempt_slot);
  const rows = [
    { id: "status", label: "Status", value: <Badge tone={status.tone}>{status.label}</Badge> },
    { id: "next", label: "Next attempt", value: day ?? "Not booked" },
    {
      id: "opted_out",
      label: "Messages",
      value: courier.opted_out ? "Stopped by the customer" : "Allowed",
      quiet: !courier.opted_out,
    },
  ];
  return (
    <section className="courier" aria-labelledby="courier-title">
      <h2 id="courier-title">What the courier sees</h2>
      <p className="quiet courier-note">
        Read from the courier's test system. It changes after you say yes and the courier has confirmed.
      </p>
      <dl aria-live="polite">
        {rows.map((r) => (
          <div key={r.id} data-quiet={r.quiet} data-changed={changed.has(r.id)}>
            <dt>{r.label}</dt>
            <dd>
              {r.value} {changed.has(r.id) && <Badge tone="info">Updated</Badge>}
            </dd>
          </div>
        ))}
      </dl>
      <p className="courier-awb">
        Tracking number <code>{awb}</code>
      </p>
      <div className="courier-desk">
        <p>See the same conversation as the team that runs the deliveries. Your chat stays open here.</p>
        <ButtonLink to={`/desk?awb=${encodeURIComponent(awb)}`} icon={LayoutDashboard}>
          Watch it on the desk
        </ButtonLink>
      </div>
    </section>
  );
}
