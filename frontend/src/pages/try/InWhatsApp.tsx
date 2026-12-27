import { Check, MessageCircle } from "lucide-react";
import { useState } from "react";
import { api, messageOf } from "../../lib/api";
import type { Chat, WhatsAppDoor } from "../../lib/contract";
import { Button } from "../../ui";
import { QrCode } from "./InTelegram";

/**
 * The same conversation in WhatsApp, through a test number of Twilio. That number answers only those
 * who have joined, so there are two messages to send. The second holds a code that works once.
 */
export function InWhatsApp({ chat }: { chat: Chat }) {
  const [door, setDoor] = useState<WhatsAppDoor | null>(null);
  const [isBusy, setIsBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const ask = async () => {
    setIsBusy(true);
    setProblem(null);
    try {
      setDoor(await api.openWhatsApp(chat.id));
    } catch (error) {
      setProblem(messageOf(error));
    }
    setIsBusy(false);
  };

  if (chat.whatsapp !== "offered" && chat.whatsapp !== "connected") return null;
  if (chat.whatsapp === "connected")
    return (
      <section className="messenger" aria-labelledby="whatsapp-title">
        <h2 id="whatsapp-title">
          <Check aria-hidden="true" /> Connected to WhatsApp
        </h2>
        <p role="status">Write there or here. The answers appear in both places, and a reminder only here.</p>
      </section>
    );
  return (
    <section className="messenger" aria-labelledby="whatsapp-title">
      <h2 id="whatsapp-title">Go on in WhatsApp</h2>
      {door ? (
        <>
          <p>Send two messages from your phone, in this order. Scan each code, or press the button.</p>
          <div className="messenger-door">
            <QrCode text={door.join_url} label="QR code for the first message, which joins the test number" />
            <div>
              <p>
                <b>1.</b> Send <code>{door.join}</code> and wait for the answer. It opens the test number for you.
              </p>
              <a className="btn btn-sm" href={door.join_url} target="_blank" rel="noreferrer">
                <MessageCircle aria-hidden="true" />
                Write the join message
              </a>
            </div>
          </div>
          <div className="messenger-door">
            <QrCode text={door.url} label="QR code for the second message, which connects this conversation" />
            <div>
              <p>
                <b>2.</b> Then send the code that is already written there. It works once, for 15 minutes.
              </p>
              <a className="btn btn-primary btn-sm" href={door.url} target="_blank" rel="noreferrer">
                <MessageCircle aria-hidden="true" />
                Write the code
              </a>
            </div>
          </div>
        </>
      ) : (
        <>
          <p>
            It is a test number of the company Twilio, and only invited phones get answers. New messages, also those
            you write here, then pass through Twilio and WhatsApp.
          </p>
          <Button size="sm" icon={MessageCircle} loading={isBusy} onClick={() => void ask()}>
            Continue in WhatsApp
          </Button>
        </>
      )}
      {problem && (
        <p className="field-error" role="alert">
          {problem}
        </p>
      )}
    </section>
  );
}
