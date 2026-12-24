import { useState } from "react";
import { drop, keep, kept } from "./keep";

/** Unsent words in a text box. They survive a reload and a new sign-in, in this tab alone. */
export function useDraft(key: string): [string, (text: string) => void] {
  const [draft, setDraft] = useState(() => kept<string>(key) ?? "");
  const change = (text: string) => {
    setDraft(text);
    if (text) keep(key, text);
    else drop(key);
  };
  return [draft, change];
}
