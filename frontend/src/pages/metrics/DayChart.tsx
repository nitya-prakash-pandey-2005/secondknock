import { useState } from "react";
import type { Period } from "../../lib/api";
import type { Metrics } from "../../lib/contract";
import { count, dayAndMonth, deliveryDay } from "../../lib/format";
import { DataTable, ready } from "../../ui";
import { type Column, columnsOf, ticksOf } from "./days";

/** So few columns have room for a weekday below and their numbers above. */
const FEW = 10;

const nameOf = ({ from, to }: Column) =>
  from === to ? deliveryDay(from) : `${dayAndMonth(from)} to ${dayAndMonth(to)}`;
const inWords = (c: Column) => `${count(c.booked)} of ${count(c.contacted)}`;

/** How many customers were contacted on each day, and how many of them have a booking now. */
export function DayChart({ rows, period }: { rows: Metrics["by_day"]; period: Period }) {
  const [pointed, setPointed] = useState<number | null>(null);
  const columns = columnsOf(rows, period);
  const ticks = ticksOf(Math.max(...columns.map((c) => c.contacted)));
  const top = ticks.at(-1) ?? 1;
  const isFew = columns.length <= FEW;
  const every = isFew ? 1 : Math.ceil(columns.length / 6);
  const active = pointed === null ? undefined : columns[pointed];

  return (
    <>
      <p className="days-key" aria-hidden="true">
        <span>Contacted</span>
        <span>Booked since then</span>
      </p>
      <div className="days" data-few={isFew} aria-hidden="true" onPointerLeave={() => setPointed(null)}>
        {ticks.map((tick) => (
          <p key={tick} className="days-tick" style={{ bottom: `${(tick / top) * 100}%` }}>
            <span>{count(tick)}</span>
          </p>
        ))}
        <ol>
          {columns.map((c, i) => (
            <li key={c.from} data-off={active && active !== c} onPointerEnter={() => setPointed(i)}>
              <span className="days-column" style={{ height: `${(c.contacted / top) * 100}%` }}>
                {isFew && c.contacted > 0 && <span className="days-number">{inWords(c)}</span>}
                <span style={{ height: c.contacted ? `${(c.booked / c.contacted) * 100}%` : 0 }} />
              </span>
              {i % every === 0 && (
                <span className="days-name">
                  {isFew ? deliveryDay(c.from)?.split(" ").slice(0, 2).join(" ") : dayAndMonth(c.from)}
                </span>
              )}
            </li>
          ))}
        </ol>
      </div>
      <p className="quiet days-note">
        {active
          ? `${nameOf(active)}: ${count(active.contacted)} contacted, ${count(active.booked)} of them booked.`
          : "A booking stands at the day we wrote to the customer, so the newest days can still grow."}
      </p>
      <details className="as-table">
        <summary>Show as a table</summary>
        <DataTable
          caption="Contacted and booked by day"
          columns={[
            { key: "day", header: "Day", cell: nameOf },
            { key: "contacted", header: "Contacted", cell: (c) => count(c.contacted), align: "right" },
            { key: "booked", header: "Booked", cell: (c) => count(c.booked), align: "right" },
          ]}
          rows={ready(columns)}
          rowKey={(c) => c.from}
          empty={{ title: "No days" }}
        />
      </details>
    </>
  );
}
