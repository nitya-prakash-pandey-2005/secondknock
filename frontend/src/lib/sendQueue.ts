import type { Message } from "./contract";
import { ApiError, messageOf } from "./api";
import { dropAll, keep, kept } from "./keep";

/** A message that the server has not confirmed yet. Its ID never changes, so a repeat is harmless. */
export interface Outgoing {
  id: string;
  text: string;
  /** When the person pressed Send. */
  at: number;
  /** The newest message on screen at that moment. */
  afterSeq: number;
  /** `refused`: the server said no, so sending the same text again is pointless. */
  state: "sending" | "failed" | "refused";
  problem?: string;
}

const PAUSES_MS = [1_000, 3_000, 8_000];
/** After this long, a person decides whether the message still makes sense. */
const STALE_MS = 10 * 60_000;

type Post<T> = (text: string, id: string) => Promise<T>;

/** 128 random bits as a UUID. `crypto.randomUUID` is missing on plain http pages. */
export function newId(): string {
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = ((b[6] ?? 0) & 0x0f) | 0x40;
  b[8] = ((b[8] ?? 0) & 0x3f) | 0x80;
  const hex = Array.from(b, (n) => n.toString(16).padStart(2, "0")).join("");
  return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join("-");
}

/**
 * Sends the messages of one conversation, one at a time and in order.
 *
 * Every message is stored before it is sent and removed only when the server has answered. So
 * after a lost connection or a reload it goes again with the same ID, and the server can tell
 * that it is the same message.
 */
export class SendQueue<T> {
  private items: readonly Outgoing[];
  private readonly listeners = new Set<() => void>();
  private readonly takers = new Set<(answer: T) => void>();
  private running = false;
  private closed = false;
  private wake: (() => void) | null = null;

  constructor(
    private readonly key: string,
    private readonly post: Post<T>,
  ) {
    const now = Date.now();
    this.items = (kept<Outgoing[]>(key) ?? []).map((m) => {
      if (m.state === "refused") return m;
      if (now - m.at < STALE_MS) return { ...m, state: "sending", problem: undefined };
      return { ...m, state: "failed", problem: "This was written a while ago." };
    });
    globalThis.addEventListener?.("online", () => this.retry());
  }

  getSnapshot = () => this.items;

  subscribe = (listener: () => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  /** Hands every answer of the server to the screen that is open, if there is one. */
  onAnswer(taker: (answer: T) => void) {
    this.takers.add(taker);
    return () => {
      this.takers.delete(taker);
    };
  }

  add(text: string, afterSeq: number) {
    this.change([...this.items, { id: newId(), text, at: Date.now(), afterSeq, state: "sending" }]);
    this.retry();
  }

  /** Tries the unsent messages again, now. They keep their IDs. */
  retry() {
    this.change(this.items.map((m) => (m.state === "failed" ? { ...m, state: "sending", problem: undefined } : m)));
    this.wake?.();
    void this.drain();
  }

  /** For when a screen opens, perhaps after a reload or a new sign-in. An old message waits for a person. */
  resume() {
    if (this.items.every((m) => Date.now() - m.at < STALE_MS)) this.retry();
  }

  /** Forgets everything, for a sign-out. */
  close() {
    this.change([]);
    this.closed = true;
  }

  remove(id: string) {
    this.change(this.items.filter((m) => m.id !== id));
  }

  private change(items: readonly Outgoing[]) {
    if (this.closed) return;
    this.items = items;
    keep(this.key, items);
    for (const listener of this.listeners) listener();
  }

  private async drain() {
    if (this.running) return;
    this.running = true;
    try {
      for (let next = this.next(); next; next = this.next()) if (!(await this.deliver(next))) break;
    } finally {
      this.running = false;
    }
  }

  /** The oldest unsent message. One that failed holds back the later ones, to keep the order. */
  private next() {
    const waiting = this.items.find((m) => m.state !== "refused");
    return waiting?.state === "sending" ? waiting : undefined;
  }

  private async deliver({ id, text }: Outgoing): Promise<boolean> {
    for (let attempt = 0; ; attempt += 1) {
      try {
        const answer = await this.post(text, id);
        for (const taker of this.takers) taker(answer);
        this.remove(id);
        return true;
      } catch (error) {
        const pause = PAUSES_MS[attempt];
        const refused = error instanceof ApiError && !error.temporary && error.status !== 401;
        if (refused) {
          this.mark(id, "refused", messageOf(error));
          return true;
        }
        const wait = error instanceof ApiError ? (error.retryAfter ?? 0) * 1_000 : 0;
        const giveUp = !(error instanceof ApiError) || error.status === 401 || pause === undefined || wait > 15_000;
        if (giveUp) {
          this.mark(id, "failed", messageOf(error));
          return false;
        }
        await this.sleep(Math.max(pause, wait));
      }
    }
  }

  private mark(id: string, state: Outgoing["state"], problem: string) {
    this.change(this.items.map((m) => (m.id === id ? { ...m, state, problem } : m)));
  }

  /** Waits, unless the network comes back or the person asks to try now. */
  private sleep(ms: number) {
    return new Promise<void>((resolve) => {
      const done = () => {
        clearTimeout(timer);
        this.wake = null;
        resolve();
      };
      const timer = setTimeout(done, ms);
      this.wake = done;
    });
  }
}

/**
 * Leaves out what the server already shows. The answers carry no message ID, so for the short
 * time between "stored" and "answered" this compares the author, the text and the order.
 */
export function notYetShown(outgoing: readonly Outgoing[], messages: readonly Message[], author: Message["author"]) {
  const taken = new Set<number>();
  return outgoing.filter((mine) => {
    if (mine.state === "refused") return true;
    const same = messages.find(
      (m) => m.author === author && m.seq > mine.afterSeq && m.text.trim() === mine.text.trim() && !taken.has(m.seq),
    );
    if (same) taken.add(same.seq);
    return !same;
  });
}

const queues = new Map<string, SendQueue<unknown>>();

/** One queue for each conversation. It keeps sending while another screen is open. */
export function queueFor<T>(key: string, post: Post<T>): SendQueue<T> {
  let queue = queues.get(key) as SendQueue<T> | undefined;
  if (!queue) {
    queue = new SendQueue(key, post);
    queues.set(key, queue as SendQueue<unknown>);
  }
  return queue;
}

/** Nothing that one person typed may be sent, or read, by the next person at this computer. */
export function forgetQueues(start: string) {
  for (const [key, queue] of queues) {
    if (!key.startsWith(start)) continue;
    queue.close();
    queues.delete(key);
  }
  dropAll(start);
}
