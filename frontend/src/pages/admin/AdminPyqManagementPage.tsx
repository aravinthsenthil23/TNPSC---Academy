import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  FileUp,
  KeyRound,
  Link2,
  Loader2,
  Plus,
  ScrollText,
  Sparkles,
  Upload,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/contexts/AuthContext";
import { useToast } from "@/contexts/ToastContext";
import { apiClient, ApiClientError } from "@/lib/api-client";
import type { ExamCategory, PreviousYearPaper, PYQQuestion, SubjectItem } from "@/types";

const ANSWER_KEY_TYPES = [
  "TENTATIVE_OFFICIAL",
  "FINAL_OFFICIAL",
  "REVISED_OFFICIAL",
  "EXPERT_VERIFIED",
  "AI_GENERATED_UNVERIFIED",
  "UNAVAILABLE",
];

export function AdminPyqManagementPage() {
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
  const [papers, setPapers] = useState<PreviousYearPaper[]>([]);
  const [exams, setExams] = useState<ExamCategory[]>([]);
  const [subjects, setSubjects] = useState<SubjectItem[]>([]);
  const [selectedPaper, setSelectedPaper] = useState<PreviousYearPaper | null>(null);
  const [questions, setQuestions] = useState<PYQQuestion[]>([]);

  // Import / Upload Panel
  const [intakeMode, setIntakeMode] = useState<"none" | "upload" | "import">("none");
  const [formExamId, setFormExamId] = useState("");
  const [formTitle, setFormTitle] = useState("");
  const [formYear, setFormYear] = useState("2024");
  const [formPaperCode, setFormPaperCode] = useState("");
  const [formPaperType, setFormPaperType] = useState("PRELIMS");
  const [formLanguage, setFormLanguage] = useState("BILINGUAL");
  const [formQuestionCount, setFormQuestionCount] = useState("200");
  const [formSourceUrl, setFormSourceUrl] = useState("");
  const [uploadFile, setUploadFile] = useState<File | null>(null);

  // Manual Question Entry
  const [qNum, setQNum] = useState("1");
  const [qTextEn, setQTextEn] = useState("");
  const [qTextTa, setQTextTa] = useState("");
  const [qSubjectId, setQSubjectId] = useState("");
  const [optA, setOptA] = useState("");
  const [optB, setOptB] = useState("");
  const [optC, setOptC] = useState("");
  const [optD, setOptD] = useState("");
  const [optE, setOptE] = useState("Answer not known");

  // Official Answer Key Editor
  const [akType, setAkType] = useState("FINAL_OFFICIAL");
  const [akPaperCodeRef, setAkPaperCodeRef] = useState("");
  const [akRows, setAkRows] = useState<
    Array<{ question_number: number; accepted_options_raw: string; is_cancelled: boolean }>
  >([{ question_number: 1, accepted_options_raw: "A", is_cancelled: false }]);

  const loadInitial = useCallback(async () => {
    setLoading(true);
    try {
      const [paperRes, examRes, subjRes] = await Promise.all([
        apiClient.adminListPyqPapers({ limit: 100 }),
        apiClient.adminListExams(),
        apiClient.adminListSubjects(),
      ]);
      setPapers(paperRes.items);
      setExams(examRes);
      setSubjects(subjRes);
      if (!formExamId && examRes.length > 0) setFormExamId(examRes[0].id);
      if (!qSubjectId && subjRes.length > 0) setQSubjectId(subjRes[0].id);
    } catch (err) {
      toast({
        title: "Failed to load PYQ archive",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  }, [formExamId, qSubjectId, toast]);

  useEffect(() => {
    void loadInitial();
  }, [loadInitial]);

  const selectPaper = async (paper: PreviousYearPaper) => {
    setSelectedPaper(paper);
    setAkPaperCodeRef(paper.paper_code || "");
    try {
      const qList = await apiClient.adminListPyqQuestions(paper.id);
      setQuestions(qList);
      if (qList.length > 0) {
        setQNum(String(qList[qList.length - 1].original_question_number + 1));
      }
    } catch (err) {
      toast({
        title: "Could not load questions",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    }
  };

  const handleUploadSubmit = async () => {
    if (!uploadFile || !formExamId || !formTitle.trim()) {
      toast({ title: "Exam, Title, and PDF file are required", variant: "error" });
      return;
    }
    setBusy("upload");
    try {
      const fd = new FormData();
      fd.append("file", uploadFile);
      fd.append("exam_category_id", formExamId);
      fd.append("title", formTitle.trim());
      if (formYear) fd.append("examination_year", formYear);
      if (formPaperCode) fd.append("paper_code", formPaperCode.trim());
      fd.append("paper_type", formPaperType);
      fd.append("language", formLanguage);
      const created = await apiClient.adminUploadPyqPaper(fd);
      toast({ title: "PYQ PDF uploaded to archive", variant: "success" });
      setIntakeMode("none");
      setUploadFile(null);
      setFormTitle("");
      await loadInitial();
      await selectPaper(created);
    } catch (err) {
      toast({
        title: "Upload failed",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setBusy(null);
    }
  };

  const handleImportUrl = async () => {
    if (!formExamId || !formTitle.trim() || !formSourceUrl.trim()) {
      toast({ title: "Exam, Title, and Source URL are required", variant: "error" });
      return;
    }
    setBusy("import");
    try {
      const created = await apiClient.adminImportPyqPaper({
        exam_category_id: formExamId,
        title: formTitle.trim(),
        examination_year: formYear ? Number(formYear) : undefined,
        paper_code: formPaperCode.trim() || undefined,
        paper_type: formPaperType,
        language: formLanguage,
        question_count: formQuestionCount ? Number(formQuestionCount) : undefined,
        source_url: formSourceUrl.trim(),
      });
      toast({ title: "Official PYQ metadata imported", variant: "success" });
      setIntakeMode("none");
      setFormTitle("");
      setFormSourceUrl("");
      await loadInitial();
      await selectPaper(created);
    } catch (err) {
      toast({
        title: "Import failed",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setBusy(null);
    }
  };

  const handleExtractQuestions = async () => {
    if (!selectedPaper) return;
    setBusy("extract");
    try {
      const res = await apiClient.adminExtractPyqQuestions(selectedPaper.id);
      toast({ title: `Extracted ${res.inserted} questions`, variant: "success" });
      await loadInitial();
      await selectPaper(selectedPaper);
    } catch (err) {
      toast({
        title: "Extraction failed",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setBusy(null);
    }
  };

  const handleAddManualQuestion = async () => {
    if (!selectedPaper || (!qTextEn.trim() && !qTextTa.trim())) {
      toast({ title: "Enter question text", variant: "error" });
      return;
    }
    setBusy("manual-q");
    try {
      await apiClient.adminAddPyqQuestion(selectedPaper.id, {
        original_question_number: Number(qNum),
        question_type: "MCQ",
        question_text_en: qTextEn.trim() || undefined,
        question_text_ta: qTextTa.trim() || undefined,
        subject_id: qSubjectId || undefined,
        options: [
          { option_label: "A", option_text_en: optA },
          { option_label: "B", option_text_en: optB },
          { option_label: "C", option_text_en: optC },
          { option_label: "D", option_text_en: optD },
          { option_label: "E", option_text_en: optE },
        ].filter((o) => o.option_text_en.trim().length > 0),
      });
      setQTextEn("");
      setQTextTa("");
      toast({ title: `Added Question #${qNum}`, variant: "success" });
      await selectPaper(selectedPaper);
    } catch (err) {
      toast({
        title: "Could not add question",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setBusy(null);
    }
  };

  const handleSaveAnswerKey = async () => {
    if (!selectedPaper) return;
    const items = akRows
      .filter((r) => r.question_number > 0)
      .map((r) => ({
        question_number: Number(r.question_number),
        accepted_options: r.is_cancelled
          ? []
          : r.accepted_options_raw
              .split(",")
              .map((s) => s.trim().toUpperCase())
              .filter(Boolean),
        is_cancelled: r.is_cancelled,
      }));
    setBusy("answer-key");
    try {
      const ak = await apiClient.adminUpsertAnswerKey(selectedPaper.id, {
        answer_key_type: akType,
        paper_code_reference: akPaperCodeRef.trim() || undefined,
        items,
      });
      toast({
        title: `Saved ${ak.answer_key_type} (v${ak.version_number})`,
        description: `${ak.items.length} answer key entries stored.`,
        variant: "success",
      });
    } catch (err) {
      toast({
        title: "Answer key save failed",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setBusy(null);
    }
  };

  const handleGenerateExplanations = async () => {
    if (!selectedPaper) return;
    setBusy("explanations");
    try {
      const res = await apiClient.adminGeneratePyqExplanations(selectedPaper.id);
      toast({
        title: `Generated ${res.generated_explanations} draft explanations`,
        description:
          res.flagged_contradictions > 0
            ? `${res.flagged_contradictions} contradiction(s) flagged against Official Answer Key!`
            : "All explanations saved as PENDING_REVIEW.",
        variant: res.flagged_contradictions > 0 ? "info" : "success",
      });
    } catch (err) {
      toast({
        title: "Explanation generation failed",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setBusy(null);
    }
  };

  const handlePublishPaper = async () => {
    if (!selectedPaper) return;
    setBusy("publish");
    try {
      const pub = await apiClient.adminPublishPyqPaper(selectedPaper.id);
      setSelectedPaper(pub);
      toast({ title: "Previous Year Paper published to Student Library", variant: "success" });
      await loadInitial();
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

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            Previous Year Question Papers & Answer Keys
          </h1>
          <p className="text-sm text-muted-foreground">
            Upload or import official TNPSC question papers, extract structured MCQs preserving
            original numbering, manage tentative/final/revised answer keys, and review AI
            explanations.
          </p>
        </div>
        <div className="flex gap-2">
          <Button
            variant={intakeMode === "upload" ? "default" : "outline"}
            onClick={() => setIntakeMode((m) => (m === "upload" ? "none" : "upload"))}
          >
            <FileUp className="mr-1.5 h-4 w-4" /> Upload PDF Paper
          </Button>
          <Button
            variant={intakeMode === "import" ? "default" : "outline"}
            onClick={() => setIntakeMode((m) => (m === "import" ? "none" : "import"))}
          >
            <Link2 className="mr-1.5 h-4 w-4" /> Import Official URL
          </Button>
        </div>
      </div>

      {intakeMode !== "none" && (
        <Card className="border-indigo-200 dark:border-indigo-900">
          <CardHeader>
            <CardTitle className="text-base">
              {intakeMode === "upload"
                ? "Upload Previous Year Question Paper PDF"
                : "Import Official TNPSC Question Paper URL"}
            </CardTitle>
          </CardHeader>
          <CardContent className="grid gap-3 md:grid-cols-3">
            <div>
              <label className="text-xs font-medium">Examination *</label>
              <select
                value={formExamId}
                onChange={(e) => setFormExamId(e.target.value)}
                className="mt-1 w-full rounded border bg-background px-2.5 py-2 text-sm"
              >
                {exams.map((ex) => (
                  <option key={ex.id} value={ex.id}>
                    {ex.name_en}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-xs font-medium">Paper Title *</label>
              <input
                value={formTitle}
                onChange={(e) => setFormTitle(e.target.value)}
                placeholder="e.g., TNPSC Group IV General Studies 2024"
                className="mt-1 w-full rounded border bg-background px-2.5 py-2 text-sm"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="text-xs font-medium">Year</label>
                <input
                  value={formYear}
                  onChange={(e) => setFormYear(e.target.value)}
                  className="mt-1 w-full rounded border bg-background px-2 py-2 text-sm"
                />
              </div>
              <div>
                <label className="text-xs font-medium">Paper Code</label>
                <input
                  value={formPaperCode}
                  onChange={(e) => setFormPaperCode(e.target.value)}
                  placeholder="G4-GS-2024"
                  className="mt-1 w-full rounded border bg-background px-2 py-2 text-sm"
                />
              </div>
            </div>
            <select
              value={formPaperType}
              onChange={(e) => setFormPaperType(e.target.value)}
              className="rounded border bg-background px-2.5 py-2 text-sm"
            >
              <option value="PRELIMS">Prelims</option>
              <option value="MAINS">Mains</option>
              <option value="GENERAL_TAMIL">General Tamil</option>
              <option value="GENERAL_ENGLISH">General English</option>
              <option value="GENERAL_STUDIES">General Studies</option>
            </select>
            <select
              value={formLanguage}
              onChange={(e) => setFormLanguage(e.target.value)}
              className="rounded border bg-background px-2.5 py-2 text-sm"
            >
              <option value="BILINGUAL">Bilingual (EN + TA)</option>
              <option value="ENGLISH">English</option>
              <option value="TAMIL">Tamil</option>
            </select>
            {intakeMode === "upload" ? (
              <input
                type="file"
                accept="application/pdf"
                onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                className="rounded border bg-background px-2.5 py-1.5 text-sm"
              />
            ) : (
              <div className="flex gap-2">
                <input
                  value={formSourceUrl}
                  onChange={(e) => setFormSourceUrl(e.target.value)}
                  placeholder="https://www.tnpsc.gov.in/..."
                  className="flex-1 rounded border bg-background px-2.5 py-2 text-sm"
                />
                <input
                  value={formQuestionCount}
                  onChange={(e) => setFormQuestionCount(e.target.value)}
                  placeholder="200"
                  className="w-20 rounded border bg-background px-2 py-2 text-sm"
                />
              </div>
            )}
            <div className="flex justify-end gap-2 md:col-span-3">
              <Button variant="outline" onClick={() => setIntakeMode("none")}>
                Cancel
              </Button>
              <Button
                onClick={() =>
                  void (intakeMode === "upload" ? handleUploadSubmit() : handleImportUrl())
                }
                disabled={busy === "upload" || busy === "import"}
              >
                {(busy === "upload" || busy === "import") && (
                  <Loader2 className="mr-1.5 h-4 w-4 animate-spin" />
                )}
                Save Paper Record
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* PYQ Papers list */}
        <Card className="lg:col-span-4">
          <CardHeader>
            <CardTitle className="text-base">PYQ Papers ({papers.length})</CardTitle>
          </CardHeader>
          <CardContent className="max-h-[680px] space-y-2 overflow-y-auto">
            {loading ? (
              <div className="py-6 text-center text-sm text-muted-foreground">Loading...</div>
            ) : papers.length === 0 ? (
              <div className="py-8 text-center text-sm text-muted-foreground">
                No previous year papers uploaded or imported yet.
              </div>
            ) : (
              papers.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => void selectPaper(p)}
                  className={`w-full rounded-lg border p-3 text-left transition ${
                    selectedPaper?.id === p.id
                      ? "border-indigo-500 bg-indigo-50/40 dark:bg-indigo-950/30"
                      : "hover:bg-muted/40"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="font-medium text-sm">{p.title}</div>
                    <Badge variant={p.publication_status === "PUBLISHED" ? "default" : "outline"}>
                      {p.publication_status}
                    </Badge>
                  </div>
                  <div className="mt-1 flex flex-wrap gap-2 text-[11px] text-muted-foreground">
                    <span>{p.examination_year || "Year N/A"}</span>
                    {p.paper_code && <span>· Code: {p.paper_code}</span>}
                    <span>· {p.language}</span>
                  </div>
                </button>
              ))
            )}
          </CardContent>
        </Card>

        {/* Paper Inspection, Extraction, Answer Keys & Explanations */}
        <div className="space-y-4 lg:col-span-8">
          {!selectedPaper ? (
            <Card>
              <CardContent className="flex flex-col items-center justify-center py-16 text-center">
                <ScrollText className="mb-3 h-10 w-10 text-muted-foreground" />
                <h3 className="text-base font-medium">Select a Previous Year Question Paper</h3>
                <p className="mt-1 max-w-md text-sm text-muted-foreground">
                  Inspect extraction validation reports, add verified official answer keys, generate
                  grounded AI explanations, and publish to students.
                </p>
              </CardContent>
            </Card>
          ) : (
            <>
              <Card>
                <CardHeader>
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap gap-2">
                        <Badge>{selectedPaper.publication_status}</Badge>
                        <Badge variant="outline">{selectedPaper.verification_status}</Badge>
                        {selectedPaper.paper_code && (
                          <Badge variant="accent">Code: {selectedPaper.paper_code}</Badge>
                        )}
                      </div>
                      <CardTitle className="mt-2 text-lg">{selectedPaper.title}</CardTitle>
                      {selectedPaper.source_url && (
                        <CardDescription className="truncate">
                          Source: {selectedPaper.source_url}
                        </CardDescription>
                      )}
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {selectedPaper.source_document_id && (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => void handleExtractQuestions()}
                          disabled={busy !== null}
                        >
                          Extract Questions
                        </Button>
                      )}
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => void handleGenerateExplanations()}
                        disabled={busy !== null || questions.length === 0}
                      >
                        <Sparkles className="mr-1.5 h-3.5 w-3.5" /> Generate Explanations
                      </Button>
                      {canPublish && selectedPaper.publication_status !== "PUBLISHED" && (
                        <Button
                          size="sm"
                          onClick={() => void handlePublishPaper()}
                          disabled={busy !== null}
                        >
                          <Upload className="mr-1.5 h-3.5 w-3.5" /> Publish Paper
                        </Button>
                      )}
                    </div>
                  </div>
                </CardHeader>
                {selectedPaper.validation_report && (
                  <CardContent>
                    <div className="rounded-md border bg-muted/30 p-3 text-xs">
                      <div className="mb-1 flex items-center gap-1.5 font-semibold">
                        <CheckCircle2 className="h-4 w-4 text-emerald-600" /> Extraction Validation
                        Report
                      </div>
                      <pre className="overflow-x-auto text-[11px] text-muted-foreground">
                        {JSON.stringify(selectedPaper.validation_report, null, 2)}
                      </pre>
                    </div>
                  </CardContent>
                )}
              </Card>

              {/* Separate Official Answer Key Manager */}
              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="flex items-center gap-2 text-base">
                    <KeyRound className="h-4 w-4" /> Official Answer Key Manager
                  </CardTitle>
                  <CardDescription>
                    Keep Tentative, Final, Revised, Expert-Verified, and Unavailable keys clearly
                    separated with optional paper-code cross-validation.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-3 text-xs">
                  <div className="grid gap-2 md:grid-cols-2">
                    <select
                      value={akType}
                      onChange={(e) => setAkType(e.target.value)}
                      className="rounded border bg-background px-2.5 py-2 text-sm"
                    >
                      {ANSWER_KEY_TYPES.map((t) => (
                        <option key={t} value={t}>
                          {t}
                        </option>
                      ))}
                    </select>
                    <input
                      value={akPaperCodeRef}
                      onChange={(e) => setAkPaperCodeRef(e.target.value)}
                      placeholder="Paper code reference (must match paper code)"
                      className="rounded border bg-background px-2.5 py-2 text-sm"
                    />
                  </div>
                  <div className="space-y-1.5">
                    {akRows.map((row, idx) => (
                      <div key={idx} className="flex flex-wrap items-center gap-2">
                        <input
                          type="number"
                          value={row.question_number}
                          onChange={(e) =>
                            setAkRows((prev) =>
                              prev.map((r, i) =>
                                i === idx ? { ...r, question_number: Number(e.target.value) } : r
                              )
                            )
                          }
                          className="w-20 rounded border bg-background px-2 py-1"
                          placeholder="Q#"
                        />
                        <input
                          value={row.accepted_options_raw}
                          disabled={row.is_cancelled}
                          onChange={(e) =>
                            setAkRows((prev) =>
                              prev.map((r, i) =>
                                i === idx ? { ...r, accepted_options_raw: e.target.value } : r
                              )
                            )
                          }
                          className="flex-1 rounded border bg-background px-2 py-1"
                          placeholder="Options e.g. A or A,C"
                        />
                        <label className="flex items-center gap-1">
                          <input
                            type="checkbox"
                            checked={row.is_cancelled}
                            onChange={(e) =>
                              setAkRows((prev) =>
                                prev.map((r, i) =>
                                  i === idx ? { ...r, is_cancelled: e.target.checked } : r
                                )
                              )
                            }
                          />
                          Cancelled
                        </label>
                      </div>
                    ))}
                  </div>
                  <div className="flex justify-between">
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() =>
                        setAkRows((prev) => [
                          ...prev,
                          {
                            question_number: (prev[prev.length - 1]?.question_number || 0) + 1,
                            accepted_options_raw: "A",
                            is_cancelled: false,
                          },
                        ])
                      }
                    >
                      + Add Key Entry
                    </Button>
                    <Button
                      size="sm"
                      onClick={() => void handleSaveAnswerKey()}
                      disabled={busy === "answer-key" || questions.length === 0}
                    >
                      Save Answer Key
                    </Button>
                  </div>
                </CardContent>
              </Card>

              {/* Manual Question Entry + Extracted Questions */}
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">
                    Paper Questions ({questions.length})
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="space-y-2 rounded-lg border bg-muted/20 p-3 text-xs">
                    <div className="font-semibold">Add Manual Question</div>
                    <div className="grid gap-2 md:grid-cols-3">
                      <input
                        type="number"
                        value={qNum}
                        onChange={(e) => setQNum(e.target.value)}
                        placeholder="Q #"
                        className="rounded border bg-background px-2 py-1.5"
                      />
                      <select
                        value={qSubjectId}
                        onChange={(e) => setQSubjectId(e.target.value)}
                        className="rounded border bg-background px-2 py-1.5 md:col-span-2"
                      >
                        <option value="">Optional Subject Link</option>
                        {subjects.map((s) => (
                          <option key={s.id} value={s.id}>
                            {s.subject_code} — {s.name_en}
                          </option>
                        ))}
                      </select>
                    </div>
                    <textarea
                      value={qTextEn}
                      onChange={(e) => setQTextEn(e.target.value)}
                      placeholder="Question stem (English)..."
                      rows={2}
                      className="w-full rounded border bg-background px-2 py-1.5"
                    />
                    <textarea
                      value={qTextTa}
                      onChange={(e) => setQTextTa(e.target.value)}
                      placeholder="கேள்வி (தமிழ்)..."
                      rows={2}
                      className="w-full rounded border bg-background px-2 py-1.5 font-tamil"
                    />
                    <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-5">
                      <input
                        value={optA}
                        onChange={(e) => setOptA(e.target.value)}
                        placeholder="(A)"
                        className="rounded border bg-background px-2 py-1"
                      />
                      <input
                        value={optB}
                        onChange={(e) => setOptB(e.target.value)}
                        placeholder="(B)"
                        className="rounded border bg-background px-2 py-1"
                      />
                      <input
                        value={optC}
                        onChange={(e) => setOptC(e.target.value)}
                        placeholder="(C)"
                        className="rounded border bg-background px-2 py-1"
                      />
                      <input
                        value={optD}
                        onChange={(e) => setOptD(e.target.value)}
                        placeholder="(D)"
                        className="rounded border bg-background px-2 py-1"
                      />
                      <input
                        value={optE}
                        onChange={(e) => setOptE(e.target.value)}
                        placeholder="(E)"
                        className="rounded border bg-background px-2 py-1"
                      />
                    </div>
                    <Button
                      size="sm"
                      onClick={() => void handleAddManualQuestion()}
                      disabled={busy === "manual-q"}
                    >
                      <Plus className="mr-1 h-3.5 w-3.5" /> Add Question
                    </Button>
                  </div>

                  <div className="max-h-96 space-y-2 overflow-y-auto text-xs">
                    {questions.map((q) => (
                      <div key={q.id} className="rounded-lg border p-3">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold">
                            Question #{q.original_question_number} ({q.question_type})
                          </span>
                          <div className="flex gap-1.5">
                            {q.needs_review_flag && (
                              <Badge variant="destructive" className="text-[10px]">
                                <AlertTriangle className="mr-1 h-3 w-3" /> Needs Review
                              </Badge>
                            )}
                            <Badge variant="outline">{q.verification_status}</Badge>
                          </div>
                        </div>
                        {q.question_text_en && <p className="mt-1 text-sm">{q.question_text_en}</p>}
                        {q.question_text_ta && (
                          <p className="mt-1 font-tamil text-sm text-muted-foreground">
                            {q.question_text_ta}
                          </p>
                        )}
                        <div className="mt-2 grid gap-1 sm:grid-cols-2">
                          {q.options.map((o) => (
                            <div key={o.id} className="rounded bg-muted/40 px-2 py-1">
                              <span className="font-semibold">({o.option_label})</span>{" "}
                              {o.option_text_en || o.option_text_ta}
                            </div>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                </CardContent>
              </Card>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
