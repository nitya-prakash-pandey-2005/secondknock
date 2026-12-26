import { History } from "lucide-react";
import { useEffect, useRef } from "react";
import { Link } from "wouter";
import { api } from "../../lib/api";
import type { Detail } from "../../lib/contract";
import { useLoad } from "../../lib/useLoad";
import { Button, Card, ready, Timeline } from "../../ui";
import { entriesOf } from "./storyOf";
import "./act.css";

/** The parcel's story. This conversation shows at once, and what came before it follows. */
export function Story({ detail }: { detail: Detail }) {
  const { value, refresh } = useLoad(detail.ref, (signal) => api.story(detail.ref, signal));
  const newest = detail.timeline.at(-1)?.seq;
  const seen = useRef(newest);
  useEffect(() => {
    if (seen.current === newest) return;
    seen.current = newest;
    refresh();
  }, [newest, refresh]);

  const entries = entriesOf(detail, value.status === "ready" ? value.data : undefined);
  return (
    <Card title="Timeline" icon={History} hue="teal">
      {value.status === "error" && (
        <div className="story-missing">
          <p>What happened before this conversation could not be loaded.</p>
          <Button size="sm" onClick={refresh}>
            Try again
          </Button>
        </div>
      )}
      <Timeline
        label="Timeline"
        events={ready(
          entries.map(({ other, ...event }) => ({
            ...event,
            more: other && (
              <details className="story-other">
                <summary>What happened in it</summary>
                <Timeline label={`${event.title}, ${event.time}`} events={ready(other.events)} />
                <Link href={`/desk/${other.ref}`}>Open this conversation</Link>
              </details>
            ),
          })),
        )}
      />
    </Card>
  );
}
