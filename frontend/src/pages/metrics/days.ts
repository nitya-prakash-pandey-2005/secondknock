import type { Period } from "../../lib/api";
import type { Metrics } from "../../lib/contract";

/** One column of the picture: a day, or some days together when the period is long. */
export interface Column {
  from: string;
  to: string;
  contacted: number;
  booked: number;
}

const MOST_COLUMNS = 62;
const DAY_MS = 86_400_000;
const time = (day: string) => Date.parse(`${day}T00:00:00Z`);
const dayOf = (ms: number) => new Date(ms).toISOString().slice(0, 10);

/** The server leaves out days on which nobody was contacted. Here they are empty places. */
export function columnsOf(rows: Metrics["by_day"], { from, to }: Period): Column[] {
  const days = Math.round((time(to) - time(from)) / DAY_MS) + 1;
  // Whole weeks, so that every column has the same weekdays in it.
  const size = days <= MOST_COLUMNS ? 1 : 7 * Math.ceil(days / 7 / MOST_COLUMNS);
  const columns = Array.from({ length: Math.ceil(days / size) }, (_, i): Column => {
    const start = time(from) + i * size * DAY_MS;
    const end = Math.min(start + (size - 1) * DAY_MS, time(to));
    return { from: dayOf(start), to: dayOf(end), contacted: 0, booked: 0 };
  });
  for (const { day, contacted, rescue_booked } of rows) {
    const column = columns[Math.floor((time(day) - time(from)) / DAY_MS / size)];
    if (!column) continue;
    column.contacted += contacted;
    column.booked += rescue_booked;
  }
  return columns;
}

/** Round numbers for the lines behind the columns, from zero to above the highest one. */
export function ticksOf(highest: number): number[] {
  const rough = Math.max(1, highest) / 3;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = Math.max(1, [1, 2, 5, 10].map((n) => n * power).find((n) => n >= rough) ?? power);
  return Array.from({ length: Math.ceil(Math.max(1, highest) / step) + 1 }, (_, i) => i * step);
}
