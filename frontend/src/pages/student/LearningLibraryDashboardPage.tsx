import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  BookMarked,
  BookOpen,
  Clock,
  FileSpreadsheet,
  Layers,
  Search,
  Sparkles,
} from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/contexts/ToastContext";
import { ApiClientError, apiClient } from "@/lib/api-client";
import { StudentKnowledgeSearchPage } from "@/pages/student/StudentKnowledgeSearchPage";
import type {
  ExamCategory,
  LearningContentCategory,
  StudentLearningDashboard,
  StudyMaterialSummary,
  UnifiedLearningSearchResult,
} from "@/types";

export function LearningLibraryDashboardPage() {
  const { i18n } = useTranslation();
  const navigate = useNavigate();
  const { toast } = useToast();
  const isTamil = i18n.language === "ta";

  const [tab, setTab] = useState<"hub" | "browse" | "kb-search">("hub");
  const [dashboard, setDashboard] = useState<StudentLearningDashboard | null>(null);
  const [categories, setCategories] = useState<LearningContentCategory[]>([]);
  const [exams, setExams] = useState<ExamCategory[]>([]);
  const [materials, setMaterials] = useState<StudyMaterialSummary[]>([]);
  const [loading, setLoading] = useState(true);

  // Filters
  const [filterSubject, setFilterSubject] = useState("");
  const [filterType, setFilterType] = useState("");
  const [filterDifficulty, setFilterDifficulty] = useState("");
  const [filterLang, setFilterLang] = useState("");
  const [searchText, setSearchText] = useState("");

  // Unified global learning search
  const [globalQuery, setGlobalQuery] = useState("");
  const [globalExamId, setGlobalExamId] = useState("");
  const [searching, setSearching] = useState(false);
  const [globalResult, setGlobalResult] = useState<UnifiedLearningSearchResult | null>(null);

  const loadHub = useCallback(async () => {
    setLoading(true);
    try {
      const [dash, cats, examList, matList] = await Promise.all([
        apiClient.getStudentLearningDashboard(),
        apiClient.listLearningCategories(),
        apiClient.listPublishedExams(),
        apiClient.listPublishedStudyMaterials({ limit: 50 }),
      ]);
      setDashboard(dash);
      setCategories(cats);
      setExams(examList);
      setMaterials(matList.items);
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to load learning library",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    void loadHub();
  }, [loadHub]);

  const loadFilteredMaterials = useCallback(async () => {
    try {
      const res = await apiClient.listPublishedStudyMaterials({
        subject_id: filterSubject || undefined,
        content_type: filterType || undefined,
        difficulty_level: filterDifficulty || undefined,
        language: filterLang || undefined,
        search: searchText.trim() || undefined,
        limit: 50,
      });
      setMaterials(res.items);
    } catch {
      setMaterials([]);
    }
  }, [filterDifficulty, filterLang, filterSubject, filterType, searchText]);

  useEffect(() => {
    if (tab === "browse") void loadFilteredMaterials();
  }, [loadFilteredMaterials, tab]);

  const handleUnifiedSearch = async (e: FormEvent) => {
    e.preventDefault();
    if (globalQuery.trim().length < 2) {
      toast({ variant: "info", title: "Enter at least 2 characters to search." });
      return;
    }
    setSearching(true);
    try {
      const res = await apiClient.unifiedLearningSearch({
        query: globalQuery.trim(),
        exam_category_id: globalExamId || undefined,
      });
      setGlobalResult(res);
    } catch (err) {
      toast({
        variant: "error",
        title: "Search failed",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setSearching(false);
    }
  };

  if (loading && !dashboard) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-9 w-72" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-28" />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b pb-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            {isTamil ? "TNPSC டிஜிட்டல் கற்றல் நூலகம்" : "Digital Learning Library & Study Materials"}
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {isTamil
              ? "பாடத்திட்ட அடிப்படையிலான பாடக் குறிப்புகள், விரைவுத் திருப்புதல், வினாத்தாள்கள் மற்றும் நினைவூட்டல் அட்டைகள்."
              : "Syllabus-aligned Tamil and English study notes, revision guides, verified knowledge search, and reading progress."}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant={tab === "hub" ? "accent" : "outline"} onClick={() => setTab("hub")}>
            <Layers className="h-3.5 w-3.5" />
            Learning Hub
          </Button>
          <Button
            size="sm"
            variant={tab === "browse" ? "accent" : "outline"}
            onClick={() => setTab("browse")}
          >
            <BookOpen className="h-3.5 w-3.5" />
            Browse Study Materials ({materials.length})
          </Button>
          <Button
            size="sm"
            variant={tab === "kb-search" ? "accent" : "outline"}
            onClick={() => setTab("kb-search")}
          >
            <Search className="h-3.5 w-3.5" />
            Official Document Search
          </Button>
        </div>
      </div>

      {tab === "kb-search" && <StudentKnowledgeSearchPage />}

      {tab === "hub" && dashboard && (
        <div className="space-y-6">
          {/* Unified Search across Materials, PYQs, Questions, Flashcards & Official Docs */}
          <Card>
            <CardContent className="pt-5">
              <form onSubmit={(e) => void handleUnifiedSearch(e)} className="flex flex-col gap-2 sm:flex-row">
                <div className="relative flex-1">
                  <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
                  <Input
                    value={globalQuery}
                    onChange={(e) => setGlobalQuery(e.target.value)}
                    placeholder={
                      isTamil
                        ? "பாடக் குறிப்புகள், வினாத்தாள்கள், நினைவூட்டல் அட்டைகளில் தேடுக..."
                        : "Search published notes, previous year questions, flashcards, or official TNPSC sources..."
                    }
                    className="pl-9"
                  />
                </div>
                <select
                  aria-label="Filter examination"
                  value={globalExamId}
                  onChange={(e) => setGlobalExamId(e.target.value)}
                  className="h-9 rounded-md border border-input bg-background px-3 text-sm"
                >
                  <option value="">All Examinations</option>
                  {exams.map((ex) => (
                    <option key={ex.id} value={ex.id}>
                      {ex.code}
                    </option>
                  ))}
                </select>
                <Button type="submit" variant="accent" disabled={searching}>
                  {searching ? "Searching..." : "Search Library"}
                </Button>
              </form>

              {globalResult && (
                <div className="mt-4 grid gap-4 border-t pt-4 md:grid-cols-2 lg:grid-cols-4">
                  <div className="space-y-1.5 text-xs">
                    <div className="font-semibold">
                      Study Materials ({globalResult.study_materials.length})
                    </div>
                    {globalResult.study_materials.map((m) => (
                      <Link
                        key={m.id}
                        to={`/dashboard/study-materials/${m.id}`}
                        className="block rounded border p-2 hover:bg-secondary/60"
                      >
                        {isTamil && m.title_ta ? m.title_ta : m.title_en}
                      </Link>
                    ))}
                  </div>
                  <div className="space-y-1.5 text-xs">
                    <div className="font-semibold">
                      PYQ Papers ({globalResult.previous_year_papers.length}) &amp; Questions (
                      {globalResult.previous_year_questions.length})
                    </div>
                    {globalResult.previous_year_papers.map((p) => (
                      <Link
                        key={p.id}
                        to={`/dashboard/previous-year-papers?paper=${p.id}`}
                        className="block rounded border p-2 hover:bg-secondary/60"
                      >
                        {p.title} ({p.examination_year ?? "-"})
                      </Link>
                    ))}
                  </div>
                  <div className="space-y-1.5 text-xs">
                    <div className="font-semibold">
                      Flashcard Decks ({globalResult.flashcard_decks.length})
                    </div>
                    {globalResult.flashcard_decks.map((d) => (
                      <Link
                        key={d.id}
                        to="/dashboard/bookmarks?tab=flashcards"
                        className="block rounded border p-2 hover:bg-secondary/60"
                      >
                        {d.title}
                      </Link>
                    ))}
                  </div>
                  <div className="space-y-1.5 text-xs">
                    <div className="font-semibold">
                      Official Sources ({globalResult.reference_documents.length})
                    </div>
                    {globalResult.reference_documents.slice(0, 3).map((r) => (
                      <div key={r.chunk_id} className="rounded border p-2">
                        <div className="font-medium">{r.document_title}</div>
                        <div className="line-clamp-2 text-muted-foreground">{r.relevant_text}</div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Real DB Summary Cards */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-1.5">
                <CardDescription className="text-xs">Previous Year Papers</CardDescription>
                <FileSpreadsheet className="h-4 w-4 text-accent" />
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-semibold">
                  {dashboard.published_pyq_papers_count}
                </div>
                <Link
                  to="/dashboard/previous-year-papers"
                  className="text-xs text-accent hover:underline"
                >
                  Open PYQ Archive &rarr;
                </Link>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-1.5">
                <CardDescription className="text-xs">Flashcard Decks</CardDescription>
                <Sparkles className="h-4 w-4 text-accent" />
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-semibold">
                  {dashboard.published_flashcard_decks_count}
                </div>
                <Link
                  to="/dashboard/bookmarks?tab=flashcards"
                  className="text-xs text-accent hover:underline"
                >
                  Study Flashcards &rarr;
                </Link>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-1.5">
                <CardDescription className="text-xs">Saved Bookmarks</CardDescription>
                <BookMarked className="h-4 w-4 text-success" />
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-semibold">{dashboard.saved_bookmarks_count}</div>
                <Link to="/dashboard/bookmarks" className="text-xs text-accent hover:underline">
                  Bookmarks &amp; Private Notes &rarr;
                </Link>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-1.5">
                <CardDescription className="text-xs">Reading History</CardDescription>
                <Clock className="h-4 w-4 text-muted-foreground" />
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-semibold">{dashboard.reading_history_count}</div>
                <span className="text-xs text-muted-foreground">
                  Tracked active sessions
                </span>
              </CardContent>
            </Card>
          </div>

          {/* Continue Learning & Quick Revision */}
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Continue Learning</CardTitle>
                <CardDescription>Resume materials currently marked in progress.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-2 text-xs">
                {dashboard.continue_learning.length === 0 ? (
                  <p className="text-muted-foreground">
                    No active reading items yet. Open any study material below to begin.
                  </p>
                ) : (
                  dashboard.continue_learning.map((item) => (
                    <div
                      key={item.resource_id}
                      className="flex items-center justify-between rounded border p-2.5"
                    >
                      <div>
                        <div className="font-medium">{item.title_en}</div>
                        <div className="text-muted-foreground">
                          Active reading: {Math.round(item.active_reading_seconds / 60)} min
                        </div>
                      </div>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => navigate(`/dashboard/study-materials/${item.resource_id}`)}
                      >
                        Resume
                      </Button>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">Quick Revision &amp; Recently Added</CardTitle>
                <CardDescription>High-yield published summaries and new releases.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-2 text-xs">
                {dashboard.recently_added.length === 0 ? (
                  <p className="text-muted-foreground">
                    No published study materials available yet.
                  </p>
                ) : (
                  dashboard.recently_added.map((m) => (
                    <Link
                      key={m.id}
                      to={`/dashboard/study-materials/${m.id}`}
                      className="flex items-center justify-between rounded border p-2.5 hover:bg-secondary/50"
                    >
                      <span className="font-medium">
                        {isTamil && m.title_ta ? m.title_ta : m.title_en}
                      </span>
                      <div className="flex gap-1.5">
                        <Badge variant="outline">{m.content_type}</Badge>
                        <Badge variant="muted">{m.language.toUpperCase()}</Badge>
                      </div>
                    </Link>
                  ))
                )}
              </CardContent>
            </Card>
          </div>

          {/* Browse by Subject Cards (100% Real DB Counts) */}
          <div>
            <h2 className="mb-3 text-lg font-semibold">Browse by Subject</h2>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {dashboard.subject_cards.map((sc) => (
                <Card key={sc.subject_id}>
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-semibold">
                      {isTamil ? sc.name_ta : sc.name_en}
                    </CardTitle>
                    <CardDescription className="text-xs">
                      {isTamil ? sc.name_en : sc.name_ta} · {sc.subject_code}
                    </CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-2 text-xs">
                    <div className="grid grid-cols-2 gap-1 text-muted-foreground">
                      <span>Units: {sc.total_units}</span>
                      <span>Topics: {sc.total_topics}</span>
                      <span>Materials: {sc.published_materials}</span>
                      <span>Completed: {sc.completed_topics}</span>
                    </div>
                    <div className="h-1.5 w-full overflow-hidden rounded-full bg-muted">
                      <div
                        className="h-full bg-accent"
                        style={{ width: `${Math.min(100, sc.progress_percentage)}%` }}
                      />
                    </div>
                    <div className="flex items-center justify-between pt-1">
                      <span className="text-muted-foreground">{sc.progress_percentage}% complete</span>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => {
                          setFilterSubject(sc.subject_id);
                          setTab("browse");
                        }}
                      >
                        Browse
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          </div>
        </div>
      )}

      {tab === "browse" && (
        <div className="space-y-4">
          <Card>
            <CardContent className="grid gap-2 pt-4 sm:grid-cols-2 lg:grid-cols-5">
              <Input
                value={searchText}
                onChange={(e) => setSearchText(e.target.value)}
                placeholder="Search title..."
                className="h-9 text-xs"
              />
              <select
                aria-label="Filter Subject"
                value={filterSubject}
                onChange={(e) => setFilterSubject(e.target.value)}
                className="h-9 rounded-md border border-input bg-background px-2 text-xs"
              >
                <option value="">All Subjects</option>
                {(dashboard?.subject_cards ?? []).map((s) => (
                  <option key={s.subject_id} value={s.subject_id}>
                    {isTamil ? s.name_ta : s.name_en}
                  </option>
                ))}
              </select>
              <select
                aria-label="Filter Content Type"
                value={filterType}
                onChange={(e) => setFilterType(e.target.value)}
                className="h-9 rounded-md border border-input bg-background px-2 text-xs"
              >
                <option value="">All Categories</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.code}>
                    {isTamil ? c.name_ta : c.name_en}
                  </option>
                ))}
              </select>
              <select
                aria-label="Filter Difficulty"
                value={filterDifficulty}
                onChange={(e) => setFilterDifficulty(e.target.value)}
                className="h-9 rounded-md border border-input bg-background px-2 text-xs"
              >
                <option value="">All Difficulties</option>
                <option value="BEGINNER">Beginner</option>
                <option value="STANDARD">Standard</option>
                <option value="ADVANCED">Advanced</option>
              </select>
              <select
                aria-label="Filter Language"
                value={filterLang}
                onChange={(e) => setFilterLang(e.target.value)}
                className="h-9 rounded-md border border-input bg-background px-2 text-xs"
              >
                <option value="">All Languages</option>
                <option value="en">English</option>
                <option value="ta">Tamil</option>
                <option value="both">Bilingual</option>
              </select>
            </CardContent>
          </Card>

          {materials.length === 0 ? (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">No Published Study Materials</CardTitle>
                <CardDescription>
                  No published materials matched your selected filters.
                </CardDescription>
              </CardHeader>
            </Card>
          ) : (
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {materials.map((mat) => (
                <Card key={mat.id} className="flex flex-col justify-between">
                  <CardHeader>
                    <CardTitle className="text-base">
                      {isTamil && mat.title_ta ? mat.title_ta : mat.title_en}
                    </CardTitle>
                    {mat.title_ta && (
                      <CardDescription className="text-xs">
                        {isTamil ? mat.title_en : mat.title_ta}
                      </CardDescription>
                    )}
                  </CardHeader>
                  <CardContent className="space-y-3 text-xs">
                    <div className="flex flex-wrap gap-1.5">
                      <Badge variant="outline">{mat.content_type}</Badge>
                      <Badge variant="muted">{mat.difficulty_level}</Badge>
                      <Badge variant="accent">{mat.language.toUpperCase()}</Badge>
                    </div>
                    <Button
                      size="sm"
                      variant="accent"
                      className="w-full"
                      onClick={() => navigate(`/dashboard/study-materials/${mat.id}`)}
                    >
                      Open in Study Reader
                    </Button>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

