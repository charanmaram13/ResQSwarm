import React, { useState } from "react";
import {
  Bell,
  LogIn,
  LogOut,
  Menu,
  ShieldAlert,
  User,
} from "lucide-react";
import type { MonitoringAlert } from "../types/resqswarm";
import type { OperatorSession } from "../services/firebase";

interface TopBarProps {
  wsConnected: boolean;
  demoMode: boolean;
  alerts: MonitoringAlert[];
  session: OperatorSession | null;
  onToggleMobileNav: () => void;
  onOpenAuthModal: () => void;
  onSignOut: () => void;
}

export const TopBar: React.FC<TopBarProps> = ({
  wsConnected,
  demoMode,
  alerts,
  session,
  onToggleMobileNav,
  onOpenAuthModal,
  onSignOut,
}) => {
  const [notifOpen, setNotifOpen] = useState(false);

  return (
    <header className="sticky top-0 z-30 border-b border-[#E5E7EB] bg-white">
      <div className="flex h-14 items-center justify-between gap-4 px-4 sm:px-6">
        {/* Left: Mobile menu + Logo */}
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={onToggleMobileNav}
            className="rounded-md border border-[#E5E7EB] p-1.5 text-[#64748B] hover:bg-[#F8FAFC] hover:text-[#172033] lg:hidden"
            aria-label="Toggle navigation menu"
          >
            <Menu className="h-4 w-4" />
          </button>

          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-md bg-[#2563EB] text-white">
              <ShieldAlert className="h-4 w-4" aria-hidden="true" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-semibold tracking-tight text-[#172033]">
                  ResQSwarm
                </span>
                <span className="rounded border border-[#E5E7EB] bg-[#F8FAFC] px-1.5 py-0.5 font-mono text-[10px] font-medium text-[#64748B]">
                  PSO2
                </span>
              </div>
              <p className="hidden text-[11px] text-[#64748B] sm:block">
                Autonomous Emergency Response &amp; Logistics Platform
              </p>
            </div>
          </div>
        </div>

        {/* Right: Operational Status, Notifications, Profile */}
        <div className="flex items-center gap-2.5">
          {/* System Operational Status */}
          <div
            className={`hidden items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium sm:flex ${
              wsConnected
                ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                : "border-amber-200 bg-amber-50 text-amber-700"
            }`}
            role="status"
          >
            <span
              className={`h-2 w-2 rounded-full ${
                wsConnected ? "bg-emerald-500" : "bg-amber-500"
              }`}
            />
            <span>
              {wsConnected ? "System Operational" : "Reconnecting"}
            </span>
            <span className="text-[#64748B]">·</span>
            <span className="text-[11px] text-[#64748B]">
              {demoMode ? "Simulated Ops" : "Live AI"}
            </span>
          </div>

          {/* Notifications Dropdown */}
          <div className="relative">
            <button
              type="button"
              onClick={() => setNotifOpen((o) => !o)}
              className="relative rounded-md border border-[#E5E7EB] bg-white p-2 text-[#64748B] hover:bg-[#F8FAFC] hover:text-[#172033]"
              aria-label={`Notifications (${alerts.length})`}
            >
              <Bell className="h-4 w-4" />
              {alerts.length > 0 && (
                <span className="absolute -right-1 -top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-red-600 px-1 text-[10px] font-semibold text-white">
                  {alerts.length}
                </span>
              )}
            </button>

            {notifOpen && (
              <div className="absolute right-0 mt-2 w-80 rounded-lg border border-[#E5E7EB] bg-white p-3 shadow-md">
                <div className="mb-2 flex items-center justify-between border-b border-[#E5E7EB] pb-2">
                  <span className="text-xs font-semibold text-[#172033]">
                    Emergency Alerts ({alerts.length})
                  </span>
                  <button
                    type="button"
                    onClick={() => setNotifOpen(false)}
                    className="text-[11px] text-[#2563EB] hover:underline"
                  >
                    Close
                  </button>
                </div>
                {alerts.length === 0 ? (
                  <p className="py-2 text-xs text-[#64748B]">No active alerts.</p>
                ) : (
                  <div className="max-h-60 space-y-2 overflow-y-auto">
                    {alerts.slice(0, 6).map((al) => (
                      <div
                        key={al.id}
                        className="rounded border border-red-200 bg-red-50 p-2 text-xs"
                      >
                        <div className="font-semibold text-red-800">{al.title}</div>
                        <p className="mt-0.5 text-[11px] text-red-700">{al.message}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* User Profile */}
          {session ? (
            <div className="flex items-center gap-2 rounded-md border border-[#E5E7EB] bg-[#F8FAFC] px-2.5 py-1.5 text-xs">
              <User className="h-3.5 w-3.5 text-[#2563EB]" aria-hidden="true" />
              <span className="hidden max-w-[150px] truncate font-medium text-[#172033] md:inline">
                {session.displayName}
              </span>
              <button
                type="button"
                onClick={onSignOut}
                className="rounded p-0.5 text-[#64748B] hover:bg-white hover:text-[#172033]"
                aria-label="Sign out"
                title="Switch or sign out"
              >
                <LogOut className="h-3.5 w-3.5" />
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={onOpenAuthModal}
              className="inline-flex items-center gap-1.5 rounded-md border border-[#E5E7EB] bg-white px-2.5 py-1.5 text-xs font-medium text-[#172033] hover:bg-[#F8FAFC]"
            >
              <LogIn className="h-3.5 w-3.5 text-[#2563EB]" aria-hidden="true" />
              <span>Sign In</span>
            </button>
          )}
        </div>
      </div>
    </header>
  );
};
