import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AuthProvider } from "@/contexts/AuthContext";
import { ThemeProvider } from "@/contexts/ThemeContext";
import { ToastProvider } from "@/contexts/ToastContext";
import "@/i18n";
import { AdminExamBuilderAndResultsPage } from "@/pages/admin/AdminExamBuilderAndResultsPage";
import { AdminQuestionBankPage } from "@/pages/admin/AdminQuestionBankPage";
import { ExamInstructionsPage } from "@/features/mock-tests/pages/ExamInstructionsPage";
import { ExamResultAndReviewPage } from "@/features/mock-tests/pages/ExamResultAndReviewPage";
import { ExamRunnerPage } from "@/features/mock-tests/pages/ExamRunnerPage";
import { MockTestsDashboardPage } from "@/features/mock-tests/pages/MockTestsDashboardPage";

function wrapWithProviders(ui: React.ReactNode, initialRoute = "/", pathPattern = "*") {
  return render(
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={[initialRoute]}>
            <Routes>
              <Route path={pathPattern} element={ui} />
            </Routes>
          </MemoryRouter>
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}

describe("TNPSC AI Academy Phase 5 UI", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/tests/practice-pool")) {
        return new Response(JSON.stringify({ success: true, data: { eligible_questions: 0 } }), { status: 200 });
      }

      if (url.endsWith("/auth/me")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: {
              id: "u-1",
              application_reference: "TNPSC-001",
              full_name: "Test Aspirant",
              email: "aspirant@tnpsc.local",
              mobile_number: "+919876543210",
              profile_photo_url: null,
              district: "Chennai",
              target_examination_id: null,
              target_examination: null,
              preferred_language: "en",
              account_status: "APPROVED",
              is_email_verified: true,
              email_verified_at: null,
              last_login_at: null,
              rejection_reason: null,
              mfa_enabled: false,
              notification_preferences: { email: true, in_app: true, security_alerts: true },
              roles: ["ADMIN"],
              permissions: ["exams:manage", "question_bank:manage", "results:read", "student:mock_tests"],
              created_at: new Date().toISOString(),
              updated_at: new Date().toISOString(),
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.endsWith("/tests/t-1/instructions")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: {
              test_id: "t-1",
              title_en: "TNPSC Group IV Polity Mock",
              title_ta: null,
              test_type: "SUBJECT_WISE",
              total_questions: 1,
              total_marks: 2,
              duration_minutes: 30,
              instructions_en: "<p>Answer all questions.</p>",
              instructions_ta: null,
              scoring_configuration: { negative_marking_enabled: true, negative_marks_per_wrong: 0.5 },
              access_configuration: {},
              result_release_policy: "IMMEDIATE",
              sections: [
                { id: "sec-1", section_name_en: "Indian Polity", section_name_ta: null, question_count: 1, maximum_marks: 2 },
              ],
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.endsWith("/tests")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: [
              {
                id: "t-1",
                test_version_id: "tv-1",
                title_en: "TNPSC Group IV Polity Mock",
                title_ta: "TNPSC தொகுதி IV ஆட்சியியல் மாதிரித் தேர்வு",
                description: null,
                exam_category_id: null,
                subject_id: null,
                test_type: "SUBJECT_WISE",
                difficulty_level: "MEDIUM",
                status: "PUBLISHED",
                total_questions: 25,
                total_marks: 50,
                duration_minutes: 30,
                max_attempts: 3,
                attempts_used: 0,
                active_attempt_id: null,
                latest_result: null,
                schedules: [],
              },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.endsWith("/attempts/att-1/questions")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: {
              attempt_id: "att-1",
              test_id: "t-1",
              test_title_en: "TNPSC Group IV Polity Mock",
              test_title_ta: null,
              status: "IN_PROGRESS",
              remaining_seconds: 1750,
              expires_at: new Date(Date.now() + 1750000).toISOString(),
              access_configuration: {},
              sections: [{ id: "sec-1", section_name_en: "Polity", section_name_ta: null, section_order: 1, question_count: 1 }],
              questions: [
                {
                  attempt_question_id: "aq-1",
                  section_id: "sec-1",
                  display_order: 1,
                  question_type: "SINGLE_MCQ",
                  marks: 2,
                  negative_marks: 0.5,
                  question_text_en: "<p>Which Article deals with Right to Equality?</p>",
                  question_text_ta: "<p>சமத்துவ உரிமை எந்த சரத்து?</p>",
                  media_urls: null,
                  table_data: null,
                  options: [
                    { option_label: "A", option_text_en: "Article 14", option_text_ta: "சரத்து 14" },
                    { option_label: "B", option_text_en: "Article 21", option_text_ta: "சரத்து 21" },
                  ],
                  saved_response: null,
                  is_marked_for_review: false,
                  is_visited: false,
                  response_version: 0,
                },
              ],
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.includes("/attempts/att-1/answers/")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: { id: "ans-1", response_version: 1, is_marked_for_review: false, saved_at: new Date().toISOString() },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.endsWith("/results/res-1")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: {
              result_id: "res-1",
              attempt_id: "att-1",
              test_id: "t-1",
              test_title_en: "TNPSC Group IV Polity Mock",
              published: true,
              result_version: 1,
              total_marks: 2,
              maximum_marks: 2,
              percentage: 100,
              accuracy: 100,
              correct_count: 1,
              incorrect_count: 0,
              unanswered_count: 0,
              time_taken_seconds: 45,
              qualification_status: "QUALIFIED",
              evaluation_status: "EVALUATED",
              rank: 1,
              sections: [
                { section_id: "sec-1", section_name: "Polity", marks_awarded: 2, maximum_marks: 2, accuracy: 100, qualification_status: "QUALIFIED" },
              ],
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.endsWith("/results/res-1/review")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: [
              {
                question_number: 1,
                question_id: "qb-1",
                topic_id: "t-1",
                subject_id: "sub-1",
                question_text_en: "<p>Which Article deals with Right to Equality?</p>",
                question_text_ta: null,
                options: [
                  { option_label: "A", option_text_en: "Article 14", option_text_ta: null },
                  { option_label: "B", option_text_en: "Article 21", option_text_ta: null },
                ],
                student_response: { selected_options: ["A"] },
                correct_answers: ["A"],
                is_cancelled: false,
                evaluation_status: "CORRECT",
                marks_awarded: 2,
                maximum_marks: 2,
                explanation_en: "<p>Article 14 ensures equality before law.</p>",
                explanation_ta: null,
                source_reference: "Laxmikanth / Official Constitution",
              },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.includes("/admin/questions")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: {
              items: [
                {
                  id: "qb-1",
                  question_code: "P5-POL-001",
                  source_type: "MANUALLY_CREATED",
                  exam_category_id: null,
                  subject_id: null,
                  topic_id: null,
                  difficulty_level: "EASY",
                  question_type: "SINGLE_MCQ",
                  original_language: "en",
                  publication_status: "PUBLISHED",
                  previous_exam_year: null,
                  created_at: new Date().toISOString(),
                  updated_at: new Date().toISOString(),
                  versions: [
                    {
                      id: "qv-1",
                      question_id: "qb-1",
                      version_number: 1,
                      question_text_en: "<p>Sample Question</p>",
                      question_text_ta: null,
                      explanation_en: "<p>Sample explanation</p>",
                      explanation_ta: null,
                      default_marks: 1.5,
                      negative_marks: 0,
                      source_reference: null,
                      verification_status: "VERIFIED",
                      published_at: new Date().toISOString(),
                      created_at: new Date().toISOString(),
                      options: [],
                      answer_keys: [],
                    },
                  ],
                },
              ],
              total: 1,
              limit: 100,
              offset: 0,
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.endsWith("/admin/examinations/dashboard")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: {
              kpis: {
                total_examinations: 1,
                published_examinations: 1,
                scheduled_examinations: 0,
                total_questions: 1,
                verified_published_questions: 1,
                questions_pending_review: 0,
                total_attempts: 1,
                active_attempts: 0,
                completed_attempts: 1,
                pending_manual_evaluations: 0,
                average_percentage: 100,
              },
              charts: {
                questions_by_type: [{ name: "SINGLE_MCQ", value: 1 }],
                questions_by_difficulty: [{ name: "EASY", value: 1 }],
                tests_by_status: [{ name: "PUBLISHED", value: 1 }],
              },
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      return new Response(JSON.stringify({ success: true, data: [] }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    });
  });

  it("renders Student Mock Tests Dashboard with real test cards", async () => {
    wrapWithProviders(<MockTestsDashboardPage />);
    fireEvent.click(screen.getByRole("button", { name: "Available Tests" }));
    await waitFor(() => {
      expect(screen.getByText(/TNPSC Group IV Polity Mock/i)).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Start Test/i })).toBeInTheDocument();
    });
  });

  it("blocks scored practice when the reviewed question pool is empty", async () => {
    wrapWithProviders(<MockTestsDashboardPage />);
    await waitFor(() => expect(screen.getByText(/No questions currently meet the scored-test review standard/)).toBeInTheDocument());
    expect(screen.getByRole("button", { name: /Create test & review instructions/ })).toBeDisabled();
    expect(screen.getByLabelText(/Questions \(1/)).toHaveValue(10);
  });

  it("renders Examination Instructions and enables Begin Examination upon acknowledgment", async () => {
    wrapWithProviders(<ExamInstructionsPage />, "/dashboard/mock-tests/t-1/instructions", "/dashboard/mock-tests/:testId/instructions");
    await waitFor(() => {
      expect(screen.getByText(/TNPSC Group IV Polity Mock/i)).toBeInTheDocument();
    });
    const beginBtn = screen.getByRole("button", { name: /Begin Examination/i });
    expect(beginBtn).toBeDisabled();
    fireEvent.click(screen.getByRole("checkbox"));
    expect(beginBtn).not.toBeDisabled();
  });

  it("renders CBT Exam Runner, switches language, selects option, and opens Submit confirmation", async () => {
    wrapWithProviders(<ExamRunnerPage />, "/dashboard/exam-runner/att-1", "/dashboard/exam-runner/:attemptId");
    await waitFor(() => {
      expect(screen.getByText(/Which Article deals with Right to Equality/i)).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /தமிழ்/i }));
    await waitFor(() => {
      expect(screen.getByText(/சமத்துவ உரிமை எந்த சரத்து/i)).toBeInTheDocument();
    });
    fireEvent.click(screen.getAllByRole("radio")[0]);
    fireEvent.click(screen.getByRole("button", { name: /Submit Examination/i }));
    await waitFor(() => {
      expect(screen.getByText(/Confirm Examination Submission/i)).toBeInTheDocument();
    });
  });

  it("renders Student Exam Result & Review breakdown", async () => {
    wrapWithProviders(<ExamResultAndReviewPage />, "/dashboard/results/res-1", "/dashboard/results/:resultId");
    await waitFor(() => {
      expect(screen.getByText(/TNPSC Group IV Polity Mock/i)).toBeInTheDocument();
      expect(screen.getByText(/Article 14 ensures equality before law/i)).toBeInTheDocument();
    });
  });

  it("renders Admin Question Bank and Admin Examination Builder workspaces", async () => {
    wrapWithProviders(<AdminQuestionBankPage />);
    await waitFor(() => {
      expect(screen.getByText(/Centralized Question Bank/i)).toBeInTheDocument();
      expect(screen.getByText(/P5-POL-001/i)).toBeInTheDocument();
    });

    wrapWithProviders(<AdminExamBuilderAndResultsPage />);
    await waitFor(() => {
      expect(screen.getByText(/Examinations & Test Results Management/i)).toBeInTheDocument();
    });
  });
});
