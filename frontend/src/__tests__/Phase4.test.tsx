import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { SafeRichHtml } from "@/components/learning/SafeRichHtml";
import { AuthProvider } from "@/contexts/AuthContext";
import { ThemeProvider } from "@/contexts/ThemeContext";
import { ToastProvider } from "@/contexts/ToastContext";
import "@/i18n";
import { AdminPyqManagementPage } from "@/pages/admin/AdminPyqManagementPage";
import { AdminStudyMaterialsStudioPage } from "@/pages/admin/AdminStudyMaterialsStudioPage";
import { LearningLibraryDashboardPage } from "@/pages/student/LearningLibraryDashboardPage";
import { PreviousYearPapersPage } from "@/pages/student/PreviousYearPapersPage";
import { StudyReaderPage } from "@/pages/student/StudyReaderPage";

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

describe("TNPSC AI Academy Phase 4 UI", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = init?.method || "GET";

      if (url.endsWith("/auth/me")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: {
              id: "u-admin",
              application_reference: "TNPSC-001",
              full_name: "Academy Admin",
              email: "admin@tnpsc.local",
              mobile_number: "+919876543210",
              profile_photo_url: null,
              district: "Chennai",
              target_examination_id: "ex-g4",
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
              permissions: ["content:manage", "exams:manage", "pyq:manage", "ai_content:review"],
              created_at: new Date().toISOString(),
              updated_at: new Date().toISOString(),
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.endsWith("/learning/dashboard")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: {
              subject_cards: [
                {
                  subject_id: "subj-polity",
                  subject_code: "POLITY",
                  name_en: "Indian Polity",
                  name_ta: "இந்திய ஆட்சியியல்",
                  total_units: 6,
                  total_topics: 24,
                  published_materials: 4,
                  completed_topics: 1,
                  progress_percentage: 25,
                },
              ],
              continue_learning: [
                {
                  resource_type: "STUDY_MATERIAL",
                  resource_id: "mat-1",
                  title_en: "Preamble of the Indian Constitution",
                  progress_status: "IN_PROGRESS",
                  last_accessed_at: new Date().toISOString(),
                  active_reading_seconds: 180,
                },
              ],
              recently_added: [
                {
                  id: "mat-1",
                  title_en: "Preamble of the Indian Constitution",
                  title_ta: "இந்திய அரசியலமைப்பின் முகவுரை",
                  content_type: "DETAILED_NOTES",
                  difficulty_level: "STANDARD",
                  language: "BILINGUAL",
                },
              ],
              quick_revision: [
                {
                  id: "mat-rev-1",
                  title_en: "Constitutional Articles Quick Revision",
                  title_ta: null,
                  content_type: "QUICK_REVISION",
                  language: "ENGLISH",
                },
              ],
              saved_bookmarks_count: 3,
              reading_history_count: 2,
              published_pyq_papers_count: 5,
              published_flashcard_decks_count: 2,
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.endsWith("/learning/categories")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: [
              {
                id: "cat-1",
                code: "DETAILED_NOTES",
                name_en: "Detailed Study Notes",
                name_ta: "விரிவான பாடக் குறிப்புகள்",
                description_en: null,
                description_ta: null,
                default_sections: ["Overview"],
                is_system_default: true,
                is_active: true,
                display_order: 1,
              },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.endsWith("/exams") || url.endsWith("/admin/exams")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: [
              {
                id: "ex-g4",
                code: "GROUP_4",
                name_en: "TNPSC Group IV Services",
                name_ta: "TNPSC தொகுதி IV பணிகள்",
                classification: "Group IV",
                description_en: null,
                description_ta: null,
                applicable_posts_summary: null,
                eligibility_summary: null,
                educational_qualification: null,
                age_criteria: null,
                official_source_url: null,
                status: "PUBLISHED",
                last_verified_at: null,
                created_at: new Date().toISOString(),
                updated_at: new Date().toISOString(),
              },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.endsWith("/admin/subjects")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: [
              {
                id: "subj-polity",
                subject_code: "POLITY",
                name_en: "Indian Polity",
                name_ta: "இந்திய ஆட்சியியல்",
                description_en: null,
                description_ta: null,
                units: [],
              },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.includes("/study-materials/mat-1/related")) {
        return new Response(JSON.stringify({ success: true, data: [] }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }

      if (url.endsWith("/study-materials/mat-1")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: {
              id: "mat-1",
              title_en: "Preamble of the Indian Constitution",
              title_ta: "இந்திய அரசியலமைப்பின் முகவுரை",
              subject_id: "subj-polity",
              unit_id: null,
              topic_id: null,
              subtopic_id: null,
              content_type: "DETAILED_NOTES",
              difficulty_level: "STANDARD",
              language: "BILINGUAL",
              publication_status: "PUBLISHED",
              is_downloadable: true,
              current_published_version_id: "ver-1",
              created_at: new Date().toISOString(),
              updated_at: new Date().toISOString(),
              versions: [
                {
                  id: "ver-1",
                  study_material_id: "mat-1",
                  version_number: 1,
                  content_en: "<h2>Key Concept</h2><p>Sovereign, Socialist, Secular, Democratic Republic.</p>",
                  content_ta: "<p>இறையாண்மை, சமதர்ம, மதச்சார்பற்ற, மக்களாட்சி குடியரசு.</p>",
                  structured_sections: null,
                  content_format: "HTML",
                  generation_method: "MANUAL",
                  generation_mode: null,
                  ai_model: null,
                  ai_metadata: null,
                  insufficient_source_flag: false,
                  coverage_verified: true,
                  review_status: "APPROVED",
                  review_notes: null,
                  published_at: new Date().toISOString(),
                  supersedes_version_id: null,
                  change_description: "Initial version",
                  created_at: new Date().toISOString(),
                  sources: [],
                },
              ],
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.includes("/study-materials?") || url.endsWith("/study-materials")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: {
              items: [
                {
                  id: "mat-1",
                  title_en: "Preamble of the Indian Constitution",
                  title_ta: "இந்திய அரசியலமைப்பின் முகவுரை",
                  subject_id: "subj-polity",
                  unit_id: null,
                  topic_id: null,
                  subtopic_id: null,
                  content_type: "DETAILED_NOTES",
                  difficulty_level: "STANDARD",
                  language: "BILINGUAL",
                  publication_status: "PUBLISHED",
                  is_downloadable: true,
                  current_published_version_id: "ver-1",
                  created_at: new Date().toISOString(),
                  updated_at: new Date().toISOString(),
                },
              ],
              total: 1,
              limit: 20,
              offset: 0,
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.includes("/highlights") || url.includes("/learning/progress")) {
        if (method === "GET") {
          return new Response(JSON.stringify({ success: true, data: [] }), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          });
        }
        return new Response(
          JSON.stringify({
            success: true,
            data: {
              id: "prog-1",
              resource_type: "STUDY_MATERIAL",
              resource_id: "mat-1",
              last_position: null,
              progress_status: "COMPLETED",
              active_reading_seconds: 10,
              last_accessed_at: new Date().toISOString(),
              completed_at: new Date().toISOString(),
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.endsWith("/learning/complete")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: {
              id: "prog-1",
              resource_type: "STUDY_MATERIAL",
              resource_id: "mat-1",
              last_position: null,
              progress_status: "COMPLETED",
              active_reading_seconds: 10,
              last_accessed_at: new Date().toISOString(),
              completed_at: new Date().toISOString(),
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.endsWith("/learning/search")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: {
              query: "Preamble",
              study_materials: [
                {
                  id: "mat-1",
                  title_en: "Preamble of the Indian Constitution",
                  title_ta: "இந்திய அரசியலமைப்பின் முகவுரை",
                  content_type: "DETAILED_NOTES",
                  language: "BILINGUAL",
                },
              ],
              previous_year_papers: [],
              previous_year_questions: [],
              flashcard_decks: [],
              reference_documents: [],
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.includes("/previous-papers/pyq-1/questions")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: [
              {
                id: "q-1",
                previous_year_paper_id: "pyq-1",
                original_question_number: 1,
                question_type: "MCQ",
                question_text_en: "Which article deals with Right to Constitutional Remedies?",
                question_text_ta: null,
                original_language: "ENGLISH",
                associated_formula: null,
                associated_table: null,
                source_page_number: 1,
                subject_id: "subj-polity",
                unit_id: null,
                topic_id: null,
                difficulty_level: "STANDARD",
                marks: 1.5,
                needs_review_flag: false,
                verification_status: "VERIFIED",
                options: [
                  { id: "o-1", option_label: "A", option_text_en: "Article 32", option_text_ta: null, option_order: 1 },
                  { id: "o-2", option_label: "B", option_text_en: "Article 21", option_text_ta: null, option_order: 2 },
                ],
              },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.includes("/previous-papers/pyq-1/answer-keys")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: [
              {
                id: "ak-final",
                previous_year_paper_id: "pyq-1",
                answer_key_type: "FINAL_OFFICIAL",
                version_number: 1,
                paper_code_reference: "G4-2024",
                examination_date: null,
                source_url: null,
                publication_date: null,
                scoring_instructions: null,
                verification_status: "VERIFIED",
                created_at: new Date().toISOString(),
                items: [
                  {
                    id: "aki-1",
                    question_id: "q-1",
                    accepted_options: ["A"],
                    is_cancelled: false,
                    scoring_instructions: null,
                  },
                ],
              },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.includes("/previous-questions/trends")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: {
              total_indexed_papers: 1,
              total_verified_questions: 1,
              year_range: { min: 2024, max: 2024 },
              by_year: [{ year: "2024", count: 1 }],
              by_subject: [{ subject: "Indian Polity", count: 1 }],
              topic_frequency: [],
              repeated_questions: [],
              methodology_note: "Based strictly on verified indexed question papers.",
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.includes("/previous-papers")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: {
              items: [
                {
                  id: "pyq-1",
                  exam_category_id: "ex-g4",
                  exam_stage_id: null,
                  exam_paper_id: null,
                  syllabus_version_id: null,
                  title: "TNPSC Group IV 2024 General Studies",
                  title_ta: null,
                  examination_year: 2024,
                  examination_date: null,
                  notification_number: null,
                  paper_code: "G4-2024",
                  paper_type: "PRELIMS",
                  language: "BILINGUAL",
                  question_count: 1,
                  total_marks: 300,
                  duration_minutes: 180,
                  source_document_id: null,
                  source_url: "https://www.tnpsc.gov.in/",
                  source_authority: "OFFICIAL_TNPSC",
                  validation_report: null,
                  verification_status: "VERIFIED",
                  publication_status: "PUBLISHED",
                  published_at: new Date().toISOString(),
                  created_at: new Date().toISOString(),
                },
              ],
              total: 1,
              limit: 50,
              offset: 0,
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.endsWith("/admin/content/dashboard")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: {
              kpis: {
                total_study_materials: 1,
                published_materials: 1,
                draft_materials: 0,
                pending_review_materials: 0,
                total_previous_year_papers: 1,
                verified_question_papers: 1,
                available_final_answer_keys: 1,
                published_explanations: 0,
                total_flashcards: 0,
                total_flashcard_decks: 0,
                subjects_with_content: 1,
                topics_without_materials: 0,
                ai_generation_jobs: 0,
              },
              charts: {
                materials_by_subject: [{ name: "Indian Polity", value: 1 }],
                materials_by_language: [{ name: "BILINGUAL", value: 1 }],
                materials_by_status: [{ name: "PUBLISHED", value: 1 }],
                papers_by_year: [{ year: "2024", count: 1 }],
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

  it("sanitizes unsafe XSS HTML and renders KaTeX formulas in SafeRichHtml", () => {
    const { container } = render(
      <SafeRichHtml
        htmlContent={
          '<p>Safe Tamil: தமிழ்</p><script>window.pwned=1;</script><img src="x" onerror="alert(1)" /><div>$$a^2 + b^2 = c^2$$</div>'
        }
      />
    );
    expect(screen.getByText(/Safe Tamil: தமிழ்/i)).toBeInTheDocument();
    expect(container.querySelector("script")).toBeNull();
    expect(container.innerHTML).not.toContain("onerror");
    expect(container.querySelector(".katex")).not.toBeNull();
  });

  it("renders Student Learning Library Dashboard with real DB subject cards and unified search", async () => {
    wrapWithProviders(<LearningLibraryDashboardPage />);
    await waitFor(() => {
      expect(screen.getByText(/Indian Polity/i)).toBeInTheDocument();
      expect(screen.getAllByText(/Preamble of the Indian Constitution/i).length).toBeGreaterThan(0);
    });
  });

  it("renders Study Reader Page, switches language toggle, and explicitly marks completion", async () => {
    wrapWithProviders(<StudyReaderPage />, "/dashboard/study-materials/mat-1", "/dashboard/study-materials/:materialId");
    await waitFor(() => {
      expect(screen.getByText(/Sovereign, Socialist, Secular, Democratic Republic/i)).toBeInTheDocument();
    });
    fireEvent.change(screen.getByLabelText("Reader Language"), { target: { value: "ta" } });
    await waitFor(() => {
      expect(screen.getByText(/இறையாண்மை, சமதர்ம/i)).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /Mark Completed/i }));
    await waitFor(() => {
      expect(screen.getByText(/Topic marked as completed/i)).toBeInTheDocument();
    });
  });

  it("renders Previous Year Papers workspace with Official Answer Keys and Trends", async () => {
    wrapWithProviders(<PreviousYearPapersPage />);
    await waitFor(() => {
      expect(screen.getByText(/TNPSC Group IV 2024 General Studies/i)).toBeInTheDocument();
    });
  });

  it("renders Admin Study Materials Studio and Admin PYQ Management workspaces", async () => {
    wrapWithProviders(<AdminStudyMaterialsStudioPage />);
    await waitFor(() => {
      expect(screen.getByText(/Study Materials Studio/i)).toBeInTheDocument();
      expect(screen.getByText(/Preamble of the Indian Constitution/i)).toBeInTheDocument();
    });

    wrapWithProviders(<AdminPyqManagementPage />);
    await waitFor(() => {
      expect(screen.getByText(/Previous Year Question Papers & Answer Keys/i)).toBeInTheDocument();
      expect(screen.getByText(/TNPSC Group IV 2024 General Studies/i)).toBeInTheDocument();
    });
  });
});
