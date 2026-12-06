import { useState } from "react";
import { Brain, CheckCircle2, Play, XCircle } from "lucide-react";
import { apiClient } from "@/lib/api-client";

export function AdaptivePracticePage() {
  const [questionCount, setQuestionCount] = useState(5);
  const [initialDiff, setInitialDiff] = useState("MEDIUM");
  const [session, setSession] = useState<Record<string, unknown> | null>(null);
  const [question, setQuestion] = useState<Record<string, unknown> | null>(null);
  const [selected, setSelected] = useState<string>("");
  const [feedback, setFeedback] = useState<Record<string, unknown> | null>(null);
  const [results, setResults] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const startSession = async () => {
    setBusy(true);
    setError(null);
    setResults(null);
    setFeedback(null);
    try {
      const s = await apiClient.adaptivePracticeStart({
        question_count: questionCount,
        initial_difficulty: initialDiff,
      });
      setSession(s);
      const next = await apiClient.adaptivePracticeNextQuestion(String(s.id));
      if (next.completed) {
        setQuestion(null);
        setResults(await apiClient.adaptivePracticeComplete(String(s.id)));
      } else {
        setQuestion((next.question as Record<string, unknown>) ?? null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start adaptive practice.");
    } finally {
      setBusy(false);
    }
  };

  const submitAnswer = async () => {
    if (!session || !question || !selected) return;
    setBusy(true);
    setError(null);
    try {
      const fb = await apiClient.adaptivePracticeSubmitAnswer(
        String(session.id),
        String(question.question_version_id),
        [selected]
      );
      setFeedback(fb);
      setSession((fb.session as Record<string, unknown>) ?? session);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit answer.");
    } finally {
      setBusy(false);
    }
  };

  const loadNext = async () => {
    if (!session) return;
    setBusy(true);
    setFeedback(null);
    setSelected("");
    try {
      const next = await apiClient.adaptivePracticeNextQuestion(String(session.id));
      if (next.completed || !next.question) {
        setQuestion(null);
        setResults(await apiClient.adaptivePracticeComplete(String(session.id)));
      } else {
        setQuestion(next.question as Record<string, unknown>);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load next question.");
    } finally {
      setBusy(false);
    }
  };

  const options = (question?.options as Array<Record<string, unknown>> | undefined) ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">Adaptive Practice</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Difficulty-responsive practice using verified published questions (separate from formal mock test rankings).
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {!session && (
        <div className="rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">
                Number of Questions
              </label>
              <input
                type="number"
                min={1}
                max={30}
                value={questionCount}
                onChange={(e) => setQuestionCount(Number(e.target.value))}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">
                Starting Difficulty
              </label>
              <select
                value={initialDiff}
                onChange={(e) => setInitialDiff(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              >
                <option value="EASY">Easy</option>
                <option value="MEDIUM">Medium</option>
                <option value="HARD">Hard</option>
              </select>
            </div>
          </div>
          <button
            type="button"
            disabled={busy}
            onClick={() => void startSession()}
            className="mt-5 inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <Play className="h-4 w-4" />
            Start Adaptive Practice
          </button>
        </div>
      )}

      {session && question && !results && (
        <div className="rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
          <div className="mb-4 flex items-center justify-between text-xs font-medium text-slate-500">
            <span>
              Question {Number(session.completed_questions ?? 0) + (feedback ? 0 : 1)} of {String(session.question_count)}
            </span>
            <span className="inline-flex items-center gap-1 rounded bg-indigo-50 px-2 py-0.5 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
              <Brain className="h-3.5 w-3.5" />
              Current Difficulty: {String(session.current_difficulty)}
            </span>
          </div>

          <p className="text-base font-medium text-slate-900 dark:text-slate-100">
            {String(question.question_text_en || question.question_text_ta || "")}
          </p>

          <div className="mt-4 space-y-2">
            {options.map((o) => {
              const lbl = String(o.option_label);
              return (
                <button
                  key={lbl}
                  type="button"
                  disabled={Boolean(feedback)}
                  onClick={() => setSelected(lbl)}
                  className={`flex w-full items-center gap-3 rounded-lg border px-4 py-2.5 text-left text-sm ${
                    selected === lbl
                      ? "border-indigo-600 bg-indigo-50 dark:bg-indigo-950/40"
                      : "border-slate-200 hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
                  }`}
                >
                  <span className="font-semibold">{lbl}.</span>
                  <span>{String(o.option_text_en || o.option_text_ta || "")}</span>
                </button>
              );
            })}
          </div>

          {!feedback ? (
            <button
              type="button"
              disabled={!selected || busy}
              onClick={() => void submitAnswer()}
              className="mt-5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              Submit Answer
            </button>
          ) : (
            <div className="mt-5 space-y-3 rounded-lg bg-slate-50 p-4 dark:bg-slate-800/70">
              <div className="flex items-center gap-2 font-semibold">
                {feedback.evaluation_status === "CORRECT" ? (
                  <>
                    <CheckCircle2 className="h-5 w-5 text-emerald-600" />
                    <span className="text-emerald-700 dark:text-emerald-400">Correct!</span>
                  </>
                ) : (
                  <>
                    <XCircle className="h-5 w-5 text-red-600" />
                    <span className="text-red-700 dark:text-red-400">
                      Incorrect — Correct Answer: {String((feedback.accepted_answers as string[] | undefined)?.join(", "))}
                    </span>
                  </>
                )}
              </div>
              {typeof feedback.explanation_en === "string" && (
                <p className="text-sm text-slate-600 dark:text-slate-300">{feedback.explanation_en}</p>
              )}
              <button
                type="button"
                onClick={() => void loadNext()}
                className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white dark:bg-indigo-600"
              >
                Next Question →
              </button>
            </div>
          )}
        </div>
      )}

      {results && (
        <div className="rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-lg font-semibold text-slate-900 dark:text-slate-100">Practice Summary</h2>
          <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
            Accuracy: {String(results.accuracy_percentage)}% · Completed:{" "}
            {String((results.session as Record<string, unknown>)?.completed_questions ?? 0)} questions
          </p>
          <button
            type="button"
            onClick={() => {
              setSession(null);
              setResults(null);
              setQuestion(null);
            }}
            className="mt-4 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white"
          >
            Start New Practice Session
          </button>
        </div>
      )}
    </div>
  );
}
