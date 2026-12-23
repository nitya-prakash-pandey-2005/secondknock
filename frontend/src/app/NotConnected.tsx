import { Cable } from "lucide-react";
import { ButtonLink, Card } from "../ui";
import { AppShell } from "./AppShell";

interface NotConnectedProps {
  title: string;
  /** What this screen will show, in one sentence. */
  will: string;
}

/** An honest stand-in: it says what is missing and shows no made-up data. */
export function NotConnected({ title, will }: NotConnectedProps) {
  return (
    <AppShell title={title}>
      <Card title="This screen is being connected" icon={Cable} tone="watch">
        <div className="stack">
          <p>{will}</p>
          <p>
            It does not talk to the SecondKnock server yet, so there is nothing to show. We do not fill it with sample
            data.
          </p>
          <p>
            <ButtonLink to="/">Back to the overview</ButtonLink>
          </p>
        </div>
      </Card>
    </AppShell>
  );
}
