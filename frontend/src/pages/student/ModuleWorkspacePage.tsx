import { ArrowLeft, Layers } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { EmptyState } from "@/components/common/EmptyState";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { StudentProfilePage } from "@/pages/student/StudentProfilePage";

interface ModuleWorkspaceProps {
  moduleId: string;
  titleKey: string;
  description: string;
  phaseNote: string;
  returnPath?: string;
}

export function ModuleWorkspacePage({
  moduleId,
  titleKey,
  description,
  phaseNote,
  returnPath = "/dashboard",
}: ModuleWorkspaceProps) {
  const { t } = useTranslation();
  const navigate = useNavigate();

  if (moduleId === "settings") {
    return <StudentProfilePage />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-semibold tracking-tight">{t(titleKey)}</h1>
            <Badge variant="outline">Unavailable in Phase 2</Badge>
          </div>
          <p className="mt-1 text-sm text-muted-foreground">{description}</p>
        </div>
        <Button variant="outline" size="sm" onClick={() => navigate(returnPath)}>
          <ArrowLeft className="h-4 w-4" />
          {t("common.backToDashboard")}
        </Button>
      </div>

      <EmptyState
        icon={Layers}
        title={`${t(titleKey)} — Scheduled for Future Phase`}
        description={phaseNote}
        actionLabel={t("common.backToDashboard")}
        onAction={() => navigate(returnPath)}
      />
    </div>
  );
}
