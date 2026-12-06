import { useEffect, useState } from "react";
import { Download, ExternalLink, Newspaper, Search } from "lucide-react";
import { apiClient } from "@/lib/api-client";

interface ArticleItem {
  id: string;
  title_en: string;
  title_ta?: string | null;
  category: string;
  source_name: string;
  source_url: string;
  original_published_date?: string | null;
  event_date?: string | null;
  summary_en: string;
  summary_ta?: string | null;
  key_facts: string[];
  revision_points: string[];
}

export function CurrentAffairsPage() {
  const [articles, setArticles] = useState<ArticleItem[]>([]);
  const [quizzes, setQuizzes] = useState<Array<Record<string, unknown>>>([]);
  const [lang, setLang] = useState<"en" | "ta">("en");
  const [category, setCategory] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAll = async () => {
    setLoading(true);
    setError(null);
    try {
      const [arts, qzs] = await Promise.all([
        apiClient.currentAffairsList(category || undefined, search || undefined),
        apiClient.currentAffairsQuizzes(),
      ]);
      setArticles(arts as unknown as ArticleItem[]);
      setQuizzes(qzs);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load current affairs.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadAll();
  }, [category]);

  const now = new Date();
  const pdfUrl = apiClient.currentAffairsMonthlyPdfUrl(now.getFullYear(), now.getMonth() + 1, lang);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">
            TNPSC Current Affairs
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Verified bilingual daily updates, source citations, quizzes, and monthly compilations.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setLang((l) => (l === "en" ? "ta" : "en"))}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-medium dark:border-slate-700"
          >
            {lang === "en" ? "தமிழ்" : "English"}
          </button>
          <a
            href={pdfUrl}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-indigo-700"
          >
            <Download className="h-4 w-4" />
            Monthly PDF
          </a>
        </div>
      </div>

      {error && <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}

      <div className="flex flex-wrap gap-2">
        <div className="relative min-w-[220px] flex-1">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && void loadAll()}
            placeholder="Search current affairs..."
            className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm dark:border-slate-700 dark:bg-slate-900"
          />
        </div>
        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
        >
          <option value="">All Categories</option>
          <option value="TAMIL_NADU">Tamil Nadu</option>
          <option value="NATIONAL">National</option>
          <option value="INTERNATIONAL">International</option>
          <option value="INDIAN_POLITY">Indian Polity</option>
          <option value="ECONOMY">Economy</option>
          <option value="SCIENCE_TECH">Science & Tech</option>
          <option value="GOVERNMENT_SCHEMES">Government Schemes</option>
        </select>
        <button
          type="button"
          onClick={() => void loadAll()}
          className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white dark:bg-indigo-600"
        >
          Search
        </button>
      </div>

      {loading ? (
        <div className="h-40 animate-pulse rounded-xl bg-slate-200 dark:bg-slate-800" />
      ) : articles.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500 dark:border-slate-700">
          <Newspaper className="mx-auto mb-2 h-8 w-8 text-slate-400" />
          No verified current affairs articles published yet.
        </div>
      ) : (
        <div className="space-y-4">
          {articles.map((a) => (
            <article
              key={a.id}
              className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
                <span className="rounded bg-indigo-50 px-2 py-0.5 font-medium text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                  {a.category}
                </span>
                <span>
                  Source: {a.source_name} · Event: {a.event_date || a.original_published_date || "Verified"}
                </span>
              </div>
              <h2 className="mt-2 text-lg font-semibold text-slate-900 dark:text-slate-100">
                {lang === "ta" && a.title_ta ? a.title_ta : a.title_en}
              </h2>
              <p className="mt-1 text-sm text-slate-700 dark:text-slate-300">
                {lang === "ta" && a.summary_ta ? a.summary_ta : a.summary_en}
              </p>
              <a
                href={a.source_url}
                target="_blank"
                rel="noreferrer"
                className="mt-3 inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:underline"
              >
                Verify Official Source <ExternalLink className="h-3 w-3" />
              </a>
            </article>
          ))}
        </div>
      )}

      {quizzes.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-lg font-semibold text-slate-900 dark:text-slate-100">
            Current Affairs Quizzes ({quizzes.length})
          </h2>
          <div className="mt-3 space-y-2">
            {quizzes.map((q) => (
              <div key={String(q.id)} className="rounded-lg border border-slate-200 p-3 text-sm dark:border-slate-800">
                <span className="font-medium">{String(q.title)}</span> — {String(q.quiz_type)} ({String(q.quiz_date)})
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
