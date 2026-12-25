import { RefreshCw, Search, SlidersHorizontal, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useLocation, useSearch } from "wouter";
import { AppShell } from "../../app/AppShell";
import { api, type ConversationFilter } from "../../lib/api";
import type { ConversationPage, Me, Outcome, Overview as OverviewData, Summary } from "../../lib/contract";
import { deliveryDay, shortTime } from "../../lib/format";
import {
  AUTHORS,
  handover,
  holderName,
  inWords,
  LANGUAGES,
  lifecycleLabel,
  LIFECYCLES,
  needsPerson,
  OUTCOMES,
  REASONS,
} from "../../lib/labels";
import { type LiveState, useLive } from "../../lib/live";
import { langOf } from "../../lib/script";
import { useLoad } from "../../lib/useLoad";
import { useWide } from "../../lib/useWide";
import { Badge, Button, ButtonLink, FilterBar, ItemList, Segmented, TextField, type Tone } from "../../ui";
import { Conversation } from "../conversation/Conversation";
import { Overview } from "./Overview";
import "./desk.css";

/** The filters live in the address, so a reload, a shared link and the back button keep them. */
const FILTERS = [
  ...(["needs_human", "awb", "status", "reason", "language", "brand_id"] as const),
  // These come from a picture on this page or on the metrics page.
  ...(["outcome", "disputed", "from"] as const),
] as const;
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

/** The customer's own words say more than our sentences. */
function Preview({ last_customer_message: said, last_message: ours }: Summary) {
  if (said)
    return (
      <span className="row-preview">
        <q lang={langOf(said.text)}>{said.text}</q>
      </span>
    );
  if (!ours) return <span className="row-preview">No messages yet</span>;
  return (
    <span className="row-preview row-ours">
      {AUTHORS[ours.author]}: <span lang={langOf(ours.text)}>{ours.text}</span>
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

/** What the customer was chosen for in a picture, in words. */
function pictureText({ outcome, disputed, from }: Filters): string | null {
  const since = from && deliveryDay(from);
  const parts = [
    outcome && (OUTCOMES[outcome as Outcome]?.label ?? inWords(outcome)),
    disputed && "Says that nobody came",
    since && (outcome || disputed ? `since ${since}` : `Contacted since ${since}`),
  ].filter(Boolean);
  return parts.length ? parts.join(", ") : null;
}

interface RowState {
  text: string;
  tone: Tone;
}

/** What is needed, or what came of it. Red is only for what cannot wait. */
function statesOf(item: Summary): RowState[] {
  const states: RowState[] = [];
  const held = item.holder === "human";
  if (held) states.push({ text: `${holderName(item)} ${item.held_by?.me ? "have" : "has"} it`, tone: "info" });
  if (item.handover_reason) {
    const { title, now } = handover(item.handover_reason);
    states.push({ text: title, tone: now ? "alert" : "watch" });
  }
  // The reason says more than "handed over", and the holder says more than the state.
  if (held || (item.handover_reason && item.lifecycle === "handed_over")) return states;
  const day = item.booking && deliveryDay(item.booking.day, item.booking.slot);
  const isDecided = !["open", "needs_person"].includes(item.outcome);
  if (isDecided && !(item.handover_reason && item.lifecycle === "opted_out"))
    states.push({ text: day ? `Booked, ${day}` : OUTCOMES[item.outcome].text, tone: OUTCOMES[item.outcome].tone });
  else {
    const { label, tone } = lifecycleLabel(item.lifecycle);
    states.push({ text: label, tone });
  }
  return states;
}

/** How long somebody has waited says more than when something last happened. */
function RowTime({ item }: { item: Summary }) {
  const since = item.holder === "human" ? null : item.waiting_since;
  return (
    <>
      {since && "since "}
      <time dateTime={since ?? item.updated_at}>{shortTime(since ?? item.updated_at)}</time>
    </>
  );
}

function RowDetail({ item }: { item: Summary }) {
  return (
    <>
      {statesOf(item).map(({ text, tone }) => (
        <span key={text} className={`row-state tone-${tone}`}>
          <span className="dot" aria-hidden="true" />
          <span>{text}</span>
        </span>
      ))}
      <span className="row-last">
        <Preview {...item} />
        {item.simulated && <span className="row-simulated">Simulated</span>}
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
  const wide = useWide();
  const overview = useLoad<OverviewData>("overview", (signal) => api.overview(signal));
  const brands = useLoad("brands", (signal) => api.brands(signal));

  const live = useLive((change) => {
    list.refresh();
    if (!openRef) overview.refresh();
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
    overview.refresh();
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
  const fromPicture = pictureText(filters);
  const isFiltered = Boolean(chosen || filters.awb || filters.needs_human || fromPicture);
  /** Where the screen is narrow, the overview makes room for the list that somebody asked for. */
  const showOverview = !openRef && (wide || !isFiltered);
  // Coming back from a conversation shows what has changed meanwhile.
  const refreshOverview = overview.refresh;
  const wasOpen = useRef(Boolean(openRef));
  useEffect(() => {
    if (wasOpen.current && !openRef) refreshOverview();
    wasOpen.current = Boolean(openRef);
  }, [openRef, refreshOverview]);
  const brandOptions =
    brands.value.status === "ready" ? brands.value.data.items.map((b) => ({ value: b.id, label: b.name })) : [];

  const picture = (
    <Overview
      value={overview.value}
      brief={!wide}
      chosen={filters.outcome}
      waitingHref="/desk?needs_human=true"
      hrefOf={(outcome, from) => (filters.outcome === outcome ? "/desk" : `/desk${writeFilters({ outcome, from })}`)}
    />
  );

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
        {showOverview && !wide && picture}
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
          {fromPicture && (
            <p className="desk-chosen">
              <span>{fromPicture}</span>
              <button
                type="button"
                className="icon-button"
                aria-label={`Remove this filter: ${fromPicture}`}
                onClick={() => filterBy({ ...filters, outcome: undefined, disputed: undefined, from: undefined })}
              >
                <X aria-hidden="true" />
              </button>
            </p>
          )}
          <p className="desk-counts" role="status">
            {counts && `${counts.needs_human} for your team, ${counts.active} active, ${counts.done} settled`}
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
              side={(c) => <RowTime item={c} />}
              href={(c) => `/desk/${c.ref}${search}`}
              selectedKey={openRef}
              groupOf={
                filters.needs_human || filters.outcome
                  ? undefined
                  : (c) => (needsPerson(c) ? "For your team" : "Handled by the assistant")
              }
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

        {openRef && (
          <div className="desk-open">
            <Conversation
              key={openRef}
              refId={openRef}
              me={me}
              pulse={pulse}
              backTo={`/desk${search}`}
              onChange={list.refresh}
            />
          </div>
        )}
        {showOverview && wide && picture}
      </div>
    </AppShell>
  );
}
