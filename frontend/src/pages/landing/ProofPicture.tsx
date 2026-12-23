import { Check, Receipt, X } from "lucide-react";

const KEY = "7f3a";

function Key() {
  return <code>key {KEY}</code>;
}

/** Drawn with HTML instead of a picture, so the words stay readable on a phone and to a screen reader. */
export function ProofPicture() {
  return (
    <section id="proof">
      <h2>One customer decision, at most one courier action, with proof</h2>
      <p className="section-lead">
        Courier systems sometimes do the work and then lose the reply. Asking again carelessly books the same parcel
        twice. SecondKnock gives every decision its own key and repeats that key when it asks again.
      </p>
      <figure className="proof">
        <div className="proof-heads" aria-hidden="true">
          <span>SecondKnock</span>
          <span>Courier system</span>
        </div>
        <ol>
          <li className="go">
            <p>
              Book Saturday afternoon <Key />
            </p>
            <span className="wire" aria-hidden="true" />
            <p className="outcome">
              <Check aria-hidden="true" /> Books it and stores the key
            </p>
          </li>
          <li className="back lost">
            <p>No answer. Was it booked?</p>
            <span className="wire" aria-hidden="true">
              <X />
            </span>
            <p className="outcome">The reply is lost on the way</p>
          </li>
          <li className="go">
            <p>
              Ask again with the same <Key />
            </p>
            <span className="wire" aria-hidden="true" />
            <p className="outcome">
              <Check aria-hidden="true" /> Knows the key. Books nothing new
            </p>
          </li>
          <li className="back">
            <p>Now the customer hears “booked”</p>
            <span className="wire" aria-hidden="true" />
            <p className="outcome">Repeats its earlier answer</p>
          </li>
        </ol>
        <figcaption>
          <Receipt aria-hidden="true" />
          <span>
            <strong>The receipt:</strong> 1 decision, 2 requests, 1 courier action. It keeps the customer's words, the
            key and the courier's confirmation together.
          </span>
        </figcaption>
      </figure>
      <p className="aside">
        This depends on the courier system honouring the key. If its record still disagrees, the customer is told the
        request is received, not booked, and a person gets the case with the evidence.
      </p>
    </section>
  );
}
