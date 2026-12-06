import { useCallback, useEffect, useState } from "react";
import {
  BarChart3,
  Bookmark,
  CheckCircle2,
  ExternalLink,
  FileSpreadsheet,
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

export function PreviousYearPapersPage() {
  const { toast } = useToast();
  const [tab, setTab] = useState<"papers" | "trends" | "viewer">("papers");
  const [exams, setExams] = useState<ExamCategory[]>([]);
  const [papers, setPapers] = useState<PreviousYearPaper[]>([]);
  const [trends, setTrends] = useState<PYQTrendsReport | null>(null);

  // Filters
  const [examId, setExamId] = useState("");
  const [yearFilter, setYearFilter] = useState("");
  const [paperType, setPaperType] = useState("");
  const [search, setSearch] = useState("");

  // Selected Paper Split-Screen State
  const [activePaper, setActivePaper] = useState<PreviousYearPaper | null>(null);
  const [questions, setQuestions] = useState<PYQQuestion[]>([]);
  const [answerKeys, setAnswerKeys] = useState<OfficialAnswerKey[]>([]);
  const [selectedKeyId, setSelectedKeyId] = useState<string>("");
  const [explanations, setExplanations] = useState<Record<string, QuestionExplanation | null>>({});

  const loadList = useCallback(async () => {
    try {
      const [exList, pypRes] = await Promise.all([
        apiClient.listPublishedExams(),
        apiClient.listPublishedPyqPapers({
          exam_category_id: examId || undefined,
          examination_year: yearFilter ? Number(yearFilter) : undefined,
          paper_type: paperType || undefined,
          search: search.trim() || undefined,
        }),
      ]);
      setExams(exList);
      setPapers(pypRes.items);
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to load previous year papers",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    }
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
    setActivePaper(paper);
    setTab("viewer");
    try {
      const [qs, aks] = await Promise.all([
        apiClient.getPublishedPyqQuestions(paper.id),
        apiClient.getPublishedPaperAnswerKeys(paper.id),
      ]);
      setQuestions(qs);
      setAnswerKeys(aks);
      if (aks.length > 0) setSelectedKeyId(aks[0].id);
    } catch (err) {
      toast({
        variant: "error",
        title: "Unable to load question paper details",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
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
            variant={tab === "trends" ? "accent" : "outline"}
            onClick={() => setTab("trends")}
          >
            <BarChart3 className="h-3.5 w-3.5" />
            Historical Trends
          </Button>
          {activePaper && (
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

          {papers.length === 0 ? (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">No Published Question Papers</CardTitle>
                <CardDescription>
                  No verified official previous year papers matched your filters yet.
                </CardDescription>
              </CardHeader>
            </Card>
          ) : (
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
                  Tentative and final keys are tracked separately. Future Phase 5 will enable
                  attempting this paper as a timed mock test.
                </CardDescription>
              </CardHeader>
              <CardContent className="max-h-[68vh] space-y-3 overflow-y-auto text-xs">
                {questions.length === 0 ? (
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

