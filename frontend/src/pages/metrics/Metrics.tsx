import {
  BadgeCheck,
  ChartColumn,
  Download,
  IndianRupee,
  Languages,
  MapPin,
  PackageX,
  PhoneCall,
  RefreshCw,
  Timer,
  UserRoundX,
  Zap,
} from "lucide-react";
import { useState } from "react";
import { AppShell } from "../../app/AppShell";
import { api, messageOf, type Period } from "../../lib/api";
import type { Me, Metrics as Numbers } from "../../lib/contract";
import { count, duration, exactRupees, percent } from "../../lib/format";
import { languageLabel, reasonLabel } from "../../lib/labels";
import { mayAct } from "../../lib/session";
import { useLoad } from "../../lib/useLoad";
import {
  AsyncView,
  Badge,
  BarList,
  Button,
  ButtonLink,
  Card,
  EmptyState,
  type Fact,
  Facts,
  SelectField,
  TextField,
  useToast,
} from "../../ui";
import { DayChart } from "./DayChart";
import { type Choice, periodOf, periodProblem } from "./period";
import "./metrics.css";

/** `null` stays `null`, so the page says that there is no data instead of showing a zero. */
const show = (value: number | null, format: (n: number) => string) => (value === null ? null : format(value));

const NoData = () => <span className="quiet">No data yet</span>;

/** Said next to the two times when simulated customers are among the cases. */
const SEEDED =
  "In the two times, failures that came with the courier's sandbox are left out, because their times are made up.";

/** From everybody who was contacted down to a booking. Each bar is a part of the one above, so
 * what the team booked without a yes in the chat is not in it. */
function Funnel({ numbers }: { numbers: Numbers }) {
  const { contacted, answered, agreed, rescue_booked, rescue_by_team } = numbers;
  const steps: [string, number][] = [
    ["Contacted", contacted],
    ["Answered", answered],
    ["Said yes to a change", agreed],
    ["Booked after that yes", rescue_booked - rescue_by_team],
  ];
  return (
    <div className="funnel">
      <dl>
        {steps.map(([name, people], i) => {
          const before = steps[i - 1]?.[1];
          return (
            <div key={name}>
              <dt>{name}</dt>
              <dd>
                <span className="funnel-bar" style={{ width: `${(people / contacted) * 100}%` }} aria-hidden="true" />
                <strong>{count(people)}</strong>
                {Boolean(before) && <span className="quiet">{percent(people / (before ?? 1))}</span>}
              </dd>
            </div>
          );
        })}
      </dl>
      <p className="quiet">Each percentage is a share of the step above it.</p>
    </div>
  );
}

function Rescue({ numbers }: { numbers: Numbers }) {
  const { rescue_booked_rate: rate, rescue_booked: booked, contacted, includes_simulated } = numbers;
  const byTeam = numbers.rescue_by_team;
  return (
    <section className="deep rescue" aria-labelledby="rescue-title">
      <div>
        <h2 id="rescue-title">Rescue booked {includes_simulated && <Badge>Includes simulated customers</Badge>}</h2>
        <p className="rescue-value word">{show(rate, percent) ?? <NoData />}</p>
        <p>
          {count(booked)} new {booked === 1 ? "attempt" : "attempts"} confirmed by the courier, out of{" "}
          {count(contacted)} {contacted === 1 ? "customer" : "customers"} contacted.
          {byTeam > 0 &&
            ` Your team booked ${count(byTeam)} of them, the assistant the other ${count(booked - byTeam)}.`}
        </p>
        <p className="quiet">
          The courier confirmed a new delivery date, and no return has replaced it. Booked is not the same as delivered:
          whether the parcel was handed over is not reported to us.
        </p>
      </div>
      {contacted > 0 && <Funnel numbers={numbers} />}
    </section>
  );
}

/** The client asked for the first message within 30 minutes. */
const inTime = (share: number | null) => (share === null ? "" : `, and ${percent(share)} took 30 minutes or less`);

const factsOf = (m: Numbers): Fact[] => [
  {
    label: "Time until contacted",
    icon: Zap,
    hue: "sun",
    value: show(m.median_minutes_to_first_message, duration),
    note: `From the failed delivery to our message. Half of the cases were faster${inTime(m.within_30_minutes_rate)}.`,
  },
  {
    label: "Time to resolve",
    icon: Timer,
    hue: "violet",
    value: show(m.median_minutes_to_resolve, duration),
    note: "From the failed delivery to the courier's confirmation. Half of the cases were faster.",
  },
  {
    label: "Cases resolved",
    icon: BadgeCheck,
    hue: "green",
    value: count(m.resolved),
    note: "The courier confirmed a new attempt, a return or a stop to messages.",
  },
  {
    label: "Fixed, no day yet",
    icon: MapPin,
    hue: "coral",
    value: count(m.fixed_without_slot),
    note: "The new address or payment is saved, but no attempt is booked. Not counted as a rescue.",
  },
  {
    label: "Automated calls answered",
    icon: PhoneCall,
    hue: "teal",
    value: m.calls ? `${count(m.calls_answered)} of ${count(m.calls)}` : null,
    note: "One call for a customer who does not answer the reminder. It rings in the chat page.",
  },
];

interface Group {
  key: string;
  name: string;
  contacted: number;
  rescue_booked: number;
}

function Booked({ label, groups }: { label: string; groups: Group[] }) {
  const most = Math.max(1, ...groups.map((g) => g.contacted));
  return (
    <BarList
      label={label}
      look="booked"
      parts={["Booked", "Contacted, not booked"]}
      rows={groups.map((g) => ({
        key: g.key,
        name: g.name,
        value: (
          <>
            <strong>{count(g.rescue_booked)}</strong> of {count(g.contacted)} booked
          </>
        ),
        length: g.contacted / most,
        part: g.contacted ? g.rescue_booked / g.contacted : 0,
      }))}
    />
  );
}

/** Attempts that the courier reported and the customer denies. The desk has every one of them. */
function Disputed({ numbers, href }: { numbers: Numbers; href: string | null }) {
  const { disputed, contacted, by_reason } = numbers;
  const reported = by_reason.filter((r) => r.disputed > 0);
  if (disputed === 0) return <p>No customer said so in this period.</p>;
  return (
    <div className="disputed">
      <p>
        <strong className="figure">{count(disputed)}</strong> of {count(contacted)}{" "}
        {contacted === 1 ? "customer" : "customers"} {disputed === 1 ? "says" : "say"} that nobody came or called.
      </p>
      <p>
        This is the customer's word and no proof. If it is true, the courier reported a visit that did not take place,
        and somebody paid for it. Compare these with the driver's record.
      </p>
      <dl className="cost-sum">
        {reported.map((r) => (
          <div key={r.reason}>
            <dt>The courier's reason: {reasonLabel(r.reason).toLowerCase()}</dt>
            <dd>
              {count(r.disputed)} of {count(r.contacted)}
            </dd>
          </div>
        ))}
      </dl>
      {href && (
        <ButtonLink size="sm" to={href}>
          {disputed === 1 ? "Read this conversation" : "Read these conversations"}
        </ButtonLink>
      )}
    </div>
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

  /** The desk can look back to a day, but not up to one. */
  const disputedOnDesk =
    applied.to === periodOf("today").to
      ? `/desk?${new URLSearchParams({ disputed: "true", from: applied.from, ...(brand && { brand_id: brand }) })}`
      : null;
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
              <Rescue numbers={numbers} />
              <Facts facts={factsOf(numbers)} />
              {numbers.includes_simulated && <p className="quiet metrics-note">{SEEDED}</p>}
              {numbers.contacted > 0 ? (
                <div className="metrics-top">
                  <Card title="Contacted and booked, day by day" icon={ChartColumn} actions={mark}>
                    <DayChart rows={numbers.by_day} period={applied} />
                  </Card>
                  <Card title="Visits that customers dispute" icon={UserRoundX} hue="coral" actions={mark}>
                    <Disputed numbers={numbers} href={disputedOnDesk} />
                  </Card>
                </div>
              ) : (
                <Card>
                  <EmptyState title="No data yet" text="Nobody was contacted in this period." />
                </Card>
              )}
              <div className="metrics-more">
                {numbers.contacted > 0 && (
                  <>
                    <Card title="By reason of the failed delivery" icon={PackageX} hue="sun">
                      <Booked
                        label="Rescues by reason of the failed delivery"
                        groups={numbers.by_reason.map((r) => ({ ...r, key: r.reason, name: reasonLabel(r.reason) }))}
                      />
                    </Card>
                    <Card title="By language of the customer" icon={Languages} hue="violet">
                      <Booked
                        label="Rescues by language of the customer"
                        groups={numbers.by_language.map((r) => ({
                          ...r,
                          key: r.language,
                          name: languageLabel(r.language),
                        }))}
                      />
                    </Card>
                  </>
                )}
                <Card title="Cost of one rescue" icon={IndianRupee} hue="pink" actions={mark}>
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
