import { Hand, Languages, ListChecks, Lock, MessageSquareHeart, Store } from "lucide-react";
import { type FormEvent, useState } from "react";
import { AppShell } from "../../app/AppShell";
import { api, messageOf } from "../../lib/api";
import type { Brand, BrandSettings, Language, Me, WriteOp } from "../../lib/contract";
import { LANGUAGES, OPS, TONE_SAMPLES } from "../../lib/labels";
import { mayChangeSettings } from "../../lib/session";
import { useLoad } from "../../lib/useLoad";
import { AsyncView, Button, Card, Disc, EmptyState, Segmented, SelectField, Switch, useToast } from "../../ui";
import "./settings.css";

const ACTIONS: Record<WriteOp, string> = {
  reattempt: "Offer and book a new delivery day.",
  address: "Correct the address with the courier.",
  "payment-mode": "Switch the order from cash to paying online.",
  rto: "Send the parcel back when the customer does not want it.",
  "opt-out": "Always on. A customer can stop messages at any time.",
};
const TRIES = (from: number, to: number) =>
  Array.from({ length: to - from + 1 }, (_, i) => ({ value: String(from + i), label: String(from + i) }));

const toggled = <T,>(list: T[], item: T, on: boolean) => (on ? [...list, item] : list.filter((x) => x !== item));
const same = (a: Brand, b: Brand) => {
  const plain = (x: Brand) =>
    JSON.stringify([
      x.tone,
      [...x.allowed_ops].sort(),
      [...x.languages].sort(),
      x.max_reschedules,
      x.max_pincode_failures,
    ]);
  return plain(a) === plain(b);
};

/** Without the ID and the name: the server refuses to change those. */
const settingsOf = (brand: Brand): BrandSettings => ({
  tone: brand.tone,
  allowed_ops: brand.allowed_ops,
  languages: brand.languages,
  max_reschedules: brand.max_reschedules,
  max_pincode_failures: brand.max_pincode_failures,
});

function BrandForm({ brand, locked, onSaved }: { brand: Brand; locked: boolean; onSaved: (brand: Brand) => void }) {
  const toast = useToast();
  const [form, setForm] = useState(brand);
  const [saving, setSaving] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const change = (part: Partial<Brand>) => setForm({ ...form, ...part });
  const changed = !same(form, brand);

  const save = async (event: FormEvent) => {
    event.preventDefault();
    if (saving) return;
    if (form.languages.length === 0) {
      setProblem("Choose at least one language.");
      return;
    }
    setSaving(true);
    setProblem(null);
    try {
      const saved = await api.saveBrand(brand.id, settingsOf(form));
      setForm(saved);
      onSaved(saved);
      toast(`${saved.name}: saved. New messages follow it at once.`, "good");
    } catch (error) {
      setProblem(`Not saved. ${messageOf(error)}`);
    }
    setSaving(false);
  };

  return (
    <Card title={brand.name} icon={Store} hue="sun">
      <form className="brand-form" onSubmit={(e) => void save(e)} aria-label={`Settings of ${brand.name}`}>
        <fieldset disabled={locked || saving}>
          <legend>
            <Disc icon={MessageSquareHeart} hue="pink" small /> Tone
          </legend>
          <p className="field-hint">
            Both wordings are approved and say the same facts. In a call the assistant always sounds neutral.
          </p>
          <div className="brand-tone">
            <Segmented
              label="Tone"
              value={form.tone}
              onChange={(tone) => change({ tone })}
              options={[
                { value: "neutral", label: "Neutral" },
                { value: "warm", label: "Warm" },
              ]}
            />
            <p className="brand-sample" aria-live="polite">
              {TONE_SAMPLES[form.tone]}
            </p>
          </div>
        </fieldset>
        <fieldset disabled={locked || saving}>
          <legend>
            <Disc icon={Languages} hue="violet" small /> Languages
          </legend>
          <p className="field-hint">The assistant writes to customers in these.</p>
          <div className="brand-switches">
            {Object.entries(LANGUAGES).map(([id, { english }]) => (
              <Switch
                key={id}
                label={english}
                checked={form.languages.includes(id as Language)}
                onChange={(on) => change({ languages: toggled(form.languages, id as Language, on) })}
              />
            ))}
          </div>
        </fieldset>
        <fieldset disabled={locked || saving}>
          <legend>
            <Disc icon={ListChecks} hue="green" small /> What the assistant may do
          </legend>
          <p className="field-hint">When a customer asks for something that is off, your team gets the conversation.</p>
          <div className="brand-switches">
            {(Object.keys(ACTIONS) as WriteOp[]).map((op) => (
              <Switch
                key={op}
                label={OPS[op]}
                hint={ACTIONS[op]}
                checked={op === "opt-out" || form.allowed_ops.includes(op)}
                disabled={op === "opt-out"}
                onChange={(on) => change({ allowed_ops: toggled(form.allowed_ops, op, on) })}
              />
            ))}
          </div>
        </fieldset>
        <fieldset disabled={locked || saving}>
          <legend>
            <Disc icon={Hand} hue="teal" small /> When a person takes over
          </legend>
          <div className="brand-numbers">
            <SelectField
              label="Changes of a booked slot"
              hint="The next change goes to your team."
              value={String(form.max_reschedules)}
              options={TRIES(0, 5)}
              onChange={(n) => change({ max_reschedules: Number(n) })}
            />
            <SelectField
              label="Pincodes that do not work"
              hint="After this many, your team gets it."
              value={String(form.max_pincode_failures)}
              options={TRIES(1, 5)}
              onChange={(n) => change({ max_pincode_failures: Number(n) })}
            />
          </div>
        </fieldset>
        {!locked && (
          <div className="brand-save">
            <Button type="submit" variant="primary" loading={saving} disabled={!changed}>
              Save changes
            </Button>
            {changed && !saving && (
              <Button variant="ghost" onClick={() => setForm(brand)}>
                Undo
              </Button>
            )}
            <p role={problem ? "alert" : "status"} className={problem ? "field-error" : "field-hint"}>
              {problem ?? (changed ? "You have changes that are not saved." : "")}
            </p>
          </div>
        )}
      </form>
    </Card>
  );
}

export default function Settings({ me }: { me: Me }) {
  const { value, put } = useLoad("brands", (signal) => api.brands(signal));
  const locked = !mayChangeSettings(me);
  return (
    <AppShell title="Settings" subtitle="How the assistant speaks for each brand, and what it may do.">
      <div className="stack">
        {locked && (
          <p className="settings-locked">
            <Lock aria-hidden="true" />
            You can read these settings. Changing them needs an admin account.
          </p>
        )}
        <AsyncView
          value={value}
          lines={6}
          isEmpty={(data) => data.items.length === 0}
          empty={<EmptyState title="No brands yet" text="A brand is added when its shipments are connected." />}
        >
          {(data) =>
            data.items.map((brand) => (
              <BrandForm
                key={brand.id}
                brand={brand}
                locked={locked}
                onSaved={(saved) => put({ items: data.items.map((b) => (b.id === saved.id ? saved : b)) })}
              />
            ))
          }
        </AsyncView>
      </div>
    </AppShell>
  );
}
