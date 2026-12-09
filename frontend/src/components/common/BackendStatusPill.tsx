import { RefreshCw } from "lucide-react";
import type { BackendConnectionState } from "../../types/health";
import { cn } from "../../utils/cn";

interface BackendStatusPillProps {
  state: BackendConnectionState;
  applicationName?: string;
  endpoint: string;
  onRefresh: () => void;
}

const STATUS_STYLE: Record<
  BackendConnectionState,
  { badge: string; dot: string; label: string; shortLabel: string }
> = {
  checking: {
    badge: "border-amber-500/25 bg-amber-500/10 text-amber-300",
    dot: "bg-amber-400 animate-pulse",
    label: "Checking API",
    shortLabel: "Checking",
  },
  connected: {
    badge: "border-emerald-500/25 bg-emerald-500/10 text-emerald-300",
    dot: "bg-emerald-400",
    label: "API Connected",
    shortLabel: "Connected",
  },
  unreachable: {
    badge: "border-zinc-700/80 bg-zinc-900 text-zinc-400",
    dot: "bg-zinc-500",
    label: "API Offline",
    shortLabel: "Offline",
  },
};

export function BackendStatusPill({
  state,
  applicationName,
  endpoint,
  onRefresh,
}: BackendStatusPillProps) {
  const style = STATUS_STYLE[state];
  const isChecking = state === "checking";

  return (
    <div className="inline-flex items-center gap-2">
      <div
        role="status"
        aria-live="polite"
        title={
          applicationName
            ? `${applicationName} · ${endpoint}`
            : `Backend health endpoint: ${endpoint}`
        }
        className={cn(
          "inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium transition-colors",
          style.badge
        )}
      >
        <span className={cn("h-1.5 w-1.5 rounded-full", style.dot)} aria-hidden="true" />
        <span className="hidden sm:inline">{style.label}</span>
        <span className="sm:hidden">{style.shortLabel}</span>
      </div>

      <button
        type="button"
        onClick={onRefresh}
        disabled={isChecking}
        aria-label="Refresh backend connection status"
        title="Refresh backend connection status"
        className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-white/[0.08] bg-zinc-900/70 text-zinc-400 transition-colors hover:border-white/[0.16] hover:bg-zinc-800/80 hover:text-zinc-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 disabled:cursor-not-allowed disabled:opacity-50"
      >
        <RefreshCw
          className={cn("h-3.5 w-3.5", isChecking && "animate-spin")}
          aria-hidden="true"
        />
      </button>
    </div>
  );
}
