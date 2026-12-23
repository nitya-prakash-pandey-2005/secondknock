import { useState } from "react";
import { count, rupees } from "../../lib/format";
import { estimateSavings, type Limits, readNumber, type SavingsInput } from "../../lib/savings";
import { Button, TextField } from "../../ui";

type Name = keyof SavingsInput;

const FIELDS: { name: Name; label: string; hint?: string; prefix?: string; suffix?: string; limits: Limits }[] = [
  { name: "orders", label: "Orders per month", limits: { max: 1_00_00_000, whole: true } },
  { name: "failedPercent", label: "Failed deliveries", suffix: "%", limits: { max: 100, whole: false } },
  { name: "returnCost", label: "Cost of one returned parcel", prefix: "₹", limits: { max: 1_00_000, whole: false } },
  {
    name: "rescuePercent",
    label: "Failed deliveries you assume are rescued",
    hint: "Your guess. We have no measured rate to offer.",
    suffix: "%",
    limits: { max: 100, whole: false },
  },
];

const EMPTY: Record<Name, string> = { orders: "", failedPercent: "", returnCost: "", rescuePercent: "" };
// Plainly round, so that nobody takes them for a result.
const ROUND_NUMBERS: Record<Name, string> = {
  orders: "10000",
  failedPercent: "10",
  returnCost: "100",
  rescuePercent: "10",
};

export function Calculator() {
  const [texts, setTexts] = useState(EMPTY);

  const read = (name: Name, limits: Limits) => readNumber(texts[name], limits);
  const values = Object.fromEntries(FIELDS.map((f) => [f.name, read(f.name, f.limits).value]));
  const complete = FIELDS.every((f) => values[f.name] !== undefined);
  const input = complete ? (values as unknown as SavingsInput) : null;

  return (
    <section id="savings">
      <h2>What would it save you?</h2>
      <p className="section-lead">Put in your own numbers. The sum is shown, so you can check it.</p>
      <div className="calculator">
        <form onSubmit={(e) => e.preventDefault()}>
          {FIELDS.map(({ name, label, hint, prefix, suffix, limits }) => (
            <TextField
              key={name}
              label={label}
              hint={hint}
              prefix={prefix}
              suffix={suffix}
              inputMode={limits.whole ? "numeric" : "decimal"}
              autoComplete="off"
              value={texts[name]}
              error={read(name, limits).error}
              onChange={(text) => setTexts({ ...texts, [name]: text })}
            />
          ))}
          <div className="calculator-buttons">
            <Button size="sm" onClick={() => setTexts(ROUND_NUMBERS)}>
              Fill in round numbers
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setTexts(EMPTY)}>
              Clear
            </Button>
          </div>
        </form>
        <div className="calculator-result" role="status">
          {input ? <Result input={input} /> : <p className="waiting">Fill in all four boxes to see the estimate.</p>}
        </div>
      </div>
    </section>
  );
}

function Result({ input }: { input: SavingsInput }) {
  const { failed, rescued, saved } = estimateSavings(input);
  return (
    <>
      <p>Estimated saving</p>
      <p className="saving">
        {rupees(saved)} <span>a month</span>
      </p>
      <dl className="sum">
        <div>
          <dt>Failed deliveries</dt>
          <dd>
            {count(input.orders)} orders × {input.failedPercent}% = <b>{count(failed)}</b>
          </dd>
        </div>
        <div>
          <dt>Rescued</dt>
          <dd>
            {count(failed)} × {input.rescuePercent}% = <b>{count(rescued)}</b>
          </dd>
        </div>
        <div>
          <dt>Saving</dt>
          <dd>
            {count(rescued)} × {rupees(input.returnCost)} = <b>{rupees(saved)}</b>
          </dd>
        </div>
      </dl>
      <p className="caveat">
        This is an estimate from the numbers you entered, not a result we measured. It counts every rescue as one return
        avoided and leaves out what the service costs, so treat it as an upper limit.
      </p>
    </>
  );
}
