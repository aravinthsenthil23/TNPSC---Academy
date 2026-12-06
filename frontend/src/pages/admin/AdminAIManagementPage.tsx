import { useEffect, useState } from "react";
import { Activity, Cpu, FileCode2, Settings2 } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiClient } from "../../lib/api-client";

export function AdminAIManagementPage() {
  const [tab, setTab] = useState<"telemetry" | "settings" | "prompts">("telemetry");
  const [dashboard, setDashboard] = useState<{
    kpis: Record<string, number>;
    charts: {
      requests_by_model: Array<{ model: string; count: number }>;
      requests_by_operation: Array<{ operation: string; count: number }>;
      errors_by_code: Array<{ error: string; count: number }>;
    };
    model_status: Record<string, unknown>;
  } | null>(null);
  const [settings, setSettings] = useState<Record<string, unknown> | null>(null);
  const [prompts, setPrompts] = useState<
    Array<{
      id: string;
      prompt_key: string;
      prompt_name: string;
      active_version_id: string | null;
      versions: Array<{
        id: string;
        version_number: number;
        status: string;
        prompt_content: string;
      }>;
    }>
  >([]);
  const [newPromptKey, setNewPromptKey] = useState("tnpsc_tutor");
  const [newPromptName, setNewPromptName] = useState("TNPSC Tutor Prompt");
  const [newPromptContent, setNewPromptContent] = useState("");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const loadAll = async () => {
    try {
      const [dash, cfg, prm] = await Promise.all([
        apiClient.adminAiGetDashboard(),
        apiClient.adminAiGetSettings(),
        apiClient.adminAiListPrompts(),
      ]);
      setDashboard(dash);
      setSettings(cfg);
      setPrompts(prm);
    } catch {
      // handled gracefully
    }
  };

  useEffect(() => {
    void loadAll();
  }, []);

  const handleSaveSettings = async () => {
    if (!settings) return;
    await apiClient.adminAiUpdateSettings({
      copilot_enabled: Boolean(settings.copilot_enabled),
      daily_request_limit: Number(settings.daily_request_limit),
      global_monthly_token_budget: Number(settings.global_monthly_token_budget),
      search_grounding_enabled: Boolean(settings.search_grounding_enabled),
      fallback_enabled: Boolean(settings.fallback_enabled),
    });
    setStatusMsg("AI settings saved.");
    await loadAll();
  };

  const handleCreatePrompt = async () => {
    if (!newPromptContent.trim()) return;
    await apiClient.adminAiCreatePrompt({
      prompt_key: newPromptKey,
      prompt_name: newPromptName,
      prompt_content: newPromptContent,
      activate: true,
    });
    setNewPromptContent("");
    setStatusMsg("Prompt version created and activated.");
    await loadAll();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 dark:text-slate-100">
            AI Copilot & Gemini Management
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Monitor token telemetry, configure model quotas, and manage versioned prompts.
          </p>
        </div>
        <div className="flex gap-1.5 rounded-lg border border-slate-200 bg-white p-1 dark:border-slate-800 dark:bg-slate-900">
          <button
            onClick={() => setTab("telemetry")}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium ${tab === "telemetry" ? "bg-indigo-600 text-white" : "text-slate-700 dark:text-slate-300"}`}
          >
            <Activity className="h-3.5 w-3.5" />
            Telemetry
          </button>
          <button
            onClick={() => setTab("settings")}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium ${tab === "settings" ? "bg-indigo-600 text-white" : "text-slate-700 dark:text-slate-300"}`}
          >
            <Settings2 className="h-3.5 w-3.5" />
            Settings & Quotas
          </button>
          <button
            onClick={() => setTab("prompts")}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium ${tab === "prompts" ? "bg-indigo-600 text-white" : "text-slate-700 dark:text-slate-300"}`}
          >
            <FileCode2 className="h-3.5 w-3.5" />
            Prompt Registry
          </button>
        </div>
      </div>

      {statusMsg && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-700">
          {statusMsg}
        </div>
      )}

      {tab === "telemetry" && dashboard && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { label: "Total AI Requests", value: dashboard.kpis.total_requests },
              { label: "Success / Failed", value: `${dashboard.kpis.successful_requests} / ${dashboard.kpis.failed_requests}` },
              { label: "Total Input + Output Tokens", value: `${dashboard.kpis.total_input_tokens + dashboard.kpis.total_output_tokens}` },
              { label: "Estimated API Cost (USD)", value: `$${dashboard.kpis.estimated_cost_usd}` },
              { label: "Requests Today", value: dashboard.kpis.requests_today },
              { label: "Active AI Users", value: dashboard.kpis.active_ai_users },
              { label: "Avg Response Latency", value: `${dashboard.kpis.avg_latency_ms} ms` },
              { label: "Helpful / Unhelpful", value: `${dashboard.kpis.helpful_feedback} / ${dashboard.kpis.unhelpful_feedback}` },
            ].map((card) => (
              <div
                key={card.label}
                className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
              >
                <p className="text-xs text-slate-500">{card.label}</p>
                <p className="mt-1 text-xl font-semibold text-slate-900 dark:text-slate-100">
                  {card.value}
                </p>
              </div>
            ))}
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <div className="mb-3 flex items-center gap-2">
              <Cpu className="h-4 w-4 text-indigo-600" />
              <h2 className="text-sm font-semibold">Requests by Model</h2>
            </div>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={dashboard.charts.requests_by_model}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="model" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#4F46E5" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      {tab === "settings" && settings && (
        <div className="max-w-2xl space-y-4 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <label className="flex items-center justify-between text-sm">
            <span>Enable Student AI Copilot</span>
            <input
              type="checkbox"
              checked={Boolean(settings.copilot_enabled)}
              onChange={(e) => setSettings({ ...settings, copilot_enabled: e.target.checked })}
            />
          </label>
          <label className="flex items-center justify-between text-sm">
            <span>Enable Google Search Grounding (Current Affairs)</span>
            <input
              type="checkbox"
              checked={Boolean(settings.search_grounding_enabled)}
              onChange={(e) =>
                setSettings({ ...settings, search_grounding_enabled: e.target.checked })
              }
            />
          </label>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="text-xs text-slate-500">Per-User Daily Request Limit</label>
              <input
                type="number"
                value={Number(settings.daily_request_limit || 100)}
                onChange={(e) =>
                  setSettings({ ...settings, daily_request_limit: Number(e.target.value) })
                }
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
            <div>
              <label className="text-xs text-slate-500">Global Monthly Token Budget</label>
              <input
                type="number"
                value={Number(settings.global_monthly_token_budget || 5000000)}
                onChange={(e) =>
                  setSettings({
                    ...settings,
                    global_monthly_token_budget: Number(e.target.value),
                  })
                }
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
          </div>
          <button
            onClick={() => void handleSaveSettings()}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-medium text-white hover:bg-indigo-700"
          >
            Save AI Configuration
          </button>
        </div>
      )}

      {tab === "prompts" && (
        <div className="space-y-4">
          <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="text-sm font-semibold">Create & Activate Prompt Version</h2>
            <div className="mt-3 grid gap-3 sm:grid-cols-2">
              <input
                value={newPromptKey}
                onChange={(e) => setNewPromptKey(e.target.value)}
                placeholder="prompt_key (e.g. tnpsc_tutor)"
                className="rounded-md border border-slate-300 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
              />
              <input
                value={newPromptName}
                onChange={(e) => setNewPromptName(e.target.value)}
                placeholder="Prompt Name"
                className="rounded-md border border-slate-300 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
            <textarea
              rows={3}
              value={newPromptContent}
              onChange={(e) => setNewPromptContent(e.target.value)}
              placeholder="System prompt instructions..."
              className="mt-3 w-full rounded-md border border-slate-300 p-2.5 text-xs dark:border-slate-700 dark:bg-slate-950"
            />
            <button
              onClick={() => void handleCreatePrompt()}
              className="mt-2 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white"
            >
              Publish Prompt Version
            </button>
          </div>

          <div className="space-y-2">
            {prompts.map((p) => (
              <div
                key={p.id}
                className="rounded-xl border border-slate-200 bg-white p-4 text-xs dark:border-slate-800 dark:bg-slate-900"
              >
                <div className="font-semibold text-slate-900 dark:text-slate-100">
                  {p.prompt_name} ({p.prompt_key})
                </div>
                <p className="mt-1 text-slate-500">Versions: {p.versions.length}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
