import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { ReviewResults } from "./ReviewResults";
import type { ResultQuestion, Results } from "./api";

const answer: ResultQuestion = {
  id: "question-a",
  question_number: 1,
  question_text: "Which number is even?",
  options: [{ label: "A", text: "2" }, { label: "B", text: "3" }],
  needs_review: false,
  user_option: "B",
  correct_option: "A",
  is_correct: false,
  verification_status: "VERIFIED_BY_CALCULATION",
  confidence: 100,
  explanation: "Two is divisible by two.",
  sources: [],
};

const completed: Results = {
  mock_test_id: "attempt",
  document_id: "paper",
  title: "Practice quiz",
  total_questions: 2,
  duration_seconds: 0,
  remaining_seconds: null,
  paused: false,
  status: "EVALUATED",
  evaluated_count: 2,
  score_correct: 0,
  score_incorrect: 1,
  score_unanswered: 0,
  score_unverified: 1,
  accuracy_percentage: 0,
  questions: [
    answer,
    {
      ...answer, id: "question-b", question_number: 2, question_text: "Which term does the passage use?",
      is_correct: null, verification_status: "PROVISIONAL_AI", confidence: 91, explanation: null,
    },
  ],
};

it("shows the scheduled retry and keeps manual retry unavailable while verification runs", () => {
  const retry = vi.fn();
  render(<ReviewResults results={{
    ...completed, status: "EVALUATING", evaluated_count: 1, score_unverified: 0,
    verification_retry_at: "2026-12-27T12:20:35Z", verification_retry_count: 1,
    questions: [answer, { ...completed.questions[1], verification_status: "PENDING" }],
  }} retry={retry} busy={false} />);

  expect(screen.getByRole("progressbar", { name: "Evaluation progress" })).toHaveAttribute("aria-valuenow", "1");
  expect(screen.getByRole("status")).toHaveTextContent("Verification will resume automatically");
  expect(screen.queryByRole("button", { name: "Retry verification" })).not.toBeInTheDocument();
  expect(screen.getByText(/Answer check: Awaiting verification/)).toBeVisible();
  expect(retry).not.toHaveBeenCalled();
});

it("keeps provisional answers out of Wrong Answers and exposes a retry after completion", () => {
  const retry = vi.fn();
  render(<ReviewResults results={completed} retry={retry} busy={false} />);

  const provisional = screen.getAllByRole("article")[1];
  expect(within(provisional).getByText(/Provisional answer/)).toBeVisible();
  expect(within(provisional).queryByText(/Verified answer/)).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Wrong Answers" }));
  expect(screen.getAllByRole("article")).toHaveLength(1);
  expect(screen.getByRole("heading", { name: /Which number is even/ })).toBeVisible();
  expect(screen.queryByRole("heading", { name: /Which term does the passage use/ })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Retry verification" }));
  expect(retry).toHaveBeenCalledTimes(1);
});
