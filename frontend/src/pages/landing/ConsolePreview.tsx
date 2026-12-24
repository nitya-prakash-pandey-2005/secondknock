import { CircleCheck, MessageCircle, TriangleAlert } from "lucide-react";
import { type PointerEvent, useRef, useState } from "react";
import { useMotion } from "../../lib/motion";
import { Badge, ButtonLink } from "../../ui";

type State = "person" | "talking" | "booked";
const STATES = {
  person: { tone: "alert", icon: TriangleAlert },
  talking: { tone: "info", icon: MessageCircle },
  booked: { tone: "good", icon: CircleCheck },
} as const;
const FILTERS: { id: State | "all"; name: string }[] = [
  { id: "all", name: "All" },
  { id: "person", name: "Needs a person" },
  { id: "talking", name: "In conversation" },
  { id: "booked", name: "Booked" },
];

// Invented people and numbers. The page says so next to them.
const ROWS: [name: string, city: string, why: string, slot: string, state: State, status: string][] = [
  ["Fatima Sheikh", "Hyderabad", "Cash not ready", "Withdrew after booking", "person", "Call the customer"],
  ["Arjun Verma", "Lucknow", "Not home", "Mon 11 Jan, morning", "person", "Courier did not confirm"],
  ["Meera Iyer", "Chennai", "Wrong address", "Address being checked", "talking", "In conversation"],
  ["Rahul Nair", "Kochi", "Not home", "Waiting for a reply", "talking", "Message sent"],
  ["Sunita Devi", "Patna", "Cash not ready", "Sat 9 Jan, evening", "booked", "Booked"],
  ["Kiran Rao", "Pune", "Asked for later", "Mon 11 Jan, morning", "booked", "Booked"],
  ["Imran Khan", "Jaipur", "Not home", "Sat 9 Jan, afternoon", "booked", "Booked"],
  ["Lakshmi Menon", "Bengaluru", "Wrong address", "Tue 12 Jan, morning", "booked", "Booked"],
];
const PER_DAY = [9, 12, 11, 14, 13, 17, 16, 19, 22, 20, 24, 27, 26, 31];
const REASONS: [string, number][] = [
  ["Not home", 142],
  ["Cash not ready", 96],
  ["Wrong address", 61],
  ["Asked for later", 48],
  ["Refused", 19],
];
const MOST = Math.max(...REASONS.map(([, n]) => n));

const [WIDTH, FLOOR] = [324, 122];
const xOf = (day: number) => 8 + (day * 284) / (PER_DAY.length - 1);
const yOf = (n: number) => FLOOR - n * 3.3;
const dayName = (day: number) => (day < 5 ? `${27 + day} Dec` : `${day - 4} Jan`);

function PerDay() {
  const [day, setDay] = useState(PER_DAY.length - 1);
  const follow = (event: PointerEvent<SVGSVGElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    const x = ((event.clientX - box.left) / box.width) * WIDTH;
    setDay(Math.min(PER_DAY.length - 1, Math.max(0, Math.round(((x - 8) / 284) * (PER_DAY.length - 1)))));
  };
  const line = `M${PER_DAY.map((n, i) => `${xOf(i)} ${yOf(n)}`).join("L")}`;
  const count = PER_DAY[day] ?? 0;
  return (
    <figure>
      <figcaption>
        <h3>Booked again, per day</h3>
        <p>
          {dayName(day)}: {count} deliveries. Example data.
        </p>
      </figcaption>
      <svg
        viewBox={`0 0 ${WIDTH} 146`}
        role="img"
        aria-label="Example: deliveries booked again rise from 9 to 31 a day over two weeks"
        onPointerMove={follow}
        onPointerLeave={() => setDay(PER_DAY.length - 1)}
      >
        <defs>
          <linearGradient id="per-day" x1="0" y1="0" x2="0" y2="1">
            <stop className="fade-from" />
            <stop className="fade-to" offset="1" />
          </linearGradient>
        </defs>
        {[0, 15, 30].map((n) => (
          <g key={n}>
            <path className="grid" d={`M8 ${yOf(n)}H292`} />
            <text x="300" y={yOf(n) + 4}>
              {n}
            </text>
          </g>
        ))}
        <path className="area" d={`${line}L292 ${FLOOR}L8 ${FLOOR}Z`} />
        <path className="line" d={line} />
        <path className="cursor" d={`M${xOf(day)} 14V${FLOOR}`} />
        <circle cx={xOf(day)} cy={yOf(count)} r="5" />
        <text x="8" y="143">
          {dayName(0)}
        </text>
        <text x="292" y="143" textAnchor="end">
          {dayName(PER_DAY.length - 1)}
        </text>
      </svg>
    </figure>
  );
}

/** What the operations desk looks like, with invented data. The real one is one click further. */
export function ConsolePreview() {
  const [filter, setFilter] = useState<State | "all">("all");
  const frame = useRef<HTMLDivElement>(null);
  useMotion(frame, ({ animate, createTimeline, stagger, svg }, root) => {
    createTimeline({ defaults: { ease: "out(4)" } })
      .add(
        root.querySelectorAll(".preview-window"),
        { opacity: [0, 1], rotateX: [18, 0], y: [50, 0], duration: 1200 },
        0,
      )
      .add(root.querySelectorAll("tbody tr"), { opacity: [0, 1], duration: 500, delay: stagger(60) }, 350)
      .add(root.querySelectorAll(".reason-bar i"), { scaleX: [0, 1], duration: 900, delay: stagger(90) }, 500);
    animate(svg.createDrawable(root.querySelectorAll("path.line")), {
      draw: ["0 0", "0 1"],
      duration: 1400,
      delay: 500,
      ease: "inOut(2)",
    });
  });

  return (
    <section id="console" className="preview">
      <h2>Your team sees what needs a person</h2>
      <p className="section-lead">
        Every shipment, every message and every courier update in one place. Refusals, unclear cases and customers who
        go quiet are handed over with the reason. The names and numbers below are invented.
      </p>
      <div className="preview-frame" ref={frame}>
        <div className="preview-window" data-reveal>
          <div className="preview-bar">
            <strong>Shipments</strong>
            <div role="group" aria-label="Show">
              {FILTERS.map(({ id, name }) => (
                <button key={id} type="button" aria-pressed={id === filter} onClick={() => setFilter(id)}>
                  {name}
                </button>
              ))}
            </div>
            <span>Neem &amp; Co, example data</span>
          </div>
          <table>
            <caption className="sr-only">Example shipments</caption>
            <thead>
              <tr>
                <th scope="col">Customer</th>
                <th scope="col" className="wide">
                  City
                </th>
                <th scope="col">Why it failed</th>
                <th scope="col" className="wide">
                  New time
                </th>
                <th scope="col">Status</th>
              </tr>
            </thead>
            <tbody>
              {ROWS.filter(([, , , , state]) => filter === "all" || state === filter).map(
                ([name, city, why, slot, state, status]) => {
                  const { tone, icon: Icon } = STATES[state];
                  return (
                    <tr key={name}>
                      <th scope="row">{name}</th>
                      <td className="wide">{city}</td>
                      <td>{why}</td>
                      <td className="wide">{slot}</td>
                      <td>
                        <Badge tone={tone}>
                          <Icon aria-hidden="true" />
                          {status}
                        </Badge>
                      </td>
                    </tr>
                  );
                },
              )}
            </tbody>
          </table>
          <div className="preview-charts">
            <PerDay />
            <figure>
              <figcaption>
                <h3>Why deliveries failed</h3>
                <p>Two weeks. Example data.</p>
              </figcaption>
              <dl>
                {REASONS.map(([reason, n]) => (
                  <div key={reason}>
                    <dt>{reason}</dt>
                    <dd>{n}</dd>
                    <dd className="reason-bar" aria-hidden="true">
                      <i ref={(bar) => bar?.style.setProperty("width", `${(n / MOST) * 100}%`)} />
                    </dd>
                  </div>
                ))}
              </dl>
            </figure>
          </div>
        </div>
      </div>
      <p className="preview-more">
        <ButtonLink to="/desk">Open the working console</ButtonLink>
      </p>
    </section>
  );
}
