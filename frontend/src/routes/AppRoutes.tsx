import { lazy, Suspense } from "react";
import { useTranslation } from "react-i18next";
import { Navigate, Route, Routes } from "react-router-dom";

import { StudentLayout } from "@/routes/Layouts";

const StudentOverviewPage = lazy(() =>
  import("@/pages/student/StudentOverviewPage").then((m) => ({ default: m.StudentOverviewPage }))
);
const QuestionScanPracticePage = lazy(() =>
  import("@/pages/student/QuestionScanPracticePage").then((m) => ({ default: m.QuestionScanPracticePage }))
);
const PreviousYearPapersPage = lazy(() =>
  import("@/pages/student/PreviousYearPapersPage").then((m) => ({ default: m.PreviousYearPapersPage }))
);
const PerformanceAnalyticsPage = lazy(() =>
  import("@/pages/student/PerformanceAnalyticsPage").then((m) => ({ default: m.PerformanceAnalyticsPage }))
);

const MockTestsDashboardPage = lazy(() => import("@/features/mock-tests/pages/MockTestsDashboardPage").then((m) => ({ default: m.MockTestsDashboardPage })));
const ExamInstructionsPage = lazy(() => import("@/features/mock-tests/pages/ExamInstructionsPage").then((m) => ({ default: m.ExamInstructionsPage })));
const ExamRunnerPage = lazy(() => import("@/features/mock-tests/pages/ExamRunnerPage").then((m) => ({ default: m.ExamRunnerPage })));
const ExamResultAndReviewPage = lazy(() => import("@/features/mock-tests/pages/ExamResultAndReviewPage").then((m) => ({ default: m.ExamResultAndReviewPage })));

/** Route entry points to the shared learner workspace. */
export function AppRoutes() {
  const { t } = useTranslation();
  return (
    <Suspense
      fallback={
        <div
          className="flex min-h-screen items-center justify-center bg-background text-sm text-muted-foreground"
          role="status"
        >
          {t("dock.opening")}
        </div>
      }
    >
      <Routes>
        <Route path="/" element={<Navigate to="/dashboard" replace />} />
        <Route path="/dashboard" element={<StudentLayout />}>
          <Route index element={<StudentOverviewPage />} />
          <Route path="scan-practice" element={<QuestionScanPracticePage />} />
          <Route path="previous-year-papers" element={<PreviousYearPapersPage />} />
          <Route path="mock-tests" element={<MockTestsDashboardPage />} />
          <Route path="mock-tests/:testId/instructions" element={<ExamInstructionsPage />} />
          <Route path="exam-runner/:attemptId" element={<ExamRunnerPage />} />
          <Route path="results/:resultId" element={<ExamResultAndReviewPage />} />
          <Route path="analytics" element={<PerformanceAnalyticsPage />} />
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Route>
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </Suspense>
  );
}
