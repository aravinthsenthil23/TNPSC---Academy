import { useEffect, useState } from "react";
import { Check, Plus, Sliders } from "lucide-react";
import { apiClient } from "@/lib/api-client";

export function AdminAdaptiveLearningPage() {
  const [dash, setDash] = useState<Record<string, unknown> | null>(null);
  const [configs, setConfigs] = useState<Array<Record<string, unknown>>>([]);
  const [templates, setTemplates] = useState<Array<Record<string, unknown>>>([]);
  const [weights, setWeights] = useState({
    knowledge_gap: 25,
    syllabus_relevance: 20,
    revision_urgency: 20,
    exam_deadline_pressure: 15,
    recurring_mistakes: 10,
    prerequisite_importance: 10,
  });
  const [tplTitle, setTplTitle] = useState("");
  const [tplDays, setTplDays] = useState(30);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const loadAll = async () => {
    try {
      const [d, c, t] = await Promise.all([
        apiClient.adminAdaptiveDashboard(),
        apiClient.adminAdaptiveConfigs(),
        apiClient.adminStudyPlanTemplates(),
      ]);
      setDash(d);
      setConfigs(c);
      setTemplates(t);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load admin adaptive learning workspace.");
    }
  };

  useEffect(() => {
    void loadAll();
  }, []);

  const weightSum = Object.values(weights).reduce((a, b) => a + Number(b), 0);

  const handleSaveWeights = async () => {
    setError(null);
    setMessage(null);
    if (Math.abs(weightSum - 100) > 0.01) {
      setError(`Priority weights must sum to 100% (currently ${weightSum}%).`);
      return;
    }
    try {
      const created = await apiClient.adminAdaptiveCreateConfig("PRIORITY_WEIGHTS", weights);
      await apiClient.adminAdaptiveActivateConfig(String(created.id));
      setMessage("Saved and activated new priority weight configuration.");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save weights.");
    }
  };

  const handleCreateTemplate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!tplTitle.trim()) return;
    try {
      await apiClient.adminCreateStudyPlanTemplate({
        title: tplTitle.trim(),
        recommended_duration_days: Number(tplDays) || 30,
      });
      setTplTitle("");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create template.");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">
          Admin Adaptive Learning Governance
        </h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Configure priority weights, study plan templates, and monitor adaptive learning adoption.
        </p>
      </div>

      {error && <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}
      {message && <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">{message}</div>}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
        {[
          { label: "PROFILES", val: dash?.students_with_profiles ?? 0 },
          { label: "ACTIVE PLANS", val: dash?.active_study_plans ?? 0 },
          { label: "TASK COMPLETION", val: `${String(dash?.average_plan_completion_rate ?? 0)}%` },
          { label: "ADAPTIVE PRACTICE", val: dash?.adaptive_practice_sessions ?? 0 },
        ].map((k) => (
          <div key={k.label} className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <span className="text-xs font-medium text-slate-500">{k.label}</span>
            <p className="mt-1 text-2xl font-bold text-slate-900 dark:text-slate-100">{String(k.val)}</p>
          </div>
        ))}
      </div>

      {/* Priority Weights */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center justify-between">
          <h2 className="flex items-center gap-2 text-lg font-semibold text-slate-900 dark:text-slate-100">
            <Sliders className="h-5 w-5 text-indigo-600" />
            Priority Scoring Weights (Sum: {weightSum}%)
          </h2>
          <button
            type="button"
            onClick={() => void handleSaveWeights()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-indigo-700"
          >
            <Check className="h-4 w-4" />
            Save & Activate
          </button>
        </div>
        <div className="mt-4 grid grid-cols-2 gap-4 md:grid-cols-3">
          {Object.entries(weights).map(([k, v]) => (
            <div key={k}>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-400">
                {k.replace(/_/g, " ").toUpperCase()} (%)
              </label>
              <input
                type="number"
                value={v}
                onChange={(e) => setWeights((prev) => ({ ...prev, [k]: Number(e.target.value) }))}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
          ))}
        </div>
        <p className="mt-3 text-xs text-slate-500">
          Stored configuration versions: {configs.length}
        </p>
      </div>

      {/* Templates */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="text-lg font-semibold text-slate-900 dark:text-slate-100">Study Plan Templates</h2>
        <form onSubmit={(e) => void handleCreateTemplate(e)} className="mt-3 flex flex-wrap gap-2">
          <input
            type="text"
            value={tplTitle}
            onChange={(e) => setTplTitle(e.target.value)}
            placeholder="Template title (e.g., 60-Day Group IV Roadmap)"
            className="min-w-[220px] flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
          <input
            type="number"
            min={7}
            max={365}
            value={tplDays}
            onChange={(e) => setTplDays(Number(e.target.value))}
            className="w-24 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
          <button
            type="submit"
            className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-2 text-sm font-medium text-white"
          >
            <Plus className="h-4 w-4" />
            Add Template
          </button>
        </form>
        <div className="mt-4 space-y-2">
          {templates.map((t) => (
            <div key={String(t.id)} className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-sm dark:border-slate-800">
              <span className="font-medium text-slate-900 dark:text-slate-100">{String(t.title)}</span>
              <span className="text-xs text-slate-500">{String(t.recommended_duration_days)} days · {String(t.publication_status)}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
