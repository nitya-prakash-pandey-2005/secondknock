import {
  Banknote,
  CalendarClock,
  DoorClosed,
  ListChecks,
  type LucideIcon,
  MapPinOff,
  MessageCircle,
  PackageX,
  Truck,
} from "lucide-react";
import { type FormEvent, useRef, useState } from "react";
import { api, ApiError, messageOf } from "../../lib/api";
import type { Chat, Language, Reason } from "../../lib/contract";
import { LANGUAGES } from "../../lib/labels";
import { forgetStart, startId } from "./startId";
import { Button, Disc, type Hue, Segmented } from "../../ui";

const CASES: { reason: Reason; icon: LucideIcon; hue: Hue; title: string; text: string }[] = [
  {
    reason: "CUSTOMER_NOT_REACHABLE",
    icon: DoorClosed,
    hue: "brand",
    title: "You were not at home",
    text: "Nobody opened and nobody answered the phone.",
  },
  {
    reason: "ADDRESS_ISSUE",
    icon: MapPinOff,
    hue: "coral",
    title: "The address was unclear",
    text: "The courier could not find your door.",
  },
  {
    reason: "COD_NOT_READY",
    icon: Banknote,
    hue: "green",
    title: "The cash was not ready",
    text: "You wanted to pay in cash and had none at hand.",
  },
  {
    reason: "FUTURE_DELIVERY_REQUESTED",
    icon: CalendarClock,
    hue: "violet",
    title: "You asked for another day",
    text: "The courier should come back later.",
  },
  {
    reason: "CUSTOMER_REFUSED",
    icon: PackageX,
    hue: "sun",
    title: "You did not take it",
    text: "The courier says that you refused the parcel.",
  },
];

const STEPS: { icon: LucideIcon; hue: Hue; title: string; text: string }[] = [
  {
    icon: MessageCircle,
    hue: "brand",
    title: "The assistant writes to you",
    text: "In the language you choose, about the problem you pick here.",
  },
  {
    icon: ListChecks,
    hue: "sun",
    title: "You agree on something",
    text: "A new day, a better address or a return. Nothing goes to the courier before you say yes.",
  },
  {
    icon: Truck,
    hue: "green",
    title: "The courier's record changes",
    text: "It is beside the chat, as the courier's test system has confirmed it.",
  },
];

function explain(error: unknown): string {
  if (error instanceof ApiError && error.status === 0)
    return "No answer arrived, so we do not know if the conversation started. Check your connection and press the button again. It will not make a second one.";
  if (error instanceof ApiError && error.status === 429) {
    const minutes = Math.ceil((error.retryAfter ?? 3600) / 60);
    return `You have started many conversations. Each makes a new test shipment, so there is a limit. Try again in ${minutes} ${minutes === 1 ? "minute" : "minutes"}.`;
  }
  return `The conversation did not start. ${messageOf(error)}`;
}

export function StartForm({ onStart }: { onStart: (chat: Chat, language: Language) => void }) {
  const [reason, setReason] = useState<Reason>("CUSTOMER_NOT_REACHABLE");
  const [language, setLanguage] = useState<Language>("en");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  // Two quick taps arrive before React has switched the button off.
  const asked = useRef(false);

  const start = async (event: FormEvent) => {
    event.preventDefault();
    if (asked.current) return;
    asked.current = true;
    setBusy(true);
    setProblem(null);
    try {
      const chat = await api.startChat({ reason, language, client_request_id: startId(reason, language) });
      forgetStart();
      onStart(chat, language);
    } catch (error) {
      setProblem(explain(error));
      setBusy(false);
      asked.current = false;
    }
  };

  return (
    <form className="try-start" onSubmit={(e) => void start(e)}>
      <fieldset className="try-cases">
        <legend>What went wrong with the delivery?</legend>
        {CASES.map((c) => (
          <label key={c.reason}>
            <input type="radio" name="reason" checked={c.reason === reason} onChange={() => setReason(c.reason)} />
            <span>
              <strong>{c.title}</strong>
              <span>{c.text}</span>
            </span>
            <Disc icon={c.icon} hue={c.hue} />
          </label>
        ))}
      </fieldset>
      <div className="try-language">
        <h2>Which language should it start in?</h2>
        <Segmented
          label="Language"
          value={language}
          onChange={setLanguage}
          options={Object.entries(LANGUAGES).map(([id, { name, tag }]) => ({
            value: id as Language,
            label: name,
            lang: tag,
          }))}
        />
        <p className="field-hint">After that it follows you: write in any of the four and it answers the same way.</p>
      </div>
      <div className="try-go">
        <Button type="submit" variant="primary" size="lg" icon={MessageCircle} loading={busy}>
          {busy ? "Making a shipment" : "Start the conversation"}
        </Button>
        <p className="field-hint">
          This makes a new shipment in the courier's test system. Please do not write real names, addresses or phone
          numbers.
        </p>
        {problem && (
          <p className="field-error" role="alert">
            {problem}
          </p>
        )}
      </div>
      <section className="try-steps" aria-labelledby="try-steps">
        <h2 id="try-steps">What you will see</h2>
        <ol>
          {STEPS.map((step) => (
            <li key={step.title}>
              <Disc icon={step.icon} hue={step.hue} />
              <h3>{step.title}</h3>
              <p>{step.text}</p>
            </li>
          ))}
        </ol>
        <p>Make it hard: change your mind halfway, ask for a person, or write STOP.</p>
      </section>
    </form>
  );
}
