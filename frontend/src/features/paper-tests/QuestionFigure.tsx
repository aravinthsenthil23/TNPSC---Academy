import { useId, useRef, useState } from "react";
import { Maximize2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { originalPageUrl, questionFigureUrl, type Question } from "./api";

export function QuestionFigure({ documentId, question, probe = false }: {
  documentId: string;
  question: Question;
  probe?: boolean;
}) {
  const preview = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const [loaded, setLoaded] = useState(false);
  const [unavailable, setUnavailable] = useState(false);
  const [fullSize, setFullSize] = useState(false);

  if (!question.page_number || (!question.references_figure && (!probe || unavailable))) return null;

  const pageUrl = originalPageUrl(documentId, question.page_number);
  const figureUrl = questionFigureUrl(documentId, question.id);
  const alt = `Original figure for question ${question.question_number}`;

  return (
    <figure hidden={!question.references_figure && !loaded} className="my-3 min-w-0 rounded-xl border bg-muted/30">
      <figcaption className="flex flex-wrap items-center justify-between gap-2 border-b px-3 py-2">
        <span className="text-sm font-medium">Source figure <span className="text-xs font-normal text-muted-foreground">· Page {question.page_number}</span></span>
        <div className="flex flex-wrap items-center gap-2">
          <a className="px-2 py-1 text-xs font-medium text-primary underline-offset-2 hover:underline" href={pageUrl} target="_blank" rel="noopener noreferrer">
            Open original page
          </a>
          {loaded && <Button size="sm" variant="outline" aria-label="Expand source figure" onClick={() => {
            setFullSize(false);
            preview.current?.showModal();
          }}>
            <Maximize2 className="size-3.5" aria-hidden="true" /> Expand
          </Button>}
        </div>
      </figcaption>
      {unavailable
        ? <p className="p-3 text-sm text-muted-foreground">Open the original page to view the figure.</p>
        : <img src={figureUrl} alt={alt} loading={probe ? "eager" : "lazy"} onLoad={() => setLoaded(true)}
            onError={() => { setLoaded(false); setUnavailable(true); }}
            className="mx-auto block max-h-96 w-full max-w-2xl object-contain p-3" />}
      {loaded && (
        <dialog ref={preview} aria-labelledby={titleId}
          className="m-auto max-h-[92dvh] w-[min(70rem,calc(100vw-1.5rem))] overflow-hidden rounded-xl border bg-card p-0 text-foreground shadow-2xl backdrop:bg-black/50">
          <div className="flex items-center justify-between gap-2 border-b px-4 py-2">
            <h2 id={titleId} className="text-sm font-semibold">{alt}</h2>
            <div className="flex shrink-0 items-center gap-2">
              <Button size="sm" variant="ghost" onClick={() => setFullSize((value) => !value)}>{fullSize ? "Fit to window" : "Full size"}</Button>
              <Button size="sm" variant="outline" onClick={() => preview.current?.close()}>Close</Button>
            </div>
          </div>
          <div className="workspace-scroll max-h-[80dvh] overflow-auto bg-muted/30 p-3">
            <img src={figureUrl} alt={alt} loading="lazy" className={fullSize
              ? "mx-auto block h-auto max-w-none"
              : "mx-auto block h-auto max-h-[75dvh] max-w-full object-contain"} />
          </div>
        </dialog>
      )}
    </figure>
  );
}
