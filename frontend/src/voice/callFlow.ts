import { ApiError } from "../lib/api";
import type { Call, CallStep, Chat, HangUp, Language, Spoken } from "../lib/contract";
import { newId } from "../lib/sendQueue";
import type { Microphone, MicrophoneEvents } from "./microphone";
import { qualityOf } from "./quality";
import { evenOut, toPcm16 } from "./signal";
import { TurnFinder } from "./turns";
import type { Voice } from "./voice";

/**
 * One call, from the ring to the end. One side speaks at a time:
 *
 *     ringing -> connecting -> speaking -> listening -> thinking -> speaking -> ... -> over
 *
 * The server decides what is said and what is booked. This only knows whose turn it is, when the
 * customer has finished, and what to do when something does not work. If the page goes away
 * without a word, the server notices that by itself.
 */
export type Phase = "ringing" | "connecting" | "speaking" | "listening" | "thinking" | "over";

/** `elsewhere`: another window has it. `ended`: the server ended it. */
export type Ending = HangUp | "finished" | "elsewhere" | "ended";

export interface CallView {
  phase: Phase;
  isMuted: boolean;
  /** Somebody is speaking right now, while it is their turn. */
  isHearing: boolean;
  /** The sentence that is being said, or was said last. */
  sentence: string;
  language: Language;
  /** What the speech service understood the last time. */
  heard: string | null;
  /** The last request had no answer and goes out again. */
  isRetrying: boolean;
  ending: Ending | null;
  /** What a screen reader has to tell, because it cannot be heard. */
  news: string;
}

export interface CallServer {
  answer: (device: string) => Promise<CallStep>;
  speak: (turn: { device: string; client_message_id: string }, sound: ArrayBuffer) => Promise<CallStep>;
  end: (device: string, reason: HangUp) => Promise<Chat>;
}

export interface CallParts {
  server: CallServer;
  voice: Voice;
  openMicrophone: (events: MicrophoneEvents) => Promise<Microphone>;
  onChat: (chat: Chat) => void;
}

/** Like the server, which also ends a call that nobody answers. The clocks of the two may differ. */
const RINGS_MS = 45_000;
const QUIET_MS = 8_000;
const QUIET_AGAIN_MS = 2_000;
const SLOW_MS = 4_000;
const PAUSES_MS = [1_000, 3_000, 6_000];
const LONGEST_PAUSE_MS = 15_000;
/** The same as on the server, which only counts the turns that it gets. */
const MOST_MISSES = 3;

const sleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

export class CallFlow {
  private view: CallView;
  private readonly listeners = new Set<() => void>();
  private readonly device = newId();
  private readonly turns = new TurnFinder();
  private microphone: Microphone | null = null;
  private prompts: CallStep["prompts"] | null = null;
  private quietTimer: ReturnType<typeof setTimeout> | undefined;
  private wasAskedTwice = false;
  private misses = 0;
  private ringTimer: ReturnType<typeof setTimeout> | undefined;

  constructor(
    private readonly parts: CallParts,
    language: Language,
  ) {
    this.view = {
      phase: "ringing",
      isMuted: false,
      isHearing: false,
      sentence: "",
      language,
      heard: null,
      isRetrying: false,
      ending: null,
      news: "",
    };
  }

  getSnapshot = () => this.view;

  subscribe = (listener: () => void) => {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  };

  /** The panel is on the screen. */
  ring = () => {
    if (this.view.phase !== "ringing") return;
    this.parts.voice.ring();
    this.ringTimer = setTimeout(() => this.view.phase === "ringing" && void this.end("missed"), RINGS_MS);
  };

  // ---------- what the customer does ----------

  /** The microphone comes first. If it is refused, nobody has to listen to a voice in vain. */
  answer = async () => {
    if (this.view.phase !== "ringing") return;
    clearTimeout(this.ringTimer);
    this.parts.voice.wake();
    this.show({ phase: "connecting" });
    try {
      const microphone = await this.parts.openMicrophone({
        onSound: this.onSound,
        onLost: () => void this.end("no_microphone"),
      });
      if (this.isOver) return microphone.close();
      this.microphone = microphone;
    } catch {
      return this.end("no_microphone");
    }
    await this.ask(() => this.parts.server.answer(this.device));
  };

  decline = () => this.end("declined");
  hangUp = () => this.end("hung_up");
  typeInstead = () => this.end("typed");

  toggleMute = () => {
    const isMuted = !this.view.isMuted;
    this.turns.forget();
    this.show({ isMuted, isHearing: false });
    if (this.view.phase === "listening") this.watchForQuiet(isMuted ? null : QUIET_MS);
  };

  /** The page closes, or shows something else. A call that only rings goes on ringing. */
  leave = () => {
    if (this.view.phase === "ringing") clearTimeout(this.ringTimer);
    else if (!this.isOver) void this.end("lost");
  };

  /** What the server says about the call, each time the page has asked. */
  sync = (call: Call | null) => {
    if (this.view.phase === "ringing") {
      if (call?.state === "active") this.close("elsewhere");
      if (call?.state === "ended") this.close("ended");
    }
    // While it is somebody else's turn, the answer is on its way and tells more.
    if (this.view.phase === "listening" && call?.state === "ended") this.close("ended");
  };

  // ---------- one turn after the other ----------

  private get isOver() {
    return this.view.phase === "over";
  }

  /** Sends a request until it is answered, and does what the answer says. */
  private async ask(request: () => Promise<CallStep>) {
    for (let attempt = 0; !this.isOver; attempt += 1) {
      try {
        const step = await request();
        this.show({ isRetrying: false });
        return await this.follow(step);
      } catch (error) {
        const code = error instanceof ApiError ? error.code : "";
        if (code === "call_over") return this.close("ended");
        if (code === "other_window") return this.close("elsewhere");
        if (code === "bad_audio" || code === "too_much_audio") return this.askAgain();
        const isTemporary = error instanceof ApiError && error.temporary;
        const pause = Math.max(PAUSES_MS[attempt] ?? Infinity, ((error as ApiError).retryAfter ?? 0) * 1_000);
        if (!isTemporary || pause > LONGEST_PAUSE_MS) return this.end("lost");
        this.show({ isRetrying: true });
        await sleep(pause);
      }
    }
  }

  private async follow(step: CallStep) {
    if (this.isOver) return;
    this.prompts = step.prompts;
    this.show({ language: step.language, heard: step.heard ?? this.view.heard });
    this.parts.onChat(step.chat);
    if (step.heard) this.misses = 0;
    await this.say(step.say);
    if (this.isOver) return;
    if (step.is_over) return this.close("finished");
    this.wasAskedTwice = false;
    await this.listen();
  }

  private async say(sentences: readonly Spoken[]) {
    this.show({ phase: "speaking", isHearing: false });
    for (const sentence of sentences) {
      if (this.isOver) return;
      await this.utter(sentence);
    }
  }

  private utter(sentence: Spoken) {
    const isAudible = this.parts.voice.canSay(sentence);
    this.show({ sentence: sentence.text, news: isAudible ? "" : sentence.text });
    return this.parts.voice.say(sentence);
  }

  private async listen() {
    await this.parts.voice.tone();
    if (this.isOver) return;
    this.turns.forget();
    this.show({ phase: "listening", news: "" });
    this.watchForQuiet(this.view.isMuted ? null : QUIET_MS);
  }

  private onSound = (samples: Float32Array, clipped: number) => {
    if (this.view.phase !== "listening" || this.view.isMuted) return this.turns.learn(samples);
    const turn = this.turns.hear(samples, clipped);
    if (this.turns.isHearing !== this.view.isHearing) this.show({ isHearing: this.turns.isHearing });
    if (!turn) return;
    const quality = qualityOf(turn);
    if (quality === "noise") return;
    clearTimeout(this.quietTimer);
    void (quality === "good" ? this.send(toPcm16(evenOut(turn.sound))) : this.askAgain());
  };

  private async send(sound: ArrayBuffer) {
    this.show({ phase: "thinking" });
    const turn = { device: this.device, client_message_id: newId() };
    let comfort = Promise.resolve();
    const slow = setTimeout(() => {
      if (this.prompts && this.view.phase === "thinking") comfort = this.utter(this.prompts.moment);
    }, SLOW_MS);
    await this.ask(async () => {
      const step = await this.parts.server.speak(turn, sound);
      clearTimeout(slow);
      // "One moment" is said to the end before the answer comes.
      await comfort;
      return step;
    });
    clearTimeout(slow);
  }

  /** The recording is not good enough to pay for it. */
  private async askAgain() {
    this.misses += 1;
    if (this.misses >= MOST_MISSES || !this.prompts) return this.end("not_heard");
    await this.say([this.prompts.say_again]);
    if (!this.isOver) await this.listen();
  }

  private watchForQuiet(ms: number | null) {
    clearTimeout(this.quietTimer);
    if (ms !== null) this.quietTimer = setTimeout(() => void this.onQuiet(), ms);
  }

  private async onQuiet() {
    if (this.view.phase !== "listening") return;
    if (this.turns.isHearing) return this.watchForQuiet(QUIET_AGAIN_MS);
    if (this.wasAskedTwice || !this.prompts) return this.end("silent");
    this.wasAskedTwice = true;
    await this.say([this.prompts.still_there]);
    if (!this.isOver) await this.listen();
  }

  // ---------- the end ----------

  private async end(reason: HangUp) {
    if (this.isOver) return;
    this.close(reason);
    try {
      this.parts.onChat(await this.parts.server.end(this.device, reason));
    } catch {
      // The server ends a call by itself when it hears nothing any more.
    }
  }

  private close(ending: Ending) {
    if (this.isOver) return;
    clearTimeout(this.ringTimer);
    clearTimeout(this.quietTimer);
    this.microphone?.close();
    this.parts.voice.close();
    this.show({ phase: "over", ending, isHearing: false, isRetrying: false, news: "" });
  }

  private show(change: Partial<CallView>) {
    this.view = { ...this.view, ...change };
    for (const listener of this.listeners) listener();
  }
}
