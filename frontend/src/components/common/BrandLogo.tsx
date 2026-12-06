import { BookOpenCheck } from "lucide-react";

import { cn } from "@/lib/utils";

interface BrandLogoProps {
  compact?: boolean;
  className?: string;
}

export function BrandLogo({ compact = false, className }: BrandLogoProps) {
  return (
    <div className={cn("flex items-center gap-2.5", className)}>
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-primary text-primary-foreground shadow-xs dark:bg-accent dark:text-accent-foreground">
        <BookOpenCheck className="h-4 w-4" aria-hidden="true" />
      </div>
      {!compact && (
        <div className="flex flex-col leading-none">
          <span className="text-xs font-semibold tracking-tight text-foreground sm:text-sm">
            TNPSC AI Academy
          </span>
          <span className="mt-0.5 hidden text-[11px] font-medium text-muted-foreground sm:block">
            Enterprise Prep Suite
          </span>
        </div>
      )}
    </div>
  );
}
