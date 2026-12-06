import { useCallback, useEffect, useState } from "react";
import {
  CalendarClock,
  CheckCircle2,
  ClipboardCheck,
  Download,
  Loader2,
  Plus,
  RefreshCw,
  Upload,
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

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useToast } from "@/contexts/ToastContext";
import { apiClient, ApiClientError, API_BASE_URL } from "@/lib/api-client";
import type { AdminExaminationDashboard, ExamCategory, SubjectItem } from "@/types";

export function AdminExamBuilderAndResultsPage({
  defaultTab = "builder",
}: {
  defaultTab?: "dashboard" | "builder" | "results";
}) {
  const { toast } = useToast();
  const [tab, setTab] = useState<"dashboard" | "builder" | "results">(defaultTab);
  const [busy, setBusy] = useState<string | null>(null);

  const [dashboard, setDashboard] = useState<AdminExaminationDashboard | null>(null);
  const [tests, setTests] = useState<
    Array<{
      id: string;
      title_en: string;
      test_type: string;
      difficulty_level: string;
      status: string;
      total_questions: number;
      total_marks: number;
      duration_minutes: number;
    }>
  >([]);
  const [results, setResults] = useState<
    Array<{
      result_id: string;
      student_ref: string | null;
      student_name: string;
      test_title: string;
      attempt_number: number;
      result_version: number;
      total_marks: number;
      maximum_marks: number;
      percentage: number;
      accuracy: number;
      evaluation_status: string;
      qualification_status: string;
      published: boolean;
    }>
  >([]);
  const [exams, setExams] = useState<ExamCategory[]>([]);
  const [subjects, setSubjects] = useState<SubjectItem[]>([]);

  // 5-Step Wizard state
  const [showWizard, setShowWizard] = useState(false);
  const [step, setStep] = useState(1);
  const [titleEn, setTitleEn] = useState("");
  const [titleTa, setTitleTa] = useState("");
  const [examCatId, setExamCatId] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [testType, setTestType] = useState("SUBJECT_WISE");
  const [difficulty, setDifficulty] = useState("MEDIUM");
  const [durationMins, setDurationMins] = useState("60");
  const [negEnabled, setNegEnabled] = useState(false);
  const [negMarks, setNegMarks] = useState("0.50");
  const [autoCount, setAutoCount] = useState("10");
  const [visibility, setVisibility] = useState("ALL_APPROVED");
  const [releasePolicy, setReleasePolicy] = useState("IMMEDIATE");
  const [instructionsEn, setInstructionsEn] = useState(
    "<p>Read each question carefully. The server timer controls automatic submission.</p>"
  );

  // Schedule modal inline
  const [scheduleTestId, setScheduleTestId] = useState<string | null>(null);
  const [schedStart, setSchedStart] = useState("");
  const [schedEnd, setSchedEnd] = useState("");

  const loadAll = useCallback(async () => {
    try {
      const [dash, tList, rList, exList, subList] = await Promise.all([
        apiClient.adminGetExaminationsDashboard(),
        apiClient.adminListTests(),
        apiClient.adminListResults(),
        apiClient.adminListExams(),
        apiClient.adminListSubjects(),
      ]);
      setDashboard(dash);
      setTests(tList);
      setResults(rList);
      setExams(exList);
      setSubjects(subList);
    } catch (err) {
      toast({
        title: "Failed to load examination data",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    }
  }, [toast]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleCreateTest = async () => {
    if (!titleEn.trim()) {
      toast({ title: "Test title is required", variant: "error" });
      return;
    }
    setBusy("create");
    try {
      const created = await apiClient.adminCreateTest({
        title_en: titleEn.trim(),
        title_ta: titleTa.trim() || undefined,
        exam_category_id: examCatId || undefined,
        subject_id: subjectId || undefined,
        test_type: testType,
        difficulty_level: difficulty,
        visibility,
        duration_minutes: Number(durationMins) || 60,
        instructions_en: instructionsEn,
        scoring_configuration: {
          default_marks: 1.5,
          negative_marking_enabled: negEnabled,
          negative_marks_per_wrong: negEnabled ? Number(negMarks) || 0.5 : 0,
        },
        result_release_policy: releasePolicy,
        auto_select_count: Number(autoCount) || 0,
      });
      toast({
        title: `Created draft test (${created.total_questions} questions)`,
        variant: "success",
      });
      setShowWizard(false);
      setStep(1);
      setTitleEn("");
      await loadAll();
    } catch (err) {
      toast({
        title: "Test creation failed",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setBusy(null);
    }
  };

  const handlePublishTest = async (testId: string) => {
    setBusy(`pub-${testId}`);
    try {
      const val = await apiClient.adminValidateTest(testId);
      if (!val.valid) {
        toast({ title: "Validation failed", description: val.errors.join("; "), variant: "error" });
        return;
      }
      await apiClient.adminPublishTest(testId);
      toast({ title: "Mock test published to students", variant: "success" });
      await loadAll();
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

  const handleScheduleSubmit = async () => {
    if (!scheduleTestId || !schedStart || !schedEnd) return;
    setBusy("sched");
    try {
      await apiClient.adminScheduleTest(scheduleTestId, {
        starts_at: new Date(schedStart).toISOString(),
        ends_at: new Date(schedEnd).toISOString(),
      });
      toast({ title: "Examination scheduled", variant: "success" });
      setScheduleTestId(null);
      await loadAll();
    } catch (err) {
      toast({
        title: "Scheduling failed",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setBusy(null);
    }
  };

  const handleRegrade = async (testId: string) => {
    const reason = window.prompt("Enter reason for controlled re-evaluation:");
    if (!reason || reason.trim().length < 3) return;
    setBusy(`regrade-${testId}`);
    try {
      const res = await apiClient.adminRegradeTest(testId, reason.trim());
      toast({
        title: `Regraded ${res.regraded_count} attempt(s)`,
        description: "Revised result versions stored with full audit history.",
        variant: "success",
      });
      await loadAll();
    } catch (err) {
      toast({
        title: "Regrade failed",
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
            Examinations &amp; Test Results Management
          </h1>
          <p className="text-sm text-muted-foreground">
            Build TNPSC mock examinations, schedule Grand Tests, monitor live participation, publish
            results, and execute auditable re-evaluations.
          </p>
        </div>
        <Button onClick={() => setShowWizard((v) => !v)}>
          <Plus className="mr-1.5 h-4 w-4" /> Create Mock Examination
        </Button>
      </div>

      <div className="flex flex-wrap gap-2 border-b pb-3">
        <Button size="sm" variant={tab === "dashboard" ? "default" : "outline"} onClick={() => setTab("dashboard")}>
          Exam Dashboard
        </Button>
        <Button size="sm" variant={tab === "builder" ? "default" : "outline"} onClick={() => setTab("builder")}>
          Mock Tests ({tests.length})
        </Button>
        <Button size="sm" variant={tab === "results" ? "default" : "outline"} onClick={() => setTab("results")}>
          Student Results ({results.length})
        </Button>
      </div>

      {showWizard && (
        <Card className="border-indigo-200 dark:border-indigo-900">
          <CardHeader>
            <CardTitle className="text-base">
              Enterprise Examination Builder — Step {step} of 5
            </CardTitle>
            <CardDescription>
              {step === 1 && "Basic Information & Track"}
              {step === 2 && "Pattern, Duration & Marking Rules"}
              {step === 3 && "Approved Question Selection"}
              {step === 4 && "Access & Result Release Policy"}
              {step === 5 && "Review & Save Draft"}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-sm">
            {step === 1 && (
              <div className="grid gap-3 md:grid-cols-2">
                <input
                  value={titleEn}
                  onChange={(e) => setTitleEn(e.target.value)}
                  placeholder="Test Title (English) *"
                  className="rounded border bg-background px-3 py-2"
                />
                <input
                  value={titleTa}
                  onChange={(e) => setTitleTa(e.target.value)}
                  placeholder="தேர்வு தலைப்பு (தமிழ்)"
                  className="rounded border bg-background px-3 py-2 font-tamil"
                />
                <select value={examCatId} onChange={(e) => setExamCatId(e.target.value)} className="rounded border bg-background px-3 py-2">
                  <option value="">All TNPSC Examinations</option>
                  {exams.map((ex) => (
                    <option key={ex.id} value={ex.id}>{ex.name_en}</option>
                  ))}
                </select>
                <select value={subjectId} onChange={(e) => setSubjectId(e.target.value)} className="rounded border bg-background px-3 py-2">
                  <option value="">All Subjects</option>
                  {subjects.map((s) => (
                    <option key={s.id} value={s.id}>{s.name_en}</option>
                  ))}
                </select>
                <select value={testType} onChange={(e) => setTestType(e.target.value)} className="rounded border bg-background px-3 py-2">
                  <option value="FULL_LENGTH">Full-Length Mock Test</option>
                  <option value="SUBJECT_WISE">Subject-Wise Test</option>
                  <option value="TOPIC_WISE">Topic-Wise Test</option>
                  <option value="DAILY_QUIZ">Daily Quiz</option>
                  <option value="WEEKLY_ASSESSMENT">Weekly Assessment</option>
                  <option value="GRAND_MOCK">Grand Mock Test</option>
                  <option value="AI_PRACTICE">AI-Assisted Practice</option>
                </select>
                <select value={difficulty} onChange={(e) => setDifficulty(e.target.value)} className="rounded border bg-background px-3 py-2">
                  <option value="EASY">EASY</option>
                  <option value="MEDIUM">MEDIUM</option>
                  <option value="HARD">HARD</option>
                  <option value="ADVANCED">ADVANCED</option>
                </select>
              </div>
            )}

            {step === 2 && (
              <div className="grid gap-3 md:grid-cols-3">
                <div>
                  <label className="text-xs font-medium">Duration (Minutes)</label>
                  <input
                    type="number"
                    value={durationMins}
                    onChange={(e) => setDurationMins(e.target.value)}
                    className="mt-1 w-full rounded border bg-background px-3 py-2"
                  />
                </div>
                <div className="flex items-center gap-2 pt-5">
                  <input type="checkbox" checked={negEnabled} onChange={(e) => setNegEnabled(e.target.checked)} />
                  <span className="text-xs">Enable Negative Marking</span>
                </div>
                {negEnabled && (
                  <div>
                    <label className="text-xs font-medium">Penalty per Wrong Answer</label>
                    <input
                      value={negMarks}
                      onChange={(e) => setNegMarks(e.target.value)}
                      className="mt-1 w-full rounded border bg-background px-3 py-2"
                    />
                  </div>
                )}
                <textarea
                  value={instructionsEn}
                  onChange={(e) => setInstructionsEn(e.target.value)}
                  rows={3}
                  className="rounded border bg-background px-3 py-2 md:col-span-3"
                />
              </div>
            )}

            {step === 3 && (
              <div>
                <label className="text-xs font-medium">
                  Auto-select published questions from matching bank filters
                </label>
                <input
                  type="number"
                  value={autoCount}
                  onChange={(e) => setAutoCount(e.target.value)}
                  className="mt-1 w-full rounded border bg-background px-3 py-2"
                />
              </div>
            )}

            {step === 4 && (
              <div className="grid gap-3 md:grid-cols-2">
                <select value={visibility} onChange={(e) => setVisibility(e.target.value)} className="rounded border bg-background px-3 py-2">
                  <option value="ALL_APPROVED">All Approved Students</option>
                  <option value="SELECTED_STUDENTS">Selected Assigned Students</option>
                </select>
                <select value={releasePolicy} onChange={(e) => setReleasePolicy(e.target.value)} className="rounded border bg-background px-3 py-2">
                  <option value="IMMEDIATE">Immediate Result Release</option>
                  <option value="AFTER_DEADLINE">After Examination Window Closes</option>
                  <option value="MANUAL_ADMIN">Manual Administrator Release</option>
                </select>
              </div>
            )}

            {step === 5 && (
              <div className="rounded border bg-muted/30 p-3 text-xs space-y-1">
                <div><strong>Title:</strong> {titleEn}</div>
                <div><strong>Type:</strong> {testType} · {difficulty}</div>
                <div><strong>Duration:</strong> {durationMins} mins · Auto Questions: {autoCount}</div>
                <div><strong>Result Policy:</strong> {releasePolicy}</div>
              </div>
            )}

            <div className="flex justify-between">
              <Button variant="outline" onClick={() => (step > 1 ? setStep(step - 1) : setShowWizard(false))}>
                {step > 1 ? "Previous" : "Cancel"}
              </Button>
              {step < 5 ? (
                <Button onClick={() => setStep(step + 1)}>Next Step</Button>
              ) : (
                <Button onClick={() => void handleCreateTest()} disabled={busy === "create"}>
                  {busy === "create" && <Loader2 className="mr-1.5 h-4 w-4 animate-spin" />}
                  Create Examination Draft
                </Button>
              )}
            </div>
          </CardContent>
        </Card>
      )}

      {tab === "dashboard" && dashboard && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Total Examinations</CardDescription>
                <CardTitle className="text-2xl">{dashboard.kpis.total_examinations}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                Published: {dashboard.kpis.published_examinations} · Scheduled: {dashboard.kpis.scheduled_examinations}
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Question Bank</CardDescription>
                <CardTitle className="text-2xl">{dashboard.kpis.total_questions}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                Published: {dashboard.kpis.verified_published_questions} · Pending: {dashboard.kpis.questions_pending_review}
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Student Attempts</CardDescription>
                <CardTitle className="text-2xl">{dashboard.kpis.total_attempts}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                Active: {dashboard.kpis.active_attempts} · Completed: {dashboard.kpis.completed_attempts}
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Avg Score &amp; Manual Queue</CardDescription>
                <CardTitle className="text-2xl">{dashboard.kpis.average_percentage}%</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                Pending descriptive reviews: {dashboard.kpis.pending_manual_evaluations}
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader><CardTitle className="text-base">Questions by Format</CardTitle></CardHeader>
              <CardContent className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={dashboard.charts.questions_by_type}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                    <YAxis allowDecimals={false} />
                    <Tooltip />
                    <Bar dataKey="value" fill="#4F46E5" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="text-base">Difficulty Distribution</CardTitle></CardHeader>
              <CardContent className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={dashboard.charts.questions_by_difficulty}>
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

      {tab === "builder" && (
        <div className="space-y-3">
          {scheduleTestId && (
            <Card className="border-indigo-300">
              <CardHeader><CardTitle className="text-sm">Schedule Examination Window</CardTitle></CardHeader>
              <CardContent className="flex flex-wrap items-center gap-3 text-xs">
                <input type="datetime-local" value={schedStart} onChange={(e) => setSchedStart(e.target.value)} className="rounded border px-2 py-1" />
                <input type="datetime-local" value={schedEnd} onChange={(e) => setSchedEnd(e.target.value)} className="rounded border px-2 py-1" />
                <Button size="sm" onClick={() => void handleScheduleSubmit()}>Save Schedule</Button>
                <Button size="sm" variant="outline" onClick={() => setScheduleTestId(null)}>Cancel</Button>
              </CardContent>
            </Card>
          )}
          {tests.length === 0 ? (
            <Card><CardContent className="py-10 text-center text-sm text-muted-foreground">No mock tests created yet.</CardContent></Card>
          ) : (
            tests.map((t) => (
              <Card key={t.id}>
                <CardContent className="flex flex-wrap items-center justify-between gap-3 p-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <ClipboardCheck className="h-4 w-4 text-accent" />
                      <span className="font-semibold">{t.title_en}</span>
                      <Badge variant={t.status === "PUBLISHED" ? "success" : "outline"}>{t.status}</Badge>
                    </div>
                    <div className="mt-1 text-xs text-muted-foreground">
                      {t.test_type} · {t.total_questions} Qs · {t.total_marks} Marks · {t.duration_minutes} mins
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {t.status === "DRAFT" && (
                      <Button size="sm" onClick={() => void handlePublishTest(t.id)} disabled={busy !== null}>
                        <Upload className="mr-1 h-3.5 w-3.5" /> Validate &amp; Publish
                      </Button>
                    )}
                    <Button size="sm" variant="outline" onClick={() => setScheduleTestId(t.id)}>
                      <CalendarClock className="mr-1 h-3.5 w-3.5" /> Schedule
                    </Button>
                    <Button size="sm" variant="outline" onClick={() => void handleRegrade(t.id)}>
                      <RefreshCw className="mr-1 h-3.5 w-3.5" /> Regrade
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {tab === "results" && (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle className="text-base">Student Test Results Register</CardTitle>
              <CardDescription>Auditable scores, qualification statuses, and release controls.</CardDescription>
            </div>
            <a
              href={`${API_BASE_URL}/admin/results/export`}
              className="inline-flex h-8 items-center rounded border px-3 text-xs font-medium hover:bg-muted"
            >
              <Download className="mr-1.5 h-3.5 w-3.5" /> Export CSV
            </a>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b bg-muted/40">
                  <th className="p-2">Student</th>
                  <th className="p-2">Examination</th>
                  <th className="p-2">Attempt / Ver</th>
                  <th className="p-2">Score</th>
                  <th className="p-2">Accuracy</th>
                  <th className="p-2">Status</th>
                  <th className="p-2">Action</th>
                </tr>
              </thead>
              <tbody>
                {results.map((r) => (
                  <tr key={r.result_id} className="border-b">
                    <td className="p-2">
                      <div className="font-medium">{r.student_name}</div>
                      <div className="text-muted-foreground">{r.student_ref}</div>
                    </td>
                    <td className="p-2">{r.test_title}</td>
                    <td className="p-2">#{r.attempt_number} · v{r.result_version}</td>
                    <td className="p-2 font-medium">{r.total_marks} / {r.maximum_marks} ({r.percentage}%)</td>
                    <td className="p-2">{r.accuracy}%</td>
                    <td className="p-2">
                      <Badge variant={r.published ? "success" : "outline"}>
                        {r.published ? "Published" : "Pending Release"}
                      </Badge>
                    </td>
                    <td className="p-2">
                      {!r.published && (
                        <Button
                          size="sm"
                          onClick={() =>
                            void apiClient
                              .adminPublishResult(r.result_id)
                              .then(loadAll)
                              .then(() => toast({ title: "Result published", variant: "success" }))
                          }
                        >
                          <CheckCircle2 className="mr-1 h-3 w-3" /> Publish
                        </Button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
