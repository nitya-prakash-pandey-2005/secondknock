import { BadgeCheck, IndianRupee, MessageCircleReply, Send, UserRound } from "lucide-react";
import type { Flow, Outcome, Overview as Data } from "../../lib/contract";
import { count, rupees, shortTime } from "../../lib/format";
import type { Async } from "../../ui";
import { AsyncView, ButtonLink, Facts } from "../../ui";
import { Decisions } from "./Decisions";
import { FlowPicture } from "./FlowPicture";
import "./overview.css";

const bookedOf = (flow: Flow) => flow.ends.find((end) => end.outcome === "booked")?.total ?? 0;
const worth = (flow: Flow) => (flow.booked_inr === null ? null : rupees(Number(flow.booked_inr)));

interface OverviewProps {
  value: Async<Data>;
  /** On a small screen the list follows below, so the newest decisions are fewer. */
  brief?: boolean;
  chosen?: string;
  hrefOf: (outcome: Outcome, from: string) => string;
  waitingHref: string;
}

/** What the desk shows before a conversation is chosen: today, the last week, and the newest proof. */
export function Overview({ value, brief, chosen, hrefOf, waitingHref }: OverviewProps) {
  return (
    <section className="overview" aria-label="Overview">
      <AsyncView value={value} lines={8}>
        {({ today, period, waiting, decisions, first }) => (
          <>
            <Facts
              facts={[
                {
                  label: "Need a person now",
                  icon: UserRound,
                  hue: "sun",
                  value: count(waiting.count),
                  note: waiting.longest_since
                    ? `Longest since ${shortTime(waiting.longest_since)}`
                    : "Nobody is waiting",
                  href: waiting.count ? waitingHref : undefined,
                },
                {
                  label: "Contacted today",
                  icon: Send,
                  hue: "brand",
                  value: count(today.contacted),
                  note: `${count(period.contacted)} in 7 days`,
                },
                {
                  label: "Answered today",
                  icon: MessageCircleReply,
                  hue: "violet",
                  value: count(today.answered),
                  note: `${count(period.answered)} in 7 days`,
                },
                {
                  label: "Booked today",
                  icon: BadgeCheck,
                  hue: "green",
                  value: count(bookedOf(today)),
                  note: `${count(bookedOf(period))} in 7 days`,
                },
                {
                  label: "Value booked",
                  icon: IndianRupee,
                  hue: "pink",
                  value: worth(today) ?? "None yet",
                  note: worth(period) ? `${worth(period)} in 7 days` : "No amounts yet",
                },
              ]}
            />
            <section className="deep" aria-labelledby="flow-title">
              <h2 id="flow-title">
                {period.contacted === 0
                  ? "No failed delivery in the last 7 days"
                  : period.contacted === 1
                    ? "What became of 1 failed delivery"
                    : `What became of ${count(period.contacted)} failed deliveries`}
              </h2>
              <p className="quiet">
                Last 7 days{period.includes_simulated && ", with simulated customers"}. Booked does not mean delivered.
              </p>
              {period.contacted > 0 ? (
                <FlowPicture flow={period} chosen={chosen} hrefOf={(outcome) => hrefOf(outcome, first)} />
              ) : (
                <ButtonLink to="/try">Try as customer</ButtonLink>
              )}
            </section>
            <Decisions decisions={brief ? decisions.slice(0, 2) : decisions} />
          </>
        )}
      </AsyncView>
    </section>
  );
}
