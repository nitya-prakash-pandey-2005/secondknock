import { Keyboard, Mic, MicOff, Phone, PhoneOff } from "lucide-react";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { api } from "../lib/api";
import type { Chat, Language } from "../lib/contract";
import { langOf } from "../lib/script";
import { Button } from "../ui";
import { CallFlow, type CallView, type Ending } from "./callFlow";
import { openMicrophone } from "./microphone";
import { DeviceVoice, tagOf } from "./voice";
import "./call.css";

interface CallPanelProps {
  chat: Chat;
  language: Language;
  onChat: (chat: Chat) => void;
  /** Between "Answer" and the last word. Nobody can write and speak at the same time. */
  onTalking: (isTalking: boolean) => void;
  /** Nothing is left to show. The customer goes on in the chat. */
  onDone: () => void;
}

/** What to say about the end. The others need no words: the customer has just pressed a button. */
const ENDINGS: Partial<Record<Ending, { title: string; text: string }>> = {
  finished: { title: "The call is over", text: "Every word of it is in the chat. You can go on in writing." },
  ended: { title: "The call is over", text: "You can go on in the chat." },
  no_microphone: {
    title: "The microphone could not be used",
    text: "Without it we cannot hear you, so the call has ended. You can go on in writing.",
  },
  silent: { title: "The call has ended", text: "We did not hear you for a while. You can go on in writing." },
  not_heard: { title: "The call has ended", text: "We could not hear you well enough. You can go on in writing." },
  lost: { title: "The connection was lost", text: "The call has ended. You can go on in writing." },
  elsewhere: { title: "The call is in another window", text: "You answered it there." },
};

const isTalking = ({ phase }: CallView) => phase !== "ringing" && phase !== "over";

function statusOf({ phase, isMuted, isHearing, isRetrying }: CallView): string {
  switch (phase) {
    case "connecting":
      return isRetrying ? "Trying to connect again" : "Connecting. Please allow the microphone.";
    case "speaking":
      return "The assistant is speaking";
    case "listening":
      if (isMuted) return "Your microphone is off";
      return isHearing ? "We hear you" : "Your turn. Please speak.";
    default:
      return isRetrying ? "The connection is weak. Trying again." : "One moment";
  }
}

/** The one automated call of a conversation. It rings in this page. */
export default function CallPanel({ chat, language, onChat, onTalking, onDone }: CallPanelProps) {
  const latest = useRef({ onChat, onTalking, onDone });
  useEffect(() => {
    latest.current = { onChat, onTalking, onDone };
  });
  const [flow] = useState(
    () =>
      new CallFlow(
        {
          server: {
            answer: (device) => api.answerCall(chat.id, { device }),
            speak: (turn, sound) => api.speak(chat.id, turn, sound),
            end: (device, reason) => api.endCall(chat.id, { device, reason }),
          },
          voice: new DeviceVoice(),
          openMicrophone,
          onChat: (fresh) => latest.current.onChat(fresh),
        },
        language,
      ),
  );
  const view = useSyncExternalStore(flow.subscribe, flow.getSnapshot);

  useEffect(() => {
    flow.ring();
    window.addEventListener("pagehide", flow.leave);
    return () => {
      window.removeEventListener("pagehide", flow.leave);
      flow.leave();
    };
  }, [flow]);
  useEffect(() => flow.sync(chat.call), [flow, chat.call]);

  const talking = isTalking(view);
  useEffect(() => latest.current.onTalking(talking), [talking]);

  // The button that was pressed is gone, so the keyboard goes to what has taken its place.
  const heading = useRef<HTMLHeadingElement>(null);
  const [wasAnswered, setWasAnswered] = useState(false);
  if (talking && !wasAnswered) setWasAnswered(true);
  useEffect(() => {
    if (wasAnswered) heading.current?.focus();
  }, [wasAnswered, talking]);

  const isOver = view.phase === "over";
  const wasEndedByServer = view.ending === "ended" && !wasAnswered;
  const ending = view.ending && !wasEndedByServer ? ENDINGS[view.ending] : undefined;
  const isDone = isOver && !ending;
  useEffect(() => {
    if (isDone) latest.current.onDone();
  }, [isDone]);
  if (isDone) return null;

  if (view.phase === "ringing")
    return (
      <section className="call call-ringing" aria-label="Incoming call">
        <span className="call-sign" aria-hidden="true">
          <Phone />
        </span>
        <div role="alert">
          <h3>Incoming automated call</h3>
          <p>The delivery assistant calls you once about your parcel.</p>
        </div>
        <div className="call-buttons">
          <Button variant="primary" icon={Phone} onClick={() => void flow.answer()}>
            Answer
          </Button>
          <Button variant="danger" icon={PhoneOff} onClick={() => void flow.decline()}>
            Decline
          </Button>
        </div>
        <p className="call-note">
          It rings in this page, because this test version has no phone line. Speak after the tone. Sarvam AI, an Indian
          speech service, turns what you say into text. We do not keep the sound, but Sarvam AI may keep it for a time,
          so please say nothing private.
        </p>
      </section>
    );

  if (ending)
    return (
      <section className="call" aria-label="Call">
        <div role="alert">
          <h3 ref={heading} tabIndex={-1}>
            {ending.title}
          </h3>
          <p>{ending.text}</p>
        </div>
        <div className="call-buttons">
          <Button icon={Keyboard} onClick={onDone}>
            Back to the chat
          </Button>
        </div>
      </section>
    );

  return (
    <section className="call" aria-label="Call" data-phase={view.phase} data-hearing={view.isHearing}>
      <h3 ref={heading} tabIndex={-1}>
        Automated call
      </h3>
      <p className="call-status">
        <span className="call-waves" aria-hidden="true">
          <i />
          <i />
          <i />
          <i />
        </span>
        {statusOf(view)}
      </p>
      {view.heard && (
        <p className="call-heard">
          We heard: <q lang={langOf(view.heard)}>{view.heard}</q>
        </p>
      )}
      {view.sentence && (
        <p className="call-sentence" lang={tagOf(view.language)}>
          {view.sentence}
        </p>
      )}
      <p className="sr-only" role="status">
        {view.isRetrying ? statusOf(view) : view.news}
      </p>
      <div className="call-buttons">
        <Button size="sm" icon={view.isMuted ? MicOff : Mic} aria-pressed={view.isMuted} onClick={flow.toggleMute}>
          Mute
        </Button>
        <Button size="sm" icon={Keyboard} onClick={() => void flow.typeInstead()}>
          Type instead
        </Button>
        <Button size="sm" variant="danger" icon={PhoneOff} onClick={() => void flow.hangUp()}>
          Hang up
        </Button>
      </div>
    </section>
  );
}
