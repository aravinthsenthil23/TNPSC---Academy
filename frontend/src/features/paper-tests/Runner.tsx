import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { api, originalPageUrl, type Answer, type Test } from "./api";

const paletteStyles = {
  Answered: "bg-emerald-100 text-emerald-950",
  "Not Answered": "bg-muted",
  "Marked for Review": "bg-amber-100 text-amber-950",
  "Answered & Marked": "bg-violet-100 text-violet-950",
};

function paletteState(question: Answer) {
  if (question.marked_for_review) return question.selected_option ? "Answered & Marked" : "Marked for Review";
  return question.selected_option ? "Answered" : "Not Answered";
}

export function Runner({ test, onChange, onSubmit }: {
  test: Test;
  onChange: (test: Test) => void;
  onSubmit: () => void;
}) {
  const [index, setIndex] = useState(0);
  const [remaining, setRemaining] = useState(test.remaining_seconds);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [confirm, setConfirm] = useState(false);
  const locked = useRef(false);
  const autoSubmitted = useRef(false);
  const confirmDialog = useRef<HTMLDialogElement>(null);
  const question = test.questions[index];
  const answered = test.questions.filter((item) => item.selected_option !== null).length;
  const marked = test.questions.filter((item) => item.marked_for_review).length;

  useEffect(() => {
    setRemaining(test.remaining_seconds);
    if (test.remaining_seconds === null || test.paused) return;
    const deadline = Date.now() + test.remaining_seconds * 1000;
    const interval = window.setInterval(() => setRemaining(Math.max(0, Math.ceil((deadline - Date.now()) / 1000))), 250);
    return () => clearInterval(interval);
  }, [test.remaining_seconds, test.paused]);

  useEffect(() => {
    if (confirm && !confirmDialog.current?.open) confirmDialog.current?.showModal();
    if (!confirm && confirmDialog.current?.open) confirmDialog.current.close();
  }, [confirm]);

  async function perform(action: () => Promise<void>) {
    if (locked.current) return;
    locked.current = true;
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The request failed.");
    } finally {
      locked.current = false;
      setBusy(false);
    }
  }

  function jump(next: number) {
    if (!locked.current && next >= 0 && next < test.questions.length) setIndex(next);
  }

  function save(answer: Answer, next = false) {
    if (test.paused || remaining === 0) return;
    void perform(async () => {
      await api(`/mock-tests/${test.mock_test_id}/responses/${question.id}`, "PUT", answer);
      onChange({ ...test, questions: test.questions.map((item) => item.id === question.id ? { ...item, ...answer } : item) });
      if (next) setIndex(Math.min(index + 1, test.questions.length - 1));
    });
  }

  function submit() {
    void perform(async () => {
      await api(`/mock-tests/${test.mock_test_id}/submit`, "POST");
      onSubmit();
    });
  }

  useEffect(() => {
    if (remaining === 0 && !busy && !autoSubmitted.current) {
      autoSubmitted.current = true;
      submit();
    }
  });

  useEffect(() => {
    function keyboard(event: KeyboardEvent) {
      if (confirm || busy || test.paused || event.ctrlKey || event.metaKey || event.altKey ||
        (event.target instanceof HTMLElement && event.target.closest("input,textarea,select,button,[contenteditable]"))) return;
      const key = event.key.toUpperCase();
      if (key === "N" || key === "P") {
        event.preventDefault();
        jump(index + (key === "N" ? 1 : -1));
      } else {
        const option = question.options.find((item) => item.label === key) || question.options[Number(key) - 1];
        if (option) {
          event.preventDefault();
          save({ selected_option: option.label, marked_for_review: question.marked_for_review });
        }
      }
    }
    window.addEventListener("keydown", keyboard);
    return () => window.removeEventListener("keydown", keyboard);
  });

  return (
    <section className="space-y-5">
      <div className="flex flex-wrap items-center gap-3 rounded-xl border bg-card p-4">
        <div className="min-w-0 flex-1"><h1 className="break-words text-xl font-semibold">{test.title}</h1>
          <p className="text-sm text-muted-foreground">{answered} answered · {test.total_questions - answered} unanswered · {marked} marked</p>
        </div>
        <strong aria-label="Time remaining" className={remaining !== null && remaining <= 300 ? "text-rose-700 tabular-nums" : "tabular-nums"}>
          {remaining === null ? "Untimed" : `${Math.floor(remaining / 60)}:${String(remaining % 60).padStart(2, "0")}`}
        </strong>
        {remaining !== null && <Button variant="outline" disabled={busy || remaining === 0} onClick={() => {
          void perform(async () => {
            const timer = await api<Partial<Test>>(`/mock-tests/${test.mock_test_id}/timer?paused=${!test.paused}`, "PATCH");
            onChange({ ...test, ...timer });
          });
        }}>{test.paused ? "Resume timer" : "Pause timer"}</Button>}
        <Button disabled={busy} onClick={() => setConfirm(true)}>Submit Test</Button>
      </div>
      {error && <p role="alert" className="text-sm text-rose-700">{error}</p>}
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_18rem]">
        <article className="relative rounded-2xl border bg-card p-5 shadow-sm">
          <p className="text-sm text-muted-foreground">Question {question.question_number} · {index + 1} of {test.total_questions}{question.section_title ? ` · ${question.section_title}` : ""}</p>
          <h2 className="my-4 whitespace-pre-wrap break-words text-lg font-medium">{question.question_text}</h2>
          {question.needs_review && question.page_number && <a className="mb-3 inline-block text-sm text-primary underline"
            href={originalPageUrl(test.document_id, question.page_number)} target="_blank" rel="noopener">View original page for Tamil and formulas</a>}
          <fieldset disabled={busy || test.paused || remaining === 0} className="space-y-2">
            <legend className="sr-only">Answer options</legend>
            {question.options.map((option) => (
              <label key={option.label} className="flex cursor-pointer gap-3 rounded-lg border p-3 has-[:checked]:border-primary has-[:checked]:bg-accent/20">
                <input type="radio" name="answer" checked={question.selected_option === option.label}
                  onChange={() => save({ selected_option: option.label, marked_for_review: question.marked_for_review })} />
                <span className="whitespace-pre-wrap break-words">({option.label}) {option.text}</span>
              </label>
            ))}
            {!question.options.length && <p className="text-muted-foreground">No readable options were extracted for this question.</p>}
          </fieldset>
          <div className="mt-6 flex flex-wrap gap-2">
            <Button variant="outline" disabled={busy || index === 0} onClick={() => jump(index - 1)}>Previous</Button>
            <Button variant="outline" disabled={busy || test.paused || remaining === 0}
              onClick={() => save({ selected_option: null, marked_for_review: question.marked_for_review })}>Clear Response</Button>
            <Button variant="outline" disabled={busy || test.paused || remaining === 0}
              onClick={() => save({ selected_option: question.selected_option, marked_for_review: !question.marked_for_review }, true)}>
              {question.marked_for_review ? "Unmark & Next" : "Mark for Review & Next"}
            </Button>
            <Button disabled={busy || index === test.questions.length - 1} onClick={() => jump(index + 1)}>Next</Button>
          </div>
          {test.paused && <div className="absolute inset-0 z-10 flex items-center justify-center rounded-2xl bg-background/75 p-6 text-center backdrop-blur-xl"><div><p className="text-lg font-semibold">Test paused</p><p className="mt-1 text-sm text-muted-foreground">Your questions are hidden while the timer is paused.</p><Button className="mt-4" onClick={() => { void perform(async () => { const timer = await api<Partial<Test>>(`/mock-tests/${test.mock_test_id}/timer?paused=false`, "PATCH"); onChange({ ...test, ...timer }); }); }}>Resume timer</Button></div></div>}
        </article>
        <details open className="rounded-xl border bg-card p-4">
          <summary className="cursor-pointer font-semibold">Question palette</summary>
          <div className="mt-4 grid grid-cols-5 gap-2">
            {test.questions.map((item, position) => {
              const state = paletteState(item);
              return <button type="button" key={item.id} disabled={busy} aria-current={position === index ? "step" : undefined}
                aria-label={`Question ${item.question_number}: ${state}`} onClick={() => jump(position)}
                className={`min-h-9 rounded-md text-sm ${paletteStyles[state]} ${position === index ? "ring-2 ring-primary ring-offset-2" : ""}`}>{item.question_number}</button>;
            })}
          </div>
          <ul className="mt-4 space-y-1 text-xs">
            {Object.entries(paletteStyles).map(([label, color]) => <li key={label}><span className={`mr-2 inline-block size-3 rounded ${color}`} />{label}</li>)}
          </ul>
        </details>
      </div>
      <dialog ref={confirmDialog} onCancel={() => setConfirm(false)} className="m-auto w-[min(90vw,28rem)] rounded-xl border bg-card p-6 text-foreground backdrop:bg-black/40">
        <h2 className="text-lg font-semibold">Submit Mock Test?</h2>
        <p className="my-3">{answered} answered · {test.total_questions - answered} unanswered. Your responses will be locked.</p>
        {error && <p role="alert" className="mb-3 text-rose-700">{error}</p>}
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" disabled={busy} onClick={() => setConfirm(false)}>Keep working</Button>
          <Button disabled={busy} onClick={submit}>Submit Mock Test</Button>
        </div>
      </dialog>
    </section>
  );
}
