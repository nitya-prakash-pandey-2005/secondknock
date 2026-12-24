import { LayoutDashboard, MessageCircle } from "lucide-react";
import { useEffect } from "react";
import { Brand } from "../../app/Brand";
import { ButtonLink } from "../../ui";
import { Calculator } from "./Calculator";
import { ConsolePreview } from "./ConsolePreview";
import { ExampleChat } from "./ExampleChat";
import { HowItWorks } from "./HowItWorks";
import { Journey } from "./journey/Journey";
import { LiveNumbers } from "./LiveNumbers";
import { Promises } from "./Promises";
import { ProofPicture } from "./ProofPicture";
import { Record } from "./record/Record";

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
          <a href="#how">How it works</a>
          <a href="#console">Console</a>
          <a href="#proof">Proof</a>
          <a href="#savings">Savings</a>
        </nav>
        <ButtonLink to="/login" size="sm">
          Sign in
        </ButtonLink>
      </header>

      <main id="main" tabIndex={-1}>
        <section className="hero">
          <div className="hero-text">
            <h1>Rebook failed deliveries over chat</h1>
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
          SecondKnock is a pilot build. It runs against a courier test system, not live parcels, and its chat runs in
          the browser, not on WhatsApp.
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
    </div>
  );
}
