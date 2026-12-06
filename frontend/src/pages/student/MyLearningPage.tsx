import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Bot,
  Calendar,
  CheckCircle2,
  Compass,
  Flame,
  Plus,
  RefreshCw,
  Sparkles,
  Target,
  Trash2,
} from "lucide-react";
import { apiClient } from "@/lib/api-client";

interface GoalItem {
  id: string;
  goal_type: string;
  title: string;
  target_value: number;
  current_value: number;
  progress_percentage: number;
  target_date?: string | null;
  status: string;
}

export function MyLearningPage() {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [profileState, setProfileState] = useState<Record<string, unknown> | null>(null);
  const [nextAction, setNextAction] = useState<Record<string, unknown> | null>(null);
  const [todaySummary, setTodaySummary] = useState<Record<string, unknown> | null>(null);
  const [goals, setGoals] = useState<GoalItem[]>([]);
  const [priorities, setPriorities] = useState<Array<Record<string, unknown>>>([]);
  const [exams, setExams] = useState<Array<Record<string, unknown>>>([]);

  // 5-Step Onboarding Wizard state
  const [showWizard, setShowWizard] = useState(false);
  const [wizardStep, setWizardStep] = useState(1);
  const [targetExamId, setTargetExamId] = useState("");
  const [targetExamDate, setTargetExamDate] = useState("");
  const [examDateSource, setExamDateSource] = useState("STUDENT_EXPECTED");
  const [prepLevel, setPrepLevel] = useState("BEGINNER");
  const [dailyMinutes, setDailyMinutes] = useState(120);
  const [restDays, setRestDays] = useState<number[]>([6]);
  const [savingWizard, setSavingWizard] = useState(false);

  // Goal creation
  const [goalTitle, setGoalTitle] = useState("");
  const [goalType, setGoalType] = useState("MOCK_TESTS");
  const [goalTarget, setGoalTarget] = useState(5);

  // AI Coach quick query
  const [coachQuery, setCoachQuery] = useState("What should I study today?");
  const [coachResp, setCoachResp] = useState<Record<string, unknown> | null>(null);
  const [coachLoading, setCoachLoading] = useState(false);

  const loadAll = async () => {
    setLoading(true);
    setError(null);
    try {
      const [prof, nba, today, gList, prios, exCats] = await Promise.all([
        apiClient.learningProfileGet(),
        apiClient.adaptiveNextAction(),
        apiClient.studyTasksToday(),
        apiClient.learningGoalsList(),
        apiClient.adaptivePriorities(),
        apiClient.listExaminations().catch(() => []),
      ]);
      setProfileState(prof);
      setNextAction(nba);
      setTodaySummary(today);
      setGoals(gList as unknown as GoalItem[]);
      setPriorities(prios);
      setExams(Array.isArray(exCats) ? (exCats as unknown as Array<Record<string, unknown>>) : []);
      if (!prof.configured) {
        setShowWizard(true);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load personalized learning hub.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadAll();
  }, []);

  const handleSaveProfileAndPlan = async () => {
    setSavingWizard(true);
    setError(null);
    try {
      await apiClient.learningProfileSave({
        target_exam_id: targetExamId || null,
        target_exam_date: targetExamDate || null,
        exam_date_source: targetExamDate ? examDateSource : "OPEN_ENDED",
        preparation_level: prepLevel,
        daily_available_minutes: dailyMinutes,
        weekly_available_minutes: dailyMinutes * Math.max(1, 7 - restDays.length),
        max_daily_workload_minutes: Math.max(dailyMinutes, 180),
        rest_days: restDays,
      });
      await apiClient.studyPlansGenerate({ plan_type: "WEEKLY", auto_approve: true });
      setShowWizard(false);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save learning profile.");
    } finally {
      setSavingWizard(false);
    }
  };

  const handleCreateGoal = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!goalTitle.trim()) return;
    try {
      await apiClient.learningGoalsCreate({
        title: goalTitle.trim(),
        goal_type: goalType,
        target_value: Number(goalTarget) || 1,
      });
      setGoalTitle("");
      setGoals((await apiClient.learningGoalsList()) as unknown as GoalItem[]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to create goal.");
    }
  };

  const handleAskCoach = async () => {
    setCoachLoading(true);
    try {
      const res = await apiClient.copilotLearningCoach(coachQuery);
      setCoachResp(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "AI Learning Coach temporarily unavailable.");
    } finally {
      setCoachLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="h-24 animate-pulse rounded-xl bg-slate-200 dark:bg-slate-800" />
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <div className="h-32 animate-pulse rounded-xl bg-slate-200 dark:bg-slate-800" />
          <div className="h-32 animate-pulse rounded-xl bg-slate-200 dark:bg-slate-800" />
          <div className="h-32 animate-pulse rounded-xl bg-slate-200 dark:bg-slate-800" />
        </div>
      </div>
    );
  }

  const profile = (profileState?.profile as Record<string, unknown> | null) ?? null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">My Learning Academy</h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Personalized daily direction, priority topics, goals, and adaptive coaching.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => {
              setWizardStep(1);
              setShowWizard((v) => !v);
            }}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
          >
            <Compass className="h-4 w-4 text-indigo-600" />
            {profile ? "Configure Profile" : "Start Setup Wizard"}
          </button>
          <button
            type="button"
            onClick={() => void loadAll()}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-3 py-2 text-sm font-medium text-white hover:bg-indigo-700"
          >
            <RefreshCw className="h-4 w-4" />
            Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900/50 dark:bg-red-950/40 dark:text-red-300">
          {error}
        </div>
      )}

      {/* 5-Step Onboarding Wizard */}
      {showWizard && (
        <div className="rounded-xl border border-indigo-200 bg-white p-6 shadow-sm dark:border-indigo-900/50 dark:bg-slate-900">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-lg font-semibold text-slate-900 dark:text-slate-100">
              Learning Setup Wizard — Step {wizardStep} of 5
            </h2>
            <span className="text-xs font-medium text-indigo-600">
              {["Select Exam", "Exam Goal", "Availability", "Diagnostic", "Generate Roadmap"][wizardStep - 1]}
            </span>
          </div>

          {wizardStep === 1 && (
            <div className="space-y-3">
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">
                Target TNPSC Examination
              </label>
              <select
                value={targetExamId}
                onChange={(e) => setTargetExamId(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              >
                <option value="">Select examination (optional)</option>
                {exams.map((ex) => (
                  <option key={String(ex.id)} value={String(ex.id)}>
                    {String(ex.name_en || ex.name)}
                  </option>
                ))}
              </select>
            </div>
          )}

          {wizardStep === 2 && (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">
                  Expected Exam Date (Optional)
                </label>
                <input
                  type="date"
                  value={targetExamDate}
                  onChange={(e) => setTargetExamDate(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">
                  Date Source
                </label>
                <select
                  value={examDateSource}
                  onChange={(e) => setExamDateSource(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                >
                  <option value="STUDENT_EXPECTED">Student Expected Date</option>
                  <option value="OFFICIAL_CONFIRMED">Official Confirmed Date</option>
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">
                  Current Preparation Level
                </label>
                <select
                  value={prepLevel}
                  onChange={(e) => setPrepLevel(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                >
                  <option value="BEGINNER">Beginner</option>
                  <option value="INTERMEDIATE">Intermediate</option>
                  <option value="ADVANCED">Advanced</option>
                  <option value="REVISION_STAGE">Revision Stage</option>
                </select>
              </div>
            </div>
          )}

          {wizardStep === 3 && (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">
                  Daily Available Study Minutes
                </label>
                <input
                  type="number"
                  min={15}
                  max={720}
                  value={dailyMinutes}
                  onChange={(e) => setDailyMinutes(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">
                  Protected Rest Day (0=Mon .. 6=Sun)
                </label>
                <div className="mt-2 flex flex-wrap gap-2">
                  {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((lbl, idx) => {
                    const active = restDays.includes(idx);
                    return (
                      <button
                        key={lbl}
                        type="button"
                        onClick={() =>
                          setRestDays((prev) =>
                            prev.includes(idx) ? prev.filter((x) => x !== idx) : [...prev, idx]
                          )
                        }
                        className={`rounded-md px-2.5 py-1 text-xs font-medium ${
                          active
                            ? "bg-indigo-600 text-white"
                            : "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                        }`}
                      >
                        {lbl}
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>
          )}

          {wizardStep === 4 && (
            <div className="space-y-2 text-sm text-slate-600 dark:text-slate-300">
              <p>
                You can take an optional adaptive diagnostic practice test anytime to calibrate topic mastery, or proceed now with a limited-data starter plan.
              </p>
              <Link
                to="/dashboard/adaptive-practice"
                className="inline-flex items-center gap-1.5 font-medium text-indigo-600 hover:underline"
              >
                Open Adaptive Diagnostic Practice →
              </Link>
            </div>
          )}

          {wizardStep === 5 && (
            <div className="space-y-2 text-sm text-slate-700 dark:text-slate-300">
              <p>
                Ready to save your profile ({dailyMinutes} mins/day, level: {prepLevel}) and generate your initial weekly preparation plan.
              </p>
            </div>
          )}

          <div className="mt-6 flex justify-between">
            <button
              type="button"
              disabled={wizardStep === 1}
              onClick={() => setWizardStep((s) => Math.max(1, s - 1))}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm disabled:opacity-40 dark:border-slate-700"
            >
              Back
            </button>
            {wizardStep < 5 ? (
              <button
                type="button"
                onClick={() => setWizardStep((s) => Math.min(5, s + 1))}
                className="rounded-lg bg-indigo-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-indigo-700"
              >
                Next
              </button>
            ) : (
              <button
                type="button"
                disabled={savingWizard}
                onClick={() => void handleSaveProfileAndPlan()}
                className="rounded-lg bg-emerald-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                {savingWizard ? "Generating..." : "Save & Generate Plan"}
              </button>
            )}
          </div>
        </div>
      )}

      {/* KPI Summary Cards */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>TODAY'S PROGRESS</span>
            <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900 dark:text-slate-100">
            {String(todaySummary?.completed_tasks ?? 0)} / {String(todaySummary?.total_tasks ?? 0)}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            {String(todaySummary?.scheduled_minutes ?? 0)} mins scheduled today
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>EXAM COUNTDOWN</span>
            <Calendar className="h-4 w-4 text-indigo-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900 dark:text-slate-100">
            {profile?.remaining_calendar_days !== null && profile?.remaining_calendar_days !== undefined
              ? `${String(profile.remaining_calendar_days)} days`
              : "Open-ended"}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            {String(profile?.target_exam_name || "No exam selected")} ({String(profile?.exam_date_source || "OPEN_ENDED")})
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>DAILY CAPACITY</span>
            <Flame className="h-4 w-4 text-amber-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900 dark:text-slate-100">
            {String(profile?.daily_available_minutes ?? 120)} mins
          </p>
          <p className="mt-1 text-xs text-slate-500">Level: {String(profile?.preparation_level ?? "BEGINNER")}</p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>PRIORITY TOPICS</span>
            <Target className="h-4 w-4 text-indigo-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900 dark:text-slate-100">{priorities.length}</p>
          <Link to="/dashboard/study-planner" className="mt-1 inline-block text-xs font-medium text-indigo-600 hover:underline">
            Open Study Planner →
          </Link>
        </div>
      </div>

      {/* Next Best Action + AI Learning Coach */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center gap-2 text-sm font-semibold text-indigo-600">
            <Sparkles className="h-4 w-4" />
            Next Best Action
          </div>
          <h2 className="mt-2 text-lg font-semibold text-slate-900 dark:text-slate-100">
            {String(nextAction?.title || "Configure your learning profile")}
          </h2>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            {String(nextAction?.reason || "")}
          </p>
          <div className="mt-4 flex flex-wrap items-center gap-3 text-xs text-slate-500">
            <span>Priority: {String(nextAction?.priority || "MEDIUM")}</span>
            <span>Estimated Duration: ~{String(nextAction?.estimated_duration_minutes ?? 15)} mins</span>
          </div>
          {typeof nextAction?.resource_link === "string" && (
            <Link
              to={nextAction.resource_link}
              className="mt-4 inline-flex items-center rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-indigo-700"
            >
              Start Recommended Activity →
            </Link>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-slate-100">
            <Bot className="h-4 w-4 text-indigo-600" />
            AI Personal Learning Coach
          </div>
          <div className="mt-3 flex gap-2">
            <input
              type="text"
              value={coachQuery}
              onChange={(e) => setCoachQuery(e.target.value)}
              placeholder="Ask: What should I study today?"
              className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
            <button
              type="button"
              disabled={coachLoading}
              onClick={() => void handleAskCoach()}
              className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50 dark:bg-indigo-600"
            >
              {coachLoading ? "Thinking..." : "Ask Coach"}
            </button>
          </div>
          {coachResp && (
            <div className="mt-3 rounded-lg bg-slate-50 p-3 text-sm dark:bg-slate-800/70">
              <p className="font-medium text-slate-900 dark:text-slate-100">
                {String((coachResp.guidance as Record<string, unknown>)?.preparation_summary || "")}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Model: {String(coachResp.model_used)} — {String((coachResp.guidance as Record<string, unknown>)?.evidence_limitations || "")}
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Learning Goals */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="text-lg font-semibold text-slate-900 dark:text-slate-100">Learning Goals</h2>
        <form onSubmit={(e) => void handleCreateGoal(e)} className="mt-3 flex flex-wrap gap-2">
          <input
            type="text"
            value={goalTitle}
            onChange={(e) => setGoalTitle(e.target.value)}
            placeholder="Goal title (e.g., Complete 5 Mock Tests)"
            className="min-w-[220px] flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
          <select
            value={goalType}
            onChange={(e) => setGoalType(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          >
            <option value="MOCK_TESTS">Mock Tests</option>
            <option value="FLASHCARD_REVIEWS">Flashcard Reviews</option>
            <option value="WEEKLY_STUDY_MINUTES">Weekly Study Minutes</option>
          </select>
          <input
            type="number"
            min={1}
            value={goalTarget}
            onChange={(e) => setGoalTarget(Number(e.target.value))}
            className="w-24 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
          <button
            type="submit"
            className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-2 text-sm font-medium text-white hover:bg-indigo-700"
          >
            <Plus className="h-4 w-4" />
            Add Goal
          </button>
        </form>

        <div className="mt-4 space-y-3">
          {goals.length === 0 ? (
            <p className="text-sm text-slate-500">No learning goals created yet.</p>
          ) : (
            goals.map((g) => (
              <div
                key={g.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 p-3 dark:border-slate-800"
              >
                <div className="min-w-[200px] flex-1">
                  <div className="flex items-center gap-2">
                    <span className="font-medium text-slate-900 dark:text-slate-100">{g.title}</span>
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                      {g.status}
                    </span>
                  </div>
                  <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                    <div
                      className="h-full bg-indigo-600"
                      style={{ width: `${Math.min(100, g.progress_percentage)}%` }}
                    />
                  </div>
                  <p className="mt-1 text-xs text-slate-500">
                    {g.current_value} / {g.target_value} ({g.progress_percentage}%)
                  </p>
                </div>
                <button
                  type="button"
                  onClick={async () => {
                    await apiClient.learningGoalsDelete(g.id);
                    setGoals((await apiClient.learningGoalsList()) as unknown as GoalItem[]);
                  }}
                  className="rounded p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600"
                  aria-label="Delete goal"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
