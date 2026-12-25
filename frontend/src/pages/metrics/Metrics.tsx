import { Download, RefreshCw } from "lucide-react";
import { useState } from "react";
import { AppShell } from "../../app/AppShell";
import { api, messageOf, type Period } from "../../lib/api";
import type { Me, Metrics as Numbers } from "../../lib/contract";
import { count, duration, exactRupees, percent } from "../../lib/format";
import { reasonLabel } from "../../lib/labels";
import { mayAct } from "../../lib/session";
import { useLoad } from "../../lib/useLoad";
import { AsyncView, Badge, Button, Card, EmptyState, SelectField, TextField, useToast } from "../../ui";
import { type Choice, periodOf, periodProblem } from "./period";
import "./metrics.css";

/** `null` stays `null`, so the page says that there is no data instead of showing a zero. */
const show = (value: number | null, format: (n: number) => string) => (value === null ? null : format(value));

const NoData = () => <span className="quiet">No data yet</span>;

/** Said next to the two times when simulated customers are among the cases. */
const SEEDED = "Failures that came with the courier's sandbox are left out, because their times are made up.";

const TIMES: { label: string; hint: string; value: (m: Numbers) => number | null }[] = [
  {
    label: "Time until contacted",
    hint: "From the failed delivery to our message. Half of the cases were faster.",
    value: (m) => m.median_minutes_to_first_message,
  },
  {
    label: "Time to resolve",
    hint: "From the failed delivery to the courier's confirmation. Half of the cases were faster.",
    value: (m) => m.median_minutes_to_resolve,
  },
];

const OUTCOMES: { label: string; hint: string; value: (m: Numbers) => string | null }[] = [
  {
    label: "Cases resolved",
    hint: "The courier confirmed a new attempt, a return or a stop to messages.",
    value: (m) => count(m.resolved),
  },
  {
    label: "Fixed, no day yet",
    hint: "The new address or payment is saved, but no attempt is booked. Not counted as a rescue.",
    value: (m) => count(m.fixed_without_slot),
  },
  {
    label: "Automated calls answered",
    hint: "One call for a customer who does not answer the reminder. It rings in the chat page.",
    value: (m) => (m.calls ? `${count(m.calls_answered)} of ${count(m.calls)}` : null),
  },
];

function Rescue({ numbers }: { numbers: Numbers }) {
  const { rescue_booked_rate: rate, rescue_booked: booked, contacted, includes_simulated } = numbers;
  return (
    <div className="rescue">
      <p className="rescue-label">
        Rescue booked {includes_simulated && <Badge tone="watch">Includes simulated customers</Badge>}
      </p>
      <p className="rescue-value">{show(rate, percent) ?? <NoData />}</p>
      <p>
        {count(booked)} new {booked === 1 ? "attempt" : "attempts"} confirmed by the courier, out of {count(contacted)}{" "}
        {contacted === 1 ? "customer" : "customers"} contacted.
      </p>
      <p className="quiet">
        The courier confirmed a new delivery date, and no return has replaced it. Booked is not the same as delivered:
        whether the parcel was handed over is not reported to us.
      </p>
      <dl className="rescue-times">
        {TIMES.map((t) => (
          <div key={t.label}>
            <dt>{t.label}</dt>
            <dd className="figure">{show(t.value(numbers), duration) ?? <NoData />}</dd>
            <dd className="quiet">{t.hint}</dd>
          </div>
        ))}
      </dl>
      {includes_simulated && <p className="quiet">{SEEDED}</p>}
    </div>
  );
}

function Outcomes({ numbers }: { numbers: Numbers }) {
  return (
    <dl className="outcomes">
      {OUTCOMES.map((o) => (
        <div key={o.label}>
          <dt>{o.label}</dt>
          <dd className="figure">{o.value(numbers) ?? <NoData />}</dd>
          <dd className="quiet">{o.hint}</dd>
        </div>
      ))}
    </dl>
  );
}

function ByReason({ rows }: { rows: Numbers["by_reason"] }) {
  const most = Math.max(1, ...rows.map((r) => r.contacted));
  if (!rows.some((r) => r.contacted))
    return <EmptyState title="No data yet" text="Nobody was contacted in this period." />;
  return (
    <>
      <p className="key">
        <span className="key-contacted">Contacted</span>
        <span className="key-booked">Rescue booked</span>
      </p>
      <ul className="bars" aria-label="Rescues by reason of the failed delivery">
        {rows.map((r) => (
          <li key={r.reason}>
            <p>
              <span>{reasonLabel(r.reason)}</span>
              <span>
                <strong>{count(r.rescue_booked)}</strong> of {count(r.contacted)} booked
              </span>
            </p>
            <div className="bar" aria-hidden="true">
              <span style={{ width: `${(r.contacted / most) * 100}%` }}>
                <span style={{ width: `${r.contacted ? (r.rescue_booked / r.contacted) * 100 : 0}%` }} />
              </span>
            </div>
          </li>
        ))}
      </ul>
    </>
  );
}

function Cost({ numbers }: { numbers: Numbers }) {
  const { cost_parts: parts, rescue_booked: booked, cost_per_rescue_inr: each } = numbers;
  const known = [parts.llm, parts.messages, parts.voice, parts.hosting];
  const total = known.every((n) => n !== null) ? known.reduce<number>((sum, n) => sum + Number(n), 0) : null;
  const rows: [string, number | null][] = [
    ["Language model", parts.llm],
    ["Messages, at a stated price", parts.messages],
    ["Speech in calls", parts.voice],
    ["Share of the hosting", parts.hosting],
  ];
  return (
    <>
      <p className="figure">{show(each, exactRupees) ?? <NoData />}</p>
      <dl className="cost-sum">
        {rows.map(([label, amount]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{amount === null ? "No data yet" : exactRupees(amount)}</dd>
          </div>
        ))}
        <div className="cost-total">
          <dt>Together</dt>
          <dd>{total === null ? "No data yet" : exactRupees(total)}</dd>
        </div>
        <div>
          <dt>Divided by rescues booked</dt>
          <dd>{count(booked)}</dd>
        </div>
      </dl>
    </>
  );
}

export default function Metrics({ me }: { me: Me }) {
  const toast = useToast();
  const [choice, setChoice] = useState<Choice>("week");
  const [own, setOwn] = useState<Period>(() => periodOf("week"));
  const [applied, setApplied] = useState<Period>(own);
  const [brand, setBrand] = useState("");
  const [exporting, setExporting] = useState(false);

  const problem = choice === "own" ? periodProblem(own) : undefined;
  // While the dates make no sense, the last good period stays on screen.
  const wanted = choice === "own" ? own : periodOf(choice);
  if (!problem && (wanted.from !== applied.from || wanted.to !== applied.to)) setApplied(wanted);

  const { value, refresh, refreshing, stale } = useLoad(`${applied.from} ${applied.to} ${brand}`, (signal) =>
    api.metrics(applied, brand || undefined, signal),
  );
  const brands = useLoad("brands", (signal) => api.brands(signal));
  const brandOptions = brands.value.status === "ready" ? brands.value.data.items : [];

  const save = async () => {
    setExporting(true);
    try {
      const address = URL.createObjectURL(await api.exportCsv(applied));
      const link = document.createElement("a");
      link.href = address;
      link.download = `secondknock-${applied.from}-to-${applied.to}.csv`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(address), 10_000);
    } catch (error) {
      toast(`The file was not made. ${messageOf(error)}`, "alert");
    }
    setExporting(false);
  };

  const mark = value.status === "ready" && value.data.includes_simulated && <Badge tone="watch">Simulated</Badge>;

  return (
    <AppShell
      title="Metrics"
      subtitle="How many failed deliveries are booked again, how fast, and at what cost."
      actions={
        <Button size="sm" variant="ghost" icon={RefreshCw} loading={refreshing} onClick={refresh}>
          Refresh
        </Button>
      }
    >
      <div className="stack">
        <div className="metrics-tools">
          <SelectField
            label="Period"
            value={choice}
            onChange={(value) => {
              if (value === "own") setOwn(applied);
              setChoice(value as Choice);
            }}
            options={[
              { value: "today", label: "Today" },
              { value: "week", label: "Last 7 days" },
              { value: "month", label: "Last 30 days" },
              { value: "own", label: "Own dates" },
            ]}
          />
          {choice === "own" && (
            <>
              <TextField label="From" type="date" value={own.from} onChange={(from) => setOwn({ ...own, from })} />
              <TextField
                label="To"
                type="date"
                value={own.to}
                onChange={(to) => setOwn({ ...own, to })}
                error={problem}
              />
            </>
          )}
          <SelectField
            label="Brand"
            value={brand}
            onChange={setBrand}
            options={[{ value: "", label: "All" }, ...brandOptions.map((b) => ({ value: b.id, label: b.name }))]}
          />
          <div className="metrics-export">
            <Button icon={Download} loading={exporting} disabled={!mayAct(me)} onClick={() => void save()}>
              Export all actions (CSV)
            </Button>
            <p className="field-hint">
              {mayAct(me) ? "For all brands. Without phone numbers." : "The export needs a team account."}
            </p>
          </div>
        </div>

        {stale && (
          <p className="notice" role="alert">
            These numbers may be out of date. {stale}
          </p>
        )}

        <AsyncView value={value} lines={5}>
          {(numbers) => (
            <>
              <div className="metrics-top">
                <Card tone="good">
                  <Rescue numbers={numbers} />
                </Card>
                <Card title="By reason of the failed delivery">
                  <ByReason rows={numbers.by_reason} />
                </Card>
              </div>
              <div className="metrics-more">
                <Card title="What came of the cases" actions={mark}>
                  <Outcomes numbers={numbers} />
                </Card>
                <Card title="Cost of one rescue" actions={mark}>
                  <Cost numbers={numbers} />
                </Card>
              </div>
            </>
          )}
        </AsyncView>
      </div>
    </AppShell>
  );
}
