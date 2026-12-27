import { motion, useReducedMotion } from "motion/react";
import type { Paper } from "./api";

const circleA = "M 12 8 C 14.21 8 16 9.79 16 12 C 16 14.21 14.21 16 12 16 C 9.79 16 8 14.21 8 12 C 8 9.79 9.79 8 12 8 Z";
const infinity = "M 12 12 C 14 8.5 19 8.5 19 12 C 19 15.5 14 15.5 12 12 C 10 8.5 5 8.5 5 12 C 5 15.5 10 15.5 12 12 Z";
const circleB = "M 12 16 C 14.21 16 16 14.21 16 12 C 16 9.79 14.21 8 12 8 C 9.79 8 8 9.79 8 12 C 8 14.21 9.79 16 12 16 Z";
const infinityFrames = [circleA, infinity, circleB, infinity, circleA];

export function ExtractionActivity({ paper }: { paper: Paper }) {
  const reducedMotion = useReducedMotion();
  const message = paper.extraction_status === "PENDING" ? "Preparing your question paper…"
    : paper.total_pages > 0 && paper.processed_pages >= paper.total_pages ? "Checking the question sequence…"
      : "Detecting Tamil and English text…";
  const spread = message.length * 2;

  return (
    <div className="grid min-h-full place-items-center">
      <div className="flex min-h-36 w-full max-w-sm flex-col items-center justify-center gap-1 rounded-xl bg-muted/35 px-4 py-3 text-center">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.5} strokeLinecap="round"
          className="size-16 text-primary" aria-hidden="true">
          {reducedMotion ? <path d={infinity} /> : (
            <motion.path
              d={circleA}
              animate={{ d: infinityFrames }}
              transition={{ duration: 5, ease: "easeInOut", repeat: Infinity, times: [0, 0.25, 0.5, 0.75, 1] }}
            />
          )}
        </svg>
        {reducedMotion ? <p className="text-sm font-medium">{message}</p> : (
          <motion.p
            className="inline-block bg-clip-text text-sm font-medium text-foreground"
            initial={{ backgroundPosition: "100% center" }}
            animate={{ backgroundPosition: "0% center" }}
            transition={{ duration: 2, ease: "linear", repeat: Infinity }}
            style={{
              backgroundImage: `linear-gradient(90deg, transparent calc(50% - ${spread}px), currentColor, transparent calc(50% + ${spread}px)), linear-gradient(hsl(var(--muted-foreground)), hsl(var(--muted-foreground)))`,
              backgroundSize: "250% 100%, 100% 100%",
              backgroundRepeat: "no-repeat",
              WebkitTextFillColor: "transparent",
            }}
          >{message}</motion.p>
        )}
        <p role="status" className="text-xs tabular-nums text-muted-foreground">
          Extracting page {paper.processed_pages} of {paper.total_pages} · {paper.extracted_count} questions
        </p>
      </div>
    </div>
  );
}
