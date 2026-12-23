const STEPS = [
  {
    title: "A delivery fails",
    text: "The courier records why: nobody was reached, the address was unclear, or the cash was not ready.",
  },
  {
    title: "The customer fixes it in chat",
    text: "They pick a new day, correct the address, switch to paying online, or cancel. In English, Hindi, Hinglish or Tamil.",
  },
  {
    title: "The courier gets one clear instruction",
    text: "SecondKnock asks for a yes, writes the change to the courier system, checks it arrived, and then tells the customer.",
  },
];

export function HowItWorks() {
  return (
    <section id="how">
      <h2>How it works</h2>
      <ol className="steps">
        {STEPS.map((s, i) => (
          <li key={s.title}>
            <span className="step-number" aria-hidden="true">
              {i + 1}
            </span>
            <h3>{s.title}</h3>
            <p>{s.text}</p>
          </li>
        ))}
      </ol>
      <p className="aside">
        Your operations desk sees every chat and can take over. Refusals, unclear cases and customers who go quiet are
        handed to a person with the reason.
      </p>
    </section>
  );
}
