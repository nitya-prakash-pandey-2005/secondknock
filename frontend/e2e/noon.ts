/**
 * For these tests it is always noon in India, whatever the real hour is.
 *
 * The example cases are up to some hours old. Shortly after midnight they would be from another
 * day, the pages would rightly show a date with the time, and tests would fail at night only.
 */
const HOUR = 3_600_000;
const INDIA = Date.now() + 5.5 * HOUR;

/** The pictures for people are made on a Wednesday: no example then books the Sunday without deliveries. */
const { PICTURES, FRAMES } = process.env;
const sinceWednesday = PICTURES || FRAMES ? (new Date(INDIA).getUTCDay() + 4) % 7 : 0;

export const TO_NOON = 12 * HOUR - (INDIA % (24 * HOUR)) - sinceWednesday * 24 * HOUR;

/** The clock keeps running, from another hour. It has to stand alone: the page gets its text. */
export function moveClock(by: number) {
  globalThis.Date = new Proxy(Date, {
    construct: (real, given) => (given.length ? Reflect.construct(real, given) : new real(real.now() + by)),
    get: (real, name) => (name === "now" ? () => real.now() + by : Reflect.get(real, name)),
  });
}

// The example server runs in this process, and it has to agree with the page.
moveClock(TO_NOON);
