import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { BookOpen, Database } from "lucide-react";

import { Button } from "@/components/ui/button";
import { AdminStudyMaterialsStudioPage } from "@/pages/admin/AdminStudyMaterialsStudioPage";
import { KnowledgeDocumentWorkspacePage } from "@/pages/admin/KnowledgeDocumentWorkspacePage";

interface AdminLearningHubPageProps {
  basePath: "/admin" | "/content-studio";
}

export function AdminLearningHubPage({ basePath }: AdminLearningHubPageProps) {
  const [searchParams] = useSearchParams();
  const initialTab = searchParams.get("tab") === "kb" ? "kb" : "studio";
  const [mode, setMode] = useState<"studio" | "kb">(initialTab);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2 rounded-lg border bg-card p-2">
        <Button
          size="sm"
          variant={mode === "studio" ? "default" : "ghost"}
          onClick={() => setMode("studio")}
        >
          <BookOpen className="mr-1.5 h-4 w-4" /> Study Materials Studio
        </Button>
        <Button
          size="sm"
          variant={mode === "kb" ? "default" : "ghost"}
          onClick={() => setMode("kb")}
        >
          <Database className="mr-1.5 h-4 w-4" /> Knowledge Base &amp; Document Library
        </Button>
      </div>

      {mode === "studio" ? (
        <AdminStudyMaterialsStudioPage />
      ) : (
        <KnowledgeDocumentWorkspacePage basePath={basePath} />
      )}
    </div>
  );
}
