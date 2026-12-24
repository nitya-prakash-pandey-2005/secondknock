import { useEffect, useRef, useSyncExternalStore } from "react";
import type { Outgoing, SendQueue } from "./sendQueue";

/** Joins a screen to the queue of its conversation: unsent messages, and the server's answers. */
export function useQueue<T>(queue: SendQueue<T>, onAnswer: (answer: T) => void): readonly Outgoing[] {
  const latest = useRef(onAnswer);
  useEffect(() => {
    latest.current = onAnswer;
  });
  useEffect(() => {
    const leave = queue.onAnswer((answer) => latest.current(answer));
    queue.resume();
    return leave;
  }, [queue]);
  return useSyncExternalStore(queue.subscribe, queue.getSnapshot);
}
