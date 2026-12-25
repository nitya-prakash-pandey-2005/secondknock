import { ArrowLeft, Bot, Hand, Sparkles, X } from "lucide-react";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Link } from "wouter";
import { api, ApiError, messageOf } from "../../lib/api";
import type { Detail, Me, Message } from "../../lib/contract";
import { fullTime } from "../../lib/format";
import { AUTHORS, languageLabel, lifecycleLabel, reasonLabel } from "../../lib/labels";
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
  type ChatMessage,
  Composer,
  EmptyState,
  LiveChat,
  Segmented,
  useToast,
} from "../../ui";
import { ActPanel, ToActPanel } from "./ActPanel";
import { mayReturn, newer, saidStop, turnOf, whatChanged } from "./caseState";
import { CourierRecord, CustomerFacts } from "./Facts";
import { HolderBand } from "./HolderBand";
import { Receipts } from "./Receipts";
import { Story } from "./Story";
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

/** The server stores no longer message. */
const LONGEST = 2_000;

/** Why a button did nothing, in plain words. */
interface Conflict {
  title: string;
  lines: string[];
}

const FROM = { customer: "customer", bot: "bot", human: "agent" } as const;

function toBubbles(messages: readonly Message[], waiting: ChatMessage[]): ChatMessage[] {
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
            backTo={backTo}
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
  backTo: string;
  stale: string | null;
  refresh: () => void;
  put: (detail: Detail) => void;
}

function OpenCase({ detail, me, backTo, stale, refresh, put }: OpenCaseProps) {
  const toast = useToast();
  const [view, setView] = useState<"chat" | "case">("chat");
  const [busy, setBusy] = useState(false);
  const [conflict, setConflict] = useState<Conflict | null>(null);
  const [draft, setDraft] = useDraft(`desk:draft:${me.login}:${detail.ref}`);
  const input = useRef<HTMLTextAreaElement>(null);

  const queue = queueFor<Detail>(`desk:${me.login}:${detail.ref}`, (message) => api.reply(detail.ref, message));
  const outgoing = useQueue(queue, put);
  const refused = outgoing.filter((m) => m.state === "refused").length;
  useEffect(() => {
    // The server said no, perhaps because a colleague was quicker. Show the state it decided on.
    if (refused) refresh();
  }, [refused, refresh]);

  const turn = turnOf(detail);
  const canAct = mayAct(me);
  const isStopped = saidStop(detail);
  const canWrite = turn === "mine" && canAct && !isStopped;

  // Whoever takes over wants to write. The box appears with the new state, which the answer or the
  // live stream may bring first. A takeover that did not work moves no focus, also not later.
  // A layout effect, because a plain one may run late and then undo the next press.
  const startsWriting = useRef(false);
  useLayoutEffect(() => {
    if (canWrite && startsWriting.current) {
      startsWriting.current = false;
      input.current?.focus();
    }
    if (!busy) startsWriting.current = false;
  }, [canWrite, busy]);

  const change = async (what: "takeOver" | "giveBack") => {
    if (busy) return;
    setBusy(true);
    setConflict(null);
    startsWriting.current = what === "takeOver";
    try {
      put(await api[what](detail.ref, { version: detail.version }));
    } catch (error) {
      const lost = error instanceof ApiError && error.status === 0;
      const changed = error instanceof ApiError && error.code === "changed";
      if (changed || lost) await explain(what, lost);
      else toast(messageOf(error), "alert");
    }
    setBusy(false);
  };

  /** Reads the new state and says what happened. The person decides again: nothing is repeated here. */
  const explain = async (what: "takeOver" | "giveBack", lost: boolean) => {
    const title = lost ? "The connection was lost." : "Nothing was done, because the conversation changed.";
    try {
      const fresh = await api.conversation(detail.ref);
      put(fresh);
      const isDone = what === "takeOver" ? Boolean(fresh.held_by?.me) : fresh.holder === "bot";
      // A lost answer may still have been a yes. The fresh state tells.
      if (lost && isDone) return;
      const news = whatChanged(detail, fresh);
      setConflict({ title, lines: lost ? ["Your last press did nothing. You can try again."] : news });
    } catch (error) {
      setConflict({ title, lines: [`The new state could not be loaded. ${messageOf(error)}`] });
      refresh();
    }
  };

  const editAgain = (m: Outgoing) => {
    setDraft(draft ? `${draft}\n${m.text}` : m.text);
    queue.remove(m.id);
    input.current?.focus();
  };

  const waiting = notYetShown(outgoing, detail.messages).map((m): ChatMessage => ({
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
        {m.state === "refused" && canWrite && (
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
  const canTakeOver = ["waiting", "flagged", "check", "assistant"].includes(turn);
  const action = mayReturn(detail, me) ? (
    <Button size="sm" icon={Bot} loading={busy} onClick={() => void change("giveBack")}>
      Return to the assistant
    </Button>
  ) : (
    canTakeOver && (
      <Button variant="primary" icon={Hand} loading={busy} disabled={!canAct} onClick={() => void change("takeOver")}>
        Take over
      </Button>
    )
  );

  return (
    <div className="case-open" data-view={view}>
      <header className="case-head">
        <div>
          <h2>
            {detail.customer_name ?? detail.awb} {/* The band below says it when a person is needed. */}
            {detail.lifecycle !== "handed_over" && <Badge tone={state.tone}>{state.label}</Badge>}
          </h2>
          <p>
            {[
              reasonLabel(detail.reason),
              detail.city,
              detail.brand,
              languageLabel(detail.language),
              detail.simulated && "simulated customer",
            ]
              .filter(Boolean)
              .join(", ")}{" "}
            <code>{detail.awb}</code>
          </p>
        </div>
        {/* Beside the list there is no way back, only a way out to the overview. */}
        <Link href={backTo} className="icon-button case-close" aria-label="Close this conversation">
          <X aria-hidden="true" />
        </Link>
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
                <strong>{conflict.title}</strong>
              </p>
              <ul>
                {conflict.lines.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            </div>
            <Button size="sm" onClick={() => setConflict(null)}>
              Understood
            </Button>
          </div>
        )}

        <HolderBand
          detail={detail}
          action={
            canWrite ? (
              <>
                <ToActPanel onOpen={() => setView("case")} />
                {action}
              </>
            ) : (
              action
            )
          }
        />
        {draft && canAct && !canWrite && (
          <div className="notice">
            <div>
              <p>
                <strong>Your unsent text is kept.</strong>{" "}
                {canTakeOver && !isStopped ? "It is back in the box when you take over." : "Nobody has received it."}
              </p>
              <p className="kept-text" lang={langOf(draft)}>
                {draft}
              </p>
            </div>
            <Button size="sm" variant="ghost" onClick={() => setDraft("")}>
              Delete it
            </Button>
          </div>
        )}
        {!canAct && turn !== "stopped" && turn !== "closed" && (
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
            <LiveChat
              label="Messages"
              messages={toBubbles(detail.messages, waiting)}
              before={detail.has_older_messages && "Older messages are not shown."}
            />
          )}
          {detail.suggested_reply &&
            !draft.includes(detail.suggested_reply) &&
            !isStopped &&
            (turn === "mine" || turn === "waiting" || turn === "flagged") && (
              <div className="suggestion">
                <Sparkles aria-hidden="true" />
                <div>
                  <h3>Suggested reply</h3>
                  <p lang={langOf(detail.suggested_reply)}>{detail.suggested_reply}</p>
                </div>
                {canWrite && (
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
          {isStopped && turn !== "stopped" && turn !== "closed" && (
            <p className="quiet reason">
              Nobody can write to this customer, because they said STOP.
              {canAct && turn === "mine" && " Check the courier's record, then return the conversation."}
            </p>
          )}
          {canWrite && (
            <Composer
              label="Message to the customer"
              placeholder="Write to the customer"
              value={draft}
              onChange={setDraft}
              onSend={(text) => queue.add(text)}
              longest={LONGEST}
              inputRef={input}
            />
          )}
        </div>
      </div>

      {/* It scrolls by itself, so the keyboard has to reach it even when nothing inside can be pressed. */}
      <div className="case-side" role="region" aria-label="Case and receipts" tabIndex={0}>
        {canAct && turn === "mine" && <ActPanel key={detail.ref} detail={detail} put={put} />}
        <CourierRecord shipment={detail.shipment} />
        <CustomerFacts detail={detail} masked={!canAct} />
        <Receipts receipts={detail.receipts} />
        <Story detail={detail} />
      </div>
    </div>
  );
}
