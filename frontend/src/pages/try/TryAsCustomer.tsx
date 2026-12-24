import { useState } from "react";
import { AppShell } from "../../app/AppShell";
import { drop, keep, kept } from "../../lib/keep";
import type { Chat, Language } from "../../lib/contract";
import { CustomerChat } from "./CustomerChat";
import { StartForm } from "./StartForm";
import "./try.css";

const KEY = "try:chat";
interface Saved {
  id: string;
  language: Language;
}

/**
 * The visitor plays the customer. The conversation ID works like a password, so it stays in this
 * tab's storage and is never put into the address.
 */
export default function TryAsCustomer() {
  const [saved, setSaved] = useState(() => kept<Saved>(KEY));
  const [started, setStarted] = useState<Chat | null>(null);

  const start = (chat: Chat, language: Language) => {
    keep(KEY, { id: chat.id, language });
    setStarted(chat);
    setSaved({ id: chat.id, language });
  };
  const startOver = () => {
    drop(KEY);
    setStarted(null);
    setSaved(null);
  };

  return (
    <AppShell
      open
      title="Try as customer"
      subtitle={
        saved
          ? undefined
          : "Your parcel could not be delivered. Answer the assistant the way you would on your phone, and watch what the courier is told."
      }
    >
      {saved ? (
        <CustomerChat key={saved.id} id={saved.id} language={saved.language} start={started} onStartOver={startOver} />
      ) : (
        <StartForm onStart={start} />
      )}
    </AppShell>
  );
}
