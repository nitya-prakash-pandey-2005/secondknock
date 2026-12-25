import { useRef, useState } from "react";
import { api, ApiError, messageOf } from "../../lib/api";
import type { Detail, WriteOp } from "../../lib/contract";
import { newId } from "../../lib/sendQueue";
import { type Asked, receiptOf } from "./actions";
import { whatChanged } from "./caseState";

export interface Problem {
  code: string;
  title: string;
  lines: string[];
}

interface Press {
  id: string;
  asked: string;
  /** The decisions that were there before it. */
  before: ReadonlySet<string>;
}

/** The answer was lost, or the server broke in the middle. It may still have done the work. */
const mayHaveWorked = (error: unknown) =>
  error instanceof ApiError && error.code !== "courier_busy" && (error.status === 0 || error.status >= 500);

/**
 * One press of the confirm button. A repeat of the same request keeps its ID, so the server
 * makes one decision of it, however often it arrives.
 */
export function useAct(detail: Detail, put: (detail: Detail) => void, onDone: (op: WriteOp, id: string) => void) {
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<Problem | null>(null);
  const press = useRef<Press | null>(null);

  const finish = (asked: Asked, before: ReadonlySet<string>, fresh: Detail) => {
    put(fresh);
    const receipt = receiptOf(asked.op, before, fresh);
    if (receipt) onDone(asked.op, receipt.decision_id);
    return Boolean(receipt);
  };

  const send = async (asked: Asked) => {
    if (busy) return;
    const text = JSON.stringify(asked);
    if (press.current?.asked !== text)
      press.current = { id: newId(), asked: text, before: new Set(detail.receipts.map((r) => r.decision_id)) };
    const { id, before } = press.current;
    setBusy(true);
    setProblem(null);
    try {
      finish(asked, before, await api.act(detail.ref, { ...asked, action_id: id, version: detail.version }));
    } catch (error) {
      await explain(asked, before, error);
    }
    setBusy(false);
  };

  /** Reads the new state where it matters. Nothing is sent again without another press. */
  const explain = async (asked: Asked, before: ReadonlySet<string>, error: unknown) => {
    const isLost = mayHaveWorked(error);
    const code = error instanceof ApiError ? error.code : "";
    if (!isLost && code !== "changed") return setProblem({ code, title: messageOf(error), lines: [] });
    try {
      const fresh = await api.conversation(detail.ref);
      if (finish(asked, before, fresh)) return;
      setProblem(
        isLost
          ? {
              code,
              title: "The connection was lost.",
              lines: ["Nothing is written down so far. You can press again: it is never done twice."],
            }
          : { code, title: "Nothing was sent, because the conversation changed.", lines: whatChanged(detail, fresh) },
      );
    } catch (reading) {
      setProblem({
        code,
        title: isLost ? "The connection was lost." : messageOf(error),
        lines: [`The new state could not be loaded. ${messageOf(reading)}`],
      });
    }
  };

  return { busy, problem, send };
}
