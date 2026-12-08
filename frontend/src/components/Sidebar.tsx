import React from "react";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bot,
  LayoutDashboard,
  Map as MapIcon,
  Package,
  PlayCircle,
  Route,
  Settings,
  X,
} from "lucide-react";

export type NavSectionId =
  | "overview"
  | "map"
  | "incidents"
  | "agents"
  | "resources"
  | "logistics"
  | "simulation"
  | "analytics"
  | "settings";

interface SidebarProps {
  activeSection: NavSectionId;
  onSelectSection: (id: NavSectionId) => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
  badges?: {
    incidents?: number;
    pendingApproval?: number;
  };
}

const NAV_ITEMS: {
  id: NavSectionId;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}[] = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "map", label: "Live Emergency Map", icon: MapIcon },
  { id: "incidents", label: "Emergency Incidents", icon: AlertTriangle },
  { id: "agents", label: "Swarm Agents", icon: Bot },
  { id: "resources", label: "Resource Inventory", icon: Package },
  { id: "logistics", label: "Logistics & Routes", icon: Route },
  { id: "simulation", label: "Simulation Centre", icon: PlayCircle },
  { id: "analytics", label: "Reports & Analytics", icon: BarChart3 },
  { id: "settings", label: "Settings", icon: Settings },
];

export const Sidebar: React.FC<SidebarProps> = ({
  activeSection,
  onSelectSection,
  mobileOpen,
  onCloseMobile,
  badges = {},
}) => {
  const navContent = (
    <div className="flex h-full flex-col justify-between bg-white px-3 py-4">
      <div>
        <div className="mb-2 flex items-center justify-between px-2 lg:hidden">
          <span className="text-xs font-semibold uppercase tracking-wider text-[#64748B]">
            Navigation
          </span>
          <button
            type="button"
            onClick={onCloseMobile}
            className="rounded p-1 text-[#64748B] hover:bg-[#F8FAFC]"
            aria-label="Close navigation menu"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav aria-label="Primary Sidebar Navigation" className="space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeSection === item.id;
            const badgeCount =
              item.id === "incidents"
                ? badges.incidents
                : item.id === "logistics"
                ? badges.pendingApproval
                : undefined;

            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onSelectSection(item.id);
                  onCloseMobile();
                }}
                aria-current={isActive ? "page" : undefined}
                className={`flex w-full items-center justify-between rounded-md px-2.5 py-2 text-left text-[13px] font-medium transition-colors ${
                  isActive
                    ? "bg-blue-50 text-[#2563EB]"
                    : "text-[#64748B] hover:bg-[#F8FAFC] hover:text-[#172033]"
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon
                    className={`h-4 w-4 shrink-0 ${
                      isActive ? "text-[#2563EB]" : "text-[#64748B]"
                    }`}
                    aria-hidden="true"
                  />
                  <span>{item.label}</span>
                </span>
                {badgeCount !== undefined && badgeCount > 0 && (
                  <span
                    className={`rounded-full px-1.5 py-0.5 font-mono text-[10px] font-semibold ${
                      item.id === "logistics"
                        ? "bg-amber-100 text-amber-800"
                        : "bg-[#F1F5F9] text-[#172033]"
                    }`}
                  >
                    {badgeCount}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </div>

      <div className="rounded-md border border-[#E5E7EB] bg-[#F8FAFC] p-3 text-[11px] text-[#64748B]">
        <div className="flex items-center gap-1.5 font-semibold text-[#172033]">
          <Activity className="h-3.5 w-3.5 text-[#2563EB]" />
          <span>Swarm Engine</span>
        </div>
        <p className="mt-1 leading-relaxed">
          6 autonomous agents + OR-Tools VRP solver synchronized via WebSockets.
        </p>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop Static Light Sidebar */}
      <aside className="hidden w-60 shrink-0 border-r border-[#E5E7EB] bg-white lg:block">
        {navContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-900/20"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <aside className="relative z-50 w-64 border-r border-[#E5E7EB] bg-white shadow-lg">
            {navContent}
          </aside>
        </div>
      )}
    </>
  );
};
