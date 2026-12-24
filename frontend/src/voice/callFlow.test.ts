import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../lib/api";
import type { CallStep, Chat, Spoken } from "../lib/contract";
import { CallFlow, type CallServer } from "./callFlow";
import type { MicrophoneEvents } from "./microphone";
import { RATE } from "./signal";
import { noise, pieces, silence, tone, voice as speech } from "./sounds";

const line = (text: string): Spoken => ({ text, aloud: text, voice: "en", parts: [], is_private: false });
const PROMPTS = {
  say_again: line("Say it again."),
  still_there: line("Still there?"),
  moment: line("One moment."),
  trouble: line("Trouble."),
};
const CHAT = { id: "c1", call: { state: "active", outcome: null } } as unknown as Chat;
const step = (say: string[], more: Partial<CallStep> = {}): CallStep => ({
  chat: CHAT,
  language: "en",
  heard: null,
  say: say.map(line),
  is_over: false,
  prompts: PROMPTS,
  ...more,
});
const lost = () => new ApiError(0, "no_connection", "");
const refused = (code: string) => new ApiError(409, code, "");

/** A page with a call that rings. Nothing in it needs a browser, a microphone or a server. */
function page() {
  const said: string[] = [];
  const order: string[] = [];
  const events: { current: MicrophoneEvents | null } = { current: null };
  const microphone = { close: vi.fn() };
  const server = {
    answer: vi.fn<CallServer["answer"]>(async () => {
      order.push("server");
      return step(["Hello!", "Which day?"]);
    }),
    speak: vi.fn<CallServer["speak"]>(async () => step(["Tomorrow. Yes?"], { heard: "tomorrow" })),
    end: vi.fn<CallServer["end"]>(async () => CHAT),
  };
  const voice = {
    wake: vi.fn(),
    ring: vi.fn(),
    say: vi.fn(async (sentence: Spoken) => {
      said.push(sentence.text);
      await new Promise((resolve) => setTimeout(resolve, 1_000));
    }),
    canSay: vi.fn(() => true),
    tone: vi.fn(async () => {
      said.push("(tone)");
    }),
    stop: vi.fn(),
    close: vi.fn(),
  };
  const open = vi.fn(async (given: MicrophoneEvents) => {
    order.push("microphone");
    events.current = given;
    return microphone;
  });
  const onChat = vi.fn();
  const flow = new CallFlow({ server, voice, openMicrophone: open, onChat }, "en");
  flow.ring();
  /** The microphone delivers this sound in real time. */
  const hear = async (sound: Float32Array, clipped = 0) => {
    for (const piece of pieces(sound, 1_600)) {
      events.current?.onSound(piece, clipped);
      await vi.advanceTimersByTimeAsync(100);
    }
  };
  const answered = async () => {
    void flow.answer();
    await vi.advanceTimersByTimeAsync(2_100);
    expect(flow.getSnapshot().phase).toBe("listening");
    await hear(noise(RATE, 2, -62));
    said.length = 0;
  };
  return { flow, server, voice, open, microphone, events, onChat, said, order, hear, answered };
}
const PAUSE = silence(RATE, 1);
const WORDS = speech(RATE, 0.8);

beforeEach(() => void vi.useFakeTimers());
afterEach(() => void vi.useRealTimers());

describe("while it rings", () => {
  it("rings once and is missed after 45 seconds", async () => {
    const { flow, server, voice, open } = page();
    expect(voice.ring).toHaveBeenCalledTimes(1);
    await vi.advanceTimersByTimeAsync(44_000);
    expect(flow.getSnapshot().phase).toBe("ringing");
    await vi.advanceTimersByTimeAsync(1_000);
    expect(flow.getSnapshot()).toMatchObject({ phase: "over", ending: "missed" });
    expect(server.end).toHaveBeenCalledWith(expect.any(String), "missed");
    expect(open).not.toHaveBeenCalled();
  });

  it("can be declined, and then nothing is recorded", async () => {
    const { flow, server, open, onChat } = page();
    await flow.decline();
    expect(server.end).toHaveBeenCalledWith(expect.any(String), "declined");
    expect(open).not.toHaveBeenCalled();
    expect(onChat).toHaveBeenCalledWith(CHAT);
    await vi.advanceTimersByTimeAsync(60_000);
    expect(server.end).toHaveBeenCalledTimes(1);
  });

  it("stops when another window has answered, or when the server ends it", () => {
    const [first, second] = [page(), page()];
    first.flow.sync({ state: "active", outcome: null });
    expect(first.flow.getSnapshot().ending).toBe("elsewhere");
    second.flow.sync({ state: "ended", outcome: "missed" });
    expect(second.flow.getSnapshot().ending).toBe("ended");
    expect(second.server.end).not.toHaveBeenCalled();
  });

  it("goes on ringing when the page is loaded again", async () => {
    const { flow, server } = page();
    flow.leave();
    await vi.advanceTimersByTimeAsync(60_000);
    expect(server.end).not.toHaveBeenCalled();
  });
});

describe("a call", () => {
  it("asks for the microphone before it tells the server", async () => {
    const { flow, order, voice } = page();
    await Promise.all([flow.answer(), flow.answer(), vi.advanceTimersByTimeAsync(3_000)]);
    expect(order).toEqual(["microphone", "server"]);
    expect(voice.wake).toHaveBeenCalledTimes(1);
  });

  it("speaks, gives a tone, listens, and sends what it has heard", async () => {
    const { flow, server, said, hear, onChat } = page();
    void flow.answer();
    await vi.advanceTimersByTimeAsync(500);
    expect(flow.getSnapshot()).toMatchObject({ phase: "speaking", sentence: "Hello!" });
    await vi.advanceTimersByTimeAsync(1_600);
    expect(said).toEqual(["Hello!", "Which day?", "(tone)"]);
    expect(onChat).toHaveBeenCalledWith(CHAT);

    await hear(noise(RATE, 2, -62));
    await hear(WORDS);
    expect(flow.getSnapshot()).toMatchObject({ phase: "listening", isHearing: true });
    server.speak.mockImplementationOnce(async () => {
      expect(flow.getSnapshot()).toMatchObject({ phase: "thinking", isHearing: false });
      return step(["Tomorrow. Yes?"], { heard: "tomorrow" });
    });
    await hear(PAUSE);
    const [turn, sound] = server.speak.mock.calls[0]!;
    expect(turn.device).toBe(server.answer.mock.calls[0]![0]);
    expect(sound.byteLength / 2 / RATE).toBeGreaterThan(0.8);
    expect(sound.byteLength / 2 / RATE).toBeLessThan(1.6);
    expect(flow.getSnapshot()).toMatchObject({ heard: "tomorrow", sentence: "Tomorrow. Yes?" });
  });

  it("ends after the last sentence, and gives the microphone back", async () => {
    const { flow, server, said, hear, answered, microphone, voice } = page();
    await answered();
    server.speak.mockResolvedValueOnce(step(["Booked.", "Goodbye!"], { heard: "yes", is_over: true }));
    await hear(WORDS);
    await hear(PAUSE);
    expect(flow.getSnapshot().phase).toBe("speaking");
    expect(microphone.close).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(2_000);
    expect(said).toEqual(["Booked.", "Goodbye!"]);
    expect(flow.getSnapshot()).toMatchObject({ phase: "over", ending: "finished" });
    expect(microphone.close).toHaveBeenCalled();
    expect(voice.close).toHaveBeenCalled();
    expect(server.end).not.toHaveBeenCalled();
  });

  it("does not listen while the voice speaks or the server thinks", async () => {
    const { flow, server, hear } = page();
    void flow.answer();
    await vi.advanceTimersByTimeAsync(100);
    await hear(WORDS);
    await hear(PAUSE);
    expect(server.speak).not.toHaveBeenCalled();
  });

  it("tells a screen reader only what cannot be heard", async () => {
    const { flow, voice } = page();
    voice.canSay.mockReturnValueOnce(true).mockReturnValueOnce(false);
    void flow.answer();
    await vi.advanceTimersByTimeAsync(500);
    expect(flow.getSnapshot()).toMatchObject({ sentence: "Hello!", news: "" });
    await vi.advanceTimersByTimeAsync(1_000);
    expect(flow.getSnapshot()).toMatchObject({ sentence: "Which day?", news: "Which day?" });
  });

  it("says that it takes a moment, and finishes that sentence first", async () => {
    const { server, said, hear, answered } = page();
    await answered();
    server.speak.mockImplementationOnce(async () => {
      await new Promise((resolve) => setTimeout(resolve, 4_500));
      return step(["Booked."], { heard: "yes", is_over: true });
    });
    await hear(WORDS);
    await hear(PAUSE);
    await vi.advanceTimersByTimeAsync(4_600);
    expect(said).toEqual(["One moment."]);
    await vi.advanceTimersByTimeAsync(1_000);
    expect(said).toEqual(["One moment.", "Booked."]);
  });
});

describe("the customer", () => {
  it.each([
    ["hangUp", "hung_up"],
    ["typeInstead", "typed"],
  ] as const)("%s ends it at once, also in the middle of a sentence", async (press, reason) => {
    const { flow, server, voice, microphone, said } = page();
    void flow.answer();
    await vi.advanceTimersByTimeAsync(500);
    await flow[press]();
    expect(server.end).toHaveBeenCalledWith(server.answer.mock.calls[0]![0], reason);
    expect(voice.close).toHaveBeenCalled();
    expect(microphone.close).toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(5_000);
    expect(said).toEqual(["Hello!"]);
  });

  it("refuses the microphone", async () => {
    const { flow, open, server } = page();
    open.mockRejectedValueOnce(new DOMException("", "NotAllowedError"));
    await flow.answer();
    expect(flow.getSnapshot()).toMatchObject({ phase: "over", ending: "no_microphone" });
    expect(server.answer).not.toHaveBeenCalled();
    expect(server.end).toHaveBeenCalledWith(expect.any(String), "no_microphone");
  });

  it("hangs up before the microphone has opened", async () => {
    const { flow, open, microphone, server } = page();
    let allow = () => {};
    open.mockImplementationOnce(async () => {
      await new Promise<void>((resolve) => (allow = resolve));
      return microphone;
    });
    void flow.answer();
    await flow.hangUp();
    allow();
    await vi.advanceTimersByTimeAsync(10);
    expect(microphone.close).toHaveBeenCalled();
    expect(server.answer).not.toHaveBeenCalled();
  });

  it("loses the microphone in the middle", async () => {
    const { flow, events, answered } = page();
    await answered();
    events.current?.onLost();
    expect(flow.getSnapshot().ending).toBe("no_microphone");
  });

  it("can switch the microphone off", async () => {
    const { flow, server, hear, answered } = page();
    await answered();
    await hear(speech(RATE, 0.4));
    flow.toggleMute();
    await hear(speech(RATE, 0.4));
    await hear(silence(RATE, 12));
    expect(server.speak).not.toHaveBeenCalled();
    expect(flow.getSnapshot()).toMatchObject({ phase: "listening", isMuted: true });
    flow.toggleMute();
    await hear(noise(RATE, 2, -62));
    await hear(WORDS);
    await hear(PAUSE);
    expect(server.speak).toHaveBeenCalledTimes(1);
  });

  it("closes the page", async () => {
    const { flow, server, answered } = page();
    await answered();
    flow.leave();
    expect(server.end).toHaveBeenCalledWith(server.answer.mock.calls[0]![0], "lost");
  });

  it("is taken over by a person while it is their turn", async () => {
    const { flow, microphone, answered } = page();
    await answered();
    flow.sync({ state: "ended", outcome: "taken_over" });
    expect(flow.getSnapshot()).toMatchObject({ phase: "over", ending: "ended" });
    expect(microphone.close).toHaveBeenCalled();
  });
});

describe("silence and bad sound", () => {
  it("asks once whether somebody is there, and then ends", async () => {
    const { flow, server, said, hear, answered } = page();
    await answered();
    await hear(silence(RATE, 7));
    expect(said).toEqual(["Still there?", "(tone)"]);
    await hear(silence(RATE, 9));
    expect(flow.getSnapshot().ending).toBe("silent");
    expect(server.speak).not.toHaveBeenCalled();
    expect(server.end).toHaveBeenCalledWith(expect.any(String), "silent");
  });

  it("does not take a knock for an answer, and is not kept waiting by it", async () => {
    const { flow, server, hear, answered } = page();
    await answered();
    for (let i = 0; i < 9; i += 1) {
      await hear(tone(RATE, 0.09, 900, 0.8));
      await hear(silence(RATE, 1.9));
    }
    expect(server.speak).not.toHaveBeenCalled();
    expect(flow.getSnapshot().ending).toBe("silent");
  });

  it("asks to repeat instead of paying for a bad recording, three times at most", async () => {
    const { flow, server, said, hear, answered } = page();
    await answered();
    for (let i = 0; i < 3; i += 1) {
      await hear(WORDS, 0.2);
      await hear(PAUSE, 0.2);
      await vi.advanceTimersByTimeAsync(1_000);
    }
    expect(said).toEqual(["Say it again.", "(tone)", "Say it again.", "(tone)"]);
    expect(server.speak).not.toHaveBeenCalled();
    expect(server.end).toHaveBeenCalledWith(expect.any(String), "not_heard");
    expect(flow.getSnapshot().ending).toBe("not_heard");
  });
});

describe("the connection", () => {
  const speakOnce = async ({ hear }: ReturnType<typeof page>) => {
    await hear(WORDS);
    await hear(PAUSE);
  };

  it("breaks for a moment: the same turn goes again with the same ID", async () => {
    const all = page();
    await all.answered();
    all.server.speak.mockRejectedValueOnce(lost()).mockRejectedValueOnce(new ApiError(502, "bad_answer", ""));
    await speakOnce(all);
    expect(all.flow.getSnapshot()).toMatchObject({ phase: "thinking", isRetrying: true });
    // One second, then three, and "one moment" is said to its end before the answer.
    await vi.advanceTimersByTimeAsync(5_000);
    const ids = all.server.speak.mock.calls.map(([turn]) => turn.client_message_id);
    expect(ids).toHaveLength(3);
    expect(new Set(ids).size).toBe(1);
    expect(all.flow.getSnapshot()).toMatchObject({ isRetrying: false, heard: "tomorrow" });
  });

  it("does not come back", async () => {
    const all = page();
    await all.answered();
    all.server.speak.mockRejectedValue(lost());
    all.server.end.mockRejectedValue(lost());
    await speakOnce(all);
    await vi.advanceTimersByTimeAsync(20_000);
    expect(all.server.speak).toHaveBeenCalledTimes(4);
    expect(all.flow.getSnapshot()).toMatchObject({ phase: "over", ending: "lost" });
    expect(all.microphone.close).toHaveBeenCalled();
  });

  it.each([
    ["call_over", "ended"],
    ["other_window", "elsewhere"],
    ["something_new", "lost"],
  ])("a refusal %s ends the call here: %s", async (code, ending) => {
    const all = page();
    await all.answered();
    all.server.speak.mockRejectedValueOnce(refused(code));
    await speakOnce(all);
    expect(all.flow.getSnapshot().ending).toBe(ending);
  });

  it("a turn that the server cannot use is asked for again", async () => {
    const all = page();
    await all.answered();
    all.server.speak.mockRejectedValueOnce(new ApiError(422, "bad_audio", ""));
    await speakOnce(all);
    expect(all.said[0]).toBe("Say it again.");
  });
});
