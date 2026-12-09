import type { LucideIcon } from "lucide-react";
import { cn } from "../../utils/cn";

interface EmptyStateProps {
  icon: LucideIcon;
  title: string;
  description: string;
  badge?: string;
  className?: string;
}

export function EmptyState({
  icon: Icon,
  title,
  description,
  badge,
  className,
}: EmptyStateProps) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center px-4 py-10 text-center sm:px-8",
        className
      )}
    >
      <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl border border-white/[0.08] bg-zinc-900 text-zinc-400">
        <Icon className="h-5 w-5" aria-hidden="true" />
      </div>

      <h3 className="text-sm font-medium text-zinc-200">{title}</h3>
      <p className="mt-1.5 max-w-md text-xs leading-relaxed text-zinc-400 sm:text-sm">
        {description}
      </p>

      {badge && (
        <span className="mt-4 inline-flex items-center rounded-full border border-white/[0.08] bg-zinc-900/90 px-2.5 py-0.5 text-[11px] font-medium text-zinc-400">
          {badge}
        </span>
      )}
    </div>
  );
}
