import { CircleCheckBig, IndianRupee, LayoutDashboard, MessageCircle, MessagesSquare, Workflow } from "lucide-react";
import { useEffect } from "react";
import { Link } from "wouter";
import { Brand } from "../../app/Brand";
import { ThemeToggle } from "../../app/ThemeToggle";
import { ButtonLink } from "../../ui";
import { Calculator } from "./Calculator";
import { Choices } from "./Choices";
import { ConsolePreview } from "./ConsolePreview";
import { ExampleChat } from "./ExampleChat";
import { HowItWorks } from "./HowItWorks";
import { Journey } from "./journey/Journey";
import { LiveNumbers } from "./LiveNumbers";
import { Promises } from "./Promises";
import { ProofPicture } from "./ProofPicture";
import { Record } from "./record/Record";

/** The parts of this page. A desktop has them at the top, a phone in the floating bar. */
const PARTS = [
  { href: "#how", name: "How it works", short: "How", icon: Workflow },
  { href: "#console", name: "Console", short: "Console", icon: MessagesSquare },
  { href: "#proof", name: "Proof", short: "Proof", icon: CircleCheckBig },
  { href: "#savings", name: "Savings", short: "Savings", icon: IndianRupee },
];

function PhoneBar() {
  const links = PARTS.map(({ href, short, icon: Icon }) => (
    <a key={href} href={href}>
      <span className="nav-icon">
        <Icon aria-hidden="true" />
      </span>
      <span>{short}</span>
    </a>
  ));
  return (
    <nav className="tabbar" aria-label="On this page">
      {links.slice(0, 2)}
      <Link href="/try" className="is-main">
        <span className="nav-icon">
          <MessageCircle aria-hidden="true" />
        </span>
        <span>Try it</span>
      </Link>
      {links.slice(2)}
    </nav>
  );
}

function Actions() {
  return (
    <div className="actions">
      <ButtonLink to="/try" variant="primary" size="lg" icon={MessageCircle}>
        Try as customer
      </ButtonLink>
      <ButtonLink to="/desk" size="lg" icon={LayoutDashboard}>
        View the console
      </ButtonLink>
    </div>
  );
}

export function Landing() {
  useEffect(() => {
    document.title = "SecondKnock: rebook failed deliveries over chat";
  }, []);

  return (
    <div className="landing">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <header className="site-head">
        <Brand />
        <nav aria-label="On this page">
          {PARTS.map(({ href, name }) => (
            <a key={href} href={href}>
              {name}
            </a>
          ))}
        </nav>
        <ThemeToggle />
        <ButtonLink to="/login" size="sm">
          Sign in
        </ButtonLink>
      </header>

      <main id="main" tabIndex={-1}>
        <section className="hero">
          <div className="hero-text">
            <h1>
              Rebook failed deliveries <span className="word">over chat</span>
            </h1>
            <p className="lead">
              When a cash-on-delivery parcel cannot be delivered, SecondKnock asks the customer in their own language,
              agrees a new time, and writes it to your courier.
            </p>
            <Actions />
            <p className="pitch">One customer decision, at most one courier action, with proof.</p>
          </div>
          <Journey />
        </section>

        {/* The backend has no numbers to give yet, so this shows nothing. */}
        <LiveNumbers numbers={null} />

        <Choices />
        <HowItWorks />
        <Record />
        <ConsolePreview />
        <ExampleChat />
        <ProofPicture />
        <Promises />
        <Calculator />

        <section className="closing">
          <div>
            <h2>See it from both sides</h2>
            <p>Answer as the customer, then look at the same case as the operations desk.</p>
          </div>
          <Actions />
        </section>
      </main>

      <footer className="site-foot">
        <p>
          SecondKnock is a pilot build. It runs against a courier test system, not live parcels. Its chat runs in the
          browser and in Telegram. The channel for WhatsApp is built and tested with a stand-in, and is off here: it
          needs a paid business account.
        </p>
        <p>
          Map:{" "}
          <a href="https://github.com/datameet/maps/blob/master/Country/india-composite.geojson" rel="noreferrer">
            India boundaries
          </a>{" "}
          by the DataMeet India community, simplified,{" "}
          <a href="https://creativecommons.org/licenses/by/4.0/" rel="noreferrer">
            CC BY 4.0
          </a>
          .
        </p>
      </footer>
      <PhoneBar />
    </div>
  );
}
