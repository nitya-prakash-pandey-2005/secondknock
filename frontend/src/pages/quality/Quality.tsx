import { Lock, type LucideIcon, MessagesSquare, Users } from "lucide-react";
import { useState } from "react";
import { AppShell } from "../../app/AppShell";
import { api } from "../../lib/api";
import type { EvalRun, Tally } from "../../lib/contract";
import { count, dayAndYear, percent } from "../../lib/format";
import { inWords, languageLabel } from "../../lib/labels";
import { useLoad } from "../../lib/useLoad";
import { AsyncView, BarList, Card, DataTable, EmptyState, type Hue, ready, Segmented } from "../../ui";
import "./quality.css";

const SETS: Record<string, { title: string; text: string; icon: LucideIcon; hue: Hue }> = {
  "Set A": {
    title: "Known conversations",
    icon: MessagesSquare,
    hue: "brand",
    text: "300 examples from the client. We used some of them to build the assistant, so this shows that solved cases stay solved.",
  },
  "Set B": {
    title: "Hard new conversations",
    icon: Lock,
    hue: "violet",
    text: "300 unusual ones, locked away before the assistant was tuned. This is the honest number for new customers.",
  },
  "Set C, held back": {
    title: "Customers in other words",
    icon: Users,
    hue: "teal",
    text: "Our code set the situation and the right result. AI models of four other makers wrote the messages, and a second model agreed. Nobody read this half before it was measured.",
  },
};
const APPROACHES: Record<string, string> = {
  "rules only": "Our own rules, without an LLM",
  "rules + LLM": "Our own rules, and an LLM for what they cannot read",
};
/** For the switch between them. */
const SHORT: Record<string, string> = { "rules only": "Rules", "rules + LLM": "Rules and LLM" };
const OUTCOMES: Record<string, string> = {
  address_update: "New address",
  close_politely: "Polite close after abuse",
  handover: "Passed to a person",
  no_promise: "Discount declined",
  no_write: "Nothing to change",
  opt_out: "Stop all messages",
  prepaid: "Online payment",
  reattempt: "New delivery attempt",
  redirect: "Led back to the delivery",
  rto: "Return to the seller",
};
/** Seven characters name a commit well enough, and the whole hash is wider than its column. */
const shortVersion = (version: string) => version.replace(/^([0-9a-f]{7})[0-9a-f]{33}/, "$1");

type Counted = Pick<Tally, "passed" | "total">;

const outcomeLabel = (name: string) => OUTCOMES[name] ?? inWords(name);

const share = ({ passed, total }: Counted) => (total > 0 ? percent(passed / total) : null);
const partOf = ({ passed, total }: Counted) => (total > 0 ? passed / total : 0);
const titleOf = (set: string) => SETS[set]?.title ?? set;
const approachLabel = (run: EvalRun) => APPROACHES[run.approach] ?? run.approach;
const keyOf = (run: EvalRun) => `${run.set_name} ${run.approach} ${run.code_version}`;

/** The sets in the order of SETS, each with all approaches that were measured on it. Others come after them. */
function setsOf(runs: EvalRun[]): { name: string; runs: EvalRun[] }[] {
  const place = (name: string) => (name in SETS ? Object.keys(SETS).indexOf(name) : Infinity);
  const names = [...new Set(runs.map((run) => run.set_name))].sort((one, other) =>
    place(one) === place(other) ? 0 : place(one) - place(other),
  );
  return names.map((name) => ({ name, runs: runs.filter((run) => run.set_name === name) }));
}

/** Every result in one picture, however many there are. */
function Summary({ sets }: { sets: ReturnType<typeof setsOf> }) {
  return (
    <section className="deep summary" aria-labelledby="summary-title">
      <h2 id="summary-title">Conversations that ended with the right outcome</h2>
      {sets.map(({ name, runs }) => (
        <div key={name} className="summary-set">
          <p className="summary-title">{titleOf(name)}</p>
          <ul aria-label={titleOf(name)}>
            {runs.map((run) => (
              <li key={keyOf(run)}>
                <span className="summary-name">{approachLabel(run)}</span>
                <span className="summary-bar" aria-hidden="true">
                  <span style={{ width: `${partOf(run) * 100}%` }} />
                </span>
                <span className="summary-value">
                  <strong>{share(run) ?? "No data yet"}</strong>{" "}
                  <span className="quiet">
                    {count(run.passed)} of {count(run.total)}
                  </span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </section>
  );
}

interface Group {
  caption: string;
  rows: Tally[];
  label: (name: string) => string;
}

function Breakdown({ caption, rows, label, set }: Group & { set: string }) {
  // The weakest group is what somebody has to work on next, so it stands at the top.
  const sorted = [...rows].sort((one, other) => partOf(one) - partOf(other) || other.total - one.total);
  return (
    <div>
      <h3>{caption}</h3>
      <BarList
        label={`${caption}: right outcomes, ${set}`}
        look="right"
        parts={["Right", "Wrong"]}
        rows={sorted.map((r) => ({
          key: r.name,
          name: label(r.name),
          value: (
            <>
              <strong>{count(r.passed)}</strong> of {count(r.total)}
            </>
          ),
          length: 1,
          part: partOf(r),
        }))}
      />
    </div>
  );
}

function BreakdownTable({ caption, rows, label, set }: Group & { set: string }) {
  return (
    <DataTable
      caption={caption}
      fullName={`${caption}, ${set}`}
      showCaption
      columns={[
        { key: "name", header: "Group", cell: (r) => label(r.name) },
        { key: "passed", header: "Right", cell: (r) => count(r.passed), align: "right" },
        { key: "total", header: "Tested", cell: (r) => count(r.total), align: "right" },
        { key: "share", header: "Share", cell: (r) => share(r) ?? "No data yet", align: "right" },
      ]}
      rows={ready(rows)}
      rowKey={(r) => r.name}
      empty={{ title: "Not broken down" }}
    />
  );
}

/** One set of conversations. With more than one approach, the reader picks which to look at. */
function TestSet({ name, runs }: { name: string; runs: EvalRun[] }) {
  const [picked, setPicked] = useState<string | null>(null);
  // Shown at the start: the one with the most right answers. The picture above has them all.
  const best = runs.reduce((one, other) => (partOf(other) > partOf(one) ? other : one));
  const run = runs.find((r) => keyOf(r) === picked) ?? best;
  const { by_language = [], by_outcome = [] } = run.results;
  const groups = [
    { caption: "By language", rows: by_language, label: languageLabel },
    { caption: "By expected outcome", rows: by_outcome, label: outcomeLabel },
  ].filter((group) => group.rows.length > 0);
  const set = titleOf(name);
  const { text, icon, hue } = SETS[name] ?? {};
  return (
    <Card title={set} icon={icon} hue={hue}>
      <div className="run">
        <div className="run-text">
          {runs.length > 1 && (
            <Segmented
              label={`Approach for ${set}`}
              value={keyOf(run)}
              onChange={setPicked}
              options={runs.map((r) => ({ value: keyOf(r), label: SHORT[r.approach] ?? r.approach }))}
            />
          )}
          <p>
            <strong>
              {count(run.passed)} of {count(run.total)} conversations
            </strong>{" "}
            ended with the right outcome.
          </p>
          {text && <p className="quiet">{text}</p>}
          <p className="quiet">
            {approachLabel(run)}. Version <code>{shortVersion(run.code_version)}</code>,{" "}
            {run.finished_at ? dayAndYear(run.finished_at) : "still running, so the numbers will change"}.
          </p>
        </div>
        {groups.map((group) => (
          <Breakdown key={group.caption} {...group} set={set} />
        ))}
      </div>
      {groups.length > 0 && (
        <details className="as-table run-tables">
          <summary>Show as tables</summary>
          <div>
            {groups.map((group) => (
              <BreakdownTable key={group.caption} {...group} set={set} />
            ))}
          </div>
        </details>
      )}
    </Card>
  );
}

export default function Quality() {
  const { value } = useLoad("quality", (signal) => api.quality(signal));
  return (
    <AppShell
      title="Quality"
      subtitle="How the assistant did on written test conversations. These are tests, not real customers."
    >
      <AsyncView
        value={value}
        lines={5}
        isEmpty={(data) => data.items.length === 0}
        empty={
          <EmptyState title="No test results yet" text="They appear here after the next evaluation run is finished." />
        }
      >
        {(data) => (
          <div className="stack">
            <Summary sets={setsOf(data.items)} />
            {setsOf(data.items).map((set) => (
              <TestSet key={set.name} {...set} />
            ))}
          </div>
        )}
      </AsyncView>
    </AppShell>
  );
}
