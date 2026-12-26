import {
  ChartNoAxesColumn,
  CircleCheckBig,
  type LucideIcon,
  MessageCircle,
  MessagesSquare,
  Settings,
} from "lucide-react";

export interface NavItem {
  to: string;
  label: string;
  /** Short name for the bar of a phone. */
  tab: string;
  icon: LucideIcon;
  /** The one place that everything starts from. It has the round button. */
  isMain?: boolean;
}

const DESK: NavItem = { to: "/desk", label: "Live desk", tab: "Desk", icon: MessagesSquare, isMain: true };
const NUMBERS: NavItem[] = [
  { to: "/metrics", label: "Metrics", tab: "Metrics", icon: ChartNoAxesColumn },
  { to: "/quality", label: "Quality", tab: "Quality", icon: CircleCheckBig },
];
const OTHERS: NavItem[] = [
  { to: "/settings", label: "Settings", tab: "Settings", icon: Settings },
  { to: "/try", label: "Try as customer", tab: "Try", icon: MessageCircle },
];

/** Five at most: that is what fits in the bar of a 390-pixel phone. */
export const NAV: readonly NavItem[] = [DESK, ...NUMBERS, ...OTHERS];
/** On a phone the main button stands in the middle, where the thumb is. */
export const TABS: readonly NavItem[] = [...NUMBERS, DESK, ...OTHERS];
