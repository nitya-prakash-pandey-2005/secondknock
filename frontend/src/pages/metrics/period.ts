import type { Period } from "../../lib/api";
import { indianDay } from "../../lib/format";

export type Choice = "today" | "week" | "month" | "own";

const daysBefore = (day: string, days: number) => {
  const date = new Date(`${day}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() - days);
  return date.toISOString().slice(0, 10);
};

/** Both days count, in Indian time. A week is today and the six days before it. */
export function periodOf(choice: Exclude<Choice, "own">, now = new Date()): Period {
  const to = indianDay(now);
  return { from: daysBefore(to, { today: 0, week: 6, month: 29 }[choice]), to };
}

export function periodProblem({ from, to }: Period): string | undefined {
  if (!from || !to) return "Choose both dates.";
  // While a year is being typed, it is 0002 for a moment. The server knows the years from 2020 to 2099.
  if (from < "2020-01-01" || to > "2099-12-31") return "Choose dates from 2020 on.";
  if (from > to) return "The start is after the end.";
  return undefined;
}
