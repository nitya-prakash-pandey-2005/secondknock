import { ArrowLeft, Bot, Hand, Sparkles } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link } from "wouter";
import { api, ApiError, messageOf } from "../../lib/api";
import type { Detail, Me, Message } from "../../lib/contract";
import { fullTime } from "../../lib/format";
import { AUTHORS, eventLabel, languageLabel, lifecycleLabel, reasonLabel } from "../../lib/labels";
import { langOf } from "../../lib/script";
import { notYetShown, type Outgoing, queueFor } from "../../lib/sendQueue";
import { loginAddress, mayAct } from "../../lib/session";
import { useDraft } from "../../lib/useDraft";
import { useLoad } from "../../lib/useLoad";
import { useQueue } from "../../lib/useQueue";
import {
  AsyncView,
  Badge,
  Button,
  Card,
  type ChatMessage,
  Composer,
  EmptyState,
  LiveChat,
  Segmented,
  ready,
  Timeline,
  useToast,
} from "../../ui";
import { eventDetail, newer, turnOf, whatChanged } from "./caseState";
import { CourierRecord, CustomerFacts } from "./Facts";
import { HolderBand } from "./HolderBand";
import { Receipts } from "./Receipts";
import "./conversation.css";

interface ConversationProps {
  refId: string;
  me: Me;
  /** Grows by one whenever this conversation may have changed on the server. */
  pulse: number;
  backTo: string;
  /** Tells the list that something changed here. */
  onChange: () => void;
}

const FROM = { customer: "customer", bot: "bot", human: "agent" } as const;

function toBubbles(messages: readonly Message[], waiting: ChatMessage[]): ChatMessage[] {
  const lastOurs = messages.findLast((m) => m.author === "human")?.seq;
  const stored = messages.map((m, i): ChatMessage => ({
    id: String(m.seq),
    from: FROM[m.author],
    text: m.text,
    time: fullTime(m.at),
    status: m.seq === lastOurs ? "sent" : undefined,
    name: messages[i - 1]?.author === m.author ? undefined : AUTHORS[m.author],
  }));
  return [...stored, ...waiting];
}

export function Conversation({ refId, me, pulse, backTo, onChange }: ConversationProps) {
  const { value, stale, refresh, put } = useLoad<Detail>(refId, (signal) => api.conversation(refId, signal), newer);
  const seenPulse = useRef(pulse);
  useEffect(() => {
    if (seenPulse.current === pulse) return;
    seenPulse.current = pulse;
    refresh();
  }, [pulse, refresh]);

  return (
    <section className="case" id="conversation" aria-label="Conversation" tabIndex={-1}>
      <Link href={backTo} className="case-back">
        <ArrowLeft aria-hidden="true" />
        All conversations
      </Link>
      <AsyncView value={value} lines={6}>
        {(detail) => (
          <OpenCase
            detail={detail}
            me={me}
            stale={stale}
            refresh={refresh}
            put={(fresh) => {
              put(fresh);
              onChange();
            }}
          />
        )}
      </AsyncView>
    </section>
  );
}

interface OpenCaseProps {
  detail: Detail;
  me: Me;
  stale: string | null;
  refresh: () => void;
  put: (detail: Detail) => void;
}

function OpenCase({ detail, me, stale, refresh, put }: OpenCaseProps) {
  const toast = useToast();
  const [view, setView] = useState<"chat" | "case">("chat");
  const [busy, setBusy] = useState(false);
  const [conflict, setConflict] = useState<string[] | null>(null);
  const [draft, setDraft] = useDraft(`desk:draft:${me.login}:${detail.ref}`);
  const input = useRef<HTMLTextAreaElement>(null);

  const queue = queueFor<Detail>(`desk:${me.login}:${detail.ref}`, (text, id) => api.reply(detail.ref, text, id));
  const outgoing = useQueue(queue, put);
  const refused = outgoing.filter((m) => m.state === "refused").length;
  useEffect(() => {
    // The server said no, perhaps because a colleague was quicker. Show the state it decided on.
    if (refused) refresh();
  }, [refused, refresh]);

  const turn = turnOf(detail);
  const canAct = mayAct(me);

  const change = async (what: "takeOver" | "giveBack") => {
    if (busy) return;
    setBusy(true);
    setConflict(null);
    try {
      put(await api[what](detail.ref, detail.version));
      if (what === "takeOver") setTimeout(() => input.current?.focus());
    } catch (error) {
      const lost = error instanceof ApiError && error.status === 0;
      if (error instanceof ApiError && (error.code === "changed" || lost)) {
        try {
          const fresh = await api.conversation(detail.ref);
          put(fresh);
          const done = turnOf(fresh) === (what === "takeOver" ? "person" : "assistant");
          // A lost answer may still have been a yes. The fresh state tells.
          if (!(lost && done))
            setConflict(lost ? ["The connection was lost, and nothing was changed."] : whatChanged(detail, fresh));
        } catch (second) {
          toast(messageOf(second), "alert");
        }
      } else toast(messageOf(error), "alert");
    }
    setBusy(false);
  };

  const editAgain = (m: Outgoing) => {
    setDraft(draft ? `${draft}\n${m.text}` : m.text);
    queue.remove(m.id);
    input.current?.focus();
  };

  const newest = detail.messages.at(-1)?.seq ?? 0;
  const waiting = notYetShown(outgoing, detail.messages, "human").map((m): ChatMessage => ({
    id: m.id,
    from: "agent",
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
        {m.state === "refused" && turn === "person" && (
          <Button size="sm" onClick={() => editAgain(m)}>
            Edit
          </Button>
        )}
        <Button size="sm" variant="ghost" onClick={() => queue.remove(m.id)}>
          Remove
        </Button>
      </>
    ),
  }));

  const state = lifecycleLabel(detail.lifecycle);
  const action =
    turn === "person" ? (
      <Button size="sm" icon={Bot} loading={busy} disabled={!canAct} onClick={() => void change("giveBack")}>
        Return to the assistant
      </Button>
    ) : (
      <Button variant="primary" icon={Hand} loading={busy} disabled={!canAct} onClick={() => void change("takeOver")}>
        Take over
      </Button>
    );

  return (
    <div className="case-open" data-view={view}>
      <header className="case-head">
        <div>
          <h2>{detail.customer_name ?? detail.awb}</h2>
          <p>
            {[detail.city, detail.brand].filter(Boolean).join(", ")} <code>{detail.awb}</code>
          </p>
        </div>
        <div className="case-badges">
          <Badge tone={state.tone}>{state.label}</Badge>
          <Badge>{reasonLabel(detail.reason)}</Badge>
          <Badge>{languageLabel(detail.language)}</Badge>
          {detail.simulated && <Badge tone="watch">Simulated customer</Badge>}
        </div>
      </header>

      <div className="case-main">
        {stale && (
          <p className="notice" role="alert">
            <span>This may be out of date. {stale}</span>
            <Button size="sm" onClick={refresh}>
              Try again
            </Button>
          </p>
        )}
        {conflict && (
          <div className="notice" role="alert">
            <div>
              <p>
                <strong>Nothing was done, because the conversation changed.</strong> This is the new state:
              </p>
              <ul>
                {conflict.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            </div>
            <Button size="sm" onClick={() => setConflict(null)}>
              Understood
            </Button>
          </div>
        )}

        <HolderBand detail={detail} action={action} />
        {!canAct && turn !== "stopped" && (
          <p className="quiet reason">
            Your view cannot change anything. <Link href={loginAddress()}>Sign in with a team account</Link> to take
            over conversations and write.
          </p>
        )}

        <div className="case-switch">
          <Segmented
            label="Part of the conversation"
            value={view}
            onChange={setView}
            options={[
              { value: "chat", label: "Chat" },
              { value: "case", label: `Case and receipts (${detail.receipts.length})` },
            ]}
          />
        </div>

        <div className="case-chat">
          {detail.messages.length + waiting.length === 0 ? (
            <EmptyState title="No messages yet" text="The assistant is about to contact the customer." />
          ) : (
            <LiveChat label="Messages" messages={toBubbles(detail.messages, waiting)} />
          )}
          {detail.suggested_reply &&
            !draft.includes(detail.suggested_reply) &&
            (turn === "person" || turn === "waiting") && (
              <div className="suggestion">
                <Sparkles aria-hidden="true" />
                <div>
                  <h3>Suggested reply</h3>
                  <p lang={langOf(detail.suggested_reply)}>{detail.suggested_reply}</p>
                </div>
                {turn === "person" && canAct && (
                  <Button
                    size="sm"
                    onClick={() => {
                      setDraft(draft ? `${draft}\n${detail.suggested_reply}` : (detail.suggested_reply ?? ""));
                      input.current?.focus();
                    }}
                  >
                    Use it
                  </Button>
                )}
              </div>
            )}
          {turn === "person" && canAct && (
            <Composer
              label="Message to the customer"
              placeholder="Write to the customer"
              value={draft}
              onChange={setDraft}
              onSend={(text) => queue.add(text, newest)}
              inputRef={input}
            />
          )}
        </div>
      </div>

      <div className="case-side">
        <CourierRecord shipment={detail.shipment} />
        <CustomerFacts detail={detail} masked={!canAct} />
        <Receipts receipts={detail.receipts} />
        <Card title="Timeline">
          <Timeline
            label="Timeline"
            events={ready(
              detail.timeline.map((e) => ({
                id: String(e.seq),
                time: fullTime(e.at),
                detail: eventDetail(e.data),
                ...eventLabel(e),
              })),
            )}
          />
        </Card>
      </div>
    </div>
  );
}
