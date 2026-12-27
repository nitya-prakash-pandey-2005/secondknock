import { Check, Send } from "lucide-react";
import { useState } from "react";
import { encode } from "uqr";
import { api, messageOf } from "../../lib/api";
import type { Chat } from "../../lib/contract";
import { Button } from "../../ui";

/**
 * The same conversation in a messenger on the visitor's own phone. The address works once, so it
 * is made when somebody asks for it, and it is never kept.
 */
export function InTelegram({ chat }: { chat: Chat }) {
  const [url, setUrl] = useState<string | null>(null);
  const [isBusy, setIsBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const ask = async () => {
    setIsBusy(true);
    setProblem(null);
    try {
      setUrl((await api.openTelegram(chat.id)).url);
    } catch (error) {
      setProblem(messageOf(error));
    }
    setIsBusy(false);
  };

  if (chat.telegram === "off") return null;
  if (chat.telegram === "connected")
    return (
      <section className="messenger" aria-labelledby="messenger-title">
        <h2 id="messenger-title">
          <Check aria-hidden="true" /> Connected to Telegram
        </h2>
        <p role="status">Write there or here. Each answer appears in both places.</p>
      </section>
    );
  return (
    <section className="messenger" aria-labelledby="messenger-title">
      <h2 id="messenger-title">Take it to your phone</h2>
      {url ? (
        <div className="messenger-door">
          <QrCode text={url} label="QR code that opens this conversation in Telegram" />
          <div>
            <p>Scan it with your phone, then press Start in Telegram. It works once, for 15 minutes.</p>
            <a className="btn btn-primary btn-sm" href={url} target="_blank" rel="noreferrer">
              <Send aria-hidden="true" />
              Open Telegram here
            </a>
          </div>
        </div>
      ) : (
        <>
          <p>
            Go on with this conversation in Telegram. New messages, also those you write here, then pass through
            Telegram.
          </p>
          <Button size="sm" icon={Send} loading={isBusy} onClick={() => void ask()}>
            Continue in Telegram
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

/** Dark on white in every theme, with the free edge that a camera needs. */
export function QrCode({ text, label }: { text: string; label: string }) {
  const { data, size } = encode(text, { ecc: "M", border: 4 });
  const path = data.flatMap((row, y) => row.map((isDark, x) => (isDark ? `M${x} ${y}h1v1h-1z` : ""))).join("");
  return (
    <svg className="messenger-qr" viewBox={`0 0 ${size} ${size}`} role="img" aria-label={label}>
      <path d={path} />
    </svg>
  );
}
