import { Phone } from "lucide-react";
import { useState } from "react";
import { api, messageOf } from "../../lib/api";
import { Button } from "../../ui";

/** The number lives in this component only. It is gone when the panel closes or the page changes. */
type Shown = { is: "hidden" | "loading" } | { is: "here"; phone: string | null } | { is: "failed"; why: string };

export function ShowNumber({ refId }: { refId: string }) {
  const [shown, setShown] = useState<Shown>({ is: "hidden" });

  const show = async () => {
    setShown({ is: "loading" });
    try {
      setShown({ is: "here", ...(await api.phoneNumber(refId)) });
    } catch (error) {
      setShown({ is: "failed", why: messageOf(error) });
    }
  };

  const phone = shown.is === "here" ? shown.phone : null;
  return (
    <div className="act-number">
      <div role="status">
        {phone ? (
          <>
            <a href={`tel:${phone.replace(/[^+\d]/g, "")}`}>{phone}</a>
            <p className="quiet">From the courier, not stored here. The timeline says that you looked.</p>
          </>
        ) : shown.is === "here" ? (
          <p>The courier has no number for this parcel.</p>
        ) : shown.is === "failed" ? (
          <p>{shown.why}</p>
        ) : (
          <p>Phone number</p>
        )}
      </div>
      {phone ? (
        <Button size="sm" variant="ghost" onClick={() => setShown({ is: "hidden" })}>
          Hide
        </Button>
      ) : (
        shown.is !== "here" && (
          <Button size="sm" icon={Phone} loading={shown.is === "loading"} onClick={() => void show()}>
            Show number
          </Button>
        )
      )}
    </div>
  );
}
