import { useEffect, useRef, useState } from "react";
import { useOptionalToast } from "@/contexts/ToastContext";
import { Button } from "@/components/ui/button";
import { api, originalPageUrl, type Paper, type Question } from "./api";
import { hasQuestionMath, QuestionText } from "./QuestionText";
import { QuestionFigure } from "./QuestionFigure";

export function PaperReview({ paper, onStart, onQuestion, onRepair, busy }: {
  paper: Paper; onStart: (minutes?: number) => void; onQuestion: (question: Question) => void; onRepair: () => void; busy: boolean;
}) {
  const [offset, setOffset] = useState(0);
  const [duration, setDuration] = useState("");
  const [untimed, setUntimed] = useState(false);
  const [reviewOnly, setReviewOnly] = useState(false);
  const flagged = paper.questions.filter((question) => question.needs_review);
  const incomplete = paper.questions.filter((question) => question.missing_option_labels?.length || question.options.length < 4);
  const visible = reviewOnly ? flagged : paper.questions;
  return (
    <section className="space-y-4">
      <div className="rounded-2xl border bg-card p-5 shadow-sm">
        <h1 className="text-2xl font-semibold">Extracted paper</h1>
        <p className="mt-1 text-sm text-muted-foreground">Extracted {paper.extracted_count} questions from {paper.total_pages} pages · {paper.filename}</p>
        <div className="my-3 rounded-lg border bg-muted/35 p-3 text-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="font-medium tabular-nums">{paper.extracted_count} / {paper.extracted_count + paper.missing_numbers.length} in detected sequence</p>
            <Button type="button" size="sm" variant={reviewOnly ? "default" : "outline"} aria-pressed={reviewOnly}
              onClick={() => { setOffset(0); setReviewOnly((value) => !value); }}>
              Needs review ({flagged.length})
            </Button>
          </div>
          {!!paper.missing_numbers.length && <p className="mt-2 text-amber-800 dark:text-amber-200">Missing question numbers: {paper.missing_numbers.join(", ")}</p>}
          {!!incomplete.length && <p className="mt-1 text-amber-800 dark:text-amber-200">Incomplete choices: {incomplete.map((question) => question.question_number).join(", ")}</p>}
          {(paper.missing_numbers.length > 0 || incomplete.length > 0) && <Button type="button" size="sm" variant="outline"
            className="mt-2" disabled={busy} onClick={onRepair}>Repair from original PDF</Button>}
        </div>
        {paper.warnings.length > 0 && <details className="mt-3 text-sm">
          <summary className="cursor-pointer">Extraction notes</summary>
          <ul className="ml-5 mt-2 list-disc">{paper.warnings.map((warning, index) => <li key={index}>{warning}</li>)}</ul>
        </details>}
        <form className="mt-4 flex flex-wrap items-end gap-3" onSubmit={(event) => {
          event.preventDefault(); onStart(untimed ? 0 : duration ? Number(duration) : undefined);
        }}>
          <label className="text-sm">Duration in minutes
            <input className="ml-2 h-9 w-24 rounded-lg border bg-background px-2 tabular-nums" type="number" min="1" max="1440"
              placeholder={String(paper.extracted_count)} value={duration} disabled={untimed}
              onChange={(event) => setDuration(event.target.value)} />
          </label>
          <label className="flex h-9 items-center gap-3 text-sm">
            <input type="checkbox" checked={untimed} onChange={(event) => setUntimed(event.target.checked)} /> Untimed
          </label>
          <Button type="submit" disabled={busy || !paper.extracted_count}>Start Mock Test ({paper.extracted_count} Questions)</Button>
        </form>
      </div>
      {!visible.length && reviewOnly && <p className="text-sm text-muted-foreground">No questions need review.</p>}
      {visible.slice(offset, offset + 20).map((question) => <QuestionReview key={question.id}
        paperId={paper.document_id} question={question} onSave={onQuestion} />)}
      {visible.length > 20 && <div className="flex items-center gap-3">
        <Button variant="outline" disabled={offset === 0} onClick={() => setOffset(offset - 20)}>Previous questions</Button>
        <span className="text-sm">{offset + 1}–{Math.min(offset + 20, visible.length)} of {visible.length}</span>
        <Button variant="outline" disabled={offset + 20 >= visible.length} onClick={() => setOffset(offset + 20)}>Next questions</Button>
      </div>}
    </section>
  );
}

function QuestionReview({ paperId, question, onSave }: { paperId: string; question: Question; onSave: (question: Question) => void }) {
  const notifications = useOptionalToast();
  const inspector = useRef<HTMLDialogElement>(null);
  const [inlinePreview, setInlinePreview] = useState(false);
  const [sheetPreview, setSheetPreview] = useState(false);
  useEffect(() => {
    if (sheetPreview) inspector.current?.showModal();
  }, [sheetPreview]);
  const [zoom, setZoom] = useState("Fit");
  const [pageWidth, setPageWidth] = useState<number>();
  const [previewError, setPreviewError] = useState(false);
  const pageUrl = question.page_number ? originalPageUrl(paperId, question.page_number) : null;
  const [editing, setEditing] = useState(false);
  const [reviewOpen, setReviewOpen] = useState(false);
  const [text, setText] = useState(question.question_text);
  const [options, setOptions] = useState(question.options);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [recoveringTamil, setRecoveringTamil] = useState(false);
  const [recoveryError, setRecoveryError] = useState("");
  const preview = pageUrl && (
    <section aria-label="Original page preview" className="mt-3 min-w-0 self-start overflow-hidden rounded-xl border bg-card">
      <div className="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-2 border-b bg-card px-4 py-2">
        <h2 className="text-sm font-semibold">Original page {question.page_number}</h2>
        <div className="flex flex-wrap items-center gap-1">
          {["Fit", "100%", "150%"].map((value) => <Button key={value} size="sm" variant={zoom === value ? "default" : "ghost"} aria-pressed={zoom === value} onClick={() => setZoom(value)}>{value}</Button>)}
          <Button variant="outline" size="sm" onClick={() => { setInlinePreview(false); inspector.current?.close(); }}>Close</Button>
        </div>
      </div>
      <div className="workspace-scroll max-h-[70dvh] overflow-auto bg-muted p-3">
        {previewError ? <p className="text-sm text-muted-foreground">Page preview unavailable.</p> : <img loading="lazy" src={pageUrl} alt={"Original scan of page " + question.page_number} onLoad={(event) => setPageWidth(event.currentTarget.naturalWidth)} onError={() => setPreviewError(true)}
          className={zoom === "Fit" ? "mx-auto h-auto max-w-full" : "h-auto max-w-none"} style={zoom === "Fit" || !pageWidth ? undefined : { width: pageWidth * (zoom === "150%" ? 1.5 : 1) }} />}
        <a href={pageUrl} target="_blank" rel="noopener noreferrer" className="mt-2 inline-block text-sm text-primary underline">Open page in a new tab</a>
      </div>
    </section>
  );

  return (
    <details className="rounded-xl border bg-card p-4" onToggle={(event) => setReviewOpen(event.currentTarget.open)}>
      <summary className="cursor-pointer break-words font-medium">
        <div className="inline-flex w-[calc(100%-1.25rem)] items-start gap-2 align-top">
          <span className="shrink-0 tabular-nums">{question.question_number}.</span>
          <div className="min-w-0 flex-1">
            <div className={hasQuestionMath(question.question_text) ? undefined : "line-clamp-3"}>
              <QuestionText text={question.question_text} />
            </div>
            {question.needs_review && <span className="mt-1 inline-block rounded bg-amber-500/10 px-2 py-1 text-xs text-amber-800 dark:text-amber-200">Review suggested</span>}
          </div>
        </div>
      </summary>
      <div className={inlinePreview ? "grid gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]" : undefined}>
        {editing ? <form className="mt-4 min-w-0 space-y-2" onSubmit={async (event) => {
          event.preventDefault(); setSaving(true); setError("");
          try {
            const updated = await api<Question>(`/documents/${paperId}/questions/${question.id}`, "PATCH",
              { question_text: text.trim(), options: ["A", "B", "C", "D", "E"].map((label) => options.find((option) => option.label === label) ?? { label, text: "" }).filter((option) => option.text.trim()) });
            onSave(updated); setEditing(false);
            notifications?.toast({ title: "Question saved", variant: "success" });
          } catch (cause) {
            const message = cause instanceof Error ? cause.message : "Could not save the question.";
            setError(message);
            notifications?.toast({ title: "Could not save the question", description: message, variant: "error" });
          } finally {
            setSaving(false);
          }
        }}>
          <label className="block text-sm">Question text
            <textarea required value={text} onChange={(event) => setText(event.target.value)}
              className="mt-1 block min-h-24 w-full rounded border bg-background p-2" />
          </label>
          {["A", "B", "C", "D", "E"].map((label) => <label key={label} className="flex items-start gap-2 text-sm"><span className="shrink-0 pt-2">Option {label}</span>
            <textarea value={options.find((option) => option.label === label)?.text || ""}
              onChange={(event) => setOptions(["A", "B", "C", "D", "E"].map((key) => key === label ? { label, text: event.target.value } : options.find((option) => option.label === key) ?? { label: key, text: "" }))}
              className="min-w-0 flex-1 rounded border bg-background p-2" />
          </label>)}
          {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
          <Button type="submit" disabled={saving}>Save correction</Button>{" "}
          <Button type="button" variant="outline" disabled={saving} onClick={() => setEditing(false)}>Cancel</Button>
        </form> : <div className="mt-3 min-w-0 space-y-2">
          <div><QuestionText text={question.question_text} layout="split" /></div>
          <QuestionFigure key={question.id} documentId={paperId} question={question} probe={reviewOpen} />
          <ul className="space-y-1.5">{question.options.map((option) => <li key={option.label} className="grid grid-cols-[1.75rem_minmax(0,1fr)] items-start gap-3 rounded-md border bg-muted/25 px-2.5 py-2">
            <span className="rounded bg-muted py-0.5 text-center text-xs font-medium">{option.label}</span>
            <div className="min-w-0 tabular-nums"><QuestionText text={option.text} /></div>
          </li>)}</ul>
          {!!question.missing_option_labels?.length && <p className="text-xs text-amber-800 dark:text-amber-200">
            Missing choices: {question.missing_option_labels.join(", ")}
          </p>}
          <p className="text-xs text-muted-foreground">
            {question.page_number && <span>Page {question.page_number}</span>}
            {question.extraction_confidence != null && !question.needs_review && <span>{question.page_number ? " · " : ""}{question.extraction_confidence}% confidence</span>}
          </p>
          {question.needs_review && <p className="text-sm text-amber-800 dark:text-amber-200">
            {pageUrl ? "Check the extracted text and answer choices against the original page." : "Some extracted text or answer choices may be incomplete."}
          </p>}
          {pageUrl && <Button size="sm" variant="outline" onClick={() => {
            if (window.innerWidth >= 1280) {
              setInlinePreview(true);
            } else {
              setInlinePreview(false);
              setSheetPreview(true);
            }
          }}>View original page</Button>}
          {pageUrl && !/[\u0B80-\u0BFF]/u.test(question.question_text) && <Button
            size="sm" variant="outline" disabled={recoveringTamil} onClick={async () => {
              setRecoveringTamil(true);
              setRecoveryError("");
              try {
                const updated = await api<Question>(`/documents/${paperId}/questions/${question.id}/recover-tamil`, "POST");
                onSave(updated);
                notifications?.toast({ title: "Tamil text recovered", variant: "success" });
              } catch (cause) {
                setRecoveryError(cause instanceof Error ? cause.message : "Could not recover Tamil text.");
              } finally {
                setRecoveringTamil(false);
              }
            }}
          >{recoveringTamil ? "Recovering Tamil…" : "Recover Tamil from original"}</Button>}
          {recoveryError && <p role="alert" className="text-sm text-destructive">{recoveryError}</p>}
          <Button size="sm" variant="ghost" onClick={async () => {
            try {
              await navigator.clipboard.writeText([question.question_text, ...question.options.map((option) => option.label + ". " + option.text)].join("\n"));
              notifications?.toast({ title: "Question copied", variant: "success" });
            } catch {
              notifications?.toast({ title: "Could not copy the question", variant: "error" });
            }
          }}>Copy question</Button>
          <Button variant="outline" onClick={() => {
            setOptions(question.options); setText(question.question_text); setEditing(true);
          }}>Edit question</Button>
        </div>}
        {inlinePreview && preview}
      </div>
      {pageUrl && <dialog ref={inspector} onClose={() => setSheetPreview(false)} aria-label={"Original page " + question.page_number}
        className="m-auto max-h-[90dvh] w-[min(46rem,calc(100%-2rem))] rounded-2xl border bg-card p-0 text-foreground shadow-2xl backdrop:bg-black/40">
        {sheetPreview && preview}
      </dialog>}
    </details>
  );
}
