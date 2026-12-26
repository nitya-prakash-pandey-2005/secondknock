import { BellOff, CalendarDays, CreditCard, Headset, type LucideIcon, MapPin, PackageX } from "lucide-react";
import { Disc, type Hue } from "../../ui";

const CHOICES: { icon: LucideIcon; hue: Hue; title: string; text: string }[] = [
  { icon: CalendarDays, hue: "brand", title: "Pick another day", text: "Morning, afternoon or evening" },
  { icon: MapPin, hue: "coral", title: "Correct the address", text: "With a landmark, if it helps" },
  { icon: CreditCard, hue: "green", title: "Pay online instead", text: "No cash needed at the door" },
  { icon: PackageX, hue: "sun", title: "Send it back", text: "When they no longer want it" },
  { icon: Headset, hue: "violet", title: "Ask for a person", text: "Your team gets the case" },
  { icon: BellOff, hue: "teal", title: "Stop all messages", text: "One word is enough" },
];

/** Everything that a customer can settle in the chat. */
export function Choices() {
  return (
    <section id="choices">
      <h2>One chat settles it</h2>
      <p className="section-lead">The customer decides in their own words. Nothing changes before they say yes.</p>
      <ul className="choices">
        {CHOICES.map(({ icon, hue, title, text }) => (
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
