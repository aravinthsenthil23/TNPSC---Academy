import { useState } from "react";
import { Button } from "@/components/ui/button";
import type { Results } from "./api";

type VerificationStatus = Results["questions"][number]["verification_status"];
type VerifiedStatus = Extract<VerificationStatus, `VERIFIED_BY_${string}`>;

function isVerified(status: VerificationStatus): status is VerifiedStatus {
  return status === "VERIFIED_BY_GOOGLE" || status === "VERIFIED_BY_VANE" || status === "VERIFIED_BY_WEB" || status === "VERIFIED_BY_CALCULATION";
}

const verificationProviders: Record<VerifiedStatus, string> = {
  VERIFIED_BY_GOOGLE: "Google",
  VERIFIED_BY_VANE: "Vane",
  VERIFIED_BY_WEB: "Web sources",
  VERIFIED_BY_CALCULATION: "Calculation",
};

export function ReviewResults({ results, retry, busy }: { results: Results; retry: () => void; busy: boolean }) {
  const [filter, setFilter] = useState("All");
  const researching = results.status === "EVALUATING" || results.status === "SUBMITTED";
  const verified = results.questions.filter((question) => isVerified(question.verification_status)).length;
  const metrics = [
    ["Score", `${results.score_correct} / ${results.total_questions}`],
    ["Verified accuracy", `${results.accuracy_percentage}%`],
    ["Correct", results.score_correct],
    ["Incorrect", results.score_incorrect],
    ["Unanswered", results.score_unanswered],
    ["Needs verification", results.score_unverified],
    ["Verified answers", verified],
  ];
  const questions = results.questions.filter((question) => {
    if (filter === "Wrong Answers") return question.is_correct === false;
    if (filter === "Correct") return question.is_correct === true;
    if (filter === "Unanswered") return !question.user_option;
    if (filter === "Needs Verification") return !isVerified(question.verification_status);
    return true;
  });
  return (
    <section className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div><h1 className="text-2xl font-semibold">Verification Results</h1><p className="text-sm text-muted-foreground">{results.title}</p></div>
        {!researching && <div className="flex flex-wrap gap-2 print:hidden">
          {(results.score_unverified > 0 || results.status === "EVALUATION_FAILED") &&
            <Button variant="outline" disabled={busy} onClick={retry}>Retry verification</Button>}
          <Button variant="outline" onClick={() => { setFilter("All"); window.setTimeout(() => window.print(), 0); }}>Print / Save PDF</Button>
        </div>}
      </div>
      {researching && <div role="status" className="rounded-2xl border bg-card p-4 shadow-sm">
        <p>Researching & validating {results.evaluated_count} / {results.total_questions} questions</p>
        <div role="progressbar" aria-label="Evaluation progress" aria-valuenow={results.evaluated_count} aria-valuemin={0} aria-valuemax={results.total_questions} className="mt-2 h-2 overflow-hidden rounded-full bg-muted"><div className="h-full rounded-full bg-primary transition-all" style={{ width: `${Math.min(100, results.evaluated_count / (results.total_questions || 1) * 100)}%` }}/></div>
      </div>}
      {results.status === "EVALUATION_FAILED" && <p role="alert">Evaluation stopped. Your answers are saved. Retry to continue.</p>}
      {!researching && results.score_unverified > 0 && <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900">
        Provisional and unverified answers are excluded from the score and verified accuracy.
      </p>}
      <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-7">
        {metrics.map(([label, value]) => <div className="rounded-lg border bg-card p-3" key={label}>
          <dt className="text-xs text-muted-foreground">{label}</dt><dd className="mt-1 text-xl font-semibold">{value}</dd>
        </div>)}
      </dl>
      <div className="flex flex-wrap gap-2 rounded-xl bg-black/[0.05] p-1 dark:bg-white/[0.08] print:hidden" aria-label="Filter results">
        {["All", "Wrong Answers", "Correct", "Unanswered", "Needs Verification"].map((option) => (
          <Button variant={filter === option ? "default" : "outline"} key={option} onClick={() => setFilter(option)}
            aria-pressed={filter === option}>{option}</Button>
        ))}
      </div>
      {!questions.length && <p className="text-muted-foreground">No questions match this filter.</p>}
      {questions.map((question) => {
        const outcome = question.is_correct === null ? "Unanswered" : question.is_correct ? "Correct" : "Incorrect";
        const badge = isVerified(question.verification_status)
          ? `${outcome} · Verified via ${verificationProviders[question.verification_status]}`
          : { PENDING: "Pending", PROVISIONAL_AI: "Provisional AI", UNVERIFIED: "Needs verification" }[question.verification_status];
        return (
          <article key={question.id} className="break-inside-avoid rounded-xl border bg-card p-4">
            <p className={`mb-2 text-sm font-medium ${question.is_correct === true ? "text-emerald-700" : question.is_correct === false ? "text-rose-700" : "text-amber-800"}`}>{badge}</p>
            <h2 className="whitespace-pre-wrap break-words font-semibold">{question.question_number}. {question.question_text}</h2>
            <p className="mt-3 text-sm">Your answer: {question.user_option || "Unanswered"}{question.user_option &&
              ` · ${question.options.find((option) => option.label === question.user_option)?.text || ""}`}</p>
            <p className="text-sm">Correct answer: {question.correct_option || "Unverified"}{question.correct_option &&
              ` · ${question.options.find((option) => option.label === question.correct_option)?.text || ""}`}</p>
            {question.confidence !== null && <p className="text-sm">Confidence: {question.confidence}%</p>}
            {question.explanation && <p className="mt-3 whitespace-pre-wrap text-sm">{question.explanation}</p>}
            {question.sources.length > 0 && (
              <ul className="mt-3 space-y-2 text-sm">
                {question.sources.filter((source) => /^https?:\/\//i.test(source.url)).map((source) => <li key={source.url}>
                  <a href={source.url} target="_blank" rel="noopener noreferrer" className="break-all text-primary underline">{source.title}</a>
                  {source.snippet && <p className="text-muted-foreground">{source.snippet}</p>}
                </li>)}
              </ul>
            )}
          </article>
        );
      })}
    </section>
  );
}
