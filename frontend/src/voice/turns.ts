import { level, RATE } from "./signal";

/**
 * Finds out when the customer has begun to speak and when they have finished, so that nobody has
 * to press a button. Speech is what stands out from the sound of the room, and the room is
 * measured all the time, because it can change in the middle of a call.
 */

const FRAME = RATE / 50; // 20 ms
const frames = (ms: number) => ms / 20;

/** The quietest moment of this time is the room. Even fast speech has a pause in it. */
const ROOM_MS = 2_000;
/** Quieter than this makes no difference any more. */
const QUIET_ROOM_DB = -65;
/** What a room is taken for until it has been measured. */
const USUAL_ROOM_DB = -45;

const STARTS_ABOVE_DB = 10;
const GOES_ON_ABOVE_DB = 6;
const QUIETEST_SPEECH_DB = -50;

const BEFORE_MS = 300;
const PAUSE_MS = 800;
const AFTER_MS = 200;
export const LONGEST_TURN_MS = 14_000;

/** How loud the room is without the speaker: the minimum over the last two seconds. */
export class Room {
  private readonly levels: number[] = [];
  private smooth: number | null = null;

  add(frameLevel: number) {
    this.smooth = this.smooth === null ? frameLevel : 0.7 * this.smooth + 0.3 * frameLevel;
    this.levels.push(this.smooth);
    if (this.levels.length > frames(ROOM_MS)) this.levels.shift();
  }

  get level(): number {
    const isMeasured = this.levels.length === frames(ROOM_MS);
    return Math.max(QUIET_ROOM_DB, Math.min(...this.levels, isMeasured ? Infinity : USUAL_ROOM_DB));
  }
}

export interface Turn {
  sound: Float32Array;
  /** How long there was a voice in it, without the pauses. */
  voiceMs: number;
  /** The loudness of the voice, and of the room around it. */
  voiceDb: number;
  roomDb: number;
  /** The part of the samples that were too loud for the microphone. */
  clipped: number;
  /** They did not stop, so it was cut off. */
  isCut: boolean;
}

export class TurnFinder {
  private readonly room = new Room();
  private rest = new Float32Array(0);
  private recent: Float32Array[] = [];
  /** For the last frames, whether there was a voice. */
  private marks: boolean[] = [];
  private turn: { frames: Float32Array[]; voices: number[]; quiet: number; clipped: number[] } | null = null;

  /** They are speaking right now. */
  get isHearing(): boolean {
    return this.turn !== null;
  }

  /** While nobody is asked: only learns how loud the room is. */
  learn(block: Float32Array) {
    this.forget();
    for (const frame of this.framesOf(block)) this.room.add(level(frame));
  }

  /** Gives a turn as soon as it is over. `clipped`: the part of this block that was too loud. */
  hear(block: Float32Array, clipped = 0): Turn | null {
    this.turn?.clipped.push(clipped);
    let found: Turn | null = null;
    for (const frame of this.framesOf(block)) found = this.take(frame, clipped) ?? found;
    return found;
  }

  /** Drops a turn that has begun. What we know about the room stays. */
  forget() {
    this.turn = null;
    this.recent = [];
    this.marks = [];
  }

  private *framesOf(block: Float32Array) {
    const all = new Float32Array(this.rest.length + block.length);
    all.set(this.rest);
    all.set(block, this.rest.length);
    let start = 0;
    for (; start + FRAME <= all.length; start += FRAME) yield all.slice(start, start + FRAME);
    this.rest = all.slice(start);
  }

  private take(frame: Float32Array, clipped: number): Turn | null {
    const loud = level(frame);
    this.room.add(loud);
    const above = this.room.level + (this.turn ? GOES_ON_ABOVE_DB : STARTS_ABOVE_DB);
    const isVoice = loud > Math.max(above, QUIETEST_SPEECH_DB);

    if (!this.turn) {
      this.recent.push(frame);
      if (this.recent.length > frames(BEFORE_MS)) this.recent.shift();
      this.marks.push(isVoice);
      if (this.marks.length > 5) this.marks.shift();
      // Three of five, so that a click does not count and a short gap does no harm.
      if (this.marks.filter(Boolean).length >= 3)
        this.turn = { frames: this.recent, voices: [loud, loud, loud], quiet: 0, clipped: [clipped] };
      return null;
    }
    const turn = this.turn;
    turn.frames.push(frame);
    if (isVoice) turn.voices.push(loud);
    turn.quiet = isVoice ? 0 : turn.quiet + 1;
    const isCut = turn.frames.length >= frames(LONGEST_TURN_MS);
    return turn.quiet >= frames(PAUSE_MS) || isCut ? this.finish(isCut) : null;
  }

  private finish(isCut: boolean): Turn {
    const { frames: all, voices, quiet, clipped } = this.turn as NonNullable<typeof this.turn>;
    const kept = all.slice(0, all.length - Math.max(0, quiet - frames(AFTER_MS)));
    const sound = new Float32Array(kept.length * FRAME);
    kept.forEach((frame, i) => sound.set(frame, i * FRAME));
    const mean = (list: number[]) => list.reduce((a, b) => a + b, 0) / list.length;
    this.forget();
    return {
      sound,
      voiceMs: voices.length * 20,
      voiceDb: mean(voices),
      roomDb: this.room.level,
      clipped: mean(clipped),
      isCut,
    };
  }
}
