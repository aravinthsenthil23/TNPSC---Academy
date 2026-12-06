import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Award,
  Clock,
  FileText,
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

  const [tab, setTab] = useState<"discover" | "history" | "custom">("discover");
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
    setLoading(true);
    try {
      const [tList, rList, exList] = await Promise.all([
        apiClient.listStudentTests({
          test_type: typeFilter || undefined,
          exam_category_id: examFilter || undefined,
          search: search || undefined,
        }),
        apiClient.listMyResults(),
        apiClient.listPublishedExams(),
      ]);
      setTests(tList);
      setResults(rList);
      setExams(exList);
    } catch (err) {
      toast({
        title: "Could not load Mock Tests",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  }, [typeFilter, examFilter, search, toast]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleStartCustomPractice = async () => {
    setCreatingCustom(true);
    try {
      const created = await apiClient.createCustomPracticeTest({
        exam_category_id: customExamId || undefined,
        question_count: Number(customCount) || 10,
        difficulty_level: customDiff || undefined,
        duration_minutes: Number(customDuration) || 20,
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
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Mock Tests &amp; Practice Engine</h1>
          <p className="text-sm text-muted-foreground">
            Attend full-length TNPSC simulations, subject/topic drills, PYQ tests, and timed custom
            practice with server-controlled timing and exact scoring.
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
            <Plus className="mr-1.5 h-4 w-4" /> Custom Practice
          </Button>
        </div>
      </div>

      {tab === "discover" && (
        <>
          <div className="grid gap-3 md:grid-cols-3">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search mock tests..."
                className="w-full rounded-md border bg-background py-2 pl-8 pr-3 text-sm"
              />
            </div>
            <select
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
              <Sparkles className="h-4 w-4 text-accent" /> Custom Practice Builder
            </CardTitle>
            <CardDescription>
              Assemble an on-demand practice session from verified published question bank items.
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-4 md:grid-cols-4 text-sm">
            <select
              value={customExamId}
              onChange={(e) => setCustomExamId(e.target.value)}
              className="rounded border bg-background px-3 py-2"
            >
              <option value="">All TNPSC Examinations</option>
              {exams.map((ex) => (
                <option key={ex.id} value={ex.id}>
                  {ex.name_en}
                </option>
              ))}
            </select>
            <input
              type="number"
              value={customCount}
              min={1}
              max={100}
              onChange={(e) => setCustomCount(e.target.value)}
              placeholder="Questions"
              className="rounded border bg-background px-3 py-2"
            />
            <input
              type="number"
              value={customDuration}
              min={5}
              max={180}
              onChange={(e) => setCustomDuration(e.target.value)}
              placeholder="Minutes"
              className="rounded border bg-background px-3 py-2"
            />
            <select
              value={customDiff}
              onChange={(e) => setCustomDiff(e.target.value)}
              className="rounded border bg-background px-3 py-2"
            >
              <option value="">Any Difficulty</option>
              <option value="EASY">EASY</option>
              <option value="MEDIUM">MEDIUM</option>
              <option value="HARD">HARD</option>
            </select>
            <div className="md:col-span-4 flex justify-end">
              <Button onClick={() => void handleStartCustomPractice()} disabled={creatingCustom}>
                Create &amp; Review Instructions
              </Button>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
