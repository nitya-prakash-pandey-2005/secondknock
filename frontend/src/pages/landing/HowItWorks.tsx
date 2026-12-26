import { Check, type LucideIcon, MessageCircle, PackageX, Truck } from "lucide-react";
import { useLayoutEffect, useRef, useState } from "react";
import { useMotion } from "../../lib/motion";
import { Disc, type Hue } from "../../ui";

const FACTS = [
  { name: "Day", value: "Saturday 9 January" },
  { name: "Time", value: "Evening" },
  { name: "Payment", value: "Cash is ready" },
];
const RULES = [
  "The courier can deliver that day",
  "The customer has said yes",
  "They have not asked us to stop",
  "Nothing else is booked",
];
const ORDER = [
  { name: "Action", value: "Deliver again" },
  { name: "When", value: "Sat 9 Jan, evening" },
  { name: "Collect", value: "₹649.50 in cash" },
  { name: "The courier's answer", value: "Matches", good: true },
];
const STEPS: { icon: LucideIcon; hue: Hue; title: string; text: string }[] = [
  {
    icon: PackageX,
    hue: "coral",
    title: "A delivery fails",
    text: "The courier records why: nobody was reached, the address was unclear, or the cash was not ready.",
  },
  {
    icon: MessageCircle,
    hue: "sun",
    title: "The customer fixes it in chat",
    text: "They pick a new day, correct the address, switch to paying online, or cancel. In English, Hindi, Hinglish or Tamil.",
  },
  {
    icon: Truck,
    hue: "green",
    title: "The courier gets one clear instruction",
    text: "SecondKnock asks for a yes, writes the change to the courier system, checks it arrived, and then tells the customer.",
  },
];

/** The lines between the boxes, measured from where the boxes really are. */
function useWires() {
  const flow = useRef<HTMLDivElement>(null);
  const [wires, setWires] = useState<{ d: string; kind: number }[]>([]);
  useLayoutEffect(() => {
    const element = flow.current;
    if (!element) return;
    const measure = () => {
      const origin = element.getBoundingClientRect();
      const [said, ...rest] = [...element.querySelectorAll("[data-node]")].map((node) => {
        const box = node.getBoundingClientRect();
        return {
          left: box.left - origin.left,
          right: box.right - origin.left,
          y: box.top - origin.top + box.height / 2,
        };
      });
      const order = rest.pop();
      const rules = rest.pop();
      if (!said || !order || !rules || order.left < said.right) return setWires([]);
      const line = (from: { right: number; y: number }, to: { left: number; y: number }) => {
        const half = (from.right + to.left) / 2;
        return `M${from.right} ${from.y}C${half} ${from.y} ${half} ${to.y} ${to.left} ${to.y}`;
      };
      setWires([
        ...rest.map((fact, i) => ({ d: line(said, fact), kind: i })),
        ...rest.map((fact, i) => ({ d: line(fact, rules), kind: i })),
        { d: line(rules, order), kind: 3 },
      ]);
    };
    const watcher = new ResizeObserver(measure);
    watcher.observe(element);
    measure();
    return () => watcher.disconnect();
  }, []);
  return { flow, wires };
}

export function HowItWorks() {
  const { flow, wires } = useWires();
  useMotion(flow, ({ animate, createTimeline, stagger, svg }, root) => {
    const paths = root.querySelectorAll<SVGPathElement>("path.wire");
    const dots = root.querySelectorAll("circle");
    createTimeline({ defaults: { ease: "out(3)", duration: 600 } })
      .add(root.querySelectorAll(".flow-said"), { opacity: [0, 1], y: [14, 0] }, 0)
      .add(root.querySelectorAll(".flow-fact"), { opacity: [0, 1], x: [-14, 0], delay: stagger(140) }, 500)
      .add(root.querySelectorAll(".flow-rules"), { opacity: [0, 1], x: [-14, 0] }, 1200)
      .add(root.querySelectorAll(".flow-rules li"), { opacity: [0, 1], x: [-8, 0], delay: stagger(170) }, 1400)
      .add(root.querySelectorAll(".flow-order"), { opacity: [0, 1], x: [-14, 0] }, 2300);
    if (!paths.length) return;
    animate(svg.createDrawable(paths), { draw: ["0 0", "0 1"], duration: 800, delay: stagger(170, { start: 250 }) });
    // Each message travels a few times and then rests.
    dots.forEach((dot, i) => {
      const path = paths[i];
      if (!path) return;
      const { translateX, translateY } = svg.createMotionPath(path);
      const timing = { duration: 1900, ease: "inOut(2)", loop: 3, delay: 2400 + (i % 3) * 260 } as const;
      animate(dot, { translateX, translateY, opacity: [0, 1, 1, 0], ...timing });
    });
  });

  return (
    <section id="how" className="how">
      <h2>One reply becomes one courier instruction</h2>
      <p className="section-lead">
        The assistant reads the message. Fixed rules decide what happens. Nobody is told that it is booked before the
        courier's own system shows it.
      </p>
      <div className="flow" ref={flow}>
        <svg aria-hidden="true">
          {wires.map(({ d, kind }, i) => (
            <path key={i} className="wire" data-kind={kind} d={d} />
          ))}
          {wires.map(({ kind }, i) => (
            <circle key={i} data-kind={kind} r="4.5" opacity="0" />
          ))}
        </svg>
        <div>
          <h3>Customer writes</h3>
          <p className="flow-said" data-node data-reveal lang="hi">
            <mark>कल</mark> <mark>शाम</mark> को <mark>नकद तैयार</mark> रहेगा
          </p>
        </div>
        <div>
          <h3>We understand</h3>
          <dl className="flow-facts">
            {FACTS.map(({ name, value }) => (
              <div key={name} className="flow-fact" data-node data-reveal>
                <dt>{name}</dt>
                <dd>{value}</dd>
              </div>
            ))}
          </dl>
        </div>
        <div>
          <h3>Rules decide</h3>
          <ul className="flow-rules" data-node data-reveal>
            {RULES.map((rule) => (
              <li key={rule}>
                <Check aria-hidden="true" />
                {rule}
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h3>Courier is updated</h3>
          <dl className="flow-order" data-node data-reveal>
            {ORDER.map(({ name, value, good }) => (
              <div key={name}>
                <dt>{name}</dt>
                <dd data-good={good}>{value}</dd>
              </div>
            ))}
          </dl>
        </div>
      </div>
      <ol className="steps">
        {STEPS.map(({ icon, hue, title, text }) => (
          <li key={title}>
            <Disc icon={icon} hue={hue} />
            <h3>{title}</h3>
            <p>{text}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}
