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
  /** Short name for the phone tab bar. */
  tab: string;
  icon: LucideIcon;
}

/** Five at most: that is what fits in the tab bar of a 390-pixel phone. */
export const NAV: readonly NavItem[] = [
  { to: "/desk", label: "Live desk", tab: "Desk", icon: MessagesSquare },
  { to: "/metrics", label: "Metrics", tab: "Metrics", icon: ChartNoAxesColumn },
  { to: "/quality", label: "Quality", tab: "Quality", icon: CircleCheckBig },
  { to: "/settings", label: "Settings", tab: "Settings", icon: Settings },
  { to: "/try", label: "Try as customer", tab: "Try", icon: MessageCircle },
];
