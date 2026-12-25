import { type FormEvent, useState } from "react";
import { api } from "../../lib/api";
import type { Choices, Detail, StaffBasis, WriteOp } from "../../lib/contract";
import { deliveryDay } from "../../lib/format";
import { languageLabel } from "../../lib/labels";
import { useLoad } from "../../lib/useLoad";
import { AsyncView, Button, Segmented, SelectField, TextField } from "../../ui";
import { askedFor, confirmLabel, type Draft, emptyDraft, openDays, toldToCourier } from "./actions";
import { Pairs } from "./Facts";
import { BASES } from "./staffWords";
import { useAct } from "./useAct";

interface ActFormProps {
  op: WriteOp;
  detail: Detail;
  put: (detail: Detail) => void;
  onDone: (op: WriteOp, decisionId: string) => void;
}

/** The days, the slots and the address are read when the form opens, so they are never old. */
export function ActForm(props: ActFormProps) {
  const { ref } = props.detail;
  const { value } = useLoad(ref, (signal) => api.choices(ref, signal));
  return <AsyncView value={value}>{(choices) => <Filled {...props} choices={choices} />}</AsyncView>;
}

const WHY = [
  { value: "", label: "Please choose" },
  ...Object.entries(BASES).map(([value, label]) => ({ value, label })),
];
const LAST = new Set<WriteOp>(["rto", "opt-out"]);

function Filled({ op, detail, put, onDone, choices }: ActFormProps & { choices: Choices }) {
  const [draft, setDraft] = useState<Draft>(() => emptyDraft(choices));
  const { busy, problem, send } = useAct(detail, put, onDone);
  const change = (part: Partial<Draft>) => setDraft((old) => ({ ...old, ...part }));
  const asked = askedFor(op, draft);
  const errorOf = (...codes: string[]) => (problem && codes.includes(problem.code) ? problem.title : undefined);
  const lineError = errorOf("bad_address");
  const pincodeError = errorOf("bad_pincode", "pincode_not_served");

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (asked) void send(asked);
  };

  return (
    <form className="act-form" onSubmit={submit} aria-busy={busy || undefined}>
      {op === "reattempt" && <DayAndSlot choices={choices} draft={draft} change={change} disabled={busy} />}
      {op === "address" && (
        <>
          <TextField
            label="House and street"
            value={draft.line1}
            onChange={(line1) => change({ line1 })}
            error={lineError}
            maxLength={200}
            disabled={busy}
          />
          <TextField
            label="Landmark"
            hint="May stay empty."
            value={draft.landmark}
            onChange={(landmark) => change({ landmark })}
            maxLength={120}
            disabled={busy}
          />
          <TextField
            label="Pincode"
            value={draft.pincode}
            onChange={(pincode) => change({ pincode })}
            error={pincodeError}
            inputMode="numeric"
            maxLength={12}
            disabled={busy}
          />
        </>
      )}
      <SelectField
        label="Reason for this change"
        value={draft.basis}
        options={WHY}
        onChange={(basis) => change({ basis: basis as StaffBasis | "" })}
        disabled={busy}
      />

      <section className="act-preview" aria-label="What the courier will be told">
        <h4>The courier will be told</h4>
        {asked ? (
          <Pairs rows={toldToCourier(asked, choices, detail.shipment)} />
        ) : (
          <p className="quiet">Fill in the form, and you see it here.</p>
        )}
        <p className="act-after">{afterwards(op, detail)}</p>
      </section>

      {problem && !lineError && !pincodeError && (
        <div className="act-problem" role="alert">
          <p>{problem.title}</p>
          {problem.lines.map((line) => (
            <p key={line}>{line}</p>
          ))}
        </div>
      )}
      <Button type="submit" variant={LAST.has(op) ? "danger" : "primary"} loading={busy} disabled={!asked}>
        {busy ? "Waiting for the courier" : confirmLabel(op, asked)}
      </Button>
      <p className="act-wait quiet" role="status">
        {busy &&
          "It is done when the courier's answer shows it. If the answer is lost, we read the courier's record. This can take half a minute."}
      </p>
    </form>
  );
}

/** What follows for the customer, before anybody presses the button. */
function afterwards(op: WriteOp, { language }: Pick<Detail, "language">): string {
  if (op === "opt-out") return "The customer gets no message about it. Nobody can write to them any more.";
  const news = `When the courier has confirmed it, the customer gets one message in ${languageLabel(language)}.`;
  return op === "rto" ? `${news} A return cannot be undone here.` : news;
}

interface DayAndSlotProps {
  choices: Choices;
  draft: Draft;
  change: (part: Partial<Draft>) => void;
  disabled: boolean;
}

function DayAndSlot({ choices, draft, change, disabled }: DayAndSlotProps) {
  const days = openDays(choices);
  const closed = choices.days.filter((day) => day.slots.length === 0).map((day) => deliveryDay(day.date));
  const slots = days.find((day) => day.date === draft.date)?.slots ?? [];
  const chooseDay = (date: string) => {
    // A slot that this day does not have is not kept silently.
    const has = days.find((day) => day.date === date)?.slots ?? [];
    change({ date, slot: draft.slot && has.includes(draft.slot) ? draft.slot : "" });
  };
  return (
    <>
      <div className="act-choice">
        <p aria-hidden="true">Day</p>
        <Segmented
          label="Day"
          value={draft.date}
          onChange={chooseDay}
          options={days.map(({ date }) => ({ value: date, label: deliveryDay(date) ?? date }))}
          disabled={disabled}
        />
        {closed.length > 0 && <p className="field-hint">No delivery on {closed.join(" and ")}.</p>}
      </div>
      <div className="act-choice">
        <p aria-hidden="true">Time</p>
        {slots.length > 0 ? (
          <Segmented
            label="Time"
            value={draft.slot}
            onChange={(slot) => change({ slot })}
            options={slots.map((slot) => ({ value: slot, label: slot.charAt(0).toUpperCase() + slot.slice(1) }))}
            disabled={disabled}
          />
        ) : (
          <p className="field-hint">Choose a day first.</p>
        )}
      </div>
    </>
  );
}
