import { useEffect, useState } from "react";
import { Bell, Save, Shield } from "lucide-react";
import { useTheme } from "@/contexts/ThemeContext";
import { apiClient } from "@/lib/api-client";

export function StudentSettingsPage() {
  const { theme, setTheme } = useTheme();
  const [inApp, setInApp] = useState(true);
  const [emailEnabled, setEmailEnabled] = useState(true);
  const [quietStart, setQuietStart] = useState("");
  const [quietEnd, setQuietEnd] = useState("");
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void (async () => {
      try {
        const pref = await apiClient.notificationPreferencesGet();
        setInApp(Boolean(pref.in_app_enabled));
        setEmailEnabled(Boolean(pref.email_enabled));
        setQuietStart(String(pref.quiet_hours_start || ""));
        setQuietEnd(String(pref.quiet_hours_end || ""));
      } catch {
        // Use defaults
      }
    })();
  }, []);

  const handleSave = async () => {
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      await apiClient.notificationPreferencesPut({
        in_app_enabled: inApp,
        email_enabled: emailEnabled,
        quiet_hours_start: quietStart || null,
        quiet_hours_end: quietEnd || null,
        timezone: "Asia/Kolkata",
        disabled_categories: [],
      });
      setMessage("Notification & display preferences saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save preferences.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">Account & Preferences</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Manage theme, notification channels, quiet hours (Asia/Kolkata), and privacy controls.
        </p>
      </div>

      {error && <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}
      {message && <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">{message}</div>}

      <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="flex items-center gap-2 text-lg font-semibold text-slate-900 dark:text-slate-100">
          <Bell className="h-5 w-5 text-indigo-600" />
          Notification Preferences
        </h2>
        <div className="mt-4 space-y-3 text-sm">
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={inApp} onChange={(e) => setInApp(e.target.checked)} />
            <span>Enable in-app learning reminders & announcements</span>
          </label>
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={emailEnabled} onChange={(e) => setEmailEnabled(e.target.checked)} />
            <span>Enable email notifications (account security emails remain mandatory)</span>
          </label>
          <div className="grid grid-cols-1 gap-4 pt-2 md:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-500">Quiet Hours Start (HH:MM)</label>
              <input
                type="time"
                value={quietStart}
                onChange={(e) => setQuietStart(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-500">Quiet Hours End (HH:MM)</label>
              <input
                type="time"
                value={quietEnd}
                onChange={(e) => setQuietEnd(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
          </div>
        </div>
        <button
          type="button"
          disabled={saving}
          onClick={() => void handleSave()}
          className="mt-5 inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          <Save className="h-4 w-4" />
          {saving ? "Saving..." : "Save Preferences"}
        </button>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="flex items-center gap-2 text-lg font-semibold text-slate-900 dark:text-slate-100">
          <Shield className="h-5 w-5 text-indigo-600" />
          Appearance
        </h2>
        <div className="mt-3 flex gap-2">
          {(["light", "dark"] as const).map((tMode) => (
            <button
              key={tMode}
              type="button"
              onClick={() => setTheme(tMode)}
              className={`rounded-lg px-4 py-2 text-sm font-medium capitalize ${
                theme === tMode
                  ? "bg-slate-900 text-white dark:bg-indigo-600"
                  : "border border-slate-300 dark:border-slate-700"
              }`}
            >
              {tMode} Theme
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
