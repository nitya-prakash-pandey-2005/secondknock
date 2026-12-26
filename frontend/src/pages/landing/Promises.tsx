import { BanknoteX, BellOff, EyeOff, type LucideIcon } from "lucide-react";
import { Disc, type Hue } from "../../ui";

const NEVER: { icon: LucideIcon; hue: Hue; title: string; text: string }[] = [
  {
    icon: BanknoteX,
    hue: "coral",
    title: "Promise money",
    text: "No refunds, discounts or free delivery. Every sentence it sends comes from an approved list, so nothing gets improvised.",
  },
  {
    icon: BellOff,
    hue: "violet",
    title: "Message after STOP",
    text: "The customer gets one confirmation, then silence. That covers reminders and your own team too.",
  },
  {
    icon: EyeOff,
    hue: "teal",
    title: "Show an address to an AI provider",
    text: "Addresses are read on our own server. Phone numbers and names are masked before any outside service sees a message.",
  },
];

export function Promises() {
  return (
    <section id="promises">
      <h2>What it will never do</h2>
      <ul className="never">
        {NEVER.map(({ icon, hue, title, text }) => (
          <li key={title}>
            <Disc icon={icon} hue={hue} />
            <h3>{title}</h3>
            <p>{text}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}
