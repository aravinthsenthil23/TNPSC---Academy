import { useCallback, useEffect, useState } from "react";
import {
  BarChart3,
  Bookmark,
  CheckCircle2,
  CircleAlert,
  ExternalLink,
  FileSpreadsheet,
  Globe2,
  LoaderCircle,
  RefreshCw,
  Search,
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

import { EnterprisePdfViewer } from "@/components/learning/EnterprisePdfViewer";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useToast } from "@/contexts/ToastContext";
import { API_BASE_URL, ApiClientError, apiClient } from "@/lib/api-client";
import type {
  ExamCategory,
  OfficialAnswerKey,
  PreviousYearPaper,
  PYQQuestion,
  PYQTrendsReport,
  QuestionExplanation,
} from "@/types";
import type { DiscoveredDocType, DiscoveredPaperSearch } from "@/services/api/research.api";
import type { TnpscPaperItem, TnpscQuestionItem } from "@/services/api/tnpsc.api";

function getSafeHostname(rawUrl: string): string {
  try {
    return new URL(rawUrl).hostname;
  } catch {
    return rawUrl;
  }
}

function normalizeTnpscOptions(
  options: TnpscQuestionItem["options"]
): Array<{ label: string; text: string }> {
  if (!options) return [];
  const readOptionText = (value: unknown): string => {
    if (typeof value === "string" || typeof value === "number") return String(value);
    if (!value || typeof value !== "object" || Array.isArray(value)) return "";
    const localized = value as Record<string, unknown>;
    for (const key of ["en", "text_en", "text", "ta", "text_ta"]) {
      if (typeof localized[key] === "string" && localized[key].trim()) {
        return localized[key].trim();
      }
    }
    return "";
  };
  if (Array.isArray(options)) {
    return options.map((opt, idx) => ({
      label: String(opt.label ?? opt.option_label ?? String.fromCharCode(65 + idx)),
      text: readOptionText(opt.text ?? opt.text_en ?? opt.text_ta),
    }));
  }
  return Object.entries(options).map(([label, text]) => ({
    label,
    text: readOptionText(text),
  }));
}

export function PreviousYearPapersPage() {
  const { toast } = useToast();
  const [tab, setTab] = useState<"papers" | "discover" | "trends" | "viewer">(() =>
    new URLSearchParams(window.location.search).get("tab") === "discover" ? "discover" : "papers"
  );
  const [exams, setExams] = useState<ExamCategory[]>([]);
  const [papers, setPapers] = useState<PreviousYearPaper[]>([]);
  const [tnpscPapers, setTnpscPapers] = useState<TnpscPaperItem[]>([]);
  const [listLoading, setListLoading] = useState(true);
  const [listError, setListError] = useState<string | null>(null);
  const [trends, setTrends] = useState<PYQTrendsReport | null>(null);

  // Filters
  const [examId, setExamId] = useState("");
  const [yearFilter, setYearFilter] = useState("");
  const [paperType, setPaperType] = useState("");
  const [search, setSearch] = useState("");

  // Selected Paper Split-Screen State
  const [activePaper, setActivePaper] = useState<PreviousYearPaper | null>(null);
  const [activeTnpscPaper, setActiveTnpscPaper] = useState<TnpscPaperItem | null>(null);
  const [tnpscQuestions, setTnpscQuestions] = useState<TnpscQuestionItem[]>([]);
  const [questions, setQuestions] = useState<PYQQuestion[]>([]);
  const [answerKeys, setAnswerKeys] = useState<OfficialAnswerKey[]>([]);
  const [selectedKeyId, setSelectedKeyId] = useState<string>("");
  const [explanations, setExplanations] = useState<Record<string, QuestionExplanation | null>>({});
  const [viewerLoading, setViewerLoading] = useState(false);
  const [discoverQuery, setDiscoverQuery] = useState("Group 4");
  const [discoverYear, setDiscoverYear] = useState("");
  const [discoverDocType, setDiscoverDocType] = useState<DiscoveredDocType>("question_paper");
  const [discovery, setDiscovery] = useState<DiscoveredPaperSearch | null>(null);
  const [discoverLoading, setDiscoverLoading] = useState(false);
  const [discoverError, setDiscoverError] = useState<string | null>(null);

  const loadList = useCallback(async () => {
    setListLoading(true);
    setListError(null);
    const parsedYear = yearFilter ? Number(yearFilter) : undefined;
    const validYear = parsedYear && Number.isFinite(parsedYear) ? parsedYear : undefined;

    const [examsRes, papersRes, tnpscRes] = await Promise.allSettled([
      apiClient.listPublishedExams(),
      apiClient.listPublishedPyqPapers({
        exam_category_id: examId || undefined,
        examination_year: validYear,
        paper_type: paperType || undefined,
        search: search.trim() || undefined,
      }),
      apiClient.listTnpscPapers({
        year: validYear,
      }),
    ]);

    if (examsRes.status === "fulfilled" && Array.isArray(examsRes.value)) {
      setExams(examsRes.value);
    }

    if (papersRes.status === "fulfilled" && Array.isArray(papersRes.value?.items)) {
      setPapers(papersRes.value.items);
    } else {
      setPapers([]);
    }

    if (tnpscRes.status === "fulfilled" && Array.isArray(tnpscRes.value?.items)) {
      const q = search.trim().toLowerCase();
      const filtered = q
        ? tnpscRes.value.items.filter(
            (item) =>
              item.paper_name.toLowerCase().includes(q) ||
              item.exam.toLowerCase().includes(q) ||
              (item.subject_code ?? "").toLowerCase().includes(q)
          )
        : tnpscRes.value.items;
      setTnpscPapers(filtered);
    } else {
      setTnpscPapers([]);
    }

    if (papersRes.status === "rejected" && tnpscRes.status === "rejected") {
      const reason = papersRes.reason;
      const msg =
        reason instanceof ApiClientError
          ? reason.message
          : "Unable to load previous year papers. Verify that the backend API is running.";
      setListError(msg);
      toast({
        variant: "error",
        title: "Failed to load previous year papers",
        description: msg,
      });
    }

    setListLoading(false);
  }, [examId, paperType, search, toast, yearFilter]);

  useEffect(() => {
    void loadList();
  }, [loadList]);

  const loadTrends = useCallback(async () => {
    try {
      setTrends(await apiClient.getPyqTrends(examId || undefined));
    } catch {
      setTrends(null);
    }
  }, [examId]);

  useEffect(() => {
    if (tab === "trends") void loadTrends();
  }, [loadTrends, tab]);

  const openSplitViewer = async (paper: PreviousYearPaper) => {
    setActiveTnpscPaper(null);
    setTnpscQuestions([]);
    setActivePaper(paper);
    setQuestions([]);
    setAnswerKeys([]);
    setSelectedKeyId("");
    setExplanations({});
    setTab("viewer");
    setViewerLoading(true);
    try {
      const [qs, aks] = await Promise.all([
        apiClient.getPublishedPyqQuestions(paper.id),
        apiClient.getPublishedPaperAnswerKeys(paper.id),
      ]);
      setQuestions(qs);
      setAnswerKeys(aks);
      setSelectedKeyId(aks.length > 0 ? aks[0].id : "");
    } catch (err) {
      toast({
        variant: "error",
        title: "Unable to load question paper details",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setViewerLoading(false);
    }
  };

  const openTnpscViewer = async (paper: TnpscPaperItem) => {
    setActivePaper(null);
    setQuestions([]);
    setAnswerKeys([]);
    setSelectedKeyId("");
    setExplanations({});
    setActiveTnpscPaper(paper);
    setTnpscQuestions([]);
    setTab("viewer");
    setViewerLoading(true);
    try {
      const res = await apiClient.listTnpscQuestions({
        exam: paper.exam,
        year: paper.year ?? undefined,
        paper_id: paper.id,
        limit: 100,
      });
      setTnpscQuestions(res.items);
    } catch (err) {
      toast({
        variant: "error",
        title: "Unable to load canonical TNPSC questions",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setViewerLoading(false);
    }
  };

  const toggleExplanation = async (questionId: string) => {
    if (questionId in explanations) {
      const next = { ...explanations };
      delete next[questionId];
      setExplanations(next);
      return;
    }
    try {
      const exp = await apiClient.getPublishedQuestionExplanation(questionId);
      setExplanations((prev) => ({ ...prev, [questionId]: exp }));
    } catch {
      setExplanations((prev) => ({ ...prev, [questionId]: null }));
    }
  };

  const activeKey = answerKeys.find((k) => k.id === selectedKeyId) ?? null;
  const answerByQuestion = new Map(activeKey?.items.map((it) => [it.question_id, it]) ?? []);

  const discoverPapers = async () => {
    const query = discoverQuery.trim();
    if (query.length < 3) {
      setDiscoverError("Enter an examination or paper name with at least three characters.");
      return;
    }
    setDiscoverLoading(true);
    setDiscoverError(null);
    try {
      setDiscovery(
        await apiClient.discoverPreviousPapers(
          query,
          discoverYear ? Number(discoverYear) : undefined,
          discoverDocType
        )
      );
    } catch (err) {
      setDiscoverError(err instanceof ApiClientError ? err.message : "Research services could not be reached.");
    } finally {
      setDiscoverLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b pb-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            Previous Year Question Papers &amp; Official Answer Keys
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Verified TNPSC historical papers with official tentative/final keys, PDF.js reader, and
            topic frequency analytics.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            variant={tab === "papers" ? "accent" : "outline"}
            onClick={() => setTab("papers")}
          >
            <FileSpreadsheet className="h-3.5 w-3.5" />
            Papers Archive
          </Button>
          <Button
            size="sm"
            variant={tab === "discover" ? "accent" : "outline"}
            onClick={() => setTab("discover")}
          >
            <Globe2 className="h-3.5 w-3.5" />
            Discover Official Papers
          </Button>
          <Button
            size="sm"
            variant={tab === "trends" ? "accent" : "outline"}
            onClick={() => setTab("trends")}
          >
            <BarChart3 className="h-3.5 w-3.5" />
            Historical Trends
          </Button>
          {(activePaper || activeTnpscPaper) && (
            <Button
              size="sm"
              variant={tab === "viewer" ? "accent" : "outline"}
              onClick={() => setTab("viewer")}
            >
              Active Paper Viewer
            </Button>
          )}
        </div>
      </div>

      {tab === "papers" && (
        <div className="space-y-4">
          <Card>
            <CardContent className="grid gap-2 pt-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="relative">
                <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-muted-foreground" />
                <Input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search paper title or code..."
                  className="h-9 pl-8 text-xs"
                />
              </div>
              <select
                aria-label="Exam filter"
                value={examId}
                onChange={(e) => setExamId(e.target.value)}
                className="h-9 rounded-md border border-input bg-background px-2 text-xs"
              >
                <option value="">All TNPSC Examinations</option>
                {exams.map((ex) => (
                  <option key={ex.id} value={ex.id}>
                    {ex.name_en} ({ex.code})
                  </option>
                ))}
              </select>
              <Input
                type="number"
                value={yearFilter}
                onChange={(e) => setYearFilter(e.target.value)}
                placeholder="Year (e.g. 2024)"
                className="h-9 text-xs"
              />
              <select
                aria-label="Paper Type filter"
                value={paperType}
                onChange={(e) => setPaperType(e.target.value)}
                className="h-9 rounded-md border border-input bg-background px-2 text-xs"
              >
                <option value="">All Paper Types</option>
                <option value="OBJECTIVE">Objective</option>
                <option value="DESCRIPTIVE">Descriptive</option>
                <option value="PRELIMINARY">Preliminary</option>
                <option value="MAIN">Main</option>
                <option value="LANGUAGE">Language</option>
              </select>
            </CardContent>
          </Card>

          {listError && (
            <div
              role="alert"
              className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-destructive/30 bg-destructive/5 px-4 py-3 text-sm text-destructive"
            >
              <span className="flex items-center gap-2">
                <CircleAlert className="h-4 w-4 shrink-0" />
                {listError}
              </span>
              <Button size="sm" variant="outline" onClick={() => void loadList()}>
                <RefreshCw className="h-3.5 w-3.5" />
                Retry
              </Button>
            </div>
          )}

          {listLoading ? (
            <Card>
              <CardContent className="flex items-center justify-center gap-2 py-10 text-sm text-muted-foreground">
                <LoaderCircle className="h-4 w-4 animate-spin" />
                Loading previous year question papers...
              </CardContent>
            </Card>
          ) : papers.length === 0 && tnpscPapers.length === 0 ? (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">No Published Question Papers</CardTitle>
                <CardDescription>
                  No verified official previous year papers matched your filters yet. You can also
                  search government portals from the <strong>Discover Official Papers</strong> tab
                  or upload a scanned paper in <strong>Scan Practice</strong>.
                </CardDescription>
              </CardHeader>
            </Card>
          ) : (
            <div className="space-y-6">
              {papers.length > 0 && (
                <div className="grid gap-4 md:grid-cols-2">
                  {papers.map((paper) => (
                    <Card key={paper.id}>
                      <CardHeader className="pb-2">
                        <div className="flex items-start justify-between gap-2">
                          <div>
                            <CardTitle className="text-base">{paper.title}</CardTitle>
                            <CardDescription className="text-xs">
                              Year: {paper.examination_year ?? "-"} · Code:{" "}
                              {paper.paper_code ?? "-"} · {paper.paper_type}
                            </CardDescription>
                          </div>
                          <Badge variant="success">{paper.verification_status}</Badge>
                        </div>
                      </CardHeader>
                      <CardContent className="space-y-3 text-xs">
                        <div className="flex flex-wrap gap-1.5">
                          <Badge variant="outline">{paper.language.toUpperCase()}</Badge>
                          <Badge variant="muted">{paper.source_authority}</Badge>
                          {paper.question_count != null && (
                            <Badge variant="accent">{paper.question_count} Questions</Badge>
                          )}
                        </div>
                        <div className="flex flex-wrap gap-2">
                          <Button
                            size="sm"
                            variant="accent"
                            onClick={() => void openSplitViewer(paper)}
                          >
                            Open Question Paper &amp; Key
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() =>
                              void apiClient
                                .createBookmark({
                                  resource_type: "QUESTION_PAPER",
                                  resource_id: paper.id,
                                  title_snapshot: paper.title,
                                })
                                .then(() => toast({ variant: "success", title: "Paper bookmarked" }))
                                .catch(() => toast({ variant: "info", title: "Already bookmarked" }))
                            }
                          >
                            <Bookmark className="h-3.5 w-3.5" />
                          </Button>
                          {paper.source_url && (
                            <a
                              href={paper.source_url}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex h-8 items-center gap-1 rounded border px-2 text-accent hover:underline"
                            >
                              Official Source <ExternalLink className="h-3 w-3" />
                            </a>
                          )}
                        </div>
                      </CardContent>
                    </Card>
                  ))}
                </div>
              )}

              {tnpscPapers.length > 0 && (
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <h2 className="text-sm font-semibold tracking-tight text-foreground">
                      Canonical TNPSC Ingested Bank ({tnpscPapers.length})
                    </h2>
                  </div>
                  <div className="grid gap-4 md:grid-cols-2">
                    {tnpscPapers.map((paper) => (
                      <Card key={paper.id}>
                        <CardHeader className="pb-2">
                          <div className="flex items-start justify-between gap-2">
                            <div>
                              <CardTitle className="text-base">{paper.paper_name}</CardTitle>
                              <CardDescription className="text-xs">
                                {paper.exam} · Year: {paper.year ?? "-"} · Code:{" "}
                                {paper.subject_code ?? "-"}
                              </CardDescription>
                            </div>
                            <Badge variant="outline">{paper.key_status}</Badge>
                          </div>
                        </CardHeader>
                        <CardContent className="space-y-3 text-xs">
                          <div className="flex flex-wrap gap-1.5">
                            <Badge variant="muted">{paper.ingestion_status}</Badge>
                            {paper.chunks.done > 0 && (
                              <Badge variant="success">{paper.chunks.done} chunks ready</Badge>
                            )}
                          </div>
                          <div className="flex flex-wrap gap-2">
                            <Button
                              size="sm"
                              variant="accent"
                              onClick={() => void openTnpscViewer(paper)}
                            >
                              Browse Extracted Questions
                            </Button>
                            {paper.canonical_url && paper.source_type === "user_supplied_ocr" && (
                              <Badge variant="outline">User supplied · OCR review</Badge>
                            )}
                            {paper.canonical_url && paper.source_type !== "user_supplied_ocr" && (
                              <a
                                href={paper.canonical_url}
                                target="_blank"
                                rel="noreferrer"
                                className="inline-flex h-8 items-center gap-1 rounded border px-2 text-accent hover:underline"
                              >
                                {paper.source_type === "user_supplied_ocr" ? "User supplied · OCR review" : "Official Source"} <ExternalLink className="h-3 w-3" />
                              </a>
                            )}
                          </div>
                        </CardContent>
                      </Card>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {tab === "discover" && (
        <div className="space-y-4">
          <Card className="rounded-2xl">
            <CardHeader>
              <CardTitle className="text-base">Search official TNPSC paper sources</CardTitle>
              <CardDescription>
                Search with SearXNG and Degoog. Results are restricted to TNPSC and Tamil Nadu Government domains; Crawl4AI
                reads the top source pages when the research stack is enabled.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="grid gap-2 sm:grid-cols-[1fr_170px_130px_auto]">
                <Input
                  value={discoverQuery}
                  onChange={(event) => setDiscoverQuery(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") void discoverPapers();
                  }}
                  placeholder="Group 1, Group 2, Group 4, Civil..."
                  aria-label="Search official previous year papers"
                />
                <select
                  aria-label="Document type"
                  value={discoverDocType}
                  onChange={(event) => setDiscoverDocType(event.target.value as DiscoveredDocType)}
                  className="h-10 rounded-md border border-input bg-background px-2.5 text-xs"
                >
                  <option value="question_paper">Question Papers</option>
                  <option value="final_key">Final Answer Keys</option>
                  <option value="tentative_key">Tentative Answer Keys</option>
                  <option value="all">All Official Docs</option>
                </select>
                <Input
                  value={discoverYear}
                  onChange={(event) => setDiscoverYear(event.target.value)}
                  type="number"
                  min={1990}
                  max={2100}
                  placeholder="Year (optional)"
                  aria-label="Filter official paper search by year"
                />
                <Button onClick={() => void discoverPapers()} disabled={discoverLoading}>
                  <Search className="h-4 w-4" />
                  {discoverLoading ? "Searching…" : "Search sources"}
                </Button>
              </div>
              {discoverError && (
                <p className="rounded-lg border border-destructive/30 bg-destructive/5 px-3 py-2 text-sm text-destructive" role="alert">
                  {discoverError}
                </p>
              )}
              {discovery && (
                <div className="flex flex-wrap items-center gap-2 border-t pt-3 text-xs text-muted-foreground" aria-live="polite">
                  <span>Search providers:</span>
                  {discovery.providers.map((provider) => <Badge key={provider} variant="outline">{provider}</Badge>)}
                  {discovery.unavailable_providers.map((provider) => (
                    <Badge key={provider} variant="warning">{provider} unavailable</Badge>
                  ))}
                  <span className="sm:ml-auto">
                    {discovery.scrape_status === "complete"
                      ? `Crawl4AI read ${discovery.scraped_count} official pages`
                      : discovery.scrape_status === "crawler_unavailable"
                        ? "Crawl4AI is unavailable; showing indexed result details"
                        : "Official search results"}
                  </span>
                </div>
              )}
            </CardContent>
          </Card>

          {discovery && discovery.results.length === 0 && (
            <Card className="rounded-2xl">
              <CardContent className="py-10 text-center">
                <Globe2 className="mx-auto h-8 w-8 text-muted-foreground/60" />
                {discovery.providers.length === 0 && discovery.unavailable_providers.length > 0 ? (
                  <>
                    <p className="mt-3 text-sm font-medium">Research search services are offline</p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      Could not reach {discovery.unavailable_providers.join(" or ")}. Start the
                      research stack with <code>docker compose --profile research up -d</code>, then
                      retry.
                    </p>
                  </>
                ) : (
                  <>
                    <p className="mt-3 text-sm font-medium">No official paper sources found</p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      Try a broader query (for example &ldquo;Group 4&rdquo; or &ldquo;Group 2&rdquo;)
                      or remove the year filter.
                    </p>
                  </>
                )}
              </CardContent>
            </Card>
          )}

          <div className="grid gap-3 lg:grid-cols-2">
            {discovery?.results.map((result) => (
              <Card key={result.url} className="rounded-2xl">
                <CardHeader className="pb-2">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <CardTitle className="text-sm leading-5">{result.title}</CardTitle>
                      <CardDescription className="mt-1 break-all text-[11px]">{getSafeHostname(result.url)}</CardDescription>
                    </div>
                    <Badge variant="success">Official domain</Badge>
                  </div>
                </CardHeader>
                <CardContent className="space-y-3 text-xs">
                  <div className="flex flex-wrap gap-1.5">
                    {result.pdf_candidate && <Badge variant="accent">PDF paper</Badge>}
                    {result.engines.map((engine) => <Badge key={engine} variant="outline">{engine}</Badge>)}
                  </div>
                  <p className="leading-5 text-muted-foreground">{result.scraped_excerpt || result.snippet || "No preview text was provided by the source."}</p>
                  <a
                    href={result.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex h-8 items-center gap-1.5 rounded-md border px-2.5 font-medium text-primary hover:bg-muted"
                  >
                    Open official source <ExternalLink className="h-3.5 w-3.5" />
                  </a>
                </CardContent>
              </Card>
            ))}
          </div>
        </div>
      )}

      {tab === "viewer" && activePaper && (
        <div className="grid gap-6 lg:grid-cols-12">
          {/* Left: Enterprise PDF.js Viewer */}
          <div className="lg:col-span-6">
            {activePaper.source_document_id ? (
              <EnterprisePdfViewer
                pdfUrl={`${API_BASE_URL}/previous-papers/${activePaper.id}/preview`}
                downloadUrl={`${API_BASE_URL}/previous-papers/${activePaper.id}/download`}
                title={activePaper.title}
                sourceUrl={activePaper.source_url}
                onBookmarkPage={(pg) =>
                  void apiClient
                    .createBookmark({
                      resource_type: "PDF_PAGE",
                      resource_id: `${activePaper.id}:p${pg}`,
                      title_snapshot: `${activePaper.title} (Page ${pg})`,
                    })
                    .then(() => toast({ variant: "success", title: `Bookmarked page ${pg}` }))
                }
              />
            ) : (
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Original PDF Unavailable</CardTitle>
                  <CardDescription>
                    This question paper entry does not have an attached original PDF file yet.
                  </CardDescription>
                </CardHeader>
              </Card>
            )}
          </div>

          {/* Right: Extracted Questions, Official Answer Keys & Published Explanations */}
          <div className="space-y-4 lg:col-span-6">
            <Card>
              <CardHeader className="pb-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <CardTitle className="text-base">
                    Solved Questions ({questions.length})
                  </CardTitle>
                  {answerKeys.length > 0 ? (
                    <select
                      aria-label="Answer Key Version"
                      value={selectedKeyId}
                      onChange={(e) => setSelectedKeyId(e.target.value)}
                      className="h-8 rounded border bg-background px-2 text-xs"
                    >
                      {answerKeys.map((ak) => (
                        <option key={ak.id} value={ak.id}>
                          {ak.answer_key_type} (v{ak.version_number})
                        </option>
                      ))}
                    </select>
                  ) : (
                    <Badge variant="warning">Answer Key Unavailable</Badge>
                  )}
                </div>
                <CardDescription className="text-xs">
                  Tentative and final official answer keys are tracked separately for verification.
                </CardDescription>
              </CardHeader>
              <CardContent className="max-h-[68vh] space-y-3 overflow-y-auto text-xs">
                {viewerLoading ? (
                  <div className="flex items-center justify-center gap-2 py-8 text-muted-foreground">
                    <LoaderCircle className="h-4 w-4 animate-spin" />
                    Loading questions and answer keys...
                  </div>
                ) : questions.length === 0 ? (
                  <p className="text-muted-foreground">
                    No structured questions have been extracted for this paper yet.
                  </p>
                ) : (
                  questions.map((q) => {
                    const akItem = answerByQuestion.get(q.id);
                    const exp = explanations[q.id];
                    return (
                      <div key={q.id} className="rounded-md border p-3">
                        <div className="mb-1 flex flex-wrap items-center justify-between gap-1">
                          <span className="font-semibold">
                            Q{q.original_question_number}. ({q.question_type})
                          </span>
                          <div className="flex items-center gap-1.5">
                            {akItem?.is_cancelled ? (
                              <Badge variant="destructive">Cancelled by Key</Badge>
                            ) : akItem && akItem.accepted_options.length > 0 ? (
                              <Badge variant="success">
                                <CheckCircle2 className="mr-1 h-3 w-3" />
                                Key ({activeKey?.answer_key_type}):{" "}
                                {akItem.accepted_options.join(", ")}
                              </Badge>
                            ) : null}
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => void toggleExplanation(q.id)}
                            >
                              {q.id in explanations ? "Hide Explanation" : "Explanation"}
                            </Button>
                          </div>
                        </div>

                        {q.question_text_en && <p className="text-sm">{q.question_text_en}</p>}
                        {q.question_text_ta && (
                          <p className="mt-1 text-sm text-muted-foreground">{q.question_text_ta}</p>
                        )}

                        {q.options.length > 0 && (
                          <ul className="mt-2 space-y-1">
                            {q.options.map((opt) => (
                              <li key={opt.id} className="rounded bg-muted/40 px-2 py-1">
                                <strong>({opt.option_label})</strong>{" "}
                                {opt.option_text_en ?? opt.option_text_ta}
                              </li>
                            ))}
                          </ul>
                        )}

                        {q.id in explanations && (
                          <div className="mt-2 rounded border border-accent/25 bg-accent/5 p-2.5">
                            {exp ? (
                              <>
                                <div className="mb-1 flex items-center gap-1.5 font-semibold">
                                  <span>Explanation</span>
                                  <Badge variant="outline">
                                    {exp.is_official_model_answer
                                      ? "Official Answer"
                                      : "Educational Guide"}
                                  </Badge>
                                </div>
                                <p>{exp.explanation_en}</p>
                                {exp.explanation_ta && (
                                  <p className="mt-1 text-muted-foreground">{exp.explanation_ta}</p>
                                )}
                              </>
                            ) : (
                              <span className="text-muted-foreground">
                                No published explanation available for this question yet.
                              </span>
                            )}
                          </div>
                        )}
                      </div>
                    );
                  })
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      )}

      {tab === "viewer" && activeTnpscPaper && (
        <Card className="rounded-2xl">
          <CardHeader className="pb-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle className="text-base">{activeTnpscPaper.paper_name}</CardTitle>
                <CardDescription className="text-xs">
                  {activeTnpscPaper.exam} · Year: {activeTnpscPaper.year ?? "-"} · Key status:{" "}
                  {activeTnpscPaper.key_status}
                </CardDescription>
              </div>
              <Button size="sm" variant="outline" onClick={() => setTab("papers")}>
                Back to Papers Archive
              </Button>
            </div>
          </CardHeader>
          <CardContent className="max-h-[70vh] space-y-3 overflow-y-auto text-xs">
            {viewerLoading ? (
              <div className="flex items-center justify-center gap-2 py-8 text-muted-foreground">
                <LoaderCircle className="h-4 w-4 animate-spin" />
                Loading canonical questions...
              </div>
            ) : tnpscQuestions.length === 0 ? (
              <p className="text-muted-foreground">
                {activeTnpscPaper?.source_type === "user_supplied_ocr"
                  ? "Question records were imported for this paper, but they are not yet available in the public question list."
                  : "No extracted questions are available for this paper yet."}
              </p>
            ) : (
              tnpscQuestions.map((q, idx) => (
                <div key={q.id} className="rounded-md border p-3">
                  <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold">Q{idx + 1}.</span>
                    <div className="flex flex-wrap gap-1.5">
                      {q.needs_review && <Badge variant="warning">OCR review needed</Badge>}
                      {q.correct_option && (
                        <Badge variant="success">
                          <CheckCircle2 className="mr-1 h-3 w-3" />
                          Answer: {q.correct_option}
                        </Badge>
                      )}
                      <Badge variant="outline">{q.key_status}</Badge>
                    </div>
                  </div>
                  {q.question_en && <p className="text-sm">{q.question_en}</p>}
                  {q.question_ta && (
                    <p className="mt-1 text-sm text-muted-foreground">{q.question_ta}</p>
                  )}
                  {q.needs_review && (
                    <p className="mt-2 text-xs text-amber-700 dark:text-amber-300">
                      OCR wording or options are unverified. This question is excluded from scored mock tests until reviewed.
                    </p>
                  )}
                  {normalizeTnpscOptions(q.options).length > 0 && (
                    <ul className="mt-2 space-y-1">
                      {normalizeTnpscOptions(q.options).map((opt) => (
                        <li key={opt.label} className="rounded bg-muted/40 px-2 py-1">
                          <strong>({opt.label})</strong> {opt.text}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              ))
            )}
          </CardContent>
        </Card>
      )}

      {tab === "trends" && trends && (
        <div className="space-y-6">
          <div className="rounded-md border border-accent/25 bg-accent/5 p-3 text-xs text-muted-foreground">
            <strong>Historical Scope:</strong> {trends.methodology_note} Indexed:{" "}
            {trends.total_indexed_papers} papers, {trends.total_verified_questions} verified
            questions.
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Questions by Examination Year</CardTitle>
              </CardHeader>
              <CardContent className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={trends.by_year}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis dataKey="year" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#4F46E5" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">Questions by Subject</CardTitle>
              </CardHeader>
              <CardContent className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={trends.by_subject}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis dataKey="subject" tick={{ fontSize: 10 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#059669" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Verified Topic Frequency Insights</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              {trends.topic_frequency.length === 0 ? (
                <p className="text-muted-foreground">
                  No syllabus-mapped historical questions indexed yet.
                </p>
              ) : (
                trends.topic_frequency.map((tf) => (
                  <div key={tf.topic_id} className="rounded border p-2.5">
                    <div className="font-semibold">{tf.topic_title}</div>
                    <div className="text-muted-foreground">{tf.insight}</div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}

