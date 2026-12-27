import { useState } from "react";
import { Button } from "@/components/ui/button";
import { SafeMarkdownHtml } from "@/components/common/SafeMarkdownHtml";
import type { Results } from "./api";
import { QuestionText } from "./QuestionText";
import { QuestionFigure } from "./QuestionFigure";

type VerificationStatus = Results["questions"][number]["verification_status"];
type VerifiedStatus = Extract<VerificationStatus, `VERIFIED_BY_${string}`>;

function isVerified(status: VerificationStatus): status is VerifiedStatus {
  return status === "VERIFIED_BY_GOOGLE" || status === "VERIFIED_BY_VANE" || status === "VERIFIED_BY_WEB" || status === "VERIFIED_BY_CALCULATION";
}

function formatExplanation(explanation: string) {
  const markdown = explanation
    .replace(/\\u([\da-f]{4})/gi, (escape, hex: string) => {
      const code = Number.parseInt(hex, 16);
      return code >= 0xa0 ? String.fromCharCode(code) : escape;
    })
    .replace(/\\\[([\s\S]+?)\\\]/g, (_, math: string) => `$$${math}$$`)
    .replace(/\\\(([^\n]+?)\\\)/g, (_, math: string) => `$${math}$`)
    .trim();

  if (markdown.length <= 300 || markdown.includes("\n") || markdown.includes("$")) return markdown;

  // Break up legacy single-paragraph explanations without changing their wording.
  const paragraphs: string[] = [];
  for (const sentence of markdown.split(/(?<=[.!?])\s+(?=\p{Lu})/u)) {
    const last = paragraphs.at(-1);
    if (last && last.length < 200) paragraphs[paragraphs.length - 1] = last + " " + sentence;
    else paragraphs.push(sentence);
  }
  return paragraphs.join("\n\n");
}

export function ReviewResults({ results, retry, busy }: { results: Results; retry: () => void; busy: boolean }) {
  const [filter, setFilter] = useState("All");
  const researching = results.status === "EVALUATING" || results.status === "SUBMITTED";
  const filters = [
    { label: "All", entries: results.questions },
    { label: "Wrong Answers", entries: results.questions.filter((question) => question.is_correct === false) },
    { label: "Correct", entries: results.questions.filter((question) => question.is_correct === true) },
    { label: "Unanswered", entries: results.questions.filter((question) => !question.user_option) },
  ];
  const questions = filters.find(({ label }) => label === filter)?.entries ?? results.questions;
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
        <p>Checking answers… {results.evaluated_count} / {results.total_questions} processed</p>
        {results.verification_retry_at && <p className="mt-1 text-sm text-muted-foreground">
          The provider is temporarily unavailable. Verification will resume automatically at{" "}
          {new Date(results.verification_retry_at).toLocaleTimeString([], { hour: "numeric", minute: "2-digit", second: "2-digit" })}.
        </p>}
        <div role="progressbar" aria-label="Evaluation progress" aria-valuenow={results.evaluated_count} aria-valuemin={0} aria-valuemax={results.total_questions} className="mt-2 h-2 overflow-hidden rounded-full bg-muted"><div className="h-full rounded-full bg-primary transition-all" style={{ width: `${Math.min(100, results.evaluated_count / (results.total_questions || 1) * 100)}%` }}/></div>
      </div>}
      {results.status === "EVALUATION_FAILED" && <p role="alert" className="rounded-lg border bg-muted/35 p-3 text-sm">
        Verification couldn’t finish after automatic retries. Your answers and completed checks are saved.
      </p>}
      <div className="space-y-2">
        <div className="rounded-2xl border bg-card p-4">
          <div><p className="text-xs font-medium text-muted-foreground">Score</p><p className="mt-1 text-3xl font-semibold tabular-nums">{results.score_correct} / {results.total_questions}</p></div>
        </div>
        <dl className="grid grid-cols-1 gap-2 sm:grid-cols-3">
          {[
            ["Correct", results.score_correct],
            ["Incorrect", results.score_incorrect],
            ["Unanswered", results.score_unanswered],
          ].map(([label, value]) => <div key={label} className="rounded-xl border bg-card p-3">
            <dt className="text-xs text-muted-foreground">{label}</dt><dd className="mt-1 text-xl font-semibold tabular-nums">{value}</dd>
          </div>)}
        </dl>
      </div>
      <div className="inline-flex flex-wrap gap-0.5 rounded-[10px] bg-black/5 p-1 dark:bg-white/[0.08] print:hidden" role="group" aria-label="Filter results">
        {filters.map(({ label, entries }) => (
          <button type="button" aria-label={label} aria-pressed={filter === label} key={label} onClick={() => setFilter(label)}
            className={"rounded-[7px] px-2.5 py-1.5 text-xs font-medium " + (filter === label ? "bg-white text-foreground shadow-sm dark:bg-neutral-700" : "text-muted-foreground hover:text-foreground")}>
            {label} <span className="ml-1 tabular-nums text-muted-foreground">({entries.length})</span>
          </button>
        ))}
      </div>
      {!questions.length && <p className="text-muted-foreground">No questions match this filter.</p>}
      {questions.map((question) => {
        const outcome = question.is_correct === null ? "Unanswered" : question.is_correct ? "Correct" : "Incorrect";
        const badge = isVerified(question.verification_status)
          ? outcome
          : { PENDING: "Pending", PROVISIONAL_AI: "Provisional AI", UNVERIFIED: "Needs verification" }[question.verification_status];
        return (
          <article key={question.id} className="break-inside-avoid rounded-xl border bg-card p-4">
            <p className={`mb-2 text-sm font-medium ${question.is_correct === true ? "text-emerald-700 dark:text-emerald-300" : question.is_correct === false ? "text-destructive" : "text-amber-800 dark:text-amber-200"}`}>{badge}</p>
            <div role="heading" aria-level={2} className="flex gap-2 font-semibold">
              <span>{question.question_number}.</span><div className="min-w-0 flex-1"><QuestionText text={question.question_text} layout="split" /></div>
            </div>
            <QuestionFigure documentId={results.document_id} question={question} />
            <div className="mt-3 grid gap-2 sm:grid-cols-2">
              {[
                { title: "Your answer", choice: question.user_option, empty: "Unanswered", background: "bg-muted" },
                {
                  title: isVerified(question.verification_status) ? "Verified answer"
                    : question.verification_status === "PROVISIONAL_AI" ? "Provisional answer" : "Answer check",
                  choice: question.verification_status === "PENDING" ? null : question.correct_option,
                  empty: question.verification_status === "PENDING" ? "Awaiting verification" : "Unverified",
                  background: "bg-primary/10",
                },
              ].map(({ title, choice, empty, background }) => {
                const option = question.options.find(({ label }) => label === choice);
                return <div key={title} className={`min-w-0 rounded-lg p-3 text-sm ${background}`}>
                  <p className="mb-1 font-medium">{title}: {choice || empty}</p>
                  {option && <QuestionText text={option.text} />}
                </div>;
              })}
            </div>
            {question.explanation?.trim() && (
              <section className="mt-4 min-w-0 rounded-lg border bg-muted/25 px-4 py-3">
                <h3 className="mb-2 text-sm font-semibold">Explanation</h3>
                <div className="max-w-[75ch] [overflow-wrap:anywhere]">
                  <SafeMarkdownHtml markdown={formatExplanation(question.explanation)} />
                </div>
              </section>
            )}
            {question.sources.length > 0 && (
              <ul className="mt-3 space-y-2 text-sm">
                {question.sources.filter((source) => /^https?:\/\//i.test(source.url)).map((source) => <li key={source.url}>
                  <a href={source.url} target="_blank" rel="noopener noreferrer" className="block break-words rounded-lg border bg-muted/40 px-3 py-2 font-medium text-primary hover:bg-muted">{source.title}</a>
                  {source.snippet && <p className="px-3 pt-1 text-muted-foreground">{source.snippet}</p>}
                </li>)}
              </ul>
            )}
          </article>
        );
      })}
    </section>
  );
}
