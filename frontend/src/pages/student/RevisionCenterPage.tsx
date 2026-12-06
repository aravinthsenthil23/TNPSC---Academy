import { useEffect, useState } from "react";
import { AlertCircle, Clock, Layers, RefreshCw } from "lucide-react";
import { apiClient } from "@/lib/api-client";

interface RevisionItem {
  id: string;
  resource_type: string;
  resource_id: string;
  title: string;
  current_interval_days: number;
  review_count: number;
  next_review_at: string;
  status: string;
}

export function RevisionCenterPage() {
  const [dash, setDash] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const loadDash = async () => {
    setLoading(true);
    setError(null);
    try {
      setDash(await apiClient.revisionDashboard(25));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load revision center.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadDash();
  }, []);

  const handleRate = async (scheduleId: string, rating: "AGAIN" | "HARD" | "GOOD" | "EASY") => {
    setBusyId(scheduleId);
    setError(null);
    try {
      await apiClient.revisionRecordReview(
        scheduleId,
        rating,
        undefined,
        `${scheduleId}-${Date.now()}`
      );
      await loadDash();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to record review.");
    } finally {
      setBusyId(null);
    }
  };

  if (loading) {
    return <div className="h-48 animate-pulse rounded-xl bg-slate-200 dark:bg-slate-800" />;
  }

  const queue = (dash?.queue as RevisionItem[] | undefined) ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">Intelligent Revision Center</h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Spaced repetition queue, mistake recovery, and flashcard decks.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadDash()}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium dark:border-slate-700"
        >
          <RefreshCw className="h-4 w-4" />
          Refresh
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <span className="text-xs font-medium text-slate-500">DUE TODAY</span>
          <p className="mt-1 text-2xl font-bold text-slate-900 dark:text-slate-100">
            {String(dash?.due_today_count ?? 0)}
          </p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <span className="text-xs font-medium text-amber-600">OVERDUE</span>
          <p className="mt-1 text-2xl font-bold text-amber-600">{String(dash?.overdue_count ?? 0)}</p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <span className="text-xs font-medium text-slate-500">UPCOMING</span>
          <p className="mt-1 text-2xl font-bold text-slate-900 dark:text-slate-100">
            {String(dash?.upcoming_count ?? 0)}
          </p>
        </div>
      </div>

      {typeof dash?.backlog_note === "string" && (
        <div className="flex items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{dash.backlog_note}</span>
        </div>
      )}

      <div className="space-y-3">
        <h2 className="flex items-center gap-2 text-lg font-semibold text-slate-900 dark:text-slate-100">
          <Layers className="h-5 w-5 text-indigo-600" />
          Active Revision Queue
        </h2>
        {queue.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500 dark:border-slate-700">
            No revision items due right now. Completed topics and mistakes will appear here automatically.
          </div>
        ) : (
          queue.map((item) => (
            <div
              key={item.id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
            >
              <div>
                <div className="flex items-center gap-2">
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                    {item.resource_type}
                  </span>
                  <span className="font-semibold text-slate-900 dark:text-slate-100">{item.title}</span>
                </div>
                <p className="mt-1 text-xs text-slate-500">
                  <Clock className="mr-1 inline h-3 w-3" />
                  Interval: {item.current_interval_days}d · Reviews: {item.review_count}
                </p>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {(["AGAIN", "HARD", "GOOD", "EASY"] as const).map((rating) => (
                  <button
                    key={rating}
                    type="button"
                    disabled={busyId === item.id}
                    onClick={() => void handleRate(item.id, rating)}
                    className={`rounded-lg px-3 py-1.5 text-xs font-medium text-white disabled:opacity-50 ${
                      rating === "AGAIN"
                        ? "bg-red-600 hover:bg-red-700"
                        : rating === "HARD"
                          ? "bg-amber-600 hover:bg-amber-700"
                          : rating === "GOOD"
                            ? "bg-indigo-600 hover:bg-indigo-700"
                            : "bg-emerald-600 hover:bg-emerald-700"
                    }`}
                  >
                    {rating}
                  </button>
                ))}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
