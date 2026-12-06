import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { BrowserRouter, Navigate, Outlet, Route, Routes } from "react-router-dom";

import { ErrorBoundary } from "@/components/common/ErrorBoundary";
import { DashboardShell } from "@/components/layout/DashboardShell";
import { Skeleton } from "@/components/ui/skeleton";
import {
  ADMIN_NAV_ITEMS,
  CONTENT_MANAGER_NAV_ITEMS,
  STUDENT_NAV_ITEMS,
} from "@/config/navigation";
import { AuthProvider, useAuth } from "@/contexts/AuthContext";
import { ThemeProvider } from "@/contexts/ThemeContext";
import { ToastProvider } from "@/contexts/ToastContext";
import {
  ForgotPasswordPage,
  RejectedPage,
  ResetPasswordPage,
  SuspendedPage,
  VerifyEmailPage,
} from "@/pages/AccountStatusPages";
import { NotFoundPage, UnauthorizedPage } from "@/pages/ErrorPages";
import { LandingPage } from "@/pages/LandingPage";
import { LoginPage } from "@/pages/LoginPage";
import { PendingApprovalPage } from "@/pages/PendingApprovalPage";
import { RegisterPage } from "@/pages/RegisterPage";
import {
  AdminAuditLogsPage,
  AdminReportsPage,
  AdminSettingsPage,
  ContentStudioOverviewPage,
} from "@/pages/admin/AdminAuxPages";
import { AdminAIManagementPage } from "@/pages/admin/AdminAIManagementPage";
import { AdminAdaptiveLearningPage } from "@/pages/admin/AdminAdaptiveLearningPage";
import { AdminAnalyticsPage } from "@/pages/admin/AdminAnalyticsPage";
import { AdminCurrentAffairsPage } from "@/pages/admin/AdminCurrentAffairsPage";
import { AdminExamBuilderAndResultsPage } from "@/pages/admin/AdminExamBuilderAndResultsPage";
import { AdminLearningHubPage } from "@/pages/admin/AdminLearningHubPage";
import { AdminOverviewPage } from "@/pages/admin/AdminOverviewPage";
import { AdminPyqManagementPage } from "@/pages/admin/AdminPyqManagementPage";
import { AdminQuestionBankPage } from "@/pages/admin/AdminQuestionBankPage";
import { AdminSyllabusCatalogPage } from "@/pages/admin/AdminSyllabusCatalogPage";
import { DocumentReviewWorkspacePage } from "@/pages/admin/DocumentReviewWorkspacePage";
import { KnowledgePlaygroundPage } from "@/pages/admin/KnowledgePlaygroundPage";
import { PendingApprovalsPage } from "@/pages/admin/PendingApprovalsPage";
import { UserManagementPage } from "@/pages/admin/UserManagementPage";
import { AICopilotPage } from "@/pages/student/AICopilotPage";
import { AdaptivePracticePage } from "@/pages/student/AdaptivePracticePage";
import { CurrentAffairsPage } from "@/pages/student/CurrentAffairsPage";
import { ExamInstructionsPage } from "@/pages/student/ExamInstructionsPage";
import { ExamResultAndReviewPage } from "@/pages/student/ExamResultAndReviewPage";
import { ExamRunnerPage } from "@/pages/student/ExamRunnerPage";
import { LearningLibraryDashboardPage } from "@/pages/student/LearningLibraryDashboardPage";
import { MockTestsDashboardPage } from "@/pages/student/MockTestsDashboardPage";
import { ModuleWorkspacePage } from "@/pages/student/ModuleWorkspacePage";
import { MyLearningPage } from "@/pages/student/MyLearningPage";
import { PerformanceAnalyticsPage } from "@/pages/student/PerformanceAnalyticsPage";
import { PreviousYearPapersPage } from "@/pages/student/PreviousYearPapersPage";
import { RevisionCenterPage } from "@/pages/student/RevisionCenterPage";
import { StudentBookmarksNotesFlashcardsPage } from "@/pages/student/StudentBookmarksNotesFlashcardsPage";
import {
  StudentLeaderboardPage,
  StudentMistakeNotebookPage,
} from "@/pages/student/StudentLeaderboardAndMistakesPage";
import { StudentOverviewPage } from "@/pages/student/StudentOverviewPage";
import { StudentSettingsPage } from "@/pages/student/StudentSettingsPage";
import { StudyCalendarPage } from "@/pages/student/StudyCalendarPage";
import { StudyPlannerPage } from "@/pages/student/StudyPlannerPage";
import { StudyReaderPage } from "@/pages/student/StudyReaderPage";
import { SyllabusExplorerPage } from "@/pages/student/SyllabusExplorerPage";
import type { RoleName } from "@/types";

function RouteLoader() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-background p-6">
      <div className="w-full max-w-md space-y-3">
        <Skeleton className="h-8 w-48" />
        <Skeleton className="h-32 w-full" />
      </div>
    </div>
  );
}

function ProtectedRoute({
  allowedRoles,
  children,
}: {
  allowedRoles: RoleName[];
  children: ReactNode;
}) {
  const { user, isLoading } = useAuth();

  if (isLoading) return <RouteLoader />;
  if (!user) return <Navigate to="/login" replace />;
  if (user.account_status === "PENDING_APPROVAL") {
    return <Navigate to="/pending-approval" replace />;
  }
  if (user.account_status === "REJECTED") {
    return <Navigate to="/rejected" replace />;
  }
  if (user.account_status === "SUSPENDED") {
    return <Navigate to="/suspended" replace />;
  }
  if (!user.is_email_verified) {
    return <Navigate to="/verify-email" replace />;
  }
  if (!user.roles.some((r) => allowedRoles.includes(r))) {
    return <Navigate to="/unauthorized" replace />;
  }
  return <>{children}</>;
}

function StatusRoute({ children }: { children: ReactNode }) {
  const { user, isLoading } = useAuth();
  if (isLoading) return <RouteLoader />;
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

function StudentLayout() {
  const { t } = useTranslation();
  return (
    <DashboardShell navItems={STUDENT_NAV_ITEMS} workspaceLabel={t("dashboard.studentWorkspace")}>
      <Outlet />
    </DashboardShell>
  );
}

function AdminLayout() {
  const { t } = useTranslation();
  return (
    <DashboardShell navItems={ADMIN_NAV_ITEMS} workspaceLabel={t("admin.consoleTitle")}>
      <Outlet />
    </DashboardShell>
  );
}

function ContentStudioLayout() {
  const { t } = useTranslation();
  return (
    <DashboardShell navItems={CONTENT_MANAGER_NAV_ITEMS} workspaceLabel={t("nav.contentStudio")}>
      <Outlet />
    </DashboardShell>
  );
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/verify-email" element={<VerifyEmailPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="/unauthorized" element={<UnauthorizedPage />} />

      <Route
        path="/pending-approval"
        element={
          <StatusRoute>
            <PendingApprovalPage />
          </StatusRoute>
        }
      />
      <Route
        path="/rejected"
        element={
          <StatusRoute>
            <RejectedPage />
          </StatusRoute>
        }
      />
      <Route
        path="/suspended"
        element={
          <StatusRoute>
            <SuspendedPage />
          </StatusRoute>
        }
      />

      {/* Student Dashboard Routes */}
      <Route
        path="/dashboard"
        element={
          <ProtectedRoute allowedRoles={["STUDENT", "ADMIN", "SUPER_ADMIN"]}>
            <StudentLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<StudentOverviewPage />} />
        <Route path="syllabus" element={<SyllabusExplorerPage />} />
        <Route path="study-materials" element={<LearningLibraryDashboardPage />} />
        <Route path="study-materials/:materialId" element={<StudyReaderPage />} />
        <Route path="mock-tests" element={<MockTestsDashboardPage />} />
        <Route path="mock-tests/:testId/instructions" element={<ExamInstructionsPage />} />
        <Route path="exam-runner/:attemptId" element={<ExamRunnerPage />} />
        <Route path="results/:resultId" element={<ExamResultAndReviewPage />} />
        <Route path="previous-year-papers" element={<PreviousYearPapersPage />} />
        <Route path="question-bank" element={<StudentMistakeNotebookPage />} />
        <Route path="current-affairs" element={<CurrentAffairsPage />} />
        <Route path="ai-copilot" element={<AICopilotPage />} />
        <Route path="my-learning" element={<MyLearningPage />} />
        <Route path="study-planner" element={<StudyPlannerPage />} />
        <Route path="study-calendar" element={<StudyCalendarPage />} />
        <Route path="adaptive-practice" element={<AdaptivePracticePage />} />
        <Route path="revision" element={<RevisionCenterPage />} />
        <Route path="analytics" element={<PerformanceAnalyticsPage />} />
        <Route path="leaderboard" element={<StudentLeaderboardPage />} />
        <Route path="bookmarks" element={<StudentBookmarksNotesFlashcardsPage />} />
        <Route path="settings" element={<StudentSettingsPage />} />
      </Route>

      {/* Admin Dashboard Routes (All 13 sidebar items) */}
      <Route
        path="/admin"
        element={
          <ProtectedRoute allowedRoles={["SUPER_ADMIN", "ADMIN"]}>
            <AdminLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<AdminOverviewPage />} />
        <Route path="approvals" element={<PendingApprovalsPage />} />
        <Route path="users" element={<UserManagementPage />} />
        <Route path="exams" element={<AdminSyllabusCatalogPage />} />
        <Route path="question-bank" element={<AdminQuestionBankPage />} />
        <Route
          path="test-results"
          element={<AdminExamBuilderAndResultsPage defaultTab="builder" />}
        />
        <Route
          path="study-materials"
          element={<AdminLearningHubPage basePath="/admin" />}
        />
        <Route
          path="study-materials/:documentId/review"
          element={<DocumentReviewWorkspacePage basePath="/admin" />}
        />
        <Route path="previous-year-papers" element={<AdminPyqManagementPage />} />
        <Route path="current-affairs" element={<AdminCurrentAffairsPage />} />
        <Route path="ai-management" element={<AdminAIManagementPage />} />
        <Route path="knowledge-playground" element={<KnowledgePlaygroundPage />} />
        <Route path="analytics" element={<AdminAnalyticsPage />} />
        <Route path="adaptive-learning" element={<AdminAdaptiveLearningPage />} />
        <Route path="reports" element={<AdminReportsPage />} />
        <Route path="audit-logs" element={<AdminAuditLogsPage />} />
        <Route path="settings" element={<AdminSettingsPage />} />
      </Route>

      {/* Content Manager Routes */}
      <Route
        path="/content-studio"
        element={
          <ProtectedRoute allowedRoles={["CONTENT_MANAGER", "ADMIN", "SUPER_ADMIN"]}>
            <ContentStudioLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<ContentStudioOverviewPage />} />
        <Route
          path="study-materials"
          element={<AdminLearningHubPage basePath="/content-studio" />}
        />
        <Route
          path="study-materials/:documentId/review"
          element={<DocumentReviewWorkspacePage basePath="/content-studio" />}
        />
        <Route path="syllabus" element={<AdminSyllabusCatalogPage />} />
        <Route path="ai-management" element={<AdminAIManagementPage />} />
        <Route path="knowledge-playground" element={<KnowledgePlaygroundPage />} />
        <Route path="question-bank" element={<AdminQuestionBankPage />} />
        <Route path="previous-year-papers" element={<AdminPyqManagementPage />} />
        <Route
          path="settings"
          element={
            <ModuleWorkspacePage
              moduleId="settings"
              titleKey="nav.settings"
              description="Personal profile and security settings."
              phaseNote=""
              returnPath="/content-studio"
            />
          }
        />
      </Route>

      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}

export default function App() {
  return (
    <ErrorBoundary>
      <ThemeProvider>
        <ToastProvider>
          <AuthProvider>
            <BrowserRouter>
              <AppRoutes />
            </BrowserRouter>
          </AuthProvider>
        </ToastProvider>
      </ThemeProvider>
    </ErrorBoundary>
  );
}
