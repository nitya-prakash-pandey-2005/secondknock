/** The four parts of the story, shared by the animation and the captions under it. */
export const STAGES = [
  { id: "arrive", seconds: 3.4, caption: "The parcel reaches the door" },
  { id: "no-answer", seconds: 2.3, caption: "Nobody answers, so the delivery fails" },
  { id: "chat", seconds: 4.6, caption: "The customer picks a new time in chat" },
  { id: "second-knock", seconds: 4.7, caption: "The second knock is answered" },
] as const;

export const LOOP_SECONDS = STAGES.reduce((sum, s) => sum + s.seconds, 0);

/** Which stage is showing at this moment. The story repeats. */
export function stageAt(seconds: number): number {
  let left = seconds % LOOP_SECONDS;
  for (const [i, stage] of STAGES.entries()) {
    if (left < stage.seconds) return i;
    left -= stage.seconds;
  }
  return STAGES.length - 1;
}
