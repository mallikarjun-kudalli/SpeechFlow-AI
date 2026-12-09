import { useEffect } from "react";
import {
  History,
  Mic,
  PanelLeftClose,
  PanelLeftOpen,
  Settings,
  X,
} from "lucide-react";
import { NavLink } from "react-router-dom";
import speechflowMark from "../../assets/speechflow-mark.svg";
import { cn } from "../../utils/cn";

interface SidebarProps {
  isCollapsed: boolean;
  isMobileOpen: boolean;
  onToggleCollapse: () => void;
  onCloseMobile: () => void;
}

const NAV_ITEMS = [
  {
    to: "/",
    label: "New Transcription",
    icon: Mic,
    end: true,
  },
  {
    to: "/history",
    label: "History",
    icon: History,
    end: false,
  },
  {
    to: "/settings",
    label: "Settings",
    icon: Settings,
    end: false,
  },
] as const;

export function Sidebar({
  isCollapsed,
  isMobileOpen,
  onToggleCollapse,
  onCloseMobile,
}: SidebarProps) {
  useEffect(() => {
    if (!isMobileOpen) {
      return;
    }

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onCloseMobile();
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isMobileOpen, onCloseMobile]);

  return (
    <>
      {/* Mobile / tablet backdrop */}
      {isMobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/70 backdrop-blur-xs lg:hidden"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}

      <aside
        aria-label="Primary navigation"
        className={cn(
          "fixed inset-y-0 left-0 z-40 flex flex-col border-r border-white/[0.07] bg-[#0E1015] transition-all duration-200 ease-out lg:static lg:translate-x-0",
          isMobileOpen ? "translate-x-0" : "-translate-x-full",
          isCollapsed ? "w-64 lg:w-[74px]" : "w-64"
        )}
      >
        {/* Brand header */}
        <div
          className={cn(
            "flex h-16 shrink-0 items-center border-b border-white/[0.07] px-4",
            isCollapsed ? "justify-between lg:justify-center lg:px-2" : "justify-between"
          )}
        >
          <div className="flex min-w-0 items-center gap-3">
            <img
              src={speechflowMark}
              alt="SpeechFlow AI"
              className="h-8 w-8 shrink-0"
            />
            <div className={cn("min-w-0", isCollapsed && "lg:hidden")}>
              <span className="block truncate text-sm font-semibold tracking-tight text-zinc-100">
                SpeechFlow AI
              </span>
              <span className="block truncate text-[11px] text-zinc-500">
                Speech Studio
              </span>
            </div>
          </div>

          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close navigation menu"
            className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-zinc-400 transition-colors hover:bg-white/[0.06] hover:text-zinc-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 lg:hidden"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>

          {!isCollapsed && (
            <button
              type="button"
              onClick={onToggleCollapse}
              aria-label="Collapse sidebar"
              title="Collapse sidebar"
              className="hidden h-8 w-8 items-center justify-center rounded-lg text-zinc-400 transition-colors hover:bg-white/[0.06] hover:text-zinc-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 lg:inline-flex"
            >
              <PanelLeftClose className="h-4 w-4" aria-hidden="true" />
            </button>
          )}
        </div>

        {/* Navigation links */}
        <nav className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={onCloseMobile}
              title={isCollapsed ? label : undefined}
              className={({ isActive }) =>
                cn(
                  "group flex items-center gap-3 rounded-xl border px-3 py-2.5 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500",
                  isCollapsed && "lg:justify-center lg:px-0",
                  isActive
                    ? "border-indigo-500/25 bg-indigo-500/[0.12] text-indigo-200"
                    : "border-transparent text-zinc-400 hover:bg-white/[0.04] hover:text-zinc-100"
                )
              }
            >
              {({ isActive }) => (
                <>
                  <Icon
                    className={cn(
                      "h-4 w-4 shrink-0 transition-colors",
                      isActive
                        ? "text-indigo-400"
                        : "text-zinc-500 group-hover:text-zinc-300"
                    )}
                    aria-hidden="true"
                  />
                  <span className={cn("truncate", isCollapsed && "lg:hidden")}>
                    {label}
                  </span>
                </>
              )}
            </NavLink>
          ))}
        </nav>

        {/* Bottom controls / status */}
        <div className="border-t border-white/[0.07] p-3">
          {isCollapsed ? (
            <button
              type="button"
              onClick={onToggleCollapse}
              aria-label="Expand sidebar"
              title="Expand sidebar"
              className="hidden h-9 w-full items-center justify-center rounded-xl text-zinc-400 transition-colors hover:bg-white/[0.05] hover:text-zinc-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 lg:flex"
            >
              <PanelLeftOpen className="h-4 w-4" aria-hidden="true" />
            </button>
          ) : (
            <div className="rounded-xl border border-white/[0.06] bg-zinc-900/60 px-3 py-2.5">
              <p className="text-xs font-medium text-zinc-300">
                Multilingual Workspace
              </p>
              <p className="mt-0.5 text-[11px] text-zinc-500">
                Whisper · MySQL History
              </p>
            </div>
          )}
        </div>
      </aside>
    </>
  );
}
