import { useCallback, useEffect, useMemo, useState } from "react";
import {
  CheckCircle2,
  Download,
  FileUp,
  HelpCircle,
  Loader2,
  Plus,
  Send,
  Sparkles,
  Upload,
  XCircle,
} from "lucide-react";

import { SafeRichHtml } from "@/components/learning/SafeRichHtml";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/contexts/AuthContext";
import { useToast } from "@/contexts/ToastContext";
import { apiClient, ApiClientError, API_BASE_URL } from "@/lib/api-client";
import type { ExamCategory, QuestionBankItem, SubjectItem } from "@/types";

const QUESTION_TYPES = [
  "SINGLE_MCQ",
  "MULTIPLE_ANSWER",
  "TRUE_FALSE",
  "ASSERTION_REASON",
  "STATEMENT_BASED",
  "MATCH_FOLLOWING",
  "NUMERICAL",
  "COMPREHENSION",
  "IMAGE_BASED",
  "TABLE_BASED",
  "MATH_APTITUDE",
  "DESCRIPTIVE",
];

export function AdminQuestionBankPage() {
  const { user } = useAuth();
  const { toast } = useToast();

  const canPublish = useMemo(
    () =>
      Boolean(
        user?.permissions?.includes("exams:manage") ||
          user?.roles?.includes("ADMIN") ||
          user?.roles?.includes("SUPER_ADMIN")
      ),
    [user]
  );

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [questions, setQuestions] = useState<QuestionBankItem[]>([]);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [selectedQuestion, setSelectedQuestion] = useState<QuestionBankItem | null>(null);
  const [subjects, setSubjects] = useState<SubjectItem[]>([]);
  const [exams, setExams] = useState<ExamCategory[]>([]);

  // Filters
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [diffFilter, setDiffFilter] = useState("");

  // Panels
  const [panel, setPanel] = useState<"none" | "create" | "import" | "ai">("none");

  // Manual create state
  const [qType, setQType] = useState("SINGLE_MCQ");
  const [qDiff, setQDiff] = useState("MEDIUM");
  const [qSubjectId, setQSubjectId] = useState("");
  const [qExamId, setQExamId] = useState("");
  const [qTextEn, setQTextEn] = useState("");
  const [qTextTa, setQTextTa] = useState("");
  const [optA, setOptA] = useState("");
  const [optB, setOptB] = useState("");
  const [optC, setOptC] = useState("");
  const [optD, setOptD] = useState("");
  const [qCorrect, setQCorrect] = useState("A");
  const [qExpEn, setQExpEn] = useState("");
  const [qMarks, setQMarks] = useState("1.50");
  const [qNegMarks, setQNegMarks] = useState("0.00");

  // Import state
  const [importFile, setImportFile] = useState<File | null>(null);
  const [confirmPartial, setConfirmPartial] = useState(false);
  const [importReport, setImportReport] = useState<Record<string, unknown> | null>(null);

  // AI Generate state
  const [aiSubjectId, setAiSubjectId] = useState("");
  const [aiCount, setAiCount] = useState("5");
  const [aiDiff, setAiDiff] = useState("MEDIUM");
  const [aiLang, setAiLang] = useState("BILINGUAL");
  const [reviewNotes, setReviewNotes] = useState("");

  const loadQuestions = useCallback(async () => {
    setLoading(true);
    try {
      const [qRes, subRes, exRes] = await Promise.all([
        apiClient.adminListQuestions({
          search: search || undefined,
          publication_status: statusFilter || undefined,
          question_type: typeFilter || undefined,
          difficulty_level: diffFilter || undefined,
          limit: 100,
        }),
        apiClient.adminListSubjects(),
        apiClient.adminListExams(),
      ]);
      setQuestions(qRes.items);
      setSubjects(subRes);
      setExams(exRes);
      if (!qSubjectId && subRes.length > 0) setQSubjectId(subRes[0].id);
      if (!aiSubjectId && subRes.length > 0) setAiSubjectId(subRes[0].id);
    } catch (err) {
      toast({
        title: "Failed to load Question Bank",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  }, [search, statusFilter, typeFilter, diffFilter, qSubjectId, aiSubjectId, toast]);

  useEffect(() => {
    void loadQuestions();
  }, [loadQuestions]);

  const handleCreateQuestion = async () => {
    if (!qTextEn.trim() && !qTextTa.trim()) {
      toast({ title: "Enter English or Tamil question stem", variant: "error" });
      return;
    }
    setBusy("create");
    try {
      const options = [
        { option_label: "A", option_text_en: optA },
        { option_label: "B", option_text_en: optB },
        { option_label: "C", option_text_en: optC },
        { option_label: "D", option_text_en: optD },
      ].filter((o) => o.option_text_en.trim().length > 0);
      const created = await apiClient.adminCreateQuestion({
        exam_category_id: qExamId || undefined,
        subject_id: qSubjectId || undefined,
        difficulty_level: qDiff,
        question_type: qType,
        question_text_en: qTextEn.trim() || undefined,
        question_text_ta: qTextTa.trim() || undefined,
        explanation_en: qExpEn.trim() || undefined,
        default_marks: Number(qMarks) || 1.5,
        negative_marks: Number(qNegMarks) || 0,
        options,
        accepted_answers:
          qType === "DESCRIPTIVE"
            ? []
            : qCorrect
                .split(",")
                .map((s) => s.trim().toUpperCase())
                .filter(Boolean),
      });
      toast({ title: `Created question ${created.question_code}`, variant: "success" });
      setQTextEn("");
      setQTextTa("");
      setQExpEn("");
      setPanel("none");
      await loadQuestions();
      setSelectedQuestion(created);
    } catch (err) {
      toast({
        title: "Question creation failed",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setBusy(null);
    }
  };

  const handleImport = async () => {
    if (!importFile) {
      toast({ title: "Choose a CSV or XLSX file first", variant: "error" });
      return;
    }
    setBusy("import");
    try {
      const fd = new FormData();
      fd.append("file", importFile);
      fd.append("confirm_partial", String(confirmPartial));
      const job = await apiClient.adminImportQuestions(fd);
      setImportReport(job.validation_report);
      toast({
        title: `Import ${job.status}: ${job.imported_count} imported, ${job.rejected_count} rejected`,
        variant: job.rejected_count > 0 ? "info" : "success",
      });
      await loadQuestions();
    } catch (err) {
      toast({
        title: "Bulk import failed",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setBusy(null);
    }
  };

  const handleAiGenerate = async () => {
    if (!aiSubjectId) {
      toast({ title: "Select a subject", variant: "error" });
      return;
    }
    setBusy("ai");
    try {
      const job = await apiClient.adminGenerateQuestions({
        subject_id: aiSubjectId,
        question_type: "SINGLE_MCQ",
        count: Number(aiCount) || 5,
        language: aiLang,
        difficulty_level: aiDiff,
      });
      toast({
        title: `AI Generation ${job.status}: ${job.generated_count} drafts`,
        description: job.error_message || "Saved as DRAFT for mandatory human review.",
        variant: job.status === "COMPLETED" ? "success" : "info",
      });
      await loadQuestions();
    } catch (err) {
      toast({
        title: "AI question generation failed",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setBusy(null);
    }
  };

  const handleReview = async (decision: "SUBMIT_REVIEW" | "APPROVE" | "REJECT") => {
    if (!selectedQuestion) return;
    if (decision === "REJECT" && !reviewNotes.trim()) {
      toast({ title: "Rejection requires notes", variant: "error" });
      return;
    }
    setBusy(decision);
    try {
      const updated = await apiClient.adminReviewQuestion(
        selectedQuestion.id,
        decision,
        reviewNotes || undefined
      );
      setSelectedQuestion(updated);
      toast({ title: `Question status: ${updated.publication_status}`, variant: "success" });
      await loadQuestions();
    } catch (err) {
      toast({
        title: "Review action failed",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setBusy(null);
    }
  };

  const handlePublish = async () => {
    if (!selectedQuestion) return;
    setBusy("publish");
    try {
      const updated = await apiClient.adminPublishQuestion(selectedQuestion.id);
      setSelectedQuestion(updated);
      toast({ title: "Question published to Question Bank", variant: "success" });
      await loadQuestions();
    } catch (err) {
      toast({
        title: "Publish failed",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setBusy(null);
    }
  };

  const handleBulkApprove = async () => {
    if (selectedIds.length === 0) return;
    setBusy("bulk");
    try {
      const res = await apiClient.adminBulkApproveQuestions(selectedIds, "Bulk approved");
      toast({ title: `Approved ${res.approved_count} questions`, variant: "success" });
      setSelectedIds([]);
      await loadQuestions();
    } catch (err) {
      toast({
        title: "Bulk approve failed",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setBusy(null);
    }
  };

  const latestVer = selectedQuestion?.versions?.[0] ?? null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Centralized Question Bank</h1>
          <p className="text-sm text-muted-foreground">
            Create, import (CSV/XLSX), generate grounded Gemini drafts, review, and publish verified
            TNPSC questions.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            variant={panel === "create" ? "default" : "outline"}
            onClick={() => setPanel((p) => (p === "create" ? "none" : "create"))}
          >
            <Plus className="mr-1.5 h-4 w-4" /> New Question
          </Button>
          <Button
            size="sm"
            variant={panel === "import" ? "default" : "outline"}
            onClick={() => setPanel((p) => (p === "import" ? "none" : "import"))}
          >
            <FileUp className="mr-1.5 h-4 w-4" /> Bulk CSV/Excel Import
          </Button>
          <Button
            size="sm"
            variant={panel === "ai" ? "default" : "outline"}
            onClick={() => setPanel((p) => (p === "ai" ? "none" : "ai"))}
          >
            <Sparkles className="mr-1.5 h-4 w-4" /> Gemini AI Drafts
          </Button>
          <a
            href={`${API_BASE_URL}/admin/questions/export`}
            className="inline-flex h-8 items-center rounded-md border px-3 text-xs font-medium hover:bg-muted"
          >
            <Download className="mr-1.5 h-3.5 w-3.5" /> Export CSV
          </a>
        </div>
      </div>

      {panel === "create" && (
        <Card className="border-indigo-200 dark:border-indigo-900">
          <CardHeader>
            <CardTitle className="text-base">Create New Question (Draft)</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-3 md:grid-cols-3 text-xs">
            <select
              value={qType}
              onChange={(e) => setQType(e.target.value)}
              className="rounded border bg-background px-2.5 py-2 text-sm"
            >
              {QUESTION_TYPES.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
            <select
              value={qDiff}
              onChange={(e) => setQDiff(e.target.value)}
              className="rounded border bg-background px-2.5 py-2 text-sm"
            >
              <option value="EASY">EASY</option>
              <option value="MEDIUM">MEDIUM</option>
              <option value="HARD">HARD</option>
              <option value="ADVANCED">ADVANCED</option>
            </select>
            <select
              value={qSubjectId}
              onChange={(e) => setQSubjectId(e.target.value)}
              className="rounded border bg-background px-2.5 py-2 text-sm"
            >
              <option value="">General Subject</option>
              {subjects.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.subject_code} — {s.name_en}
                </option>
              ))}
            </select>
            <select
              value={qExamId}
              onChange={(e) => setQExamId(e.target.value)}
              className="rounded border bg-background px-2.5 py-2 text-sm"
            >
              <option value="">All TNPSC Exams</option>
              {exams.map((ex) => (
                <option key={ex.id} value={ex.id}>
                  {ex.name_en}
                </option>
              ))}
            </select>
            <input
              value={qMarks}
              onChange={(e) => setQMarks(e.target.value)}
              placeholder="Marks e.g. 1.50"
              className="rounded border bg-background px-2.5 py-2 text-sm"
            />
            <input
              value={qNegMarks}
              onChange={(e) => setQNegMarks(e.target.value)}
              placeholder="Negative marks e.g. 0.00"
              className="rounded border bg-background px-2.5 py-2 text-sm"
            />
            <textarea
              value={qTextEn}
              onChange={(e) => setQTextEn(e.target.value)}
              placeholder="Question stem (English)..."
              rows={2}
              className="rounded border bg-background px-2.5 py-2 text-sm md:col-span-3"
            />
            <textarea
              value={qTextTa}
              onChange={(e) => setQTextTa(e.target.value)}
              placeholder="கேள்வி (தமிழ்)..."
              rows={2}
              className="rounded border bg-background px-2.5 py-2 font-tamil text-sm md:col-span-3"
            />
            {qType !== "DESCRIPTIVE" && (
              <>
                <input value={optA} onChange={(e) => setOptA(e.target.value)} placeholder="Option (A)" className="rounded border bg-background px-2 py-1.5" />
                <input value={optB} onChange={(e) => setOptB(e.target.value)} placeholder="Option (B)" className="rounded border bg-background px-2 py-1.5" />
                <input value={optC} onChange={(e) => setOptC(e.target.value)} placeholder="Option (C)" className="rounded border bg-background px-2 py-1.5" />
                <input value={optD} onChange={(e) => setOptD(e.target.value)} placeholder="Option (D)" className="rounded border bg-background px-2 py-1.5" />
                <input
                  value={qCorrect}
                  onChange={(e) => setQCorrect(e.target.value)}
                  placeholder="Correct Answer(s) e.g. A or A,C"
                  className="rounded border bg-background px-2 py-1.5 md:col-span-2"
                />
              </>
            )}
            <textarea
              value={qExpEn}
              onChange={(e) => setQExpEn(e.target.value)}
              placeholder="Explanation (English)..."
              rows={2}
              className="rounded border bg-background px-2.5 py-2 text-sm md:col-span-3"
            />
            <div className="flex justify-end gap-2 md:col-span-3">
              <Button variant="outline" onClick={() => setPanel("none")}>Cancel</Button>
              <Button onClick={() => void handleCreateQuestion()} disabled={busy === "create"}>
                {busy === "create" && <Loader2 className="mr-1.5 h-4 w-4 animate-spin" />}
                Save Question Draft
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {panel === "import" && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Bulk CSV / Excel Question Import</CardTitle>
            <CardDescription>
              Download the template, validate rows, and import valid questions as DRAFTS.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            <div className="flex flex-wrap items-center gap-3">
              <a
                href={`${API_BASE_URL}/admin/questions/template`}
                className="inline-flex h-8 items-center rounded border px-3 font-medium hover:bg-muted"
              >
                <Download className="mr-1.5 h-3.5 w-3.5" /> Download CSV Template
              </a>
              <input
                type="file"
                accept=".csv,.xlsx"
                onChange={(e) => setImportFile(e.target.files?.[0] || null)}
              />
              <label className="flex items-center gap-1.5">
                <input
                  type="checkbox"
                  checked={confirmPartial}
                  onChange={(e) => setConfirmPartial(e.target.checked)}
                />
                Confirm partial import (import valid rows if some fail)
              </label>
              <Button size="sm" onClick={() => void handleImport()} disabled={busy === "import"}>
                Validate &amp; Import
              </Button>
            </div>
            {importReport && (
              <pre className="rounded border bg-muted/40 p-2 text-[11px]">
                {JSON.stringify(importReport, null, 2)}
              </pre>
            )}
          </CardContent>
        </Card>
      )}

      {panel === "ai" && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Gemini Grounded Question Generator</CardTitle>
            <CardDescription>
              Generates question drafts strictly from published Knowledge Base excerpts. Stops if
              verified source backing is unavailable.
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-3 md:grid-cols-4 text-xs">
            <select
              value={aiSubjectId}
              onChange={(e) => setAiSubjectId(e.target.value)}
              className="rounded border bg-background px-2.5 py-2 text-sm"
            >
              {subjects.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name_en}
                </option>
              ))}
            </select>
            <input
              type="number"
              value={aiCount}
              min={1}
              max={25}
              onChange={(e) => setAiCount(e.target.value)}
              className="rounded border bg-background px-2.5 py-2 text-sm"
            />
            <select
              value={aiDiff}
              onChange={(e) => setAiDiff(e.target.value)}
              className="rounded border bg-background px-2.5 py-2 text-sm"
            >
              <option value="EASY">EASY</option>
              <option value="MEDIUM">MEDIUM</option>
              <option value="HARD">HARD</option>
              <option value="ADVANCED">ADVANCED</option>
            </select>
            <select
              value={aiLang}
              onChange={(e) => setAiLang(e.target.value)}
              className="rounded border bg-background px-2.5 py-2 text-sm"
            >
              <option value="BILINGUAL">BILINGUAL</option>
              <option value="ENGLISH">ENGLISH</option>
              <option value="TAMIL">TAMIL</option>
            </select>
            <div className="flex justify-end md:col-span-4">
              <Button onClick={() => void handleAiGenerate()} disabled={busy === "ai"}>
                {busy === "ai" && <Loader2 className="mr-1.5 h-4 w-4 animate-spin" />}
                Generate Grounded Question Drafts
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-7">
          <CardHeader className="space-y-2 pb-3">
            <div className="flex items-center justify-between gap-2">
              <CardTitle className="text-base">Questions ({questions.length})</CardTitle>
              {selectedIds.length > 0 && (
                <Button size="sm" variant="outline" onClick={() => void handleBulkApprove()}>
                  Approve Selected ({selectedIds.length})
                </Button>
              )}
            </div>
            <div className="grid gap-2 sm:grid-cols-4">
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search code..."
                className="rounded border bg-background px-2 py-1 text-xs"
              />
              <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="rounded border bg-background px-2 py-1 text-xs">
                <option value="">All Status</option>
                <option value="DRAFT">DRAFT</option>
                <option value="UNDER_REVIEW">UNDER_REVIEW</option>
                <option value="VERIFIED">VERIFIED</option>
                <option value="PUBLISHED">PUBLISHED</option>
              </select>
              <select value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)} className="rounded border bg-background px-2 py-1 text-xs">
                <option value="">All Types</option>
                {QUESTION_TYPES.map((t) => (
                  <option key={t} value={t}>{t}</option>
                ))}
              </select>
              <select value={diffFilter} onChange={(e) => setDiffFilter(e.target.value)} className="rounded border bg-background px-2 py-1 text-xs">
                <option value="">All Difficulty</option>
                <option value="EASY">EASY</option>
                <option value="MEDIUM">MEDIUM</option>
                <option value="HARD">HARD</option>
                <option value="ADVANCED">ADVANCED</option>
              </select>
            </div>
          </CardHeader>
          <CardContent className="max-h-[600px] space-y-2 overflow-y-auto text-xs">
            {loading ? (
              <div className="py-8 text-center text-muted-foreground">Loading...</div>
            ) : questions.length === 0 ? (
              <div className="py-10 text-center text-muted-foreground">
                No questions in bank matching filters.
              </div>
            ) : (
              questions.map((q) => {
                const v = q.versions[0];
                return (
                  <div
                    key={q.id}
                    className={`flex items-start gap-2 rounded-lg border p-3 transition ${
                      selectedQuestion?.id === q.id
                        ? "border-indigo-500 bg-indigo-50/40 dark:bg-indigo-950/30"
                        : "hover:bg-muted/30"
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={selectedIds.includes(q.id)}
                      onChange={(e) =>
                        setSelectedIds((prev) =>
                          e.target.checked ? [...prev, q.id] : prev.filter((id) => id !== q.id)
                        )
                      }
                      className="mt-1"
                    />
                    <button
                      type="button"
                      onClick={() => setSelectedQuestion(q)}
                      className="flex-1 text-left"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold">{q.question_code}</span>
                        <div className="flex gap-1">
                          <Badge variant="outline">{q.source_type}</Badge>
                          <Badge variant={q.publication_status === "PUBLISHED" ? "success" : "outline"}>
                            {q.publication_status}
                          </Badge>
                        </div>
                      </div>
                      <p className="mt-1 line-clamp-2 text-sm">
                        {(v?.question_text_en || v?.question_text_ta || "").replace(/<[^>]+>/g, " ")}
                      </p>
                      <div className="mt-1 text-[11px] text-muted-foreground">
                        {q.question_type} · {q.difficulty_level} · v{v?.version_number || 1}
                      </div>
                    </button>
                  </div>
                );
              })
            )}
          </CardContent>
        </Card>

        <Card className="lg:col-span-5">
          <CardHeader>
            <CardTitle className="text-base">Question Preview &amp; Review</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            {!selectedQuestion || !latestVer ? (
              <div className="flex flex-col items-center py-12 text-center text-muted-foreground">
                <HelpCircle className="mb-2 h-8 w-8" />
                Select a question to inspect options, answer key, and review history.
              </div>
            ) : (
              <>
                <div className="flex flex-wrap gap-1.5">
                  <Badge>{selectedQuestion.publication_status}</Badge>
                  <Badge variant="accent">{selectedQuestion.question_type}</Badge>
                  <Badge variant="outline">v{latestVer.version_number}</Badge>
                </div>
                {latestVer.question_text_en && <SafeRichHtml htmlContent={latestVer.question_text_en} />}
                {latestVer.question_text_ta && (
                  <SafeRichHtml htmlContent={latestVer.question_text_ta} className="font-tamil" />
                )}
                <div className="space-y-1">
                  {latestVer.options.map((o) => {
                    const isAns = latestVer.answer_keys[0]?.accepted_answers?.includes(o.option_label);
                    return (
                      <div
                        key={o.option_label}
                        className={`rounded border p-2 ${isAns ? "border-emerald-500 bg-emerald-50/40 dark:bg-emerald-950/30" : ""}`}
                      >
                        <span className="font-semibold">({o.option_label})</span>{" "}
                        {o.option_text_en || o.option_text_ta}
                      </div>
                    );
                  })}
                </div>
                {latestVer.explanation_en && (
                  <div className="rounded border bg-muted/30 p-2">
                    <div className="font-semibold">Explanation:</div>
                    <SafeRichHtml htmlContent={latestVer.explanation_en} />
                  </div>
                )}
                <input
                  value={reviewNotes}
                  onChange={(e) => setReviewNotes(e.target.value)}
                  placeholder="Reviewer notes (required when rejecting)..."
                  className="w-full rounded border bg-background px-2.5 py-1.5"
                />
                <div className="flex flex-wrap gap-2">
                  <Button size="sm" variant="outline" onClick={() => void handleReview("SUBMIT_REVIEW")}>
                    <Send className="mr-1 h-3.5 w-3.5" /> Submit
                  </Button>
                  <Button size="sm" variant="outline" onClick={() => void handleReview("APPROVE")}>
                    <CheckCircle2 className="mr-1 h-3.5 w-3.5 text-emerald-600" /> Approve
                  </Button>
                  <Button size="sm" variant="outline" onClick={() => void handleReview("REJECT")}>
                    <XCircle className="mr-1 h-3.5 w-3.5 text-rose-600" /> Reject
                  </Button>
                  {canPublish && (
                    <Button size="sm" onClick={() => void handlePublish()}>
                      <Upload className="mr-1 h-3.5 w-3.5" /> Publish
                    </Button>
                  )}
                </div>
              </>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
