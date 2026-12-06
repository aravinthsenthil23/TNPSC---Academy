import { useEffect, useState, type FormEvent } from "react";
import { BarChart3, Cpu, Plus, Play, Search, ShieldAlert } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useToast } from "@/contexts/ToastContext";
import { ApiClientError, apiClient } from "@/lib/api-client";
import type { ExamCategory, KnowledgeSearchResponse, RagEvaluationReport } from "@/types";

export function KnowledgePlaygroundPage() {
  const { toast } = useToast();
  const [exams, setExams] = useState<ExamCategory[]>([]);
  const [query, setQuery] = useState("");
  const [mode, setMode] = useState<"hybrid" | "keyword" | "semantic">("hybrid");
  const [language, setLanguage] = useState("");
  const [examCategoryId, setExamCategoryId] = useState("");
  const [includeUnpublished, setIncludeUnpublished] = useState(true);
  const [generateAnswer, setGenerateAnswer] = useState(false);

  const [searching, setSearching] = useState(false);
  const [searchResult, setSearchResult] = useState<KnowledgeSearchResponse | null>(null);

  const [evalQuestion, setEvalQuestion] = useState("");
  const [evalLanguage, setEvalLanguage] = useState("en");
  const [evalKeywords, setEvalKeywords] = useState("");
  const [evalReport, setEvalReport] = useState<RagEvaluationReport | null>(null);
  const [runningEval, setRunningEval] = useState(false);

  useEffect(() => {
    void apiClient
      .adminListExams()
      .then(setExams)
      .catch(() => setExams([]));
  }, []);

  const handleSearch = async (e: FormEvent) => {
    e.preventDefault();
    if (query.trim().length < 2) {
      toast({ variant: "info", title: "Enter at least 2 characters." });
      return;
    }
    setSearching(true);
    try {
      const res = await apiClient.adminSearchPlayground({
        query: query.trim(),
        mode,
        language: language || undefined,
        exam_category_id: examCategoryId || undefined,
        include_unpublished: includeUnpublished,
        generate_grounded_answer: generateAnswer,
        top_k: 8,
      });
      setSearchResult(res);
    } catch (err) {
      toast({
        variant: "error",
        title: "Retrieval playground error",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setSearching(false);
    }
  };

  const handleAddEvalCase = async (e: FormEvent) => {
    e.preventDefault();
    if (evalQuestion.trim().length < 3) return;
    try {
      const keywords = evalKeywords
        .split(",")
        .map((k) => k.trim())
        .filter(Boolean);
      await apiClient.adminCreateRagEvalCase({
        question: evalQuestion.trim(),
        language: evalLanguage,
        expected_keywords: keywords,
      });
      setEvalQuestion("");
      setEvalKeywords("");
      toast({ variant: "success", title: "Evaluation case saved" });
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to save evaluation case",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    }
  };

  const handleRunEval = async () => {
    setRunningEval(true);
    try {
      const rep = await apiClient.adminRunRagEval(5);
      setEvalReport(rep);
    } catch (err) {
      toast({
        variant: "error",
        title: "RAG evaluation failed",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setRunningEval(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">
          AI Knowledge Retrieval Playground &amp; RAG Evaluation
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Inspect hybrid pgvector + keyword retrieval scores, draft vs. published filtering, grounded
          Gemini answer tests, and Recall@K / MRR benchmarks.
        </p>
      </div>

      {/* Retrieval Testing Playground */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Cpu className="h-4 w-4 text-accent" />
            Retrieval Testing Playground
          </CardTitle>
          <CardDescription>
            Students are always restricted to VERIFIED &amp; PUBLISHED records. Enable &quot;Include
            draft / unverified&quot; only when inspecting pending ingestion chunks.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <form onSubmit={(e) => void handleSearch(e)} className="space-y-4">
            <div className="flex flex-col gap-2 sm:flex-row">
              <div className="relative flex-1">
                <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
                <Input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Enter English or Tamil TNPSC query..."
                  className="pl-9"
                />
              </div>
              <Button type="submit" variant="accent" disabled={searching}>
                {searching ? "Retrieving..." : "Run Retrieval Test"}
              </Button>
            </div>

            <div className="grid gap-3 sm:grid-cols-3">
              <select
                aria-label="Exam Category"
                value={examCategoryId}
                onChange={(e) => setExamCategoryId(e.target.value)}
                className="h-9 rounded-md border border-input bg-background px-3 text-sm"
              >
                <option value="">All Examinations</option>
                {exams.map((ex) => (
                  <option key={ex.id} value={ex.id}>
                    {ex.name_en} ({ex.code})
                  </option>
                ))}
              </select>

              <select
                aria-label="Language"
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                className="h-9 rounded-md border border-input bg-background px-3 text-sm"
              >
                <option value="">Auto / All Languages</option>
                <option value="en">English</option>
                <option value="ta">Tamil</option>
              </select>

              <select
                aria-label="Search Mode"
                value={mode}
                onChange={(e) => setMode(e.target.value as "hybrid" | "keyword" | "semantic")}
                className="h-9 rounded-md border border-input bg-background px-3 text-sm"
              >
                <option value="hybrid">Hybrid (pgvector + Trigram)</option>
                <option value="keyword">Keyword / Trigram Only</option>
                <option value="semantic">Semantic Vector Only</option>
              </select>
            </div>

            <div className="flex flex-wrap gap-6 text-sm">
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={includeUnpublished}
                  onChange={(e) => setIncludeUnpublished(e.target.checked)}
                />
                <span>Include unpublished / pending-review documents (Admin inspection)</span>
              </label>

              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={generateAnswer}
                  onChange={(e) => setGenerateAnswer(e.target.checked)}
                />
                <span>Synthesize strictly grounded Gemini response (if key configured)</span>
              </label>
            </div>
          </form>

          {searchResult && (
            <div className="space-y-4 border-t pt-4">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
                <span>
                  Mode: <strong>{searchResult.mode_used}</strong> · Results:{" "}
                  <strong>{searchResult.result_count}</strong> · Detected Language:{" "}
                  <strong>{searchResult.detected_language}</strong>
                </span>
                <span>Response Time: {searchResult.response_time_ms} ms</span>
              </div>

              {searchResult.grounded_answer && (
                <div className="rounded-md border border-accent/25 bg-accent/5 p-3 text-sm">
                  <div className="mb-1 flex items-center gap-2 text-xs font-semibold">
                    <ShieldAlert className="h-3.5 w-3.5 text-accent" />
                    Grounded Synthesis{" "}
                    <Badge variant={searchResult.evidence_supported ? "success" : "warning"}>
                      {searchResult.evidence_supported ? "Cited Excerpts Attached" : "Notice"}
                    </Badge>
                  </div>
                  <p className="whitespace-pre-wrap">{searchResult.grounded_answer}</p>
                </div>
              )}

              <div className="space-y-2">
                {searchResult.results.map((r, idx) => (
                  <div key={r.chunk_id} className="rounded-md border p-3 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="font-semibold">
                        #{idx + 1} · {r.document_title}
                      </div>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <Badge
                          variant={r.publication_status === "PUBLISHED" ? "success" : "warning"}
                        >
                          {r.publication_status}
                        </Badge>
                        <Badge variant="outline">{r.verification_status}</Badge>
                        <span>Page {r.page_number ?? "-"}</span>
                        <span className="font-mono">Score {r.relevance_score.toFixed(4)}</span>
                      </div>
                    </div>
                    <p className="mt-1.5 whitespace-pre-wrap text-muted-foreground">
                      {r.relevant_text}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* RAG Evaluation Benchmark */}
      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle className="flex items-center gap-2 text-base">
              <BarChart3 className="h-4 w-4 text-accent" />
              RAG Evaluation Suite (Recall@5 &amp; MRR)
            </CardTitle>
            <CardDescription>
              Measures published retrieval accuracy over ground-truth Tamil and English test cases.
            </CardDescription>
          </div>
          <Button variant="accent" size="sm" onClick={() => void handleRunEval()} disabled={runningEval}>
            <Play className="h-3.5 w-3.5" />
            {runningEval ? "Evaluating..." : "Run Evaluation"}
          </Button>
        </CardHeader>
        <CardContent className="space-y-4">
          <form onSubmit={(e) => void handleAddEvalCase(e)} className="grid gap-3 md:grid-cols-4">
            <div className="space-y-1 md:col-span-2">
              <Label htmlFor="eval-q">Test Question</Label>
              <Input
                id="eval-q"
                value={evalQuestion}
                onChange={(e) => setEvalQuestion(e.target.value)}
                placeholder="e.g., What is the minimum qualification for TNPSC Group IV?"
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="eval-kw">Expected Keywords (comma-separated)</Label>
              <Input
                id="eval-kw"
                value={evalKeywords}
                onChange={(e) => setEvalKeywords(e.target.value)}
                placeholder="SSLC, VAO, Group IV"
              />
            </div>
            <div className="flex items-end gap-2">
              <select
                aria-label="Case language"
                value={evalLanguage}
                onChange={(e) => setEvalLanguage(e.target.value)}
                className="h-9 rounded-md border border-input bg-background px-2 text-sm"
              >
                <option value="en">EN</option>
                <option value="ta">TA</option>
              </select>
              <Button type="submit" variant="outline" size="sm">
                <Plus className="h-3.5 w-3.5" />
                Add Case
              </Button>
            </div>
          </form>

          {evalReport && (
            <div className="space-y-4 border-t pt-4">
              <div className="grid gap-3 sm:grid-cols-3">
                <div className="rounded-md border p-3">
                  <div className="text-xs text-muted-foreground">Total Test Cases</div>
                  <div className="text-xl font-semibold">{evalReport.total_cases}</div>
                </div>
                <div className="rounded-md border p-3">
                  <div className="text-xs text-muted-foreground">Recall@{evalReport.k}</div>
                  <div className="text-xl font-semibold text-success">
                    {(evalReport.recall_at_k * 100).toFixed(1)}%
                  </div>
                </div>
                <div className="rounded-md border p-3">
                  <div className="text-xs text-muted-foreground">Mean Reciprocal Rank (MRR)</div>
                  <div className="text-xl font-semibold">{evalReport.mrr.toFixed(3)}</div>
                </div>
              </div>

              {evalReport.details.length > 0 && (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Question</TableHead>
                      <TableHead>Lang</TableHead>
                      <TableHead>Rank Found</TableHead>
                      <TableHead>Result</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {evalReport.details.map((d) => (
                      <TableRow key={d.case_id}>
                        <TableCell className="text-xs">{d.question}</TableCell>
                        <TableCell className="text-xs uppercase">{d.language}</TableCell>
                        <TableCell className="font-mono text-xs">
                          {d.rank_found ?? "-"}
                        </TableCell>
                        <TableCell>
                          <Badge variant={d.hit ? "success" : "destructive"}>
                            {d.hit ? "HIT" : "MISS"}
                          </Badge>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
