import { useState } from "react";
import { Button } from "@/components/ui/button";
import { api, originalPageUrl, type Paper, type Question } from "./api";

export function PaperReview({ paper, onStart, onQuestion, busy }: {
  paper: Paper; onStart: (minutes?: number) => void; onQuestion: (question: Question) => void; busy: boolean;
}) {
  const [offset, setOffset] = useState(0);
  const [duration, setDuration] = useState("");
  const [untimed, setUntimed] = useState(false);
  return (
    <section className="space-y-4">
      <div className="rounded-2xl border bg-card p-5 shadow-sm">
        <h1 className="text-2xl font-semibold">Extracted paper</h1>
        <p className="mt-1 text-sm text-muted-foreground">Extracted {paper.extracted_count} questions from {paper.total_pages} pages · {paper.filename}</p>
        {!!paper.missing_numbers.length && <p role="status" className="my-3 rounded-lg bg-amber-50 p-2 text-sm text-amber-900">
          Missing question numbers: {paper.missing_numbers.join(", ")}
        </p>}
        {paper.warnings.length > 0 && <details className="mt-3 text-sm">
          <summary className="cursor-pointer">Extraction notes</summary>
          <ul className="ml-5 mt-2 list-disc">{paper.warnings.map((warning, index) => <li key={index}>{warning}</li>)}</ul>
        </details>}
        <form className="mt-4 flex flex-wrap items-end gap-3" onSubmit={(event) => {
          event.preventDefault(); onStart(untimed ? 0 : duration ? Number(duration) : undefined);
        }}>
          <label className="text-sm">Duration in minutes
            <input className="ml-2 w-24 rounded-lg border bg-background p-2 tabular-nums" type="number" min="1" max="1440"
              placeholder={String(paper.extracted_count)} value={duration} disabled={untimed}
              onChange={(event) => setDuration(event.target.value)} />
          </label>
          <label className="flex items-center gap-2 pb-2 text-sm">
            <input type="checkbox" checked={untimed} onChange={(event) => setUntimed(event.target.checked)} /> Untimed
          </label>
          <Button type="submit" disabled={busy || !paper.extracted_count}>Start Mock Test ({paper.extracted_count} Questions)</Button>
        </form>
      </div>
      {paper.questions.slice(offset, offset + 20).map((question) => <QuestionReview key={question.id}
        paperId={paper.document_id} question={question} onSave={onQuestion} />)}
      {paper.questions.length > 20 && <div className="flex items-center gap-3">
        <Button variant="outline" disabled={offset === 0} onClick={() => setOffset(offset - 20)}>Previous questions</Button>
        <span className="text-sm">{offset + 1}–{Math.min(offset + 20, paper.questions.length)} of {paper.questions.length}</span>
        <Button variant="outline" disabled={offset + 20 >= paper.questions.length} onClick={() => setOffset(offset + 20)}>Next questions</Button>
      </div>}
    </section>
  );
}

function QuestionReview({ paperId, question, onSave }: { paperId: string; question: Question; onSave: (question: Question) => void }) {
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(question.question_text);
  const [options, setOptions] = useState(question.options);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  return (
    <details className="rounded-xl border bg-card p-4">
      <summary className="cursor-pointer break-words font-medium">
        {question.question_number}. {question.question_text.slice(0, 160)}
        {question.needs_review && <span className="ml-2 rounded bg-amber-100 px-2 py-1 text-xs text-amber-950">Review suggested</span>}
      </summary>
      {editing ? <form className="mt-4 space-y-2" onSubmit={async (event) => {
        event.preventDefault(); setSaving(true); setError("");
        try {
          const updated = await api<Question>(`/documents/${paperId}/questions/${question.id}`, "PATCH",
            { question_text: text.trim(), options: ["A", "B", "C", "D", "E"].map((label) => options.find((option) => option.label === label) ?? { label, text: "" }).filter((option) => option.text.trim()) });
          onSave(updated); setEditing(false);
        } catch (cause) {
          setError(cause instanceof Error ? cause.message : "Could not save the question.");
        } finally {
          setSaving(false);
        }
      }}>
        <label className="block text-sm">Question text
          <textarea required value={text} onChange={(event) => setText(event.target.value)}
            className="mt-1 block min-h-24 w-full rounded border bg-background p-2" />
        </label>
        {["A", "B", "C", "D", "E"].map((label) => <label key={label} className="flex items-center gap-2 text-sm">Option {label}
          <textarea value={options.find((option) => option.label === label)?.text || ""}
            onChange={(event) => setOptions(["A", "B", "C", "D", "E"].map((key) => key === label ? { label, text: event.target.value } : options.find((option) => option.label === key) ?? { label: key, text: "" }))}
            className="flex-1 rounded border bg-background p-2" />
        </label>)}
        {error && <p role="alert" className="text-sm text-rose-700">{error}</p>}
        <Button type="submit" disabled={saving}>Save correction</Button>{" "}
        <Button type="button" variant="outline" disabled={saving} onClick={() => setEditing(false)}>Cancel</Button>
      </form> : <div className="mt-3 space-y-2">
        <p className="whitespace-pre-wrap break-words">{question.question_text}</p>
        <ul>{question.options.map((option) => <li key={option.label} className="whitespace-pre-wrap break-words">({option.label}) {option.text}</li>)}</ul>
        <p className="text-xs text-muted-foreground">{question.page_number && `Page ${question.page_number} · `}{question.extraction_confidence ?? "Unknown"}% confidence</p>
        {question.page_number && <a className="block text-sm text-primary underline"
          href={originalPageUrl(paperId, question.page_number)} target="_blank" rel="noopener">View original page</a>}
        <Button variant="outline" onClick={() => {
          setOptions(question.options); setText(question.question_text); setEditing(true);
        }}>Edit question</Button>
      </div>}
    </details>
  );
}
