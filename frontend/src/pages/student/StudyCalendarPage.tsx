import { useEffect, useState } from "react";
import { Calendar as CalendarIcon, Download, Plus } from "lucide-react";
import { apiClient } from "@/lib/api-client";

interface CalendarEvent {
  id: string;
  title: string;
  task_type: string;
  priority: string;
  status: string;
  scheduled_start: string;
  scheduled_end: string;
  estimated_duration_minutes: number;
}

export function StudyCalendarPage() {
  const [events, setEvents] = useState<CalendarEvent[]>([]);
  const [view, setView] = useState<"agenda" | "week" | "month">("agenda");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [newTitle, setNewTitle] = useState("");
  const [newDate, setNewDate] = useState(new Date().toISOString().slice(0, 10));

  const loadEvents = async () => {
    setLoading(true);
    try {
      const data = await apiClient.studyCalendarEvents();
      setEvents(data as unknown as CalendarEvent[]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load calendar.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadEvents();
  }, []);

  const handleAddEvent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim()) return;
    setError(null);
    try {
      const start = new Date(`${newDate}T09:00:00+05:30`).toISOString();
      const end = new Date(`${newDate}T09:45:00+05:30`).toISOString();
      await apiClient.studyCalendarCreateEvent({
        title: newTitle.trim(),
        task_type: "CUSTOM_STUDY",
        scheduled_start: start,
        scheduled_end: end,
      });
      setNewTitle("");
      await loadEvents();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create event.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">Study Calendar</h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Timezone: Asia/Kolkata (IST). Manage study sessions, revisions, and ICS export.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {(["agenda", "week", "month"] as const).map((v) => (
            <button
              key={v}
              type="button"
              onClick={() => setView(v)}
              className={`rounded-lg px-3 py-1.5 text-sm font-medium capitalize ${
                view === v
                  ? "bg-slate-900 text-white dark:bg-indigo-600"
                  : "border border-slate-300 text-slate-700 dark:border-slate-700 dark:text-slate-300"
              }`}
            >
              {v}
            </button>
          ))}
          <a
            href={apiClient.studyCalendarExportUrl()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-200"
          >
            <Download className="h-4 w-4" />
            Export .ICS
          </a>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <form onSubmit={(e) => void handleAddEvent(e)} className="flex flex-wrap gap-2 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
        <input
          type="text"
          value={newTitle}
          onChange={(e) => setNewTitle(e.target.value)}
          placeholder="Add custom study session..."
          className="min-w-[200px] flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
        />
        <input
          type="date"
          value={newDate}
          onChange={(e) => setNewDate(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
        />
        <button
          type="submit"
          className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
        >
          <Plus className="h-4 w-4" />
          Add Session
        </button>
      </form>

      {loading ? (
        <div className="h-40 animate-pulse rounded-xl bg-slate-200 dark:bg-slate-800" />
      ) : events.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500 dark:border-slate-700">
          <CalendarIcon className="mx-auto mb-2 h-8 w-8 text-slate-400" />
          No calendar events in the current window.
        </div>
      ) : (
        <div className="space-y-2">
          {events.map((ev) => (
            <div
              key={ev.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
            >
              <div>
                <p className="font-semibold text-slate-900 dark:text-slate-100">{ev.title}</p>
                <p className="text-xs text-slate-500">
                  {new Date(ev.scheduled_start).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" })} · {ev.estimated_duration_minutes} mins · {ev.task_type}
                </p>
              </div>
              <span className="rounded bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                {ev.status}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
