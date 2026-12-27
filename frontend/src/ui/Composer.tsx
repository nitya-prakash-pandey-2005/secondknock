import { ArrowUp } from "lucide-react";
import { type FormEvent, type KeyboardEvent, type Ref, useEffect, useId, useRef } from "react";
import { Button } from "./Button";

interface ComposerProps {
  label: string;
  placeholder?: string;
  value: string;
  onChange: (value: string) => void;
  /** Gets the text once, however quickly Send is pressed twice. The box is emptied before. */
  onSend: (text: string) => void;
  hint?: string;
  /** A longer text can be written but not sent, so nothing is cut off without a word. */
  longest?: number;
  inputRef?: Ref<HTMLTextAreaElement>;
}

/** Enter sends and Shift+Enter starts a new line. */
export function Composer({
  label,
  placeholder,
  value,
  onChange,
  onSend,
  hint,
  longest = Infinity,
  inputRef,
}: ComposerProps) {
  const id = useId();
  const form = useRef<HTMLFormElement>(null);
  // Two taps can arrive before React draws the empty box, so the text is taken from here.
  const unsent = useRef(value);
  useEffect(() => {
    unsent.current = value;
  }, [value]);

  // A phone's keyboard takes half of the screen. The whole box stays above it, not only its first line.
  useEffect(() => {
    const keepInView = () => {
      if (form.current?.contains(document.activeElement)) form.current.scrollIntoView({ block: "nearest" });
    };
    window.addEventListener("resize", keepInView);
    return () => window.removeEventListener("resize", keepInView);
  }, []);

  const send = () => {
    const text = unsent.current.trim();
    if (!text || text.length > longest) return;
    unsent.current = "";
    onChange("");
    onSend(text);
    form.current?.querySelector("textarea")?.focus();
  };

  const isTooLong = value.trim().length > longest;
  const note = isTooLong
    ? `This is too long to send: ${value.trim().length} characters. The most is ${longest}.`
    : hint;

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    send();
  };
  const onKeyDown = (event: KeyboardEvent) => {
    // While a Hindi or Tamil keyboard is building a letter, Enter picks the letter.
    if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
    event.preventDefault();
    if (!event.repeat) send();
  };

  return (
    <form ref={form} className="composer" onSubmit={onSubmit}>
      <label className="sr-only" htmlFor={id}>
        {label}
      </label>
      <span className="input-box">
        <textarea
          ref={inputRef}
          id={id}
          rows={1}
          dir="auto"
          enterKeyHint="send"
          value={value}
          placeholder={placeholder}
          aria-invalid={isTooLong || undefined}
          aria-describedby={note ? `${id}-hint` : undefined}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={onKeyDown}
        />
      </span>
      <Button type="submit" variant="primary" icon={ArrowUp} disabled={!value.trim() || isTooLong}>
        <span className="sr-only">Send</span>
      </Button>
      {note && (
        <p id={`${id}-hint`} className={isTooLong ? "field-error" : "field-hint"}>
          {note}
        </p>
      )}
    </form>
  );
}
