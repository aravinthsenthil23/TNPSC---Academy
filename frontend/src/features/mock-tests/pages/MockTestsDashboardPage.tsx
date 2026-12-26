import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Award,
  Clock,
  FileText,
  Globe2,
  History,
  Play,
  Plus,
  Search,
  Sparkles,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useToast } from "@/contexts/ToastContext";
import { apiClient, ApiClientError } from "@/lib/api-client";
import type { ExamCategory, ExamResultSummary, StudentMockTestSummary } from "@/types";

export function MockTestsDashboardPage() {
  const navigate = useNavigate();
  const { toast } = useToast();

  const [tab, setTab] = useState<"discover" | "history" | "custom">("custom");
  const [error, setError] = useState<string | null>(null);
  const [eligibleCount, setEligibleCount] = useState(0);
  const requestId = useRef(0);
  const [loading, setLoading] = useState(true);
  const [tests, setTests] = useState<StudentMockTestSummary[]>([]);
  const [results, setResults] = useState<ExamResultSummary[]>([]);
  const [exams, setExams] = useState<ExamCategory[]>([]);

  // Filters
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [examFilter, setExamFilter] = useState("");

  // Custom Practice
  const [customExamId, setCustomExamId] = useState("");
  const [customCount, setCustomCount] = useState("10");
  const [customDuration, setCustomDuration] = useState("20");
  const [customDiff, setCustomDiff] = useState("");
  const [creatingCustom, setCreatingCustom] = useState(false);

  const loadData = useCallback(async () => {
    const currentRequest = ++requestId.current;
    setLoading(true);
    setError(null);
    try {
      const [tList, rList, exList, pool] = await Promise.all([
        apiClient.listStudentTests({
          test_type: typeFilter || undefined,
          exam_category_id: examFilter || undefined,
          search: search || undefined,
        }),
        apiClient.listMyResults(),
        apiClient.listPublishedExams(),
        apiClient.getPracticePool(),
      ]);
      if (currentRequest !== requestId.current) return;
      setTests(tList);
      setResults(rList);
      setExams(exList);
      setEligibleCount(pool.eligible_questions);
    } catch (err) {
      if (currentRequest !== requestId.current) return;
      setError(err instanceof ApiClientError ? err.message : "We couldn't load your tests. Please try again.");
      toast({
        title: "Could not load Mock Tests",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      if (currentRequest === requestId.current) setLoading(false);
    }
  }, [typeFilter, examFilter, search, toast]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleStartCustomPractice = async () => {
    if (creatingCustom) return;
    const count = Number(customCount);
    const duration = Number(customDuration);
    if (!Number.isInteger(count) || count < 1 || count > 100 || !Number.isInteger(duration) || duration < 5 || duration > 180) {
      toast({ title: "Choose 1–100 questions and 5–180 minutes.", variant: "error" });
      return;
    }
    setCreatingCustom(true);
    try {
      const created = await apiClient.createCustomPracticeTest({
        previous_year_only: true,
        exam_category_id: customExamId || undefined,
        question_count: count,
        difficulty_level: customDiff || undefined,
        duration_minutes: duration,
      });
      toast({ title: `Created ${created.title_en}`, variant: "success" });
      navigate(`/dashboard/mock-tests/${created.id}/instructions`);
    } catch (err) {
      toast({
        title: "Could not assemble custom test",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setCreatingCustom(false);
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <section className="rounded-2xl border bg-gradient-to-br from-primary/10 via-background to-accent/10 p-6 sm:p-8">
        <Badge variant="outline">PREVIOUS YEAR PRACTICE</Badge>
        <h1 className="mt-4 text-3xl font-semibold tracking-tight sm:text-4xl">Practice with purpose.</h1>
        <p className="mt-3 max-w-2xl text-sm leading-6 text-muted-foreground">Build confidence with reviewed TNPSC questions, timed sessions, and a detailed review after submission. Work through the topics that need your attention.</p>
        <Button className="mt-4" variant="outline" onClick={() => navigate("/dashboard/previous-year-papers?tab=discover")}>
          <Globe2 className="mr-2 h-4 w-4" /> Research official TNPSC papers
        </Button>
        <div className="mt-6 grid gap-3 sm:grid-cols-3">
          {[{ label: "Reviewed previous-year questions", value: loading ? "…" : eligibleCount }, { label: "Published tests", value: loading ? "…" : tests.length }, { label: "Completed attempts", value: loading ? "…" : results.length }].map(item => (
            <div key={item.label} className="rounded-xl border bg-background/80 p-4"><p className="text-2xl font-semibold">{item.value}</p><p className="mt-1 text-xs text-muted-foreground">{item.label}</p></div>
          ))}
        </div>
      </section>
      {error && <div role="alert" className="rounded-lg border border-destructive/40 p-4 text-sm">{error}<Button variant="outline" size="sm" className="ml-3" onClick={() => void loadData()}>Try again</Button></div>}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold tracking-tight">Your practice space</h2>
          <p className="text-sm text-muted-foreground">
            Prepare a session, resume a test, or learn from your last attempt.
          </p>
        </div>
        <div className="flex gap-2">
          <Button size="sm" variant={tab === "discover" ? "default" : "outline"} onClick={() => setTab("discover")}>
            Available Tests
          </Button>
          <Button size="sm" variant={tab === "history" ? "default" : "outline"} onClick={() => setTab("history")}>
            <History className="mr-1.5 h-4 w-4" /> Test History ({results.length})
          </Button>
          <Button size="sm" variant={tab === "custom" ? "default" : "outline"} onClick={() => setTab("custom")}>
            <Plus className="mr-1.5 h-4 w-4" /> Previous Year Practice
          </Button>
        </div>
      </div>

      {tab === "discover" && (
        <>
          <div className="grid gap-3 md:grid-cols-3">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
              <input
                aria-label="Search mock tests"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search mock tests..."
                className="w-full rounded-md border bg-background py-2 pl-8 pr-3 text-sm"
              />
            </div>
            <select
              aria-label="Filter by test type"
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
              className="rounded-md border bg-background px-3 py-2 text-sm"
            >
              <option value="">All Test Types</option>
              <option value="FULL_LENGTH">Full-Length Mock</option>
              <option value="SUBJECT_WISE">Subject-Wise</option>
              <option value="TOPIC_WISE">Topic-Wise</option>
              <option value="PREVIOUS_YEAR_PAPER">Previous Year Paper</option>
              <option value="DAILY_QUIZ">Daily Quiz</option>
              <option value="WEEKLY_ASSESSMENT">Weekly Assessment</option>
              <option value="GRAND_MOCK">Grand Mock</option>
            </select>
            <select
              aria-label="Filter by examination"
              value={examFilter}
              onChange={(e) => setExamFilter(e.target.value)}
              className="rounded-md border bg-background px-3 py-2 text-sm"
            >
              <option value="">All TNPSC Examinations</option>
              {exams.map((ex) => (
                <option key={ex.id} value={ex.id}>
                  {ex.name_en}
                </option>
              ))}
            </select>
          </div>

          {loading ? (
            <div className="py-12 text-center text-sm text-muted-foreground">Loading tests...</div>
          ) : tests.length === 0 ? (
            <Card>
              <CardContent className="py-12 text-center text-sm text-muted-foreground">
                No published mock examinations match your filters yet.
              </CardContent>
            </Card>
          ) : (
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {tests.map((t) => (
                <Card key={t.id} className="flex flex-col justify-between">
                  <CardHeader className="pb-3">
                    <div className="flex items-center justify-between gap-2">
                      <Badge variant="outline">{t.test_type}</Badge>
                      <Badge variant="accent">{t.difficulty_level}</Badge>
                    </div>
                    <CardTitle className="mt-2 text-base">{t.title_en}</CardTitle>
                    {t.title_ta && (
                      <CardDescription className="font-tamil text-xs">{t.title_ta}</CardDescription>
                    )}
                  </CardHeader>
                  <CardContent className="space-y-3 text-xs">
                    <div className="grid grid-cols-3 gap-2 rounded bg-muted/40 p-2 text-center">
                      <div>
                        <div className="font-semibold">{t.total_questions}</div>
                        <div className="text-muted-foreground">Questions</div>
                      </div>
                      <div>
                        <div className="font-semibold">{t.total_marks}</div>
                        <div className="text-muted-foreground">Marks</div>
                      </div>
                      <div>
                        <div className="font-semibold">{t.duration_minutes}m</div>
                        <div className="text-muted-foreground">Duration</div>
                      </div>
                    </div>
                    <div className="flex items-center justify-between text-muted-foreground">
                      <span>
                        Attempts: {t.attempts_used} / {t.max_attempts}
                      </span>
                      {t.latest_result && (
                        <span className="font-medium text-emerald-600">
                          Last: {t.latest_result.percentage}%
                        </span>
                      )}
                    </div>
                    <div className="flex gap-2">
                      {t.active_attempt_id ? (
                        <Button
                          className="w-full"
                          onClick={() => navigate(`/dashboard/exam-runner/${t.active_attempt_id}`)}
                        >
                          <Clock className="mr-1.5 h-4 w-4" /> Resume Active Attempt
                        </Button>
                      ) : (
                        <Button
                          className="w-full"
                          disabled={t.attempts_used >= t.max_attempts}
                          onClick={() => navigate(`/dashboard/mock-tests/${t.id}/instructions`)}
                        >
                          <Play className="mr-1.5 h-4 w-4" />
                          {t.attempts_used >= t.max_attempts ? "Attempt Limit Reached" : "Start Test"}
                        </Button>
                      )}
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </>
      )}

      {tab === "history" && (
        <div className="space-y-3">
          {results.length === 0 ? (
            <Card>
              <CardContent className="py-12 text-center text-sm text-muted-foreground">
                You have not completed any mock examinations yet.
              </CardContent>
            </Card>
          ) : (
            results.map((r) => (
              <Card key={r.result_id}>
                <CardContent className="flex flex-wrap items-center justify-between gap-3 p-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <FileText className="h-4 w-4 text-accent" />
                      <span className="font-semibold">{r.test_title_en}</span>
                      <Badge variant="outline">Attempt #{r.attempt_number}</Badge>
                    </div>
                    <div className="mt-1 text-xs text-muted-foreground">
                      {r.published
                        ? `Score: ${r.total_marks}/${r.maximum_marks} (${r.percentage}%) · Accuracy: ${r.accuracy}%`
                        : "Result pending administrator release"}
                    </div>
                  </div>
                  <div className="flex gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => navigate(`/dashboard/results/${r.result_id}`)}
                    >
                      <Award className="mr-1.5 h-3.5 w-3.5" /> View Result &amp; Review
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {tab === "custom" && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Sparkles className="h-4 w-4 text-accent" /> Build your previous-year test
            </CardTitle>
            <CardDescription>
              Questions are balanced across available topics, with newer papers first within each topic. This is practice selection, not a prediction of future exam questions.
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-4 md:grid-cols-4 text-sm">
            {!loading && !error && eligibleCount === 0 && <div role="status" className="md:col-span-4 rounded-lg border bg-muted/40 p-4 leading-6">No questions currently meet the scored-test review standard. Search official TNPSC papers to study the source material; questions enter scored tests only after their wording and final answer key have been verified. Published tests remain available in the Available Tests tab.</div>}
            <label className="block space-y-2"><span>Examination</span>
            <select
              value={customExamId}
              onChange={(e) => setCustomExamId(e.target.value)}
              className="w-full rounded border bg-background px-3 py-2"
            >
              <option value="">All TNPSC Examinations</option>
              {exams.map((ex) => (
                <option key={ex.id} value={ex.id}>
                  {ex.name_en}
                </option>
              ))}
            </select>
            </label>
            <label className="block space-y-2"><span>Questions (1–100)</span>
            <input
              type="number"
              value={customCount}
              min={1}
              max={100}
              onChange={(e) => setCustomCount(e.target.value)}
              placeholder="Questions"
              className="w-full rounded border bg-background px-3 py-2"
            />
            </label>
            <label className="block space-y-2"><span>Minutes (5–180)</span>
            <input
              type="number"
              value={customDuration}
              min={5}
              max={180}
              onChange={(e) => setCustomDuration(e.target.value)}
              placeholder="Minutes"
              className="w-full rounded border bg-background px-3 py-2"
            />
            </label>
            <label className="block space-y-2"><span>Difficulty</span>
            <select
              value={customDiff}
              onChange={(e) => setCustomDiff(e.target.value)}
              className="w-full rounded border bg-background px-3 py-2"
            >
              <option value="">Any Difficulty</option>
              <option value="EASY">EASY</option>
              <option value="MEDIUM">MEDIUM</option>
              <option value="HARD">HARD</option>
            </select>
            </label>
            <div className="md:col-span-4 flex justify-end">
              <Button onClick={() => void handleStartCustomPractice()} disabled={creatingCustom || loading || !!error || eligibleCount === 0}>
                {creatingCustom ? "Preparing your test…" : "Create test & review instructions"}
              </Button>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
