import type { LucideIcon } from "lucide-react";

/** The colours of the round icons. They help to find things again and never carry a meaning alone. */
export type Hue = "brand" | "violet" | "teal" | "green" | "sun" | "coral" | "pink";

export function Disc({ icon: Icon, hue = "brand", small = false }: { icon: LucideIcon; hue?: Hue; small?: boolean }) {
  return (
    <span className={`disc hue-${hue}${small ? " disc-sm" : ""}`} aria-hidden="true">
      <Icon />
    </span>
  );
}
