import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  Archive,
  BookOpen,
  CheckCircle2,
  FileText,
  History,
  Layers,
  Loader2,
  MessageSquareWarning,
  Plus,
  RotateCcw,
  Send,
  Sparkles,
  Upload,
  XCircle,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { RichTextEditor } from "@/components/learning/RichTextEditor";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/contexts/AuthContext";
import { useToast } from "@/contexts/ToastContext";
import { apiClient, ApiClientError } from "@/lib/api-client";
import type {
  AdminContentDashboard,
  BulkGenerationJob,
  ContentFeedbackItem,
  ExamCategory,
  FlashcardDeck,
  LearningContentCategory,
  StudyMaterialDetail,
  StudyMaterialSummary,
  SubjectItem,
  SyllabusCoverageRow,
} from "@/types";

type StudioTab =
  | "dashboard"
  | "materials"
  | "coverage"
  | "bulk_ai"
  | "flashcards"
  | "feedback";

const GENERATION_MODES = [
  { value: "STANDARD_STUDY_NOTES", label: "Standard Study Notes" },
  { value: "BEGINNER_EXPLANATION", label: "Beginner Explanation" },
  { value: "ADVANCED_TNPSC_PREP", label: "Advanced TNPSC Prep" },
  { value: "QUICK_REVISION", label: "Quick Revision" },
  { value: "BILINGUAL", label: "Bilingual (English + Tamil)" },
];

export function AdminStudyMaterialsStudioPage() {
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

  const [tab, setTab] = useState<StudioTab>("materials");
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState<string | null>(null);

  const [dashboard, setDashboard] = useState<AdminContentDashboard | null>(null);
  const [categories, setCategories] = useState<LearningContentCategory[]>([]);
  const [subjects, setSubjects] = useState<SubjectItem[]>([]);
  const [exams, setExams] = useState<ExamCategory[]>([]);
  const [materials, setMaterials] = useState<StudyMaterialSummary[]>([]);
  const [selectedMaterial, setSelectedMaterial] = useState<StudyMaterialDetail | null>(null);

  // Filters
  const [searchFilter, setSearchFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [languageFilter, setLanguageFilter] = useState("");

  // Create form
  const [showCreateForm, setShowCreateForm] = useState(false);
  const [newTitleEn, setNewTitleEn] = useState("");
  const [newTitleTa, setNewTitleTa] = useState("");
  const [newSubjectId, setNewSubjectId] = useState("");
  const [newTopicId, setNewTopicId] = useState("");
  const [newContentType, setNewContentType] = useState("DETAILED_NOTES");
  const [newDifficulty, setNewDifficulty] = useState("STANDARD");
  const [newLanguage, setNewLanguage] = useState("BILINGUAL");
  const [newDownloadable, setNewDownloadable] = useState(true);

  // Editor state
  const [editorLangTab, setEditorLangTab] = useState<"en" | "ta">("en");
  const [editTitleEn, setEditTitleEn] = useState("");
  const [editTitleTa, setEditTitleTa] = useState("");
  const [editContentEn, setEditContentEn] = useState("");
  const [editContentTa, setEditContentTa] = useState("");
  const [changeDescription, setChangeDescription] = useState("");
  const [reviewNotes, setReviewNotes] = useState("");

  // AI Draft Generator
  const [aiMode, setAiMode] = useState("STANDARD_STUDY_NOTES");
  const [aiLanguage, setAiLanguage] = useState("BILINGUAL");
  const [aiLength, setAiLength] = useState("medium");
  const [aiExamId, setAiExamId] = useState("");

  // Coverage, Bulk AI, Flashcards, Feedback
  const [coverageRows, setCoverageRows] = useState<SyllabusCoverageRow[]>([]);
  const [coverageExamId, setCoverageExamId] = useState("");
  const [coverageSubjectId, setCoverageSubjectId] = useState("");

  const [bulkJobs, setBulkJobs] = useState<BulkGenerationJob[]>([]);
  const [bulkTopicIds, setBulkTopicIds] = useState<string[]>([]);
  const [bulkContentType, setBulkContentType] = useState("DETAILED_NOTES");
  const [bulkMode, setBulkMode] = useState("STANDARD_STUDY_NOTES");
  const [bulkLanguage, setBulkLanguage] = useState("BILINGUAL");

  const [decks, setDecks] = useState<FlashcardDeck[]>([]);
  const [deckTitle, setDeckTitle] = useState("");
  const [deckTitleTa, setDeckTitleTa] = useState("");
  const [deckCategory, setDeckCategory] = useState("KEY_FACTS");
  const [deckSubjectId, setDeckSubjectId] = useState("");
  const [deckLanguage, setDeckLanguage] = useState("BILINGUAL");
  const [deckCards, setDeckCards] = useState<
    Array<{ question_en: string; answer_en: string; question_ta: string; answer_ta: string }>
  >([{ question_en: "", answer_en: "", question_ta: "", answer_ta: "" }]);

  const [feedbackItems, setFeedbackItems] = useState<ContentFeedbackItem[]>([]);
  const [feedbackResolutionNotes, setFeedbackResolutionNotes] = useState<Record<string, string>>({});

  const loadBaseData = useCallback(async () => {
    setLoading(true);
    try {
      const [cats, subs, exms, matsRes, dash] = await Promise.all([
        apiClient.listLearningCategories(),
        apiClient.adminListSubjects(),
        apiClient.adminListExams(),
        apiClient.adminListStudyMaterials({
          search: searchFilter || undefined,
          publication_status: statusFilter || undefined,
          limit: 100,
        }),
        apiClient.adminGetContentDashboard(),
      ]);
      setCategories(cats);
      setSubjects(subs);
      setExams(exms);
      setMaterials(matsRes.items);
      setDashboard(dash);
      if (!newSubjectId && subs.length > 0) {
        setNewSubjectId(subs[0].id);
      }
      if (!deckSubjectId && subs.length > 0) {
        setDeckSubjectId(subs[0].id);
      }
    } catch (err) {
      toast({
        title: "Failed to load Study Materials Studio",
        description: err instanceof ApiClientError ? err.message : "Unexpected error",
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  }, [searchFilter, statusFilter, newSubjectId, deckSubjectId, toast]);

  useEffect(() => {
    void loadBaseData();
  }, [loadBaseData]);

  const selectMaterial = async (materialId: string) => {
    try {
      const detail = await apiClient.adminGetStudyMaterial(materialId);
      setSelectedMaterial(detail);
      const latest = detail.versions[0];
      setEditTitleEn(detail.title_en);
      setEditTitleTa(detail.title_ta || "");
      setEditContentEn(latest?.content_en || "<p></p>");
      setEditContentTa(latest?.content_ta || "<p></p>");
      setChangeDescription("");
      setReviewNotes("");
    } catch (err) {
      toast({
        title: "Could not load material",
        description: err instanceof ApiClientError ? err.message : "Unexpected error",
        variant: "error",
      });
    }
  };

  const loadCoverage = useCallback(async () => {
    try {
      const rows = await apiClient.adminGetSyllabusCoverage({
        exam_category_id: coverageExamId || undefined,
        subject_id: coverageSubjectId || undefined,
      });
      setCoverageRows(rows);
    } catch (err) {
      toast({
        title: "Failed to load coverage",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    }
  }, [coverageExamId, coverageSubjectId, toast]);

  const loadBulkAndOthers = useCallback(async () => {
    try {
      const [jobs, deckList, fbList] = await Promise.all([
        apiClient.adminListBulkGenerationJobs(),
        apiClient.adminListFlashcardDecks(),
        apiClient.adminListContentFeedback(),
      ]);
      setBulkJobs(jobs);
      setDecks(deckList);
      setFeedbackItems(fbList);
    } catch {
      // Non-fatal partial refresh
    }
  }, []);

  useEffect(() => {
    if (tab === "coverage" || tab === "bulk_ai") {
      void loadCoverage();
    }
    if (tab === "bulk_ai" || tab === "flashcards" || tab === "feedback") {
      void loadBulkAndOthers();
    }
  }, [tab, loadCoverage, loadBulkAndOthers]);

  const availableTopicsForNew = useMemo(() => {
    const subj = subjects.find((s) => s.id === newSubjectId);
    if (!subj) return [];
    return subj.units.flatMap((u) =>
      u.topics.map((t) => ({ id: t.id, label: `Unit ${u.unit_number}: ${t.title_en}` }))
    );
  }, [subjects, newSubjectId]);

  const filteredMaterials = useMemo(() => {
    if (!languageFilter) return materials;
    return materials.filter((m) => m.language === languageFilter);
  }, [materials, languageFilter]);

  const latestVersion = selectedMaterial?.versions?.[0] ?? null;

  const handleCreateMaterial = async () => {
    if (!newTitleEn.trim() || !newSubjectId) {
      toast({ title: "English title and Subject are required", variant: "error" });
      return;
    }
    setBusyAction("create");
    try {
      const created = await apiClient.adminCreateStudyMaterial({
        title_en: newTitleEn.trim(),
        title_ta: newTitleTa.trim() || undefined,
        subject_id: newSubjectId,
        topic_id: newTopicId || undefined,
        content_type: newContentType,
        difficulty_level: newDifficulty,
        language: newLanguage,
        content_en: `<p>${newTitleEn.trim()}</p>`,
        is_downloadable: newDownloadable,
      });
      setShowCreateForm(false);
      setNewTitleEn("");
      setNewTitleTa("");
      toast({ title: "Draft study material created", variant: "success" });
      await loadBaseData();
      await selectMaterial(created.id);
      setTab("materials");
    } catch (err) {
      toast({
        title: "Creation failed",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setBusyAction(null);
    }
  };

  const handleSaveRevision = async () => {
    if (!selectedMaterial) return;
    setBusyAction("save");
    try {
      const updated = await apiClient.adminUpdateStudyMaterial(selectedMaterial.id, {
        title_en: editTitleEn.trim(),
        title_ta: editTitleTa.trim() || undefined,
        content_en: editContentEn,
        content_ta: editContentTa,
        change_description: changeDescription.trim() || "Updated in Studio Editor",
      });
      setSelectedMaterial(updated);
      toast({ title: `Saved Version ${updated.versions[0]?.version_number ?? ""}`, variant: "success" });
      await loadBaseData();
    } catch (err) {
      toast({
        title: "Save failed",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setBusyAction(null);
    }
  };

  const handleGenerateAiDraft = async () => {
    if (!selectedMaterial) return;
    setBusyAction("generate");
    try {
      const ver = await apiClient.adminGenerateStudyMaterialDraft(selectedMaterial.id, {
        mode: aiMode,
        language: aiLanguage,
        difficulty_level: selectedMaterial.difficulty_level,
        preferred_length: aiLength,
        exam_category_id: aiExamId || undefined,
      });
      await selectMaterial(selectedMaterial.id);
      toast({
        title: ver.insufficient_source_flag
          ? `AI Draft v${ver.version_number} saved with Insufficient Source Warning`
          : `Grounded AI Draft v${ver.version_number} created`,
        description: ver.insufficient_source_flag
          ? "Limited verified KB chunks matched this topic. Review carefully before approval."
          : "Generated from verified TNPSC knowledge chunks. Human review required before publish.",
        variant: ver.insufficient_source_flag ? "info" : "success",
      });
    } catch (err) {
      toast({
        title: "AI generation failed",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setBusyAction(null);
    }
  };

  const handleWorkflow = async (action: "submit" | "approve" | "reject" | "publish" | "archive") => {
    if (!selectedMaterial) return;
    if (action === "reject" && !reviewNotes.trim()) {
      toast({ title: "Rejection requires reviewer notes", variant: "error" });
      return;
    }
    setBusyAction(action);
    try {
      let updated: StudyMaterialDetail;
      if (action === "submit") {
        updated = await apiClient.adminSubmitStudyMaterialReview(
          selectedMaterial.id,
          reviewNotes || undefined
        );
      } else if (action === "approve") {
        updated = await apiClient.adminApproveStudyMaterial(
          selectedMaterial.id,
          reviewNotes || undefined,
          true
        );
      } else if (action === "reject") {
        updated = await apiClient.adminRejectStudyMaterial(selectedMaterial.id, reviewNotes.trim());
      } else if (action === "publish") {
        updated = await apiClient.adminPublishStudyMaterial(
          selectedMaterial.id,
          reviewNotes || undefined
        );
      } else {
        updated = await apiClient.adminArchiveStudyMaterial(
          selectedMaterial.id,
          reviewNotes || undefined
        );
      }
      setSelectedMaterial(updated);
      toast({ title: `Material status: ${updated.publication_status}`, variant: "success" });
      await loadBaseData();
    } catch (err) {
      toast({
        title: "Workflow transition failed",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setBusyAction(null);
    }
  };

  const handleRestoreVersion = async (versionId: string) => {
    if (!selectedMaterial) return;
    setBusyAction(`restore-${versionId}`);
    try {
      const updated = await apiClient.adminRestoreStudyMaterialVersion(
        selectedMaterial.id,
        versionId
      );
      setSelectedMaterial(updated);
      const latest = updated.versions[0];
      setEditContentEn(latest?.content_en || "<p></p>");
      setEditContentTa(latest?.content_ta || "<p></p>");
      toast({ title: `Restored as Version ${latest?.version_number}`, variant: "success" });
    } catch (err) {
      toast({
        title: "Restore failed",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setBusyAction(null);
    }
  };

  const handleLaunchBulkJob = async () => {
    if (bulkTopicIds.length === 0) {
      toast({ title: "Select at least one syllabus topic", variant: "error" });
      return;
    }
    setBusyAction("bulk");
    try {
      await apiClient.adminCreateBulkGenerationJob({
        generation_type: "STUDY_MATERIALS",
        topic_ids: bulkTopicIds,
        content_type: bulkContentType,
        mode: bulkMode,
        language: bulkLanguage,
      });
      setBulkTopicIds([]);
      toast({ title: "Bulk AI generation job queued", variant: "success" });
      await loadBulkAndOthers();
    } catch (err) {
      toast({
        title: "Could not start bulk job",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setBusyAction(null);
    }
  };

  const handleCreateFlashcardDeck = async () => {
    const validCards = deckCards.filter((c) => c.question_en.trim() && c.answer_en.trim());
    if (!deckTitle.trim() || validCards.length === 0) {
      toast({
        title: "Deck title and at least one Question/Answer card are required",
        variant: "error",
      });
      return;
    }
    setBusyAction("deck");
    try {
      await apiClient.adminCreateFlashcardDeck({
        title: deckTitle.trim(),
        title_ta: deckTitleTa.trim() || undefined,
        category: deckCategory,
        subject_id: deckSubjectId || undefined,
        language: deckLanguage,
        cards: validCards.map((c) => ({
          question_en: c.question_en.trim(),
          answer_en: c.answer_en.trim(),
          question_ta: c.question_ta.trim() || undefined,
          answer_ta: c.answer_ta.trim() || undefined,
        })),
      });
      setDeckTitle("");
      setDeckTitleTa("");
      setDeckCards([{ question_en: "", answer_en: "", question_ta: "", answer_ta: "" }]);
      toast({ title: "Flashcard deck created as DRAFT", variant: "success" });
      await loadBulkAndOthers();
    } catch (err) {
      toast({
        title: "Could not create deck",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setBusyAction(null);
    }
  };

  const handleResolveFeedback = async (
    feedbackId: string,
    resolution_status: "IN_REVIEW" | "RESOLVED" | "REJECTED"
  ) => {
    const notes = feedbackResolutionNotes[feedbackId] || `${resolution_status} by reviewer`;
    setBusyAction(`fb-${feedbackId}`);
    try {
      await apiClient.adminResolveContentFeedback(feedbackId, {
        resolution_status,
        resolution_notes: notes,
      });
      toast({ title: `Feedback marked ${resolution_status}`, variant: "success" });
      await loadBulkAndOthers();
    } catch (err) {
      toast({
        title: "Feedback update failed",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setBusyAction(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Study Materials Studio</h1>
          <p className="text-sm text-muted-foreground">
            Author bilingual TNPSC study materials, run grounded Gemini drafts, govern editorial
            approvals, inspect syllabus coverage, and publish flashcards.
          </p>
        </div>
        <Button onClick={() => setShowCreateForm((v) => !v)}>
          <Plus className="mr-1.5 h-4 w-4" /> New Study Material
        </Button>
      </div>

      {/* Sub-navigation tabs */}
      <div className="flex flex-wrap gap-2 border-b pb-3">
        {(
          [
            { id: "materials", label: "Materials & Editor" },
            { id: "dashboard", label: "Content Analytics" },
            { id: "coverage", label: "Syllabus Coverage Matrix" },
            { id: "bulk_ai", label: "Bulk AI Generation" },
            { id: "flashcards", label: "Flashcard Decks" },
            { id: "feedback", label: "Feedback Queue" },
          ] as Array<{ id: StudioTab; label: string }>
        ).map((item) => (
          <Button
            key={item.id}
            size="sm"
            variant={tab === item.id ? "default" : "outline"}
            onClick={() => setTab(item.id)}
          >
            {item.label}
          </Button>
        ))}
      </div>

      {showCreateForm && (
        <Card className="border-indigo-200 dark:border-indigo-900">
          <CardHeader>
            <CardTitle className="text-base">Create Structured Study Material</CardTitle>
            <CardDescription>
              Anchored to verified TNPSC Subjects and Syllabus Topics. Starts in DRAFT status.
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            <div>
              <label className="text-xs font-medium">Title (English) *</label>
              <input
                value={newTitleEn}
                onChange={(e) => setNewTitleEn(e.target.value)}
                placeholder="e.g., Constitutional Framework — Preamble & Key Features"
                className="mt-1 w-full rounded-md border bg-background px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="text-xs font-medium">Title (Tamil)</label>
              <input
                value={newTitleTa}
                onChange={(e) => setNewTitleTa(e.target.value)}
                placeholder="தமிழ் தலைப்பு"
                className="mt-1 w-full rounded-md border bg-background px-3 py-2 font-tamil text-sm"
              />
            </div>
            <div>
              <label className="text-xs font-medium">Subject *</label>
              <select
                value={newSubjectId}
                onChange={(e) => {
                  setNewSubjectId(e.target.value);
                  setNewTopicId("");
                }}
                className="mt-1 w-full rounded-md border bg-background px-3 py-2 text-sm"
              >
                <option value="">Select Subject</option>
                {subjects.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.subject_code} — {s.name_en}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-xs font-medium">Syllabus Topic</label>
              <select
                value={newTopicId}
                onChange={(e) => setNewTopicId(e.target.value)}
                className="mt-1 w-full rounded-md border bg-background px-3 py-2 text-sm"
              >
                <option value="">General Subject Level</option>
                {availableTopicsForNew.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-xs font-medium">Category</label>
              <select
                value={newContentType}
                onChange={(e) => setNewContentType(e.target.value)}
                className="mt-1 w-full rounded-md border bg-background px-3 py-2 text-sm"
              >
                {categories.map((c) => (
                  <option key={c.id} value={c.code}>
                    {c.name_en}
                  </option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="text-xs font-medium">Difficulty</label>
                <select
                  value={newDifficulty}
                  onChange={(e) => setNewDifficulty(e.target.value)}
                  className="mt-1 w-full rounded-md border bg-background px-2 py-2 text-sm"
                >
                  <option value="BEGINNER">Beginner</option>
                  <option value="STANDARD">Standard</option>
                  <option value="ADVANCED">Advanced</option>
                </select>
              </div>
              <div>
                <label className="text-xs font-medium">Language</label>
                <select
                  value={newLanguage}
                  onChange={(e) => setNewLanguage(e.target.value)}
                  className="mt-1 w-full rounded-md border bg-background px-2 py-2 text-sm"
                >
                  <option value="BILINGUAL">Bilingual</option>
                  <option value="ENGLISH">English</option>
                  <option value="TAMIL">Tamil</option>
                </select>
              </div>
            </div>
            <div className="flex items-center justify-between md:col-span-2 lg:col-span-3">
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={newDownloadable}
                  onChange={(e) => setNewDownloadable(e.target.checked)}
                />
                Allow printable / downloadable student copy
              </label>
              <div className="flex gap-2">
                <Button variant="outline" onClick={() => setShowCreateForm(false)}>
                  Cancel
                </Button>
                <Button onClick={() => void handleCreateMaterial()} disabled={busyAction === "create"}>
                  {busyAction === "create" && <Loader2 className="mr-1.5 h-4 w-4 animate-spin" />}
                  Create Draft
                </Button>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {tab === "dashboard" && dashboard && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Total Study Materials</CardDescription>
                <CardTitle className="text-2xl">{dashboard.kpis.total_study_materials}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                Published: {dashboard.kpis.published_materials} · Pending Review:{" "}
                {dashboard.kpis.pending_review_materials}
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Previous Year Papers</CardDescription>
                <CardTitle className="text-2xl">{dashboard.kpis.total_previous_year_papers}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                Verified: {dashboard.kpis.verified_question_papers} · Final Keys:{" "}
                {dashboard.kpis.available_final_answer_keys}
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Topics Without Materials</CardDescription>
                <CardTitle className="text-2xl">{dashboard.kpis.topics_without_materials}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                Subjects covered: {dashboard.kpis.subjects_with_content}
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Flashcards & Bulk AI</CardDescription>
                <CardTitle className="text-2xl">{dashboard.kpis.total_flashcards}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                Decks: {dashboard.kpis.total_flashcard_decks} · AI Jobs:{" "}
                {dashboard.kpis.ai_generation_jobs}
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Materials by Subject</CardTitle>
              </CardHeader>
              <CardContent className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={dashboard.charts.materials_by_subject}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} />
                    <Tooltip />
                    <Bar dataKey="value" fill="#4F46E5" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Publication Lifecycle Distribution</CardTitle>
              </CardHeader>
              <CardContent className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={dashboard.charts.materials_by_status}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} />
                    <Tooltip />
                    <Bar dataKey="value" fill="#059669" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
          </div>
        </div>
      )}

      {tab === "materials" && (
        <div className="grid gap-6 lg:grid-cols-12">
          {/* Material selector sidebar */}
          <Card className="lg:col-span-4">
            <CardHeader className="space-y-2 pb-3">
              <CardTitle className="text-base">Library Catalog ({filteredMaterials.length})</CardTitle>
              <input
                value={searchFilter}
                onChange={(e) => setSearchFilter(e.target.value)}
                placeholder="Search title..."
                className="w-full rounded-md border bg-background px-2.5 py-1.5 text-sm"
              />
              <div className="grid grid-cols-2 gap-2">
                <select
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                  className="rounded-md border bg-background px-2 py-1.5 text-xs"
                >
                  <option value="">All Statuses</option>
                  <option value="DRAFT">DRAFT</option>
                  <option value="UNDER_REVIEW">UNDER_REVIEW</option>
                  <option value="VERIFIED">VERIFIED</option>
                  <option value="PUBLISHED">PUBLISHED</option>
                  <option value="ARCHIVED">ARCHIVED</option>
                </select>
                <select
                  value={languageFilter}
                  onChange={(e) => setLanguageFilter(e.target.value)}
                  className="rounded-md border bg-background px-2 py-1.5 text-xs"
                >
                  <option value="">All Languages</option>
                  <option value="BILINGUAL">BILINGUAL</option>
                  <option value="ENGLISH">ENGLISH</option>
                  <option value="TAMIL">TAMIL</option>
                </select>
              </div>
            </CardHeader>
            <CardContent className="max-h-[650px] space-y-2 overflow-y-auto">
              {loading ? (
                <div className="py-6 text-center text-sm text-muted-foreground">Loading...</div>
              ) : filteredMaterials.length === 0 ? (
                <div className="py-8 text-center text-sm text-muted-foreground">
                  No study materials match current filters.
                </div>
              ) : (
                filteredMaterials.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => void selectMaterial(item.id)}
                    className={`w-full rounded-lg border p-3 text-left transition ${
                      selectedMaterial?.id === item.id
                        ? "border-indigo-500 bg-indigo-50/40 dark:bg-indigo-950/30"
                        : "hover:bg-muted/40"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="font-medium text-sm">{item.title_en}</div>
                      <Badge
                        variant={
                          item.publication_status === "PUBLISHED"
                            ? "default"
                            : item.publication_status === "VERIFIED"
                            ? "success"
                            : "outline"
                        }
                      >
                        {item.publication_status}
                      </Badge>
                    </div>
                    {item.title_ta && (
                      <div className="mt-1 font-tamil text-xs text-muted-foreground">
                        {item.title_ta}
                      </div>
                    )}
                    <div className="mt-2 flex flex-wrap gap-2 text-[11px] text-muted-foreground">
                      <span>{item.content_type}</span>
                      <span>·</span>
                      <span>{item.language}</span>
                      <span>·</span>
                      <span>{item.difficulty_level}</span>
                    </div>
                  </button>
                ))
              )}
            </CardContent>
          </Card>

          {/* Main editor & governance workspace */}
          <div className="space-y-4 lg:col-span-8">
            {!selectedMaterial ? (
              <Card>
                <CardContent className="flex flex-col items-center justify-center py-16 text-center">
                  <BookOpen className="mb-3 h-10 w-10 text-muted-foreground" />
                  <h3 className="text-base font-medium">Select a study material to author or review</h3>
                  <p className="mt-1 max-w-md text-sm text-muted-foreground">
                    Choose an item on the left or create a new draft mapped to a verified TNPSC
                    syllabus topic.
                  </p>
                </CardContent>
              </Card>
            ) : (
              <>
                <Card>
                  <CardHeader>
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge>{selectedMaterial.publication_status}</Badge>
                          <Badge variant="outline">{selectedMaterial.content_type}</Badge>
                          <Badge variant="outline">{selectedMaterial.language}</Badge>
                          {latestVersion && (
                            <Badge variant="accent">v{latestVersion.version_number}</Badge>
                          )}
                        </div>
                        <CardTitle className="mt-2 text-lg">{selectedMaterial.title_en}</CardTitle>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => void handleWorkflow("submit")}
                          disabled={busyAction !== null}
                        >
                          <Send className="mr-1.5 h-3.5 w-3.5" /> Submit Review
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => void handleWorkflow("approve")}
                          disabled={busyAction !== null}
                        >
                          <CheckCircle2 className="mr-1.5 h-3.5 w-3.5 text-emerald-600" /> Approve
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => void handleWorkflow("reject")}
                          disabled={busyAction !== null}
                        >
                          <XCircle className="mr-1.5 h-3.5 w-3.5 text-rose-600" /> Reject
                        </Button>
                        {canPublish && (
                          <>
                            <Button
                              size="sm"
                              onClick={() => void handleWorkflow("publish")}
                              disabled={busyAction !== null}
                            >
                              <Upload className="mr-1.5 h-3.5 w-3.5" /> Publish
                            </Button>
                            <Button
                              size="sm"
                              variant="ghost"
                              onClick={() => void handleWorkflow("archive")}
                              disabled={busyAction !== null}
                            >
                              <Archive className="mr-1.5 h-3.5 w-3.5" /> Archive
                            </Button>
                          </>
                        )}
                      </div>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-4">
                    {latestVersion?.insufficient_source_flag && (
                      <div className="flex items-start gap-2 rounded-md border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200">
                        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                        <div>
                          <div className="font-semibold">
                            Insufficient Verified Source Flagged
                          </div>
                          <div>
                            Few or zero verified TNPSC Knowledge Base chunks matched this topic.
                            Review and cite authoritative reference sources before approving.
                          </div>
                        </div>
                      </div>
                    )}

                    {/* Gemini AI Grounded Draft Generator */}
                    <div className="rounded-lg border bg-muted/30 p-3">
                      <div className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-indigo-700 dark:text-indigo-300">
                        <Sparkles className="h-4 w-4" /> Grounded Gemini Study Draft Generator
                      </div>
                      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
                        <select
                          value={aiMode}
                          onChange={(e) => setAiMode(e.target.value)}
                          className="rounded border bg-background px-2 py-1.5 text-xs"
                        >
                          {GENERATION_MODES.map((m) => (
                            <option key={m.value} value={m.value}>
                              {m.label}
                            </option>
                          ))}
                        </select>
                        <select
                          value={aiLanguage}
                          onChange={(e) => setAiLanguage(e.target.value)}
                          className="rounded border bg-background px-2 py-1.5 text-xs"
                        >
                          <option value="BILINGUAL">Bilingual</option>
                          <option value="ENGLISH">English Only</option>
                          <option value="TAMIL">Tamil Only</option>
                        </select>
                        <select
                          value={aiLength}
                          onChange={(e) => setAiLength(e.target.value)}
                          className="rounded border bg-background px-2 py-1.5 text-xs"
                        >
                          <option value="short">Concise</option>
                          <option value="medium">Standard</option>
                          <option value="detailed">Comprehensive</option>
                        </select>
                        <select
                          value={aiExamId}
                          onChange={(e) => setAiExamId(e.target.value)}
                          className="rounded border bg-background px-2 py-1.5 text-xs"
                        >
                          <option value="">All TNPSC Exams</option>
                          {exams.map((ex) => (
                            <option key={ex.id} value={ex.id}>
                              {ex.code}
                            </option>
                          ))}
                        </select>
                      </div>
                      <div className="mt-2 flex items-center justify-between gap-2">
                        <span className="text-[11px] text-muted-foreground">
                          Retrieves top verified chunks via pgvector RAG and creates a new DRAFT
                          version requiring human review.
                        </span>
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => void handleGenerateAiDraft()}
                          disabled={busyAction === "generate"}
                        >
                          {busyAction === "generate" && (
                            <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />
                          )}
                          Generate Grounded Draft
                        </Button>
                      </div>
                    </div>

                    {/* Titles */}
                    <div className="grid gap-3 md:grid-cols-2">
                      <div>
                        <label className="text-xs font-medium">Title (English)</label>
                        <input
                          value={editTitleEn}
                          onChange={(e) => setEditTitleEn(e.target.value)}
                          className="mt-1 w-full rounded border bg-background px-2.5 py-1.5 text-sm"
                        />
                      </div>
                      <div>
                        <label className="text-xs font-medium">Title (Tamil)</label>
                        <input
                          value={editTitleTa}
                          onChange={(e) => setEditTitleTa(e.target.value)}
                          className="mt-1 w-full rounded border bg-background px-2.5 py-1.5 font-tamil text-sm"
                        />
                      </div>
                    </div>

                    {/* Language tabs for Tiptap RichTextEditor */}
                    <div>
                      <div className="mb-2 flex items-center gap-2">
                        <Button
                          size="sm"
                          variant={editorLangTab === "en" ? "default" : "outline"}
                          onClick={() => setEditorLangTab("en")}
                        >
                          English Rich Content
                        </Button>
                        <Button
                          size="sm"
                          variant={editorLangTab === "ta" ? "default" : "outline"}
                          onClick={() => setEditorLangTab("ta")}
                        >
                          Tamil Rich Content (தமிழ்)
                        </Button>
                      </div>
                      {editorLangTab === "en" ? (
                        <RichTextEditor
                          key={`en-${selectedMaterial.id}-${latestVersion?.id ?? "0"}`}
                          editorKey={`en-${selectedMaterial.id}-${latestVersion?.id ?? "0"}`}
                          value={editContentEn}
                          onChange={setEditContentEn}
                          lang="en"
                        />
                      ) : (
                        <RichTextEditor
                          key={`ta-${selectedMaterial.id}-${latestVersion?.id ?? "0"}`}
                          editorKey={`ta-${selectedMaterial.id}-${latestVersion?.id ?? "0"}`}
                          value={editContentTa}
                          onChange={setEditContentTa}
                          lang="ta"
                          placeholder="தமிழ் பாடக் குறிப்புகளை இங்கே எழுதவும்..."
                        />
                      )}
                    </div>

                    <div className="grid gap-3 md:grid-cols-2">
                      <input
                        value={changeDescription}
                        onChange={(e) => setChangeDescription(e.target.value)}
                        placeholder="Revision change summary..."
                        className="rounded border bg-background px-2.5 py-1.5 text-sm"
                      />
                      <input
                        value={reviewNotes}
                        onChange={(e) => setReviewNotes(e.target.value)}
                        placeholder="Reviewer notes (required when rejecting)..."
                        className="rounded border bg-background px-2.5 py-1.5 text-sm"
                      />
                    </div>
                    <div className="flex justify-end">
                      <Button onClick={() => void handleSaveRevision()} disabled={busyAction === "save"}>
                        {busyAction === "save" && <Loader2 className="mr-1.5 h-4 w-4 animate-spin" />}
                        Save New Draft Version
                      </Button>
                    </div>
                  </CardContent>
                </Card>

                {/* Citations & Version History */}
                <div className="grid gap-4 md:grid-cols-2">
                  <Card>
                    <CardHeader className="pb-2">
                      <CardTitle className="flex items-center gap-2 text-sm">
                        <FileText className="h-4 w-4" /> Grounded Reference Citations
                      </CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-2 text-xs">
                      {!latestVersion?.sources?.length ? (
                        <p className="text-muted-foreground">
                          No linked knowledge chunks attached to this version yet.
                        </p>
                      ) : (
                        latestVersion.sources.map((src) => (
                          <div key={src.id} className="rounded border p-2">
                            <div className="font-medium">{src.citation_label || "KB Source"}</div>
                            {src.source_page_number && (
                              <div className="text-muted-foreground">
                                Page {src.source_page_number}
                              </div>
                            )}
                          </div>
                        ))
                      )}
                    </CardContent>
                  </Card>

                  <Card>
                    <CardHeader className="pb-2">
                      <CardTitle className="flex items-center gap-2 text-sm">
                        <History className="h-4 w-4" /> Immutable Version History
                      </CardTitle>
                    </CardHeader>
                    <CardContent className="max-h-56 space-y-2 overflow-y-auto text-xs">
                      {selectedMaterial.versions.map((v) => (
                        <div
                          key={v.id}
                          className="flex items-center justify-between gap-2 rounded border p-2"
                        >
                          <div>
                            <div className="font-medium">
                              v{v.version_number} · {v.generation_method} · {v.review_status}
                            </div>
                            <div className="text-muted-foreground">
                              {v.change_description || "Revision saved"}
                            </div>
                          </div>
                          {v.id !== latestVersion?.id && (
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => void handleRestoreVersion(v.id)}
                              disabled={busyAction !== null}
                            >
                              <RotateCcw className="mr-1 h-3 w-3" /> Restore
                            </Button>
                          )}
                        </div>
                      ))}
                    </CardContent>
                  </Card>
                </div>
              </>
            )}
          </div>
        </div>
      )}

      {tab === "coverage" && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Syllabus Content Coverage Matrix</CardTitle>
            <CardDescription>
              Real-time database counts of study notes, revision notes, historical PYQs, flashcards,
              and Tamil/English completeness per verified syllabus topic.
            </CardDescription>
            <div className="flex flex-wrap gap-2 pt-2">
              <select
                value={coverageExamId}
                onChange={(e) => setCoverageExamId(e.target.value)}
                className="rounded border bg-background px-2.5 py-1.5 text-sm"
              >
                <option value="">All Examinations</option>
                {exams.map((ex) => (
                  <option key={ex.id} value={ex.id}>
                    {ex.name_en}
                  </option>
                ))}
              </select>
              <select
                value={coverageSubjectId}
                onChange={(e) => setCoverageSubjectId(e.target.value)}
                className="rounded border bg-background px-2.5 py-1.5 text-sm"
              >
                <option value="">All Subjects</option>
                {subjects.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name_en}
                  </option>
                ))}
              </select>
            </div>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b bg-muted/40">
                  <th className="p-2">Subject / Unit</th>
                  <th className="p-2">Topic</th>
                  <th className="p-2">Notes</th>
                  <th className="p-2">Revision</th>
                  <th className="p-2">PYQs</th>
                  <th className="p-2">Decks</th>
                  <th className="p-2">EN / TA</th>
                  <th className="p-2">Status</th>
                  <th className="p-2">Action</th>
                </tr>
              </thead>
              <tbody>
                {coverageRows.map((row) => (
                  <tr key={row.topic_id} className="border-b hover:bg-muted/20">
                    <td className="p-2">
                      <div className="font-medium">{row.subject_name}</div>
                      <div className="text-muted-foreground">{row.unit_title}</div>
                    </td>
                    <td className="p-2">
                      <div className="font-medium">{row.topic_title_en}</div>
                      <div className="font-tamil text-muted-foreground">{row.topic_title_ta}</div>
                    </td>
                    <td className="p-2">{row.study_notes_count}</td>
                    <td className="p-2">{row.revision_notes_count}</td>
                    <td className="p-2">{row.historical_questions_count}</td>
                    <td className="p-2">{row.flashcards_decks_count}</td>
                    <td className="p-2">
                      <Badge variant={row.has_english_content ? "success" : "outline"}>
                        EN {row.has_english_content ? "Yes" : "No"}
                      </Badge>{" "}
                      <Badge variant={row.has_tamil_content ? "success" : "outline"}>
                        TA {row.has_tamil_content ? "Yes" : "No"}
                      </Badge>
                    </td>
                    <td className="p-2">
                      <Badge variant="outline">{row.verification_status}</Badge>
                    </td>
                    <td className="p-2">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => {
                          if (row.subject_id) setNewSubjectId(row.subject_id);
                          setNewTopicId(row.topic_id);
                          setNewTitleEn(`${row.topic_title_en} — Study Notes`);
                          setShowCreateForm(true);
                          setTab("materials");
                        }}
                      >
                        + Draft
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      {tab === "bulk_ai" && (
        <div className="grid gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-5">
            <CardHeader>
              <CardTitle className="text-base">Launch Bulk AI Generation Job</CardTitle>
              <CardDescription>
                Dispatches asynchronous Celery generation across selected syllabus topics. Existing
                materials are skipped automatically.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <div>
                <label className="text-xs font-medium">Category & Mode</label>
                <div className="mt-1 grid grid-cols-2 gap-2">
                  <select
                    value={bulkContentType}
                    onChange={(e) => setBulkContentType(e.target.value)}
                    className="rounded border bg-background px-2 py-1.5 text-xs"
                  >
                    {categories.map((c) => (
                      <option key={c.id} value={c.code}>
                        {c.name_en}
                      </option>
                    ))}
                  </select>
                  <select
                    value={bulkMode}
                    onChange={(e) => setBulkMode(e.target.value)}
                    className="rounded border bg-background px-2 py-1.5 text-xs"
                  >
                    {GENERATION_MODES.map((m) => (
                      <option key={m.value} value={m.value}>
                        {m.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <div>
                <label className="text-xs font-medium">Language</label>
                <select
                  value={bulkLanguage}
                  onChange={(e) => setBulkLanguage(e.target.value)}
                  className="mt-1 w-full rounded border bg-background px-2 py-1.5 text-xs"
                >
                  <option value="BILINGUAL">BILINGUAL</option>
                  <option value="ENGLISH">ENGLISH</option>
                  <option value="TAMIL">TAMIL</option>
                </select>
              </div>
              <div>
                <label className="text-xs font-medium">
                  Select Topics ({bulkTopicIds.length} selected)
                </label>
                <div className="mt-1 max-h-64 space-y-1 overflow-y-auto rounded border p-2 text-xs">
                  {coverageRows.map((row) => {
                    const checked = bulkTopicIds.includes(row.topic_id);
                    return (
                      <label key={row.topic_id} className="flex items-center gap-2 py-0.5">
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={(e) =>
                            setBulkTopicIds((prev) =>
                              e.target.checked
                                ? [...prev, row.topic_id]
                                : prev.filter((id) => id !== row.topic_id)
                            )
                          }
                        />
                        <span>
                          {row.subject_name}: {row.topic_title_en}
                        </span>
                      </label>
                    );
                  })}
                </div>
              </div>
              <Button
                className="w-full"
                onClick={() => void handleLaunchBulkJob()}
                disabled={busyAction === "bulk"}
              >
                <Layers className="mr-1.5 h-4 w-4" /> Queue Bulk Generation Job
              </Button>
            </CardContent>
          </Card>

          <Card className="lg:col-span-7">
            <CardHeader>
              <CardTitle className="text-base">Recent Bulk Generation Jobs</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              {bulkJobs.length === 0 ? (
                <p className="text-muted-foreground">No bulk AI jobs have been queued yet.</p>
              ) : (
                bulkJobs.map((job) => (
                  <div key={job.id} className="rounded-lg border p-3">
                    <div className="flex items-center justify-between gap-2">
                      <div className="font-medium">
                        {job.generation_type} · {job.status}
                      </div>
                      {(job.status === "QUEUED" || job.status === "RUNNING") && (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => void apiClient.adminCancelBulkGenerationJob(job.id).then(loadBulkAndOthers)}
                        >
                          Cancel
                        </Button>
                      )}
                    </div>
                    <div className="mt-1 text-muted-foreground">
                      Total: {job.total_items} · Completed: {job.completed_items} · Skipped Duplicates:{" "}
                      {job.skipped_duplicates} · Failed: {job.failed_items} · Tokens: {job.token_usage}
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {tab === "flashcards" && (
        <div className="grid gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-5">
            <CardHeader>
              <CardTitle className="text-base">Create Flashcard Deck</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              <input
                value={deckTitle}
                onChange={(e) => setDeckTitle(e.target.value)}
                placeholder="Deck Title (English) *"
                className="w-full rounded border bg-background px-2.5 py-2 text-sm"
              />
              <input
                value={deckTitleTa}
                onChange={(e) => setDeckTitleTa(e.target.value)}
                placeholder="Deck Title (Tamil)"
                className="w-full rounded border bg-background px-2.5 py-2 font-tamil text-sm"
              />
              <div className="grid grid-cols-3 gap-2">
                <select
                  value={deckCategory}
                  onChange={(e) => setDeckCategory(e.target.value)}
                  className="rounded border bg-background px-2 py-1.5"
                >
                  <option value="DEFINITIONS">Definitions</option>
                  <option value="KEY_FACTS">Key Facts</option>
                  <option value="DATES_EVENTS">Dates & Events</option>
                  <option value="FORMULAS">Formulas</option>
                  <option value="TAMIL_GRAMMAR">Tamil Grammar</option>
                  <option value="CONSTITUTION_ARTICLES">Articles</option>
                </select>
                <select
                  value={deckSubjectId}
                  onChange={(e) => setDeckSubjectId(e.target.value)}
                  className="rounded border bg-background px-2 py-1.5"
                >
                  <option value="">General</option>
                  {subjects.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.subject_code}
                    </option>
                  ))}
                </select>
                <select
                  value={deckLanguage}
                  onChange={(e) => setDeckLanguage(e.target.value)}
                  className="rounded border bg-background px-2 py-1.5"
                >
                  <option value="BILINGUAL">Bilingual</option>
                  <option value="ENGLISH">English</option>
                  <option value="TAMIL">Tamil</option>
                </select>
              </div>
              <div className="space-y-2">
                {deckCards.map((c, idx) => (
                  <div key={idx} className="space-y-1.5 rounded border p-2">
                    <div className="font-medium">Card #{idx + 1}</div>
                    <input
                      value={c.question_en}
                      onChange={(e) =>
                        setDeckCards((prev) =>
                          prev.map((row, i) =>
                            i === idx ? { ...row, question_en: e.target.value } : row
                          )
                        )
                      }
                      placeholder="Question / Prompt (English) *"
                      className="w-full rounded border bg-background px-2 py-1"
                    />
                    <input
                      value={c.answer_en}
                      onChange={(e) =>
                        setDeckCards((prev) =>
                          prev.map((row, i) =>
                            i === idx ? { ...row, answer_en: e.target.value } : row
                          )
                        )
                      }
                      placeholder="Answer (English) *"
                      className="w-full rounded border bg-background px-2 py-1"
                    />
                    <input
                      value={c.question_ta}
                      onChange={(e) =>
                        setDeckCards((prev) =>
                          prev.map((row, i) =>
                            i === idx ? { ...row, question_ta: e.target.value } : row
                          )
                        )
                      }
                      placeholder="கேள்வி (தமிழ்)"
                      className="w-full rounded border bg-background px-2 py-1 font-tamil"
                    />
                    <input
                      value={c.answer_ta}
                      onChange={(e) =>
                        setDeckCards((prev) =>
                          prev.map((row, i) =>
                            i === idx ? { ...row, answer_ta: e.target.value } : row
                          )
                        )
                      }
                      placeholder="பதில் (தமிழ்)"
                      className="w-full rounded border bg-background px-2 py-1 font-tamil"
                    />
                  </div>
                ))}
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    setDeckCards((prev) => [
                      ...prev,
                      { question_en: "", answer_en: "", question_ta: "", answer_ta: "" },
                    ])
                  }
                >
                  + Add Card
                </Button>
              </div>
              <Button
                className="w-full"
                onClick={() => void handleCreateFlashcardDeck()}
                disabled={busyAction === "deck"}
              >
                Create Flashcard Deck
              </Button>
            </CardContent>
          </Card>

          <Card className="lg:col-span-7">
            <CardHeader>
              <CardTitle className="text-base">Flashcard Decks ({decks.length})</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              {decks.map((d) => (
                <div key={d.id} className="flex items-center justify-between rounded-lg border p-3">
                  <div>
                    <div className="font-medium text-sm">{d.title}</div>
                    <div className="text-muted-foreground">
                      {d.category} · {d.language} · {d.cards.length} cards ·{" "}
                      <Badge variant="outline">{d.publication_status}</Badge>
                    </div>
                  </div>
                  {canPublish && d.publication_status !== "PUBLISHED" && (
                    <Button
                      size="sm"
                      onClick={() =>
                        void apiClient
                          .adminPublishFlashcardDeck(d.id)
                          .then(loadBulkAndOthers)
                          .then(() => toast({ title: "Deck published", variant: "success" }))
                      }
                    >
                      Publish
                    </Button>
                  )}
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      )}

      {tab === "feedback" && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <MessageSquareWarning className="h-4 w-4" /> Student Content Error & Translation
              Feedback
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            {feedbackItems.length === 0 ? (
              <p className="text-muted-foreground">No content feedback submitted yet.</p>
            ) : (
              feedbackItems.map((fb) => (
                <div key={fb.id} className="space-y-2 rounded-lg border p-3">
                  <div className="flex items-center justify-between">
                    <div className="font-semibold">
                      {fb.feedback_category} · {fb.resource_type}
                    </div>
                    <Badge variant="outline">{fb.resolution_status}</Badge>
                  </div>
                  <p className="text-sm">{fb.description}</p>
                  {fb.supporting_reference && (
                    <div className="text-muted-foreground">Ref: {fb.supporting_reference}</div>
                  )}
                  <div className="flex flex-wrap items-center gap-2">
                    <input
                      value={feedbackResolutionNotes[fb.id] || ""}
                      onChange={(e) =>
                        setFeedbackResolutionNotes((prev) => ({ ...prev, [fb.id]: e.target.value }))
                      }
                      placeholder="Reviewer resolution notes..."
                      className="flex-1 rounded border bg-background px-2 py-1"
                    />
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => void handleResolveFeedback(fb.id, "IN_REVIEW")}
                    >
                      In Review
                    </Button>
                    <Button
                      size="sm"
                      onClick={() => void handleResolveFeedback(fb.id, "RESOLVED")}
                    >
                      Resolve
                    </Button>
                    <Button
                      size="sm"
                      variant="destructive"
                      onClick={() => void handleResolveFeedback(fb.id, "REJECTED")}
                    >
                      Reject
                    </Button>
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
