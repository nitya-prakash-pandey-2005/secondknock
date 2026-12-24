import { ArrowDown } from "lucide-react";
import { type ReactNode, useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { Button } from "./Button";
import { ChatList, type ChatMessage } from "./Chat";

const NEAR_PX = 80;

interface LiveChatProps {
  label: string;
  messages: ChatMessage[];
  /** A line above the first message, for example when older ones are left out. */
  before?: ReactNode;
  /** Something else tells the news right now, so new messages are not read aloud. */
  isQuiet?: boolean;
  /** Shown below the newest message, for example "The assistant is writing". */
  children?: ReactNode;
}

/**
 * A running conversation in its own scroll box. New messages are read aloud. The box follows
 * them, unless the reader has scrolled up: then a button offers to go down.
 */
export function LiveChat({ label, messages, before, isQuiet = false, children }: LiveChatProps) {
  const box = useRef<HTMLDivElement>(null);
  const following = useRef(true);
  const [unseen, setUnseen] = useState(false);
  const newest = messages.at(-1);
  const isMine = newest?.status === "sending";

  const toEnd = useCallback(() => {
    const element = box.current;
    if (element) element.scrollTop = element.scrollHeight;
    following.current = true;
    setUnseen(false);
  }, []);

  const shownBefore = useRef(newest?.id);
  useLayoutEffect(() => {
    const isNew = shownBefore.current !== newest?.id;
    shownBefore.current = newest?.id;
    if (following.current || isMine) toEnd();
    else if (isNew) setUnseen(true);
  }, [newest?.id, isMine, children, toEnd]);

  // The box gets smaller when a keyboard opens or the text field grows.
  useEffect(() => {
    if (!box.current || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(() => following.current && toEnd());
    observer.observe(box.current);
    return () => observer.disconnect();
  }, [toEnd]);

  const onScroll = () => {
    const element = box.current;
    if (!element) return;
    following.current = element.scrollHeight - element.scrollTop - element.clientHeight < NEAR_PX;
    if (following.current) setUnseen(false);
  };

  return (
    <div className="live-chat">
      <div
        ref={box}
        className="live-chat-box"
        role="log"
        aria-live={isQuiet ? "off" : undefined}
        aria-label={label}
        tabIndex={0}
        onScroll={onScroll}
      >
        {before && <p className="chat-before">{before}</p>}
        <ChatList messages={messages} />
        {children}
      </div>
      {unseen && (
        <Button size="sm" icon={ArrowDown} onClick={toEnd}>
          New message
        </Button>
      )}
    </div>
  );
}
