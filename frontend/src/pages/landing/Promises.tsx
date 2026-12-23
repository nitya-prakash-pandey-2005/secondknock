import { BanknoteX, BellOff, EyeOff } from "lucide-react";

const NEVER = [
  {
    icon: BanknoteX,
    title: "Promise money",
    text: "No refunds, discounts or free delivery. Every sentence it sends comes from an approved list, so nothing gets improvised.",
  },
  {
    icon: BellOff,
    title: "Message after STOP",
    text: "The customer gets one confirmation, then silence. That covers reminders and your own team too.",
  },
  {
    icon: EyeOff,
    title: "Show an address to an AI provider",
    text: "Addresses are read on our own server. Phone numbers and names are masked before any outside service sees a message.",
  },
];

export function Promises() {
  return (
    <section>
      <h2>What it will never do</h2>
      <ul className="never">
        {NEVER.map(({ icon: Icon, title, text }) => (
          <li key={title}>
            <Icon aria-hidden="true" />
            <h3>{title}</h3>
            <p>{text}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}
