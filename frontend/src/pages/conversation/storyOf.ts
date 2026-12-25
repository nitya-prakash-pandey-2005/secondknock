import type { Detail, OtherConversation, Story, TimelineItem } from "../../lib/contract";
import { fullTime } from "../../lib/format";
import { eventLabel, lifecycleLabel } from "../../lib/labels";
import type { TimelineEvent } from "../../ui";
import { eventDetail } from "./caseState";
import { attemptDetail, attemptTitle } from "./staffWords";

export interface Entry extends TimelineEvent {
  /** Another conversation about the same parcel. It can be opened in place. */
  other?: { ref: string; events: TimelineEvent[] };
}

const NOTHING: Story = { attempts: [], others: [], people: [] };

/** One event in words. `who` is the login of the person who did it. */
function inOwnWords(event: TimelineItem, who: string | undefined): TimelineEvent {
  const detail = [who && `By ${who}`, eventDetail(event.data)].filter(Boolean).join(". ");
  return { id: String(event.seq), time: fullTime(event.at), detail: detail || undefined, ...eventLabel(event) };
}

/**
 * Everything that is known about the parcel, the oldest first: failed attempts, the other
 * conversations, and the events of this one. Without `story` only the last of these.
 */
export function entriesOf(detail: Pick<Detail, "timeline" | "started_at">, story: Story = NOTHING): Entry[] {
  const people = new Map(story.people.map((p) => [p.seq, p.login]));
  const toEvent = (e: TimelineItem) => inOwnWords(e, people.get(e.seq));
  const other = (c: OtherConversation): Entry => ({
    id: `conversation ${c.ref}`,
    time: fullTime(c.started_at),
    title: c.started_at < detail.started_at ? "An earlier conversation" : "A newer conversation",
    detail: lifecycleLabel(c.lifecycle).label,
    other: { ref: c.ref, events: c.timeline.map(toEvent) },
  });
  const dated: { at: number; entry: Entry }[] = [
    ...story.attempts.map((a, i) => ({
      at: Date.parse(a.at ?? a.noticed_at),
      entry: {
        id: `attempt ${i}`,
        time: fullTime(a.at ?? a.noticed_at),
        title: attemptTitle(a),
        detail: attemptDetail(a),
        tone: "alert" as const,
      },
    })),
    ...story.others.map((c) => ({ at: Date.parse(c.started_at), entry: other(c) })),
    ...detail.timeline.map((e) => ({ at: Date.parse(e.at), entry: toEvent(e) })),
  ];
  // The sort keeps the order of events with the same time.
  return dated.sort((a, b) => a.at - b.at).map(({ entry }) => entry);
}
