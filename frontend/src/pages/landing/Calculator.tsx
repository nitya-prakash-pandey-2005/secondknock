import { type CSSProperties, useState } from "react";
import { count, rupees } from "../../lib/format";
import { estimateSavings, type Limits, readNumber, type SavingsInput } from "../../lib/savings";
import { Button, TextField } from "../../ui";

type Name = keyof SavingsInput;

interface CalculatorField {
  name: Name;
  label: string;
  hint: string;
  prefix?: string;
  suffix?: string;
  limits: Limits;
  /** The slider covers the usual numbers. The box takes every number up to its limit. */
  slider: { max: number; step: number };
}

const FIELDS: CalculatorField[] = [
  {
    name: "orders",
    label: "Orders per month",
    hint: "An example. Put in your own number.",
    limits: { max: 1_00_00_000, whole: true },
    slider: { max: 50_000, step: 500 },
  },
  {
    name: "failedPercent",
    label: "Failed deliveries",
    hint: "From the project brief: 18%.",
    suffix: "%",
    limits: { max: 100, whole: false },
    slider: { max: 50, step: 1 },
  },
  {
    name: "returnCost",
    label: "Cost of one returned parcel",
    hint: "From the project brief: ₹150 to ₹200.",
    prefix: "₹",
    limits: { max: 1_00_000, whole: false },
    slider: { max: 500, step: 5 },
  },
  {
    name: "rescuePercent",
    label: "Failed deliveries you assume are rescued",
    hint: "Your guess. We have no measured rate to offer.",
    suffix: "%",
    limits: { max: 100, whole: false },
    slider: { max: 100, step: 1 },
  },
];

const EMPTY: Record<Name, string> = { orders: "", failedPercent: "", returnCost: "", rescuePercent: "" };
const EXAMPLE: Record<Name, string> = { orders: "10000", failedPercent: "18", returnCost: "175", rescuePercent: "10" };

export function Calculator() {
  const [texts, setTexts] = useState(EXAMPLE);

  const read = (name: Name, limits: Limits) => readNumber(texts[name], limits);
  const values = Object.fromEntries(FIELDS.map((f) => [f.name, read(f.name, f.limits).value]));
  const complete = FIELDS.every((f) => values[f.name] !== undefined);
  const input = complete ? (values as unknown as SavingsInput) : null;
  const isExample = FIELDS.every((f) => texts[f.name] === EXAMPLE[f.name]);

  return (
    <section id="savings">
      <h2>What would it save you?</h2>
      <p className="section-lead">Put in your own numbers. The sum is shown, so you can check it.</p>
      <div className="calculator">
        <form onSubmit={(e) => e.preventDefault()}>
          {FIELDS.map(({ name, label, hint, prefix, suffix, limits, slider }) => {
            const { value = 0, error } = read(name, limits);
            const set = (text: string) => setTexts({ ...texts, [name]: text });
            return (
              <div key={name} className="calculator-field">
                <TextField
                  label={label}
                  hint={hint}
                  prefix={prefix}
                  suffix={suffix}
                  inputMode={limits.whole ? "numeric" : "decimal"}
                  autoComplete="off"
                  value={texts[name]}
                  error={error}
                  onChange={set}
                />
                {/* The same number once more, for a finger or a mouse. Keyboards and screen readers have the box. */}
                <input
                  type="range"
                  aria-hidden="true"
                  tabIndex={-1}
                  min={0}
                  max={slider.max}
                  step={slider.step}
                  value={Math.min(value, slider.max)}
                  style={{ "--at": `${Math.min(1, value / slider.max) * 100}%` } as CSSProperties}
                  onChange={(e) => set(e.target.value)}
                />
              </div>
            );
          })}
          <div className="calculator-buttons">
            <Button size="sm" disabled={isExample} onClick={() => setTexts(EXAMPLE)}>
              Back to the example
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setTexts(EMPTY)}>
              Clear
            </Button>
          </div>
        </form>
        <div className="calculator-result" role="status">
          {input ? (
            <Result input={input} isExample={isExample} />
          ) : (
            <p className="waiting">Fill in all four boxes to see the estimate.</p>
          )}
        </div>
      </div>
    </section>
  );
}

/** All failed deliveries as a hundred squares. Each is one percent of them. */
function Squares({ percent }: { percent: number }) {
  return (
    <div className="squares">
      <div aria-hidden="true">
        {Array.from({ length: 100 }, (_, i) => (
          <span key={i} style={{ "--part": `${Math.min(1, Math.max(0, percent - i)) * 100}%` } as CSSProperties} />
        ))}
      </div>
      <p>Each square is 1% of your failed deliveries. The bright ones are rescued.</p>
    </div>
  );
}

function Result({ input, isExample }: { input: SavingsInput; isExample: boolean }) {
  const { failed, rescued, saved } = estimateSavings(input);
  return (
    <>
      <p>{isExample ? "Estimated saving with the example numbers" : "Estimated saving"}</p>
      <p className="saving">
        {rupees(saved)} <span>a month</span>
      </p>
      <Squares percent={input.rescuePercent} />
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
