import { Inbox, RefreshCw, Search, SlidersHorizontal } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useLocation, useSearch } from "wouter";
import { AppShell } from "../../app/AppShell";
import { api, type ConversationFilter } from "../../lib/api";
import type { ConversationPage, Me, Summary } from "../../lib/contract";
import { shortTime } from "../../lib/format";
import {
  AUTHORS,
  handover,
  holderName,
  languageLabel,
  LANGUAGES,
  lifecycleLabel,
  LIFECYCLES,
  reasonLabel,
  REASONS,
} from "../../lib/labels";
import { type LiveState, useLive } from "../../lib/live";
import { langOf } from "../../lib/script";
import { useLoad } from "../../lib/useLoad";
import { Badge, Button, ButtonLink, FilterBar, ItemList, Segmented, TextField } from "../../ui";
import { Conversation } from "../conversation/Conversation";
import "./desk.css";

/** The filters live in the address, so a reload, a shared link and the back button keep them. */
const FILTERS = ["needs_human", "awb", "status", "reason", "language", "brand_id"] as const;
type FilterName = (typeof FILTERS)[number];
type Filters = Partial<Record<FilterName, string>>;

const readFilters = (search: string): Filters => {
  const given = new URLSearchParams(search);
  return Object.fromEntries(FILTERS.flatMap((name) => (given.get(name) ? [[name, given.get(name)]] : [])));
};
const writeFilters = (filters: Filters) => {
  const pairs = FILTERS.flatMap((name) => (filters[name] ? [[name, filters[name]] as [string, string]] : []));
  return pairs.length ? `?${new URLSearchParams(pairs)}` : "";
};

const LIVE: Record<LiveState, { tone: "good" | "watch" | "neutral"; text: string }> = {
  connecting: { tone: "neutral", text: "Connecting" },
  live: { tone: "good", text: "Live" },
  reconnecting: { tone: "watch", text: "Reconnecting" },
  crowded: { tone: "watch", text: "Slow updates: too many pages open" },
};

function Preview({ last_message: message }: Summary) {
  if (!message) return <span className="row-preview">No messages yet</span>;
  return (
    <span className="row-preview">
      {AUTHORS[message.author]}: <span lang={langOf(message.text)}>{message.text}</span>
    </span>
  );
}

/** Two customers may have the same name, and a guest sees only its first letter. */
function RowTitle({ item }: { item: Summary }) {
  if (!item.customer_name) return item.awb;
  return (
    <>
      <span lang={langOf(item.customer_name)}>{item.customer_name}</span> <span className="row-awb">{item.awb}</span>
    </>
  );
}

function RowDetail({ item }: { item: Summary }) {
  const state = lifecycleLabel(item.lifecycle);
  const held = item.holder === "human";
  const reason = item.handover_reason && handover(item.handover_reason).title;
  return (
    <>
      <span className="row-line">
        {[reasonLabel(item.reason), item.city, languageLabel(item.language)].filter(Boolean).join(", ")}
      </span>
      <Preview {...item} />
      <span className="row-badges">
        {held && (
          <Badge tone="info" dot>
            {holderName(item)} {item.held_by?.me ? "have" : "has"} it
          </Badge>
        )}
        {reason && (
          <Badge tone="alert" dot>
            {reason}
          </Badge>
        )}
        {/* The reason says more than "handed over", and the holder says more than the state. */}
        {!held && !(reason && item.lifecycle === "handed_over") && <Badge tone={state.tone}>{state.label}</Badge>}
        {item.simulated && <Badge tone="watch">Simulated</Badge>}
      </span>
    </>
  );
}

/** Waits until the typing pauses, so that not every digit is a question to the server. */
function AwbSearch({ value, onChange }: { value: string; onChange: (awb: string) => void }) {
  const [text, setText] = useState(value);
  const [applied, setApplied] = useState(value);
  if (applied !== value) {
    setApplied(value);
    if (text.trim() !== value) setText(value);
  }
  const change = useRef(onChange);
  useEffect(() => {
    change.current = onChange;
  });
  useEffect(() => {
    if (text.trim() === value) return;
    const timer = setTimeout(() => change.current(text.trim()), 350);
    return () => clearTimeout(timer);
  }, [text, value]);
  return (
    <TextField
      label="Tracking number"
      type="search"
      maxLength={40}
      value={text}
      onChange={setText}
      placeholder="Find a shipment"
    />
  );
}

export default function Desk({ me, openRef }: { me: Me; openRef?: string }) {
  const [, navigate] = useLocation();
  const filters = readFilters(useSearch());
  const search = writeFilters(filters);
  const [showFilters, setShowFilters] = useState(false);
  const [pulse, setPulse] = useState(0);

  // How many pages of the list are open. A refresh reads all of them again.
  const pages = useRef({ search, count: 1 });
  const list = useLoad<ConversationPage>(search, async (signal) => {
    if (pages.current.search !== search) pages.current = { search, count: 1 };
    const filter: ConversationFilter = filters;
    let page = await api.conversations(filter, signal);
    const items = [...page.items];
    for (let n = 1; n < pages.current.count && page.next_cursor; n += 1) {
      page = await api.conversations({ ...filter, cursor: page.next_cursor }, signal);
      items.push(...page.items);
    }
    // A conversation that moved up while we were reading is in two pages.
    const unique = [...new Map(items.map((item) => [item.ref, item])).values()];
    return { ...page, items: unique };
  });
  const brands = useLoad("brands", (signal) => api.brands(signal));

  const live = useLive((change) => {
    list.refresh();
    if (!change || change.ref === openRef) setPulse((n) => n + 1);
  });

  const filterBy = (next: Filters) =>
    navigate(`${openRef ? `/desk/${openRef}` : "/desk"}${writeFilters(next)}`, { replace: true });
  const more = () => {
    pages.current.count += 1;
    list.refresh();
  };
  /** From the first page on, because the place where we stopped may not exist any more. */
  const loadAgain = () => {
    pages.current.count = 1;
    list.refresh();
  };
  const refreshAll = () => {
    list.refresh();
    setPulse((n) => n + 1);
  };

  // On a small screen the list and the conversation take turns, and the focus goes along.
  const panel = useRef<HTMLDivElement>(null);
  const before = useRef(openRef);
  useEffect(() => {
    const previous = before.current;
    before.current = openRef;
    if (previous === openRef) return;
    const listIsHidden = panel.current?.offsetParent === null;
    if (openRef && listIsHidden) {
      window.scrollTo(0, 0);
      document.getElementById("conversation")?.focus({ preventScroll: true });
    }
    if (!openRef && previous) document.getElementById(`row-${previous}`)?.focus();
  }, [openRef]);

  const data = list.value.status === "ready" ? list.value.data : null;
  const counts = data?.counts;
  const chosen = (["status", "reason", "language", "brand_id"] as const).filter((name) => filters[name]).length;
  const isFiltered = Boolean(chosen || filters.awb || filters.needs_human);
  const brandOptions =
    brands.value.status === "ready" ? brands.value.data.items.map((b) => ({ value: b.id, label: b.name })) : [];

  return (
    <AppShell
      fill
      title="Live desk"
      tabTitle={counts?.needs_human ? `(${counts.needs_human}) Live desk` : "Live desk"}
      actions={
        <div className="live-state">
          <span role="status">
            <Badge tone={LIVE[live].tone} dot>
              {LIVE[live].text}
            </Badge>
          </span>
          <Button
            size="sm"
            variant="ghost"
            icon={RefreshCw}
            loading={list.refreshing && Boolean(data)}
            onClick={refreshAll}
          >
            Refresh
          </Button>
        </div>
      }
    >
      <div className="desk" data-open={Boolean(openRef)}>
        <div className="desk-list" ref={panel}>
          <div className="desk-tools">
            <Segmented
              label="Which conversations"
              value={filters.needs_human ? "needs" : "all"}
              onChange={(value) => filterBy({ ...filters, needs_human: value === "needs" ? "true" : undefined })}
              options={[
                { value: "all", label: "All" },
                { value: "needs", label: counts ? `Needs a person (${counts.needs_human})` : "Needs a person" },
              ]}
            />
            <Button
              size="sm"
              variant="ghost"
              icon={chosen ? SlidersHorizontal : Search}
              aria-expanded={showFilters}
              onClick={() => setShowFilters(!showFilters)}
            >
              {chosen || filters.awb ? `Filters (${chosen + (filters.awb ? 1 : 0)})` : "Filters"}
            </Button>
          </div>
          {showFilters && (
            <div className="desk-filters">
              <AwbSearch value={filters.awb ?? ""} onChange={(awb) => filterBy({ ...filters, awb })} />
              <FilterBar
                label="Filter conversations"
                filters={[
                  {
                    id: "status",
                    label: "State",
                    options: Object.entries(LIFECYCLES).map(([value, { label }]) => ({ value, label })),
                  },
                  {
                    id: "reason",
                    label: "Reason",
                    options: Object.entries(REASONS).map(([value, label]) => ({ value, label })),
                  },
                  {
                    id: "language",
                    label: "Language",
                    options: Object.entries(LANGUAGES).map(([value, { english }]) => ({ value, label: english })),
                  },
                  { id: "brand_id", label: "Brand", options: brandOptions },
                ]}
                values={filters as Record<string, string>}
                onChange={(values) =>
                  // "Clear filters" hands back an empty object, and that clears the search too.
                  filterBy(Object.keys(values).length ? values : {})
                }
              />
            </div>
          )}
          <p className="desk-counts" role="status">
            {counts && `${counts.active} active, ${counts.done} settled`}
          </p>
          {list.stale && (
            <p className="notice" role="alert">
              <span>The list may be out of date. {list.stale}</span>
              <Button size="sm" onClick={loadAgain}>
                Load again
              </Button>
            </p>
          )}
          <div className="desk-rows">
            <ItemList
              label="Conversations"
              items={list.value.status === "ready" ? { status: "ready", data: list.value.data.items } : list.value}
              itemKey={(c) => c.ref}
              title={(c) => <RowTitle item={c} />}
              detail={(c) => <RowDetail item={c} />}
              side={(c) => <time dateTime={c.updated_at}>{shortTime(c.updated_at)}</time>}
              href={(c) => `/desk/${c.ref}${search}`}
              selectedKey={openRef}
              empty={
                isFiltered
                  ? {
                      title: "No conversation matches",
                      text: "Try fewer filters.",
                      action: (
                        <Button size="sm" onClick={() => filterBy({})}>
                          Show all
                        </Button>
                      ),
                    }
                  : {
                      title: "No conversations yet",
                      text: "They appear here by themselves when a delivery fails. You can also make one.",
                      action: (
                        <ButtonLink size="sm" to="/try">
                          Try as customer
                        </ButtonLink>
                      ),
                    }
              }
            />
            {data?.next_cursor && (
              <Button onClick={more} loading={list.refreshing}>
                Show more
              </Button>
            )}
          </div>
        </div>

        <div className="desk-open">
          {openRef ? (
            <Conversation
              key={openRef}
              refId={openRef}
              me={me}
              pulse={pulse}
              backTo={`/desk${search}`}
              onChange={list.refresh}
            />
          ) : (
            <div className="desk-idle">
              <Inbox aria-hidden="true" />
              {counts?.needs_human ? (
                <>
                  <h2>
                    {counts.needs_human === 1
                      ? "1 conversation needs a person"
                      : `${counts.needs_human} conversations need a person`}
                  </h2>
                  <p>Open {counts.needs_human === 1 ? "it" : "them"} to see why, and take over.</p>
                  {!filters.needs_human && (
                    <Button variant="primary" onClick={() => filterBy({ needs_human: "true" })}>
                      {counts.needs_human === 1 ? "Show it" : "Show them"}
                    </Button>
                  )}
                </>
              ) : (
                <EmptyIdle hasCounts={Boolean(counts)} />
              )}
            </div>
          )}
        </div>
      </div>
    </AppShell>
  );
}

function EmptyIdle({ hasCounts }: { hasCounts: boolean }) {
  return (
    <>
      <h2>{hasCounts ? "Nobody is waiting for your team" : "Pick a conversation"}</h2>
      <p>Pick a conversation to read the chat, the courier's record and the decision receipts.</p>
    </>
  );
}
