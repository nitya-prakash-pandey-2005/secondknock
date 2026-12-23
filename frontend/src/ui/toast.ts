import { createContext, useContext } from "react";

export type ToastTone = "good" | "alert" | "neutral";
export type ShowToast = (text: string, tone?: ToastTone) => void;

export const ToastContext = createContext<ShowToast | null>(null);

/** `const toast = useToast(); toast("Saved", "good")` */
export function useToast(): ShowToast {
  const show = useContext(ToastContext);
  if (!show) throw new Error("useToast needs a ToastProvider above it");
  return show;
}
