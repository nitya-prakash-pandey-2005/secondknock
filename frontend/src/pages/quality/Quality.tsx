import { AppShell } from "../../app/AppShell";
import { api } from "../../lib/api";
import type { EvalRun, Tally } from "../../lib/contract";
import { count, dayAndYear, percent } from "../../lib/format";
import { inWords, languageLabel } from "../../lib/labels";
import { useLoad } from "../../lib/useLoad";
import { AsyncView, Card, DataTable, EmptyState, ready } from "../../ui";
import "./quality.css";

const share = ({ passed, total }: { passed: number; total: number }) => (total > 0 ? percent(passed / total) : null);

function Breakdown({ caption, rows, label }: { caption: string; rows: Tally[]; label: (name: string) => string }) {
  return (
    <DataTable
      caption={caption}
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

function Run({ run }: { run: EvalRun }) {
  const { by_language: languages = [], by_outcome: outcomes = [] } = run.results;
  return (
    <Card title={run.set_name}>
      <div className="run">
        <div>
          <p className="run-share">{share(run) ?? <span className="quiet">No data yet</span>}</p>
          <p>
            {count(run.passed)} of {count(run.total)} conversations ended with the right outcome.
          </p>
          <p className="quiet">
            Approach {run.approach}, code version <code>{run.code_version}</code>.{" "}
            {run.finished_at
              ? `Finished on ${dayAndYear(run.finished_at)}.`
              : "Still running, so the numbers will change."}
          </p>
        </div>
        {languages.length > 0 && <Breakdown caption="By language" rows={languages} label={languageLabel} />}
        {outcomes.length > 0 && <Breakdown caption="By expected outcome" rows={outcomes} label={inWords} />}
      </div>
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
            {data.items.map((run) => (
              <Run key={`${run.set_name} ${run.approach} ${run.code_version}`} run={run} />
            ))}
          </div>
        )}
      </AsyncView>
    </AppShell>
  );
}
