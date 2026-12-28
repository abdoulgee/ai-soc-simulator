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
  /** Set until the section is implemented. */
  planned?: { phase: number; purpose: string };
}

export const NAV_ITEMS: NavItem[] = [
  { path: "/", label: "Overview", icon: LayoutDashboard },
  { path: "/soc", label: "SOC Dashboard", icon: ShieldAlert },
  {
    path: "/scenarios",
    label: "Scenarios",
    icon: ListTree,
    planned: { phase: 3, purpose: "Choose a training scenario and review its safety information." },
  },
  {
    path: "/exercises",
    label: "Exercises",
    icon: Play,
    planned: { phase: 4, purpose: "Run a scenario, follow each action, and stop it at any time." },
  },
  {
    path: "/investigations",
    label: "Investigations",
    icon: Search,
    planned: { phase: 6, purpose: "Collect evidence, record findings, and submit a conclusion." },
  },
  {
    path: "/reports",
    label: "Reports",
    icon: FileText,
    planned: { phase: 9, purpose: "Review scores and findings from completed exercises." },
  },
  { path: "/integrations", label: "Integrations", icon: Cable },
  {
    path: "/ai-providers",
    label: "AI Providers",
    icon: BrainCircuit,
    planned: { phase: 8, purpose: "Connect an optional AI provider for planning and coaching." },
  },
  { path: "/settings", label: "Settings", icon: Settings },
];
