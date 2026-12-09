import { Menu } from "lucide-react";
import type { UseHealthCheckResult } from "../../hooks/useHealthCheck";
import { BackendStatusPill } from "./BackendStatusPill";

interface PageHeaderProps {
  title: string;
  onOpenMobileNav: () => void;
  health: UseHealthCheckResult;
}

export function PageHeader({
  title,
  onOpenMobileNav,
  health,
}: PageHeaderProps) {
  return (
    <header className="sticky top-0 z-20 flex h-16 shrink-0 items-center justify-between gap-4 border-b border-white/[0.07] bg-zinc-950/85 px-4 backdrop-blur-md sm:px-6 lg:px-8">
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobileNav}
          aria-label="Open navigation menu"
          className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-white/[0.08] bg-zinc-900/70 text-zinc-300 transition-colors hover:border-white/[0.15] hover:bg-zinc-800 hover:text-zinc-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 lg:hidden"
        >
          <Menu className="h-4 w-4" aria-hidden="true" />
        </button>

        <h1 className="truncate text-sm font-semibold tracking-tight text-zinc-100 sm:text-base">
          {title}
        </h1>
      </div>

      <BackendStatusPill
        state={health.state}
        applicationName={health.data?.application}
        endpoint={health.endpoint}
        onRefresh={health.refresh}
      />
    </header>
  );
}
