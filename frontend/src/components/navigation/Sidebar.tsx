import { PanelLeftClose, PanelLeftOpen } from "lucide-react";
import { NavLink } from "react-router";
import { StatusIndicator } from "@/components/common/StatusIndicator";
import { NAV_ITEMS } from "@/components/navigation/nav-items";
import { type StatusView, useSystemStatus } from "@/features/system/queries";
import { useCompactSidebar } from "@/hooks/useCompactSidebar";

function StatusRow({
  name,
  status,
  compact,
}: {
  name: string;
  status: StatusView;
  compact: boolean;
}) {
  if (compact) {
    return (
      <div className="flex justify-center" title={`${name}: ${status.label}`}>
        <span className="flex w-4 overflow-hidden">
          <StatusIndicator tone={status.tone} label={`${name}: ${status.label}`} />
        </span>
      </div>
    );
  }
  return (
    <div className="flex items-center justify-between gap-2">
      <span className="text-muted">{name}</span>
      <StatusIndicator {...status} />
    </div>
  );
}

export function Sidebar() {
  const { isCompact, canToggle, toggle } = useCompactSidebar();
  const { health, backend, wazuhManager, wazuhIndexer } = useSystemStatus();
  const version = health.isError ? undefined : health.data?.version;
  const ToggleIcon = isCompact ? PanelLeftOpen : PanelLeftClose;

  return (
    <aside
      className={`flex shrink-0 flex-col border-r print:hidden border-line bg-sidebar ${isCompact ? "w-14" : "w-64"}`}
    >
      <div
        className={`flex h-14 items-center gap-2.5 border-b border-line ${isCompact ? "justify-center" : "px-4"}`}
      >
        <img src="/icon.svg" alt={isCompact ? "AI SOC Simulator" : ""} className="size-7" />
        {!isCompact && <span className="font-semibold">AI SOC Simulator</span>}
      </div>

      <nav aria-label="Main" className="grow overflow-y-auto p-2">
        <ul className="space-y-0.5">
          {NAV_ITEMS.map(({ path, label, icon: Icon }) => (
            <li key={path}>
              <NavLink
                to={path}
                end={path === "/"}
                aria-label={label}
                title={isCompact ? label : undefined}
                className={({ isActive }) =>
                  `flex items-center gap-2.5 rounded px-3 py-2 ${isCompact ? "justify-center" : ""} ${
                    isActive
                      ? "bg-elevated font-medium text-ink"
                      : "text-muted hover:bg-card hover:text-ink"
                  }`
                }
              >
                {({ isActive }) => (
                  <>
                    <Icon
                      aria-hidden
                      className={`size-4 shrink-0 ${isActive ? "text-accent" : ""}`}
                    />
                    {!isCompact && label}
                  </>
                )}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>

      <div className="space-y-2 border-t border-line p-3 text-[13px]">
        <StatusRow name="Backend" status={backend} compact={isCompact} />
        <StatusRow name="Wazuh Manager" status={wazuhManager} compact={isCompact} />
        <StatusRow name="Wazuh Indexer" status={wazuhIndexer} compact={isCompact} />
        <div className={`flex items-center ${isCompact ? "justify-center" : "justify-between"}`}>
          {!isCompact && (
            <span className="font-mono text-xs text-muted">
              {version ? `v${version}` : "Version unknown"}
            </span>
          )}
          {canToggle && (
            <button
              type="button"
              onClick={toggle}
              aria-label={isCompact ? "Expand sidebar" : "Collapse sidebar"}
              title={isCompact ? "Expand sidebar" : "Collapse sidebar"}
              className="rounded p-1 text-muted hover:bg-card hover:text-ink"
            >
              <ToggleIcon aria-hidden className="size-4" />
            </button>
          )}
        </div>
      </div>
    </aside>
  );
}
