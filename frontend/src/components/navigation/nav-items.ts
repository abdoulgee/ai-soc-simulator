import {
  BrainCircuit,
  Cable,
  FileText,
  LayoutDashboard,
  ListTree,
  type LucideIcon,
  Play,
  Search,
  Settings,
  ShieldAlert,
} from "lucide-react";

export interface NavItem {
  path: string;
  label: string;
  icon: LucideIcon;
}

export const NAV_ITEMS: NavItem[] = [
  { path: "/", label: "Overview", icon: LayoutDashboard },
  { path: "/soc", label: "SOC Dashboard", icon: ShieldAlert },
  { path: "/scenarios", label: "Scenarios", icon: ListTree },
  { path: "/exercises", label: "Exercises", icon: Play },
  { path: "/investigations", label: "Investigations", icon: Search },
  { path: "/reports", label: "Reports", icon: FileText },
  { path: "/integrations", label: "Integrations", icon: Cable },
  { path: "/ai-providers", label: "AI Providers", icon: BrainCircuit },
  { path: "/settings", label: "Settings", icon: Settings },
];
