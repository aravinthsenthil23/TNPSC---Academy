import { useMemo, type ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { TopNavbar } from "@/components/layout/TopNavbar";
import { Dock, type DockItemConfig } from "@/components/ui/dock";
import type { NavItem } from "@/config/navigation";

/**
 * macOS-inspired squircle gradient palettes keyed by navigation item id.
 * Provides clear visual grouping across core workspace modules while keeping
 * high icon contrast in both light and dark modes.
 */
const NAV_TILE_GRADIENTS: Record<string, string> = {
  overview: "from-sky-400 via-blue-500 to-blue-600",
  "scan-practice": "from-cyan-400 via-sky-500 to-blue-600",
  "syllabus-explorer": "from-indigo-400 via-indigo-500 to-violet-600",
  "study-materials": "from-cyan-400 via-sky-500 to-blue-600",
  "mock-tests": "from-emerald-400 via-emerald-500 to-teal-600",
  "previous-year-papers": "from-amber-400 via-orange-500 to-orange-600",
  "question-bank": "from-violet-400 via-purple-500 to-purple-600",
  "current-affairs": "from-rose-400 via-rose-500 to-pink-600",
  "ai-copilot": "from-fuchsia-400 via-purple-500 to-indigo-600",
  "my-learning": "from-teal-400 via-cyan-500 to-sky-600",
  "study-planner": "from-orange-400 via-amber-500 to-orange-600",
  "study-calendar": "from-red-400 via-rose-500 to-red-600",
  "adaptive-practice": "from-pink-400 via-fuchsia-500 to-violet-600",
  "revision-center": "from-lime-500 via-emerald-500 to-green-600",
  "performance-analytics": "from-blue-400 via-indigo-500 to-blue-700",
  leaderboard: "from-yellow-400 via-amber-500 to-orange-500",
  bookmarks: "from-pink-400 via-rose-500 to-rose-600",
  settings: "from-slate-500 via-slate-600 to-slate-700",
};

interface DashboardShellProps {
  navItems: NavItem[];
  workspaceLabel: string;
  children: ReactNode;
}

export function DashboardShell({ navItems, workspaceLabel, children }: DashboardShellProps) {
  const { t } = useTranslation();

  const dockItems = useMemo<DockItemConfig[]>(
    () =>
      navItems.map((item) => {
        const Icon = item.icon;
        return {
          id: item.id,
          label: t(item.labelKey),
          to: item.path,
          end: item.path === "/dashboard",
          icon: <Icon className="h-[19px] w-[19px] drop-shadow-sm" aria-hidden="true" />,
          tileGradientClass: NAV_TILE_GRADIENTS[item.id] ?? "from-slate-500 to-slate-700",
          badge: !item.isAvailable ? t("common.upcomingBadge") : undefined,
          disabled: !item.isAvailable,
        };
      }),
    [navItems, t]
  );

  return (
    <div className="relative min-h-screen overflow-x-clip bg-background text-foreground">
      {/* Bright enterprise ambient mesh wash inspired by macOS wave tones */}
      <div
        aria-hidden="true"
        className="pointer-events-none fixed inset-0 bg-[radial-gradient(ellipse_55%_45%_at_15%_0%,rgba(56,189,248,0.12),transparent_65%),radial-gradient(ellipse_45%_40%_at_85%_8%,rgba(244,114,182,0.10),transparent_65%),radial-gradient(ellipse_60%_50%_at_22%_100%,rgba(251,113,133,0.16),transparent_65%),radial-gradient(ellipse_50%_45%_at_55%_100%,rgba(251,191,36,0.13),transparent_65%),radial-gradient(ellipse_55%_45%_at_84%_100%,rgba(56,189,248,0.18),transparent_65%)] dark:bg-[radial-gradient(ellipse_55%_80%_at_25%_100%,rgba(244,63,94,0.14),transparent_65%),radial-gradient(ellipse_50%_75%_at_55%_100%,rgba(99,102,241,0.16),transparent_65%),radial-gradient(ellipse_55%_80%_at_82%_100%,rgba(14,165,233,0.16),transparent_65%)]"
      />

      <TopNavbar navItems={navItems} />

      <main className="relative z-10 mx-auto w-full max-w-7xl px-4 py-6 pb-28 lg:px-8">
        {children}
      </main>

      <Dock items={dockItems} position="bottom" ariaLabel={workspaceLabel} />
    </div>
  );
}
