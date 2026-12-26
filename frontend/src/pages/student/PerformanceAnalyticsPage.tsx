import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  Award,
  BarChart3,
  BookOpen,
  Download,
  RefreshCw,
  Sparkles,
  Target,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiClient } from "../../lib/api-client";
import { practiceApi, type ScanPracticeStats } from "@/services/api/practice.api";

export function PerformanceAnalyticsPage() {
  const [tab, setTab] = useState<"exams" | "subjects" | "syllabus" | "insights">("exams");
  const [testType, setTestType] = useState("");
  const [latestOnly, setLatestOnly] = useState(false);

  const [summary, setSummary] = useState<Record<string, unknown> | null>(null);
  const [subjects, setSubjects] = useState<Array<Record<string, unknown>>>([]);
  const [topics, setTopics] = useState<Array<Record<string, unknown>>>([]);
  const [syllabus, setSyllabus] = useState<Record<string, unknown> | null>(null);
  const [activity, setActivity] = useState<Record<string, unknown> | null>(null);
  const [insights, setInsights] = useState<Array<Record<string, unknown>>>([]);
  const [reports, setReports] = useState<Array<Record<string, unknown>>>([]);
  const [scanStats, setScanStats] = useState<ScanPracticeStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [sum, sub, top, syl, act, rep, scan] = await Promise.all([
        apiClient.analyticsMeSummary({
          test_type: testType || undefined,
          latest_attempt_only: latestOnly,
        }),
        apiClient.analyticsMeSubjects(),
        apiClient.analyticsMeTopicMastery(),
        apiClient.analyticsMeSyllabusProgress(),
        apiClient.analyticsMeActivityCalendar(),
        apiClient.analyticsMeReports(),
        practiceApi.getStats().catch(() => null),
      ]);
      setSummary(sum);
      setSubjects(sub);
      setTopics(top);
      setSyllabus(syl);
      setActivity(act);
      setReports(rep);
      setScanStats(scan);
    } finally {
      setLoading(false);
    }
  }, [testType, latestOnly]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleGenerateInsights = async () => {
    const res = await apiClient.analyticsMeGenerateInsights();
    setInsights(res);
    setStatusMsg("AI performance insights updated from deterministic metrics.");
  };

  const handleGenerateReport = async (fmt: "pdf" | "xlsx") => {
    await apiClient.analyticsMeGenerateReport({ report_format: fmt, period_days: 30 });
    setReports(await apiClient.analyticsMeReports());
    setStatusMsg(`Generated ${fmt.toUpperCase()} learning report.`);
  };

  const scoreTrend = (summary?.score_trend as Array<Record<string, unknown>>) || [];
  const timeVsAcc = (summary?.time_vs_accuracy as Array<Record<string, unknown>>) || [];
  const examHistory = (summary?.examination_history as Array<Record<string, unknown>>) || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 dark:text-slate-100">
            Performance Analytics & Learning Intelligence
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Deterministic assessment metrics, topic mastery, syllabus coverage, and grounded insights.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Filter by Test Type"
            value={testType}
            onChange={(e) => setTestType(e.target.value)}
            className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
          >
            <option value="">All Test Types</option>
            <option value="FULL_LENGTH_MOCK">Full Length Mock</option>
            <option value="TOPIC_TEST">Topic Test</option>
            <option value="SUBJECT_TEST">Subject Test</option>
            <option value="PREVIOUS_YEAR_PAPER">Previous Year Paper</option>
          </select>

          <label className="flex items-center gap-1.5 text-xs text-slate-700 dark:text-slate-300">
            <input
              type="checkbox"
              checked={latestOnly}
              onChange={(e) => setLatestOnly(e.target.checked)}
            />
            Latest attempt only
          </label>

          <button
            onClick={() => void loadAll()}
            className="inline-flex items-center gap-1 rounded-md border border-slate-300 px-2.5 py-1.5 text-xs hover:bg-slate-100 dark:border-slate-700"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-1.5 border-b border-slate-200 pb-2 dark:border-slate-800">
        {[
          { id: "exams", label: "Exam Performance", icon: BarChart3 },
          { id: "subjects", label: "Subject & Topic Mastery", icon: Target },
          { id: "syllabus", label: "Syllabus & Activity", icon: Activity },
          { id: "insights", label: "AI Insights & Reports", icon: Sparkles },
        ].map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              onClick={() => setTab(t.id as typeof tab)}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium ${
                tab === t.id
                  ? "bg-indigo-600 text-white"
                  : "text-slate-700 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {t.label}
            </button>
          );
        })}
      </div>

      <section className="grid gap-3 sm:grid-cols-3" aria-label="Scanned question practice performance">
        <div className="rounded-xl border bg-card p-4">
          <p className="text-xs text-muted-foreground">Scan questions attempted</p>
          <p className="mt-2 text-2xl font-semibold tabular-nums">{scanStats?.questions_attempted ?? "—"}</p>
        </div>
        <div className="rounded-xl border bg-card p-4">
          <p className="text-xs text-muted-foreground">Scan answer accuracy</p>
          <p className="mt-2 text-2xl font-semibold tabular-nums">{scanStats ? `${scanStats.accuracy_percentage}%` : "—"}</p>
        </div>
        <div className="rounded-xl border bg-card p-4">
          <p className="text-xs text-muted-foreground">Average AI confidence</p>
          <p className="mt-2 text-2xl font-semibold tabular-nums">{scanStats ? `${Math.round(scanStats.average_ai_confidence * 100)}%` : "—"}</p>
        </div>
      </section>

      {statusMsg && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-700">
          {statusMsg}
        </div>
      )}

      {loading ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
          Calculating verified analytics...
        </div>
      ) : (
        <>
          {tab === "exams" && summary && (
            <div className="space-y-6">
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                {[
                  { label: "Completed Tests", value: summary.total_completed_tests },
                  { label: "Average Score", value: `${summary.average_score}%` },
                  { label: "Overall Accuracy", value: `${summary.overall_accuracy}%` },
                  {
                    label: "Score Improvement",
                    value:
                      summary.score_improvement !== null && summary.score_improvement !== undefined
                        ? `${summary.score_improvement} pts`
                        : "Insufficient data",
                  },
                ].map((c) => (
                  <div
                    key={c.label}
                    className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
                  >
                    <p className="text-xs text-slate-500">{c.label}</p>
                    <p className="mt-1 text-xl font-semibold">{String(c.value ?? 0)}</p>
                  </div>
                ))}
              </div>

              {Boolean(summary.insufficient_data) ? (
                <div className="rounded-xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500 dark:border-slate-700">
                  No eligible published examination attempts match your filters yet.
                </div>
              ) : (
                <div className="grid gap-6 lg:grid-cols-2">
                  <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                    <h2 className="mb-3 text-sm font-semibold">Score & Accuracy Trend</h2>
                    <div className="h-64">
                      <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={scoreTrend}>
                          <CartesianGrid strokeDasharray="3 3" />
                          <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                          <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                          <Tooltip />
                          <Line type="monotone" dataKey="score_percentage" name="Score %" stroke="#4F46E5" strokeWidth={2} />
                          <Line type="monotone" dataKey="accuracy" name="Accuracy %" stroke="#059669" strokeWidth={2} />
                        </LineChart>
                      </ResponsiveContainer>
                    </div>
                  </div>

                  <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                    <h2 className="mb-3 text-sm font-semibold">Time vs Accuracy (Inferred Duration)</h2>
                    <div className="h-64">
                      <ResponsiveContainer width="100%" height="100%">
                        <ScatterChart>
                          <CartesianGrid strokeDasharray="3 3" />
                          <XAxis type="number" dataKey="minutes" name="Minutes" tick={{ fontSize: 11 }} />
                          <YAxis type="number" dataKey="accuracy" name="Accuracy %" domain={[0, 100]} tick={{ fontSize: 11 }} />
                          <Tooltip />
                          <Scatter name="Attempts" data={timeVsAcc} fill="#4F46E5" />
                        </ScatterChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                </div>
              )}

              {examHistory.length > 0 && (
                <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-200 bg-slate-50 dark:border-slate-800 dark:bg-slate-950">
                      <tr>
                        <th className="px-3 py-2.5">Test</th>
                        <th className="px-3 py-2.5">Attempt</th>
                        <th className="px-3 py-2.5">Marks</th>
                        <th className="px-3 py-2.5">Score %</th>
                        <th className="px-3 py-2.5">Accuracy</th>
                      </tr>
                    </thead>
                    <tbody>
                      {examHistory.map((h) => (
                        <tr key={String(h.result_id)} className="border-b border-slate-100 dark:border-slate-800">
                          <td className="px-3 py-2 font-medium">{String(h.test_title)}</td>
                          <td className="px-3 py-2">#{String(h.attempt_number)} (v{String(h.result_version)})</td>
                          <td className="px-3 py-2">{String(h.total_marks)} / {String(h.maximum_marks)}</td>
                          <td className="px-3 py-2 font-semibold text-indigo-600">{String(h.percentage)}%</td>
                          <td className="px-3 py-2">{String(h.accuracy)}%</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {tab === "subjects" && (
            <div className="space-y-6">
              <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                <h2 className="mb-3 text-sm font-semibold">Subject-Wise Accuracy (%)</h2>
                {subjects.length === 0 ? (
                  <p className="text-xs text-slate-500">Complete an examination mapped to syllabus subjects to see subject analytics.</p>
                ) : (
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={subjects} layout="vertical">
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 11 }} />
                        <YAxis type="category" dataKey="subject_name_en" width={150} tick={{ fontSize: 11 }} />
                        <Tooltip />
                        <Bar dataKey="accuracy" fill="#4F46E5" radius={[0, 4, 4, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                <h2 className="mb-3 text-sm font-semibold">Evidence-Based Topic Mastery Matrix (mastery_v1)</h2>
                {topics.length === 0 ? (
                  <p className="text-xs text-slate-500">No topic assessment evidence recorded yet.</p>
                ) : (
                  <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                    {topics.map((t) => (
                      <div key={String(t.topic_id)} className="rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800">
                        <p className="font-semibold">{String(t.topic_name_en)}</p>
                        <p className="text-[11px] text-slate-500">{String(t.subject_name_en)}</p>
                        <div className="mt-2 flex items-center justify-between">
                          <span className="font-medium text-indigo-600">{String(t.mastery_score)}%</span>
                          <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-semibold dark:bg-slate-800">
                            {String(t.mastery_status)} ({String(t.evidence_sample_size)} Qs)
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}

          {tab === "syllabus" && syllabus && (
            <div className="space-y-6">
              <div className="grid gap-4 sm:grid-cols-3">
                <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                  <p className="text-xs text-slate-500">Complete Syllabus Coverage</p>
                  <p className="mt-1 text-xl font-semibold">{String(syllabus.overall_syllabus_completion)}%</p>
                  <p className="text-[11px] text-slate-500">
                    {String(syllabus.topics_completed)} / {String(syllabus.total_topics)} topics
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                  <p className="text-xs text-slate-500">Available-Content Completion</p>
                  <p className="mt-1 text-xl font-semibold">{String(syllabus.available_content_completion)}%</p>
                  <p className="text-[11px] text-slate-500">
                    Across {String(syllabus.available_content_topics)} topics with published materials
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                  <p className="text-xs text-slate-500">Study Streak (Asia/Kolkata)</p>
                  <p className="mt-1 text-xl font-semibold">
                    {String((activity?.streak as Record<string, unknown>)?.current_streak ?? 0)} days
                  </p>
                  <p className="text-[11px] text-slate-500">
                    Longest: {String((activity?.streak as Record<string, unknown>)?.longest_streak ?? 0)} days
                  </p>
                </div>
              </div>

              <div className="space-y-2 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                <h2 className="text-sm font-semibold">Subject Syllabus Completion</h2>
                {((syllabus.subjects as Array<Record<string, unknown>>) || []).map((s) => (
                  <div key={String(s.subject_id)} className="space-y-1 py-1.5">
                    <div className="flex justify-between text-xs">
                      <span className="font-medium">{String(s.name_en)}</span>
                      <span>{String(s.completion_percentage)}%</span>
                    </div>
                    <div className="h-2 overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                      <div
                        className="h-full bg-indigo-600"
                        style={{ width: `${Number(s.completion_percentage || 0)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {tab === "insights" && (
            <div className="space-y-6">
              <div className="flex flex-wrap gap-2">
                <button
                  onClick={() => void handleGenerateInsights()}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-medium text-white hover:bg-indigo-700"
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  Generate Grounded AI Insights
                </button>
                <button
                  onClick={() => void handleGenerateReport("pdf")}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium hover:bg-slate-100 dark:border-slate-700"
                >
                  <Download className="h-3.5 w-3.5" />
                  Export PDF Report
                </button>
                <button
                  onClick={() => void handleGenerateReport("xlsx")}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium hover:bg-slate-100 dark:border-slate-700"
                >
                  <BookOpen className="h-3.5 w-3.5" />
                  Export Excel Report
                </button>
              </div>

              {insights.length > 0 && (
                <div className="space-y-3">
                  {insights.map((ins) => (
                    <div key={String(ins.id)} className="rounded-xl border border-indigo-200 bg-indigo-50/40 p-4 text-xs dark:border-indigo-900 dark:bg-indigo-950/20">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-indigo-700 dark:text-indigo-300">{String(ins.title)}</span>
                        <span className="text-[11px] text-slate-500">{String(ins.model_name)}</span>
                      </div>
                      <p className="mt-2 whitespace-pre-wrap leading-relaxed text-slate-800 dark:text-slate-200">
                        {String(ins.description)}
                      </p>
                      <p className="mt-2 text-[11px] text-slate-500">{String(ins.evidence_limitations || "")}</p>
                    </div>
                  ))}
                </div>
              )}

              <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                <h2 className="mb-3 flex items-center gap-1.5 text-sm font-semibold">
                  <Award className="h-4 w-4 text-indigo-600" />
                  Generated Reports
                </h2>
                {reports.length === 0 ? (
                  <p className="text-xs text-slate-500">No generated reports yet.</p>
                ) : (
                  <div className="space-y-2">
                    {reports.map((r) => (
                      <div key={String(r.id)} className="flex items-center justify-between rounded-lg border border-slate-200 p-2.5 text-xs dark:border-slate-800">
                        <span>
                          {String(r.report_type)} ({String(r.report_format).toUpperCase()}) ·{" "}
                          {String(r.reporting_period_start)} → {String(r.reporting_period_end)}
                        </span>
                        <a
                          href={apiClient.analyticsReportDownloadUrl(String(r.id))}
                          className="font-medium text-indigo-600 hover:underline"
                        >
                          Download
                        </a>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
