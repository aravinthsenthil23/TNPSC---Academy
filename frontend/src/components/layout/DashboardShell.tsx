import { useState, type ReactNode } from "react";
import { ChevronLeft, ChevronRight, X } from "lucide-react";
import { useTranslation } from "react-i18next";
import { NavLink } from "react-router-dom";

import { BrandLogo } from "@/components/common/BrandLogo";
import { TopNavbar } from "@/components/layout/TopNavbar";
import { Button } from "@/components/ui/button";
import type { NavItem } from "@/config/navigation";
import { cn } from "@/lib/utils";

interface DashboardShellProps {
  navItems: NavItem[];
  workspaceLabel: string;
  children: ReactNode;
}

export function DashboardShell({ navItems, workspaceLabel, children }: DashboardShellProps) {
  const { t } = useTranslation();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const renderLinks = (isCollapsed: boolean, onNavigate?: () => void) => (
    <nav aria-label={workspaceLabel} className="flex-1 space-y-1 overflow-y-auto px-2.5 py-3">
      {navItems.map((item) => {
        const Icon = item.icon;
        return (
          <NavLink
            key={item.id}
            to={item.path}
            end={
              item.path === "/dashboard" ||
              item.path === "/admin" ||
              item.path === "/content-studio"
            }
            onClick={onNavigate}
            title={isCollapsed ? t(item.labelKey) : undefined}
            className={({ isActive }) =>
              cn(
                "flex items-center justify-between gap-2 rounded-md px-2.5 py-2 text-sm font-medium transition-colors",
                isActive
                  ? "bg-primary text-primary-foreground dark:bg-accent dark:text-accent-foreground"
                  : item.isAvailable
                  ? "text-muted-foreground hover:bg-secondary hover:text-foreground"
                  : "text-muted-foreground/75 hover:bg-secondary/60 hover:text-foreground",
                isCollapsed && "justify-center px-2"
              )
            }
          >
            <span className="flex min-w-0 items-center gap-3">
              <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
              {!isCollapsed && <span className="truncate">{t(item.labelKey)}</span>}
            </span>
            {!isCollapsed && !item.isAvailable && (
              <span className="shrink-0 rounded border border-border/70 px-1.5 py-0.5 text-[10px] font-normal opacity-80">
                {t("common.upcomingBadge")}
              </span>
            )}
          </NavLink>
        );
      })}
    </nav>
  );

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      {/* Desktop Collapsible Sidebar */}
      <aside
        className={cn(
          "hidden shrink-0 flex-col border-r bg-card transition-all duration-200 lg:flex",
          collapsed ? "w-16" : "w-64"
        )}
      >
        <div
          className={cn(
            "flex h-14 items-center border-b px-3",
            collapsed ? "justify-center" : "justify-between"
          )}
        >
          <BrandLogo compact={collapsed} />
          {!collapsed && (
            <Button
              variant="ghost"
              size="icon"
              onClick={() => setCollapsed(true)}
              aria-label={t("common.collapseSidebar")}
              title={t("common.collapseSidebar")}
              className="h-7 w-7"
            >
              <ChevronLeft className="h-4 w-4" />
            </Button>
          )}
        </div>

        {collapsed && (
          <div className="flex justify-center border-b py-1.5">
            <Button
              variant="ghost"
              size="icon"
              onClick={() => setCollapsed(false)}
              aria-label={t("common.expandSidebar")}
              title={t("common.expandSidebar")}
              className="h-7 w-7"
            >
              <ChevronRight className="h-4 w-4" />
            </Button>
          </div>
        )}

        {!collapsed && (
          <div className="px-4 pt-3 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
            {workspaceLabel}
          </div>
        )}

        {renderLinks(collapsed)}
      </aside>

      {/* Mobile Drawer Sidebar */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-50 flex lg:hidden"
          role="dialog"
          aria-modal="true"
          aria-label="Mobile navigation"
        >
          <div
            className="fixed inset-0 bg-black/50"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-10 flex w-72 flex-col border-r bg-card">
            <div className="flex h-14 items-center justify-between border-b px-4">
              <BrandLogo />
              <Button
                variant="ghost"
                size="icon"
                onClick={() => setMobileOpen(false)}
                aria-label="Close navigation menu"
              >
                <X className="h-4 w-4" />
              </Button>
            </div>
            <div className="px-4 pt-3 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
              {workspaceLabel}
            </div>
            {renderLinks(false, () => setMobileOpen(false))}
          </aside>
        </div>
      )}

      {/* Main Content Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <TopNavbar onOpenMobileMenu={() => setMobileOpen(true)} navItems={navItems} />
        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 lg:px-8">{children}</main>
      </div>
    </div>
  );
}
