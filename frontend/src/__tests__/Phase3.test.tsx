import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AuthProvider } from "@/contexts/AuthContext";
import { ThemeProvider } from "@/contexts/ThemeContext";
import { ToastProvider } from "@/contexts/ToastContext";
import "@/i18n";
import { AdminSyllabusCatalogPage } from "@/pages/admin/AdminSyllabusCatalogPage";
import { KnowledgeDocumentWorkspacePage } from "@/pages/admin/KnowledgeDocumentWorkspacePage";
import { KnowledgePlaygroundPage } from "@/pages/admin/KnowledgePlaygroundPage";
import { StudentKnowledgeSearchPage } from "@/pages/student/StudentKnowledgeSearchPage";
import { SyllabusExplorerPage } from "@/pages/student/SyllabusExplorerPage";

function wrapWithProviders(ui: React.ReactNode, initialRoute = "/") {
  return render(
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={[initialRoute]}>
            <Routes>
              <Route path="*" element={ui} />
            </Routes>
          </MemoryRouter>
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}

describe("TNPSC AI Academy Phase 3 UI", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);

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
              permissions: ["MANAGE_CONTENT", "MANAGE_EXAMS", "REVIEW_AI_CONTENT"],
              created_at: new Date().toISOString(),
              updated_at: new Date().toISOString(),
            },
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
                description_en: "Combined Civil Services Examination - IV",
                description_ta: null,
                applicable_posts_summary: "Junior Assistant, Typist, Village Administrative Officer (VAO)",
                eligibility_summary: "SSLC",
                educational_qualification: "SSLC (10th Standard)",
                age_criteria: "As per TNPSC notification",
                official_source_url: "https://www.tnpsc.gov.in/",
                status: "PUBLISHED",
                last_verified_at: null,
                created_at: new Date().toISOString(),
                updated_at: new Date().toISOString(),
                posts: [
                  {
                    id: "post-vao",
                    exam_category_id: "ex-g4",
                    post_name_en: "Village Administrative Officer (VAO)",
                    post_name_ta: "கிராம நிர்வாக அலுவலர் (VAO)",
                    notification_reference: "TNPSC Notification No. 01/2024",
                    description: "Included under Group IV.",
                    created_at: new Date().toISOString(),
                  },
                ],
              },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.includes("/syllabus/versions/compare")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: {
              base_version: { id: "v1", version_number: "v2024.1" },
              target_version: { id: "v2", version_number: "v2025.1" },
              added: [{ key: ["s1", "u2"], label: "General Studies > Unit 8: Tamil Society" }],
              removed: [],
              modified: [
                {
                  key: ["s1", "u1"],
                  label: "General Studies > Unit 6: Indian Polity",
                  previous_question_count: 10,
                  new_question_count: 15,
                },
              ],
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.includes("/syllabus/versions")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: [
              {
                id: "v1",
                exam_category_id: "ex-g4",
                version_number: "v2024.1",
                title_en: "Group IV Revised Syllabus",
                title_ta: "தொகுதி IV திருத்தப்பட்ட பாடத்திட்டம்",
                notification_reference: "01/2024",
                official_publication_date: null,
                effective_date: null,
                applicable_year: 2024,
                source_url: "https://www.tnpsc.gov.in/",
                verification_status: "VERIFIED",
                status: "PUBLISHED",
                published_at: new Date().toISOString(),
                created_at: new Date().toISOString(),
              },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.includes("/exams/ex-g4/syllabus")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: {
              version: {
                id: "v1",
                exam_category_id: "ex-g4",
                version_number: "v2024.1",
                title_en: "Group IV Revised Syllabus",
                title_ta: "தொகுதி IV திருத்தப்பட்ட பாடத்திட்டம்",
                notification_reference: "01/2024",
                official_publication_date: null,
                effective_date: null,
                applicable_year: 2024,
                source_url: "https://www.tnpsc.gov.in/",
                verification_status: "VERIFIED",
                status: "PUBLISHED",
                published_at: null,
                created_at: new Date().toISOString(),
              },
              stages: [],
              subjects: [
                {
                  id: "sub-gs",
                  subject_code: "GEN_STUDIES",
                  name_en: "General Studies",
                  name_ta: "பொது அறிவு",
                  description_en: null,
                  description_ta: null,
                  units: [
                    {
                      id: "u-pol",
                      unit_number: 6,
                      title_en: "Indian Polity",
                      title_ta: "இந்திய ஆட்சியியல்",
                      description_en: null,
                      description_ta: null,
                      topics: [
                        {
                          id: "t-const",
                          title_en: "Preamble & Fundamental Rights",
                          title_ta: "முகவுரை மற்றும் அடிப்படை உரிமைகள்",
                          description_en: "Constitutional provisions",
                          description_ta: null,
                          indicative_question_count: 12,
                          source_page_number: 4,
                          subtopics: [],
                        },
                      ],
                    },
                  ],
                },
              ],
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.endsWith("/admin/subjects")) {
        return new Response(JSON.stringify({ success: true, data: [] }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }

      if (url.includes("/resources")) {
        return new Response(JSON.stringify({ success: true, data: [] }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }

      if (url.includes("/admin/knowledge/documents")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: {
              items: [
                {
                  id: "doc-1",
                  source_id: null,
                  exam_category_id: "ex-g4",
                  subject_id: null,
                  title: "TNPSC Group IV Notification 2024",
                  title_ta: null,
                  description: null,
                  document_type: "OFFICIAL_NOTIFICATION",
                  original_language: "en",
                  source_authority: "OFFICIAL_TNPSC",
                  source_url: null,
                  notification_number: "01/2024",
                  publication_date: null,
                  examination_year: 2024,
                  file_size: 20480,
                  mime_type: "application/pdf",
                  checksum: "abc123",
                  processing_status: "READY_FOR_REVIEW",
                  verification_status: "PENDING_REVIEW",
                  publication_status: "DRAFT",
                  translation_status: "ORIGINAL",
                  translation_source: "OFFICIAL_SOURCE",
                  ocr_avg_confidence: 94.2,
                  ai_structured_data: null,
                  ai_classification_uncertain: false,
                  review_notes: null,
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

      if (url.endsWith("/knowledge/search") || url.endsWith("/admin/knowledge/search")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: {
              query: "Fundamental Rights",
              detected_language: "en",
              mode_used: "hybrid_semantic",
              result_count: 1,
              response_time_ms: 14.5,
              results: [
                {
                  chunk_id: "chk-1",
                  document_id: "doc-1",
                  document_title: "Indian Polity Official Syllabus",
                  relevant_text: "Articles 12 to 35 guarantee Fundamental Rights.",
                  page_number: 4,
                  section_title: "Unit 6",
                  examination_category: "TNPSC Group IV Services",
                  subject: "General Studies",
                  language: "en",
                  document_version: 1,
                  relevance_score: 0.91,
                  verification_status: "VERIFIED",
                  publication_status: "PUBLISHED",
                  source_authority: "OFFICIAL_TNPSC",
                },
              ],
              grounded_answer: null,
              evidence_supported: false,
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (url.includes("/admin/knowledge/eval")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: {
              total_cases: 1,
              recall_at_k: 1.0,
              mrr: 1.0,
              k: 5,
              details: [
                {
                  case_id: "c1",
                  question: "Fundamental Rights articles",
                  language: "en",
                  rank_found: 1,
                  hit: true,
                },
              ],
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

  it("renders Student Syllabus Explorer with VAO post under Group IV and expandable syllabus tree", async () => {
    wrapWithProviders(<SyllabusExplorerPage />);
    await waitFor(() => {
      expect(screen.getByText(/TNPSC Syllabus Explorer/i)).toBeInTheDocument();
      expect(screen.getByText("Village Administrative Officer (VAO)")).toBeInTheDocument();
      expect(screen.getByText(/Unit 6: Indian Polity/i)).toBeInTheDocument();
    });
    expect(screen.getAllByText(/Preamble & Fundamental Rights/i).length).toBeGreaterThan(0);
  });

  it("executes Published Knowledge Search and displays source citations", async () => {
    wrapWithProviders(<StudentKnowledgeSearchPage />);
    const input = screen.getByPlaceholderText(/Search official TNPSC syllabus/i);
    fireEvent.change(input, { target: { value: "Fundamental Rights" } });
    fireEvent.click(screen.getByRole("button", { name: /Search Knowledge/i }));

    await waitFor(() => {
      expect(screen.getByText("Indian Polity Official Syllabus")).toBeInTheDocument();
      expect(screen.getByText(/Articles 12 to 35 guarantee Fundamental Rights/i)).toBeInTheDocument();
    });
  });

  it("renders Admin Document Library & Upload workspace and 12-column table", async () => {
    wrapWithProviders(<KnowledgeDocumentWorkspacePage basePath="/admin" />);
    await waitFor(() => {
      expect(screen.getByText(/Knowledge Base & Document Library/i)).toBeInTheDocument();
      expect(screen.getByText("TNPSC Group IV Notification 2024")).toBeInTheDocument();
      expect(screen.getByText("94%")).toBeInTheDocument();
    });
  });

  it("renders Admin Syllabus Catalog and Version Comparison Diff", async () => {
    wrapWithProviders(<AdminSyllabusCatalogPage />);
    await waitFor(() => {
      expect(screen.getByText(/TNPSC Examination Categories/i)).toBeInTheDocument();
    });
    fireEvent.click(screen.getAllByRole("button", { name: /Compare Versions/i })[0]);
    fireEvent.click(screen.getAllByRole("button", { name: /^Compare Versions$/i })[1]);

    await waitFor(() => {
      expect(screen.getByText(/Unit 8: Tamil Society/i)).toBeInTheDocument();
      expect(screen.getByText(/Questions: 10 -> 15/i)).toBeInTheDocument();
    });
  });

  it("renders Knowledge Retrieval Playground & Recall@5 Evaluation", async () => {
    wrapWithProviders(<KnowledgePlaygroundPage />);
    fireEvent.click(screen.getByRole("button", { name: /Run Evaluation/i }));

    await waitFor(() => {
      expect(screen.getByText("100.0%")).toBeInTheDocument();
      expect(screen.getByText("1.000")).toBeInTheDocument();
    });
  });
});
