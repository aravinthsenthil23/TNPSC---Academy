import { useTranslation } from "react-i18next";
import { Outlet } from "react-router-dom";

import { DashboardShell } from "@/components/layout/DashboardShell";
import { STUDENT_NAV_ITEMS } from "@/config/navigation";

const workspacePaths = new Set([
  "/dashboard",
  "/dashboard/scan-practice",
  "/dashboard/mock-tests",
  "/dashboard/previous-year-papers",
  "/dashboard/analytics",
]);
const workspaceNavigation = STUDENT_NAV_ITEMS.filter(({ path }) => workspacePaths.has(path));

export function StudentLayout() {
  const { t } = useTranslation();
  return (
    <DashboardShell navItems={workspaceNavigation} workspaceLabel={t("dashboard.studentWorkspace")}>
      <Outlet />
    </DashboardShell>
  );
}

