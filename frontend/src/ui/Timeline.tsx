import type { ReactNode } from "react";
import { type Async, AsyncView, EmptyState } from "./async";
import type { Tone } from "./Badge";

export interface TimelineEvent {
  id: string;
  /** Already formatted, for example "14:06". */
  time: string;
  title: string;
  detail?: string;
  /** What can be opened below it. */
  more?: ReactNode;
  tone?: Tone;
}

interface TimelineProps {
  label: string;
  events: Async<TimelineEvent[]>;
}

export function Timeline({ label, events }: TimelineProps) {
  return (
    <AsyncView
      value={events}
      isEmpty={(data) => data.length === 0}
      empty={<EmptyState title="Nothing has happened yet" />}
    >
      {(data) => (
        <ol className="timeline" aria-label={label}>
          {data.map((e) => (
            <li key={e.id} className={`tone-${e.tone ?? "neutral"}`}>
              <span className="timeline-time">{e.time}</span>
              <div>
                <p className="timeline-title">{e.title}</p>
                {e.detail && <p className="timeline-detail">{e.detail}</p>}
                {e.more}
              </div>
            </li>
          ))}
        </ol>
      )}
    </AsyncView>
  );
}
