import { useState } from "react";
import { ChatThread, ready, Segmented } from "../../ui";
import { CHAT_LANGUAGES, type ChatLanguage, exampleChat } from "./exampleChats";

const NOTES = [
  {
    title: "It asks before it acts",
    text: "Nothing is sent to the courier until the customer says yes to a day and time.",
  },
  {
    title: "A changed detail starts a new question",
    text: "Evening became afternoon, so the earlier offer is dropped and asked again.",
  },
  {
    title: "It says booked when it is booked",
    text: "The last message goes out after the courier system has confirmed the change.",
  },
];

export function ExampleChat() {
  const [language, setLanguage] = useState<ChatLanguage>("en");
  const lang = CHAT_LANGUAGES.find((l) => l.id === language)?.tag;
  const messages = exampleChat(language).map((m, i) => ({ ...m, id: String(i), lang }));

  return (
    <section id="chat" className="split">
      <div>
        <h2>The customer writes the way they talk</h2>
        <p className="section-lead">The same case in four languages. The reply always follows the customer's own.</p>
        <Segmented
          label="Language of the example chat"
          value={language}
          onChange={setLanguage}
          options={CHAT_LANGUAGES.map((l) => ({ value: l.id, label: l.name, lang: l.tag }))}
        />
      </div>
      <figure className="chat-window">
        <figcaption>
          <strong>Example conversation</strong>
          <span>Written by us to show the flow. Friday 8 January.</span>
        </figcaption>
        <ChatThread label="Example conversation" messages={ready(messages)} />
        <p className="chat-result">Sent to the courier: 1 new delivery, Saturday 9 January, afternoon</p>
      </figure>
      <dl className="notes">
        {NOTES.map((n) => (
          <div key={n.title}>
            <dt>{n.title}</dt>
            <dd>{n.text}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
