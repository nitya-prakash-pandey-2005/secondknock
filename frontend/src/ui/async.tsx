import { CircleAlert, Inbox } from "lucide-react";
import type { ReactNode } from "react";
import { Button } from "./Button";

/** Data that is still loading, failed, or here. Every component that shows server data takes this. */
export type Async<T> =
  { status: "loading" } | { status: "error"; message: string; retry?: () => void } | { status: "ready"; data: T };

export const ready = <T,>(data: T): Async<T> => ({ status: "ready", data });

export function Skeleton({ lines = 3, label = "Loading" }: { lines?: number; label?: string }) {
  return (
    <div className="skeleton" role="status">
      <span className="sr-only">{label}</span>
      {Array.from({ length: lines }, (_, i) => (
        <span key={i} className="skeleton-line" />
      ))}
    </div>
  );
}

export function EmptyState({ title, text, action }: { title: string; text?: string; action?: ReactNode }) {
  return (
    <div className="state">
      <Inbox aria-hidden="true" />
      <p className="state-title">{title}</p>
      {text && <p>{text}</p>}
      {action}
    </div>
  );
}

export function ErrorState({ message, retry }: { message: string; retry?: () => void }) {
  return (
    <div className="state state-error" role="alert">
      <CircleAlert aria-hidden="true" />
      <p className="state-title">This could not be loaded</p>
      <p>{message}</p>
      {retry && (
        <Button size="sm" onClick={retry}>
          Try again
        </Button>
      )}
    </div>
  );
}

interface AsyncViewProps<T> {
  value: Async<T>;
  children: (data: T) => ReactNode;
  /** Says when loaded data counts as empty. Needs `empty`. */
  isEmpty?: (data: T) => boolean;
  empty?: ReactNode;
  lines?: number;
}

/** Picks the loading, error, empty or normal view. */
export function AsyncView<T>({ value, children, isEmpty, empty, lines }: AsyncViewProps<T>) {
  if (value.status === "loading") return <Skeleton lines={lines} />;
  if (value.status === "error") return <ErrorState message={value.message} retry={value.retry} />;
  if (empty && isEmpty?.(value.data)) return <>{empty}</>;
  return <>{children(value.data)}</>;
}
