import { SendHorizontal } from "lucide-react";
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
  inputRef?: Ref<HTMLTextAreaElement>;
}

/** Enter sends and Shift+Enter starts a new line. */
export function Composer({ label, placeholder, value, onChange, onSend, hint, inputRef }: ComposerProps) {
  const id = useId();
  const form = useRef<HTMLFormElement>(null);
  // Two taps can arrive before React draws the empty box, so the text is taken from here.
  const unsent = useRef(value);
  useEffect(() => {
    unsent.current = value;
  }, [value]);

  const send = () => {
    const text = unsent.current.trim();
    if (!text) return;
    unsent.current = "";
    onChange("");
    onSend(text);
    form.current?.querySelector("textarea")?.focus();
  };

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
          aria-describedby={hint ? `${id}-hint` : undefined}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={onKeyDown}
        />
      </span>
      <Button type="submit" variant="primary" icon={SendHorizontal} disabled={!value.trim()}>
        Send
      </Button>
      {hint && (
        <p id={`${id}-hint`} className="field-hint">
          {hint}
        </p>
      )}
    </form>
  );
}
