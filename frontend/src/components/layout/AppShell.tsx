import { useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { useHealthCheck, type UseHealthCheckResult } from "../../hooks/useHealthCheck";
import { PageHeader } from "../common/PageHeader";
import { Sidebar } from "./Sidebar";

const PAGE_TITLES: Record<string, string> = {
  "/": "New Transcription",
  "/history": "History",
  "/settings": "Settings",
};

export interface AppOutletContext {
  health: UseHealthCheckResult;
}

export function AppShell() {
  const location = useLocation();
  const health = useHealthCheck();
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [isMobileNavOpen, setIsMobileNavOpen] = useState(false);

  const pageTitle = PAGE_TITLES[location.pathname] ?? "SpeechFlow AI";

  return (
    <div className="flex min-h-screen bg-zinc-950 text-zinc-100">
      <Sidebar
        isCollapsed={isSidebarCollapsed}
        isMobileOpen={isMobileNavOpen}
        onToggleCollapse={() => setIsSidebarCollapsed((prev) => !prev)}
        onCloseMobile={() => setIsMobileNavOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <PageHeader
          title={pageTitle}
          onOpenMobileNav={() => setIsMobileNavOpen(true)}
          health={health}
        />

        <main className="flex-1 overflow-x-hidden">
          <div className="mx-auto w-full max-w-5xl px-4 py-6 sm:px-6 sm:py-7 lg:px-8">
            <Outlet context={{ health } satisfies AppOutletContext} />
          </div>
        </main>
      </div>
    </div>
  );
}
