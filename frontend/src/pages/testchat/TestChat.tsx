import { History, RefreshCw, Search } from "lucide-react";
import { type FormEvent, useState } from "react";
import { useLocation } from "wouter";
import { AppShell } from "../../app/AppShell";
import { api, ApiError } from "../../lib/api";
import type { Detail } from "../../lib/contract";
import { handover } from "../../lib/labels";
import { useLoad } from "../../lib/useLoad";
import { AsyncView, Button, Card, ChatThread, EmptyState, ready, TextField, Timeline } from "../../ui";
import { toBubbles } from "../conversation/bubbles";
import { CaseTitle } from "../conversation/CaseTitle";
import { CourierRecord, CustomerFacts } from "../conversation/Facts";
import { Receipts } from "../conversation/Receipts";
import { entriesOf } from "../conversation/storyOf";
import "../conversation/conversation.css";
import "./testchat.css";

/**
 * A tester reads the conversation that they started through the test hooks. It belongs to their
 * courier key, so the desk does not have it. There is no list: only who knows an ID sees that one.
 */
export default function TestChat({ id }: { id?: string }) {
  return (
    <AppShell
      open
      title="Test chat"
      subtitle="Read a conversation that you started through the test hooks, the way the desk shows it to a guest."
    >
      <div className="test-chat">
        <IdForm id={id} />
        {id && <Found id={id} />}
      </div>
    </AppShell>
  );
}

function IdForm({ id = "" }: { id?: string }) {
  const [, go] = useLocation();
  const [text, setText] = useState(id);
  const [error, setError] = useState<string>();

  const open = (event: FormEvent) => {
    event.preventDefault();
    // Who copies it from the answer often takes the quotation marks along.
    const wanted = text.replace(/["'\s,]/g, "");
    setError(wanted ? undefined : "Enter the ID first.");
    if (wanted) go(`/test-chat/${encodeURIComponent(wanted)}`);
  };
  return (
    <form className="test-chat-form" onSubmit={open} noValidate>
      <TextField
        label="Conversation ID"
        hint="The conversation_id in the answer of POST /api/eval/conversations."
        value={text}
        onChange={setText}
        error={error}
        autoComplete="off"
      />
      <Button type="submit" variant="primary" icon={Search}>
        Open the conversation
      </Button>
    </form>
  );
}

/** Null: there is no such test chat. That is an answer and not a failure, so nothing to try again. */
async function read(id: string, signal: AbortSignal): Promise<Detail | null> {
  try {
    return await api.testChat(id, signal);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

function Found({ id }: { id: string }) {
  const { value, stale, refresh, refreshing } = useLoad(id, (signal) => read(id, signal));
  return (
    <AsyncView value={value} lines={6}>
      {(detail) =>
        detail ? (
          <div className="test-chat-parts">
            <header className="case-head">
              <div>
                <CaseTitle detail={detail} alone />
              </div>
              <Button size="sm" icon={RefreshCw} loading={refreshing} onClick={refresh}>
                Refresh
              </Button>
            </header>
            {stale && (
              <p className="notice" role="alert">
                This may be out of date. {stale}
              </p>
            )}
            {detail.handover_reason && (
              <p className="notice">
                <span>
                  <strong>It waits for a person.</strong> {handover(detail.handover_reason).title}.
                </span>
              </p>
            )}
            <div className="case-chat">
              {detail.has_older_messages && <p className="chat-before">Older messages are not shown.</p>}
              <ChatThread label="Messages" messages={ready(toBubbles(detail.messages))} />
            </div>
            <div className="case-side">
              <CourierRecord shipment={detail.shipment} />
              <CustomerFacts detail={detail} masked />
              <Receipts receipts={detail.receipts} />
              <Card title="Timeline" icon={History} hue="teal">
                <Timeline label="Timeline" events={ready(entriesOf(detail))} />
              </Card>
            </div>
          </div>
        ) : (
          <div role="alert">
            <EmptyState
              title="There is no test chat with this ID"
              text="Only a conversation from the test hooks opens here. Check that you copied the whole ID."
            />
          </div>
        )
      }
    </AsyncView>
  );
}
