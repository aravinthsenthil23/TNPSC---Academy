import { useEffect, useState } from "react";
import { Check, Megaphone, Plus, RefreshCw, Sparkles } from "lucide-react";
import { apiClient } from "@/lib/api-client";

export function AdminCurrentAffairsPage() {
  const [sources, setSources] = useState<Array<Record<string, unknown>>>([]);
  const [articles, setArticles] = useState<Array<Record<string, unknown>>>([]);
  const [titleEn, setTitleEn] = useState("");
  const [sourceName, setSourceName] = useState("PIB India");
  const [sourceUrl, setSourceUrl] = useState("https://pib.gov.in");
  const [summaryEn, setSummaryEn] = useState("");
  const [category, setCategory] = useState("TAMIL_NADU");
  const [annTitle, setAnnTitle] = useState("");
  const [annBody, setAnnBody] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const loadAll = async () => {
    try {
      const [s, a] = await Promise.all([
        apiClient.adminCurrentAffairsSources(),
        apiClient.adminCurrentAffairsArticles(),
      ]);
      setSources(s);
      setArticles(a);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load current affairs admin.");
    }
  };

  useEffect(() => {
    void loadAll();
  }, []);

  const handleCreateArticle = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiClient.adminCurrentAffairsCreateArticle({
        title_en: titleEn,
        source_name: sourceName,
        source_url: sourceUrl,
        summary_en: summaryEn,
        category,
      });
      setTitleEn("");
      setSummaryEn("");
      setMsg("Current affairs draft created (pending review).");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create article.");
    }
  };

  const handleBroadcast = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!annTitle.trim() || !annBody.trim()) return;
    try {
      const res = await apiClient.adminBroadcastAnnouncement(annTitle.trim(), annBody.trim());
      setAnnTitle("");
      setAnnBody("");
      setMsg(`Announcement sent to ${String(res.recipients)} approved users.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send announcement.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">
            Current Affairs & Announcements Studio
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Verify official sources, generate Gemini drafts, approve articles, and broadcast announcements.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadAll()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700"
        >
          <RefreshCw className="h-4 w-4" /> Refresh
        </button>
      </div>

      {error && <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}
      {msg && <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">{msg}</div>}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <form onSubmit={(e) => void handleCreateArticle(e)} className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-lg font-semibold">Create Current Affairs Draft</h2>
          <input
            type="text"
            required
            value={titleEn}
            onChange={(e) => setTitleEn(e.target.value)}
            placeholder="Article Title (English)"
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
          <div className="grid grid-cols-2 gap-2">
            <input
              type="text"
              required
              value={sourceName}
              onChange={(e) => setSourceName(e.target.value)}
              placeholder="Official Source Name"
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            >
              <option value="TAMIL_NADU">Tamil Nadu</option>
              <option value="NATIONAL">National</option>
              <option value="GOVERNMENT_SCHEMES">Government Schemes</option>
              <option value="ECONOMY">Economy</option>
            </select>
          </div>
          <input
            type="url"
            required
            value={sourceUrl}
            onChange={(e) => setSourceUrl(e.target.value)}
            placeholder="Official Source URL"
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
          <textarea
            required
            rows={3}
            value={summaryEn}
            onChange={(e) => setSummaryEn(e.target.value)}
            placeholder="Grounded summary from official source..."
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
          <button type="submit" className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white">
            <Plus className="h-4 w-4" /> Save Draft
          </button>
        </form>

        <form onSubmit={(e) => void handleBroadcast(e)} className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="flex items-center gap-2 text-lg font-semibold">
            <Megaphone className="h-5 w-5 text-indigo-600" /> Broadcast Notification
          </h2>
          <input
            type="text"
            required
            value={annTitle}
            onChange={(e) => setAnnTitle(e.target.value)}
            placeholder="Announcement Title"
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
          <textarea
            required
            rows={3}
            value={annBody}
            onChange={(e) => setAnnBody(e.target.value)}
            placeholder="Announcement message for approved students..."
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
          <button type="submit" className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white dark:bg-indigo-600">
            Send In-App Announcement
          </button>
          <p className="text-xs text-slate-500">Registered official sources: {sources.length}</p>
        </form>
      </div>

      <div className="space-y-3">
        <h2 className="text-lg font-semibold">Current Affairs Review Queue ({articles.length})</h2>
        {articles.map((a) => (
          <div key={String(a.id)} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <div>
              <p className="font-semibold">{String(a.title_en)}</p>
              <p className="text-xs text-slate-500">
                {String(a.category)} · {String(a.source_name)} · {String(a.verification_status)} / {String(a.publication_status)}
              </p>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={async () => {
                  await apiClient.adminCurrentAffairsGenerateDraft(String(a.id));
                  await loadAll();
                }}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs dark:border-slate-700"
              >
                <Sparkles className="h-3.5 w-3.5" /> Gemini Draft
              </button>
              {a.publication_status !== "PUBLISHED" && (
                <button
                  type="button"
                  onClick={async () => {
                    await apiClient.adminCurrentAffairsReviewArticle(String(a.id), "VERIFIED", true);
                    await loadAll();
                  }}
                  className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1.5 text-xs font-medium text-white"
                >
                  <Check className="h-3.5 w-3.5" /> Verify & Publish
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
