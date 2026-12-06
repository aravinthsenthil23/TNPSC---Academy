import { useEffect, useState } from "react";
import { AlertTriangle, Check, CheckCircle2, Clock, Play, RefreshCw, SkipForward } from "lucide-react";
import { apiClient } from "@/lib/api-client";

interface TaskItem {
  id: string;
  task_type: string;
  title: string;
  description?: string | null;
  priority: string;
  estimated_duration_minutes: number;
  scheduled_start: string;
  scheduled_end: string;
  status: string;
  is_locked: boolean;
}

export function StudyPlannerPage() {
  const [tab, setTab] = useState<"today" | "week" | "roadmap">("today");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [todayData, setTodayData] = useState<Record<string, unknown> | null>(null);
  const [weekData, setWeekData] = useState<Record<string, unknown> | null>(null);
  const [activePlan, setActivePlan] = useState<Record<string, unknown> | null>(null);
  const [plans, setPlans] = useState<Array<Record<string, unknown>>>([]);
  const [planType, setPlanType] = useState<"WEEKLY" | "MONTHLY" | "DAILY">("WEEKLY");
  const [generating, setGenerating] = useState(false);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [td, wk, act, all] = await Promise.all([
        apiClient.studyTasksToday(),
        apiClient.studyTasksWeek(),
        apiClient.studyPlansActive(),
        apiClient.studyPlansList(),
      ]);
      setTodayData(td);
      setWeekData(wk);
      setActivePlan(act);
      setPlans(all);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load study planner.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, []);

  const handleGenerate = async () => {
    setGenerating(true);
    setError(null);
    try {
      await apiClient.studyPlansGenerate({ plan_type: planType, auto_approve: false });
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate study plan.");
    } finally {
      setGenerating(false);
    }
  };

  const handleTaskAction = async (taskId: string, action: "start" | "complete" | "skip") => {
    setError(null);
    try {
      if (action === "start") await apiClient.studyTaskStart(taskId);
      if (action === "complete") await apiClient.studyTaskComplete(taskId);
      if (action === "skip") await apiClient.studyTaskSkip(taskId);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update task.");
    }
  };

  if (loading) {
    return <div className="h-48 animate-pulse rounded-xl bg-slate-200 dark:bg-slate-800" />;
  }

  const todayTasks = (todayData?.tasks as TaskItem[] | undefined) ?? [];
  const weekTasks = (weekData?.tasks as TaskItem[] | undefined) ?? [];
  const activeVersion = (activePlan?.active_version as Record<string, unknown> | undefined) ?? undefined;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">Adaptive Study Planner</h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Deterministic daily schedule, weekly board, and preparation roadmap.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={planType}
            onChange={(e) => setPlanType(e.target.value as "WEEKLY" | "MONTHLY" | "DAILY")}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
          >
            <option value="DAILY">Daily Plan</option>
            <option value="WEEKLY">Weekly Plan</option>
            <option value="MONTHLY">Monthly Roadmap</option>
          </select>
          <button
            type="button"
            disabled={generating}
            onClick={() => void handleGenerate()}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <RefreshCw className="h-4 w-4" />
            {generating ? "Generating..." : "Generate Proposed Plan"}
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900/50 dark:bg-red-950/40 dark:text-red-300">
          {error}
        </div>
      )}

      {typeof activeVersion?.capacity_warning === "string" && (
        <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800 dark:border-amber-900/50 dark:bg-amber-950/40 dark:text-amber-200">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{activeVersion.capacity_warning}</span>
        </div>
      )}

      {/* Pending Approval Plans */}
      {plans
        .filter((p) => p.status === "PENDING_APPROVAL")
        .map((p) => (
          <div
            key={String(p.id)}
            className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-indigo-200 bg-indigo-50/70 p-4 dark:border-indigo-900 dark:bg-indigo-950/30"
          >
            <div>
              <p className="font-semibold text-slate-900 dark:text-slate-100">
                Proposed Plan Ready: {String(p.title)}
              </p>
              <p className="text-xs text-slate-600 dark:text-slate-400">
                {String(p.starts_at)} to {String(p.ends_at)} ({String(p.plan_type)})
              </p>
            </div>
            <button
              type="button"
              onClick={async () => {
                await apiClient.studyPlansApprove(String(p.id));
                await loadData();
              }}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-emerald-700"
            >
              <Check className="h-4 w-4" />
              Approve & Activate
            </button>
          </div>
        ))}

      {/* View Switcher */}
      <div className="flex gap-2 border-b border-slate-200 pb-2 dark:border-slate-800">
        {[
          { id: "today", label: "Today's Plan" },
          { id: "week", label: "Weekly Planner" },
          { id: "roadmap", label: "Monthly Roadmap & Versions" },
        ].map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id as "today" | "week" | "roadmap")}
            className={`rounded-lg px-3 py-1.5 text-sm font-medium ${
              tab === t.id
                ? "bg-slate-900 text-white dark:bg-indigo-600"
                : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "today" && (
        <div className="space-y-3">
          <div className="flex flex-wrap gap-4 text-sm text-slate-600 dark:text-slate-400">
            <span>Date: {String(todayData?.date || "")} (IST)</span>
            <span>Completed: {String(todayData?.completed_tasks ?? 0)}/{String(todayData?.total_tasks ?? 0)}</span>
            <span>Completion: {String(todayData?.completion_percentage ?? 0)}%</span>
          </div>
          {todayTasks.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500 dark:border-slate-700">
              No tasks scheduled for today. Generate and approve a study plan above.
            </div>
          ) : (
            todayTasks.map((t) => (
              <div
                key={t.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="rounded bg-indigo-50 px-2 py-0.5 text-xs font-medium text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                      {t.task_type}
                    </span>
                    <span className="font-semibold text-slate-900 dark:text-slate-100">{t.title}</span>
                  </div>
                  <p className="mt-1 text-xs text-slate-500">
                    <Clock className="mr-1 inline h-3 w-3" />
                    {t.estimated_duration_minutes} mins · Priority: {t.priority} · Status: {t.status}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  {t.status === "PENDING" && (
                    <button
                      type="button"
                      onClick={() => void handleTaskAction(t.id, "start")}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-medium hover:bg-slate-50 dark:border-slate-700"
                    >
                      <Play className="h-3.5 w-3.5" /> Start
                    </button>
                  )}
                  {t.status !== "COMPLETED" && t.status !== "SKIPPED" && (
                    <>
                      <button
                        type="button"
                        onClick={() => void handleTaskAction(t.id, "complete")}
                        className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-emerald-700"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" /> Complete
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleTaskAction(t.id, "skip")}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-medium hover:bg-slate-50 dark:border-slate-700"
                      >
                        <SkipForward className="h-3.5 w-3.5" /> Skip
                      </button>
                    </>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {tab === "week" && (
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <p className="text-sm text-slate-600 dark:text-slate-400">
              Week: {String(weekData?.week_start || "")} to {String(weekData?.week_end || "")} ({weekTasks.length} tasks)
            </p>
            {activePlan && (
              <button
                type="button"
                onClick={async () => {
                  await apiClient.studyPlansReplan(String(activePlan.id), "Student requested weekly rebalance");
                  await loadData();
                }}
                className="rounded-lg border border-indigo-300 px-3 py-1.5 text-xs font-medium text-indigo-700 hover:bg-indigo-50 dark:border-indigo-800 dark:text-indigo-300"
              >
                Replan Incomplete Tasks
              </button>
            )}
          </div>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {weekTasks.map((t) => (
              <div
                key={t.id}
                className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
              >
                <div className="flex items-center justify-between text-xs text-slate-500">
                  <span>{new Date(t.scheduled_start).toLocaleDateString()}</span>
                  <span className="font-medium">{t.status}</span>
                </div>
                <p className="mt-1 font-medium text-slate-900 dark:text-slate-100">{t.title}</p>
                <p className="mt-1 text-xs text-slate-500">{t.estimated_duration_minutes} mins · {t.priority}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "roadmap" && (
        <div className="space-y-3">
          {plans.map((p) => (
            <div
              key={String(p.id)}
              className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
            >
              <div>
                <p className="font-semibold text-slate-900 dark:text-slate-100">{String(p.title)}</p>
                <p className="text-xs text-slate-500">
                  {String(p.plan_type)} · {String(p.starts_at)} → {String(p.ends_at)} · Status: {String(p.status)}
                </p>
              </div>
              {p.status === "ACTIVE" && (
                <button
                  type="button"
                  onClick={async () => {
                    await apiClient.studyPlansPause(String(p.id));
                    await loadData();
                  }}
                  className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium dark:border-slate-700"
                >
                  Pause Plan
                </button>
              )}
              {p.status === "PAUSED" && (
                <button
                  type="button"
                  onClick={async () => {
                    await apiClient.studyPlansResume(String(p.id));
                    await loadData();
                  }}
                  className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white"
                >
                  Resume Plan
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
