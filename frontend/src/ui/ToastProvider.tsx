import { CircleAlert, CircleCheck, Info, X } from "lucide-react";
import { type ReactNode, useCallback, useRef, useState } from "react";
import { ToastContext, type ToastTone } from "./toast";

interface Toast {
  id: number;
  text: string;
  tone: ToastTone;
}

const SHOWN_FOR_MS = 6000;
const ICONS = { good: CircleCheck, alert: CircleAlert, neutral: Info };

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const nextId = useRef(0);

  const remove = useCallback((id: number) => setToasts((all) => all.filter((t) => t.id !== id)), []);
  const show = useCallback(
    (text: string, tone: ToastTone = "neutral") => {
      const id = nextId.current++;
      setToasts((all) => [...all.slice(-2), { id, text, tone }]);
      // An error stays until it is closed, so nobody misses it.
      if (tone !== "alert") setTimeout(() => remove(id), SHOWN_FOR_MS);
    },
    [remove],
  );

  return (
    <ToastContext value={show}>
      {children}
      <div className="toasts" role="status">
        {toasts.map(({ id, text, tone }) => {
          const Icon = ICONS[tone];
          return (
            <div key={id} className={`toast toast-${tone}`}>
              <Icon aria-hidden="true" />
              <p>{text}</p>
              <button type="button" className="icon-button" onClick={() => remove(id)} aria-label="Close message">
                <X aria-hidden="true" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext>
  );
}
