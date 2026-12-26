import { useEffect, useMemo, useRef, useState } from "react";
import {
  Bell,
  Check,
  CheckCheck,
  Search,
} from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";

import { BrandLogo } from "@/components/common/BrandLogo";
import { LanguageSwitcher } from "@/components/common/LanguageSwitcher";
import { ThemeToggle } from "@/components/common/ThemeToggle";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import type { NavItem } from "@/config/navigation";
import { useWorkspace } from "@/contexts/AuthContext";
import { useToast } from "@/contexts/ToastContext";
import { apiClient } from "@/lib/api-client";
import type { NotificationItem } from "@/types";

interface TopNavbarProps {
  navItems: NavItem[];
}

export function TopNavbar({ navItems }: TopNavbarProps) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const { user } = useWorkspace();
  const { toast } = useToast();

  const [searchOpen, setSearchOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);

  const notifRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleShortcut = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setSearchOpen(true);
      }
    };
    window.addEventListener("keydown", handleShortcut);
    return () => window.removeEventListener("keydown", handleShortcut);
  }, []);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (notifRef.current && !notifRef.current.contains(event.target as Node)) {
        setNotifOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const fetchNotifications = async () => {
    if (!user) return;
    try {
      const res = await apiClient.listNotifications();
      setNotifications(res.items);
      setUnreadCount(res.unread_count);
    } catch {
      setNotifications([]);
      setUnreadCount(0);
    }
  };

  useEffect(() => {
    void fetchNotifications();
  }, [user?.id]);

  const searchableItems = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return navItems;
    return navItems.filter(
      (item) =>
        t(item.labelKey).toLowerCase().includes(q) ||
        item.keywords.some((kw) => kw.includes(q))
    );
  }, [navItems, searchQuery, t]);

  const handleMarkRead = async (id: string) => {
    try {
      const updated = await apiClient.markNotificationRead(id);
      setNotifications((prev) => prev.map((n) => (n.id === id ? updated : n)));
      setUnreadCount((c) => Math.max(0, c - 1));
    } catch {
      toast({ variant: "error", title: "Unable to update notification" });
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await apiClient.markAllNotificationsRead();
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setUnreadCount(0);
    } catch {
      toast({ variant: "error", title: "Unable to mark notifications read" });
    }
  };

  return (
    <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-3 border-b bg-card/95 px-4 backdrop-blur-xs lg:px-6">
      <div className="flex min-w-0 flex-1 items-center gap-3">
        <Link to="/dashboard" aria-label="TNPSC AI Academy home" className="shrink-0">
          <span className="hidden md:inline-flex"><BrandLogo /></span>
          <span className="inline-flex md:hidden"><BrandLogo compact /></span>
        </Link>

        <button
          type="button"
          onClick={() => setSearchOpen(true)}
          className="flex h-9 w-full max-w-md items-center justify-between gap-2 rounded-md border border-input bg-background px-3 text-sm text-muted-foreground transition-colors hover:border-ring/60 hover:text-foreground"
          aria-label={t("common.searchPlaceholder")}
        >
          <span className="flex items-center gap-2 truncate">
            <Search className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span className="truncate">{t("common.searchPlaceholder")}</span>
          </span>
          <kbd className="hidden rounded border bg-muted px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground sm:inline-block">
            {t("common.searchShortcut")}
          </kbd>
        </button>
      </div>

      <div className="flex items-center gap-2">
        <LanguageSwitcher />
        <ThemeToggle />

        {/* Notifications Popover */}
        <div ref={notifRef} className="relative">
          <Button
            variant="outline"
            size="icon"
            onClick={() => {
              const next = !notifOpen;
              setNotifOpen(next);
              if (next) void fetchNotifications();
            }}
            aria-label={t("common.notifications")}
            aria-expanded={notifOpen}
            className="relative"
          >
            <Bell className="h-4 w-4" aria-hidden="true" />
            {unreadCount > 0 && (
              <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-accent px-1 text-[10px] font-semibold text-accent-foreground">
                {unreadCount}
              </span>
            )}
          </Button>

          {notifOpen && (
            <div className="absolute right-0 mt-2 w-80 rounded-lg border bg-card p-3 shadow-lg">
              <div className="flex items-center justify-between border-b pb-2">
                <span className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                  {t("common.notifications")} ({unreadCount})
                </span>
                {unreadCount > 0 && (
                  <button
                    type="button"
                    onClick={() => void handleMarkAllRead()}
                    className="inline-flex items-center gap-1 text-xs font-medium text-accent hover:underline"
                  >
                    <CheckCheck className="h-3.5 w-3.5" />
                    {t("common.markAllRead")}
                  </button>
                )}
              </div>
              <div className="mt-2 max-h-72 space-y-2 overflow-y-auto">
                {notifications.length === 0 ? (
                  <p className="py-6 text-center text-xs text-muted-foreground">
                    {t("common.noNotifications")}
                  </p>
                ) : (
                  notifications.map((item) => (
                    <div
                      key={item.id}
                      className={`rounded-md border p-2.5 text-xs ${
                        item.is_read ? "bg-background opacity-75" : "border-accent/30 bg-accent/5"
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <p className="font-medium text-foreground">
                          {i18n.language === "ta"
                            ? item.title_ta || item.title
                            : item.title_en || item.title}
                        </p>
                        {!item.is_read && (
                          <button
                            type="button"
                            onClick={() => void handleMarkRead(item.id)}
                            aria-label="Mark notification as read"
                            className="rounded p-0.5 text-accent hover:bg-accent/10"
                          >
                            <Check className="h-3.5 w-3.5" />
                          </button>
                        )}
                      </div>
                      <p className="mt-1 text-muted-foreground">
                        {i18n.language === "ta"
                          ? item.body_ta || item.message
                          : item.body_en || item.message}
                      </p>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </div>

        <span className="hidden rounded-md border bg-background px-2.5 py-1.5 text-xs font-medium text-muted-foreground sm:inline-flex">
          Shared workspace
        </span>
      </div>

      {/* Global Command Search Dialog */}
      <Dialog
        open={searchOpen}
        onOpenChange={setSearchOpen}
        title="Quick Workspace Navigation"
        description="Jump directly to any workspace module or setting."
      >
        <div className="space-y-3">
          <Input
            autoFocus
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder={t("common.searchPlaceholder")}
          />
          <div className="max-h-64 space-y-1 overflow-y-auto">
            {searchableItems.length === 0 ? (
              <p className="py-6 text-center text-xs text-muted-foreground">
                {t("common.emptyResults")}
              </p>
            ) : (
              searchableItems.map((item) => {
                const Icon = item.icon;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => {
                      setSearchOpen(false);
                      setSearchQuery("");
                      navigate(item.path);
                    }}
                    className="flex w-full items-center justify-between rounded-md px-3 py-2 text-left text-sm hover:bg-muted"
                  >
                    <span className="flex items-center gap-2.5">
                      <Icon className="h-4 w-4 text-muted-foreground" />
                      <span>{t(item.labelKey)}</span>
                    </span>
                    <span className="text-xs text-muted-foreground">
                      {item.isAvailable ? item.path : t("common.upcomingBadge")}
                    </span>
                  </button>
                );
              })
            )}
          </div>
        </div>
      </Dialog>
    </header>
  );
}
