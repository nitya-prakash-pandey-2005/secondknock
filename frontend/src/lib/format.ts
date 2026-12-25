const RUPEES = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 });
const COUNT = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 1 });

export const rupees = (amount: number) => RUPEES.format(amount);
export const count = (amount: number) => COUNT.format(amount);

const EXACT_RUPEES = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", minimumFractionDigits: 2 });
const SHARE = new Intl.NumberFormat("en-IN", { style: "percent", maximumFractionDigits: 1 });

/** For costs of a few rupees, where the paise matter. */
export const exactRupees = (amount: number) => EXACT_RUPEES.format(amount);
/** Takes a share between 0 and 1. */
export const percent = (share: number) => SHARE.format(share);

// Couriers, customers and the desk are in India, so every time is Indian time on any computer.
const ZONE = { timeZone: "Asia/Kolkata" } as const;
const CLOCK = new Intl.DateTimeFormat("en-GB", { ...ZONE, hour: "2-digit", minute: "2-digit" });
const DAY = new Intl.DateTimeFormat("en-GB", { ...ZONE, day: "numeric", month: "short" });
const DAY_AND_YEAR = new Intl.DateTimeFormat("en-GB", { ...ZONE, day: "numeric", month: "short", year: "numeric" });
const SORTABLE = new Intl.DateTimeFormat("en-CA", { ...ZONE, year: "numeric", month: "2-digit", day: "2-digit" });
const WEEKDAY = new Intl.DateTimeFormat("en-GB", { timeZone: "UTC", weekday: "short" });
const MONTH = new Intl.DateTimeFormat("en-GB", { timeZone: "UTC", month: "short" });

/** The date in India as YYYY-MM-DD. */
export const indianDay = (moment: Date) => SORTABLE.format(moment);

/** "14:03" for today, "23 Dec" for another day. */
export function shortTime(iso: string, now = new Date()): string {
  const moment = new Date(iso);
  return indianDay(moment) === indianDay(now) ? CLOCK.format(moment) : DAY.format(moment);
}

/** "14:03" for today, "23 Dec, 14:03" for another day. */
export function fullTime(iso: string, now = new Date()): string {
  const moment = new Date(iso);
  const clock = CLOCK.format(moment);
  return indianDay(moment) === indianDay(now) ? clock : `${DAY.format(moment)}, ${clock}`;
}

/** "2026-12-26" becomes "26 Dec". */
export const dayAndMonth = (day: string) => DAY.format(new Date(`${day}T12:00:00+05:30`));
export const dayAndYear = (iso: string) => DAY_AND_YEAR.format(new Date(iso));

/** "2026-12-26" and "evening" become "Sat 26 Dec, evening". */
export function deliveryDay(day: string | null | undefined, slot?: string | null): string | null {
  if (!day) return null;
  const date = new Date(`${day.slice(0, 10)}T00:00:00Z`);
  if (Number.isNaN(date.getTime())) return [day, slot].filter(Boolean).join(", ");
  const text = `${WEEKDAY.format(date)} ${date.getUTCDate()} ${MONTH.format(date)}`;
  return slot ? `${text}, ${slot}` : text;
}

/** Minutes as "40 sec", "12 min" or "2 h 15 min". The server rounds to a tenth of a minute, so
 * its zero is a short time and not none. */
export function duration(minutes: number): string {
  if (minutes === 0) return "a few seconds";
  if (minutes < 1) {
    const seconds = Math.round(minutes * 60);
    if (seconds < 60) return `${seconds} sec`;
  }
  const whole = Math.round(minutes);
  if (whole < 60) return `${whole} min`;
  const rest = whole % 60;
  return rest ? `${Math.floor(whole / 60)} h ${rest} min` : `${whole / 60} h`;
}
