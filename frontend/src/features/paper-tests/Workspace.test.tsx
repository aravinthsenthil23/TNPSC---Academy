import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import App from "@/App";
import type { Answer, Paper, Question, Test } from "./api";

afterEach(() => {
  vi.restoreAllMocks();
  window.history.replaceState({}, "", "/");
});

it("shows a wallpaper-only home with two dock icons and opens the application from its icon", () => {
  render(<App />);

  const dock = screen.getByRole("navigation", { name: "Her Victory navigation" });
  expect(within(dock).getAllByRole("button")).toHaveLength(2);
  expect(screen.getByRole("button", { name: "Home" })).toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "Upload a question paper" })).not.toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: "Open Her Victory" }));
  expect(screen.getByRole("heading", { name: "Upload a question paper" })).toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: "Home" }));
  expect(screen.queryByRole("heading", { name: "Upload a question paper" })).not.toBeInTheDocument();
});

it("explains that an empty PDF needs a fresh copy without uploading it", () => {
  const fetchMock = vi.spyOn(globalThis, "fetch");
  render(<App />);
  fireEvent.click(screen.getByRole("button", { name: "Open Her Victory" }));
  fireEvent.change(screen.getByLabelText("Choose question paper"), {
    target: { files: [new File([], "paper.pdf", { type: "application/pdf" })] },
  });
  fireEvent.click(screen.getByRole("button", { name: "Upload & Extract" }));
  expect(screen.getByRole("alert")).toHaveTextContent("This file is empty (0 bytes).");
  expect(fetchMock).not.toHaveBeenCalled();
});

it("uploads a paper, reviews OCR, resumes saved CBT responses, submits, and filters sourced results", async () => {
  Object.defineProperties(HTMLDialogElement.prototype, {
    showModal: { configurable: true, value(this: HTMLDialogElement) { this.setAttribute("open", ""); } },
    close: { configurable: true, value(this: HTMLDialogElement) { this.removeAttribute("open"); } },
  });
  const questions: Question[] = [
    { id: "q1", question_number: 1, question_text: "தமிழ்நாட்டின் தலைநகரம் எது?", options: [{ label: "A", text: "Chennai" }, { label: "B", text: "Madurai" }], needs_review: true },
    { id: "q2", question_number: 2, question_text: "Which city is the capital?", options: [{ label: "A", text: "Chennai" }, { label: "B", text: "Salem" }], needs_review: false },
  ];
  const paper: Paper = {
    document_id: "doc", filename: "paper.pdf", page_count: 2, extraction_status: "COMPLETED",
    processed_pages: 2, total_pages: 2, extracted_count: 2, warnings: ["Vision"], missing_numbers: [], questions,
  };
  const answers: Record<string, Answer> = {
    q1: { selected_option: null, marked_for_review: false },
    q2: { selected_option: null, marked_for_review: false },
  };
  let submitted = false;
  let resultRequests = 0;
  const mockTest = (): Test => ({
    mock_test_id: "test", document_id: "doc", title: "Paper", total_questions: 2, duration_seconds: 0,
    remaining_seconds: null, paused: false, status: "IN_PROGRESS", evaluated_count: 0,
    questions: questions.map((question) => ({ ...question, ...answers[question.id] })),
  });
  const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = String(input);
    const reply = (data: unknown, status = 200) => new Response(JSON.stringify(data), { status });
    if (url.endsWith("/documents/upload")) {
      expect(init?.body).toBeInstanceOf(FormData);
      return reply({ document_id: "doc", status: "PENDING" }, 202);
    }
    if (url.endsWith("/documents/doc")) return reply(paper);
    if (url.endsWith("/mock-tests") && init?.method === "POST") return reply({ mock_test_id: "test" }, 201);
    if (url.endsWith("/mock-tests/test")) return reply(mockTest());
    if (url.includes("/responses/")) {
      const answer = JSON.parse(String(init?.body));
      answers[url.split("/").at(-1)!] = answer;
      return reply(answer);
    }
    if (url.endsWith("/submit")) {
      submitted = true;
      return reply({ status: "EVALUATING" }, 202);
    }
    if (url.endsWith("/results") && submitted && resultRequests++ === 0) return reply({
      ...mockTest(), status: "EVALUATING", score_correct: 0, score_incorrect: 0, score_unanswered: 0,
      score_unverified: 0, accuracy_percentage: 0, evaluated_count: 0, questions: [],
    });
    if (url.endsWith("/results") && submitted) return reply({
      ...mockTest(), status: "EVALUATED", score_correct: 1, score_incorrect: 1,
      score_unanswered: 0, score_unverified: 0, accuracy_percentage: 50, evaluated_count: 2,
      questions: questions.map((question, index) => ({
        ...question, user_option: answers[question.id].selected_option, correct_option: "A",
        is_correct: index === 0, verification_status: index === 0 ? "VERIFIED_BY_VANE" : "VERIFIED_BY_GOOGLE", confidence: 95,
        explanation: "Chennai is the capital.",
        sources: [{ title: "Government of Tamil Nadu", url: "https://www.tn.gov.in/", snippet: "Chennai" }],
      })),
    });
    return reply({ detail: "Unexpected test request" }, 500);
  });
  const { unmount } = render(<App />);
  fireEvent.click(screen.getByRole("button", { name: "Open Her Victory" }));
  fireEvent.change(screen.getByLabelText("Choose question paper"), {
    target: { files: [new File(["%PDF-"], "paper.pdf", { type: "application/pdf" })] },
  });
  fireEvent.click(screen.getByRole("button", { name: "Upload & Extract" }));
  expect(await screen.findByText(/Extracted 2 questions from 2 pages/)).toBeInTheDocument();
  expect(screen.getByText(/Review suggested/)).toBeInTheDocument();
  fireEvent.click(screen.getByLabelText("Untimed"));
  fireEvent.click(screen.getByRole("button", { name: "Start Mock Test (2 Questions)" }));
  fireEvent.click(await screen.findByRole("radio", { name: "(A) Chennai" }));
  await waitFor(() => expect(screen.getByRole("radio", { name: "(A) Chennai" })).toBeChecked());
  fireEvent.click(screen.getByRole("button", { name: "Mark for Review & Next" }));
  expect(await screen.findByRole("heading", { name: questions[1].question_text })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Question 1: Answered & Marked" })).toBeInTheDocument();
  fireEvent.click(screen.getByRole("radio", { name: "(B) Salem" }));
  await waitFor(() => expect(screen.getByRole("radio", { name: "(B) Salem" })).toBeChecked());
  unmount();

  render(<App />);
  fireEvent.click(screen.getByRole("button", { name: "Open Her Victory" }));
  expect(await screen.findByRole("radio", { name: "(A) Chennai" })).toBeChecked();
  fireEvent.click(screen.getByRole("button", { name: "Question 2: Answered" }));
  expect(screen.getByRole("radio", { name: "(B) Salem" })).toBeChecked();
  fireEvent.click(screen.getByRole("button", { name: "Submit Test" }));
  const dialog = screen.getByRole("dialog");
  expect(within(dialog).getByText(/2 answered · 0 unanswered/)).toBeInTheDocument();
  fireEvent.click(within(dialog).getByRole("button", { name: "Submit Mock Test" }));
  expect(await screen.findByRole("heading", { name: "Verification Results" })).toBeInTheDocument();
  expect(screen.getByRole("progressbar")).toBeInTheDocument();
  await waitFor(() => expect(screen.queryByRole("progressbar")).not.toBeInTheDocument(), { timeout: 3500 });
  expect(screen.getByText(/Correct · Verified via Vane/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Wrong Answers" }));
  expect(screen.getAllByRole("article")).toHaveLength(1);
  expect(screen.getByRole("link", { name: "Government of Tamil Nadu" })).toHaveAttribute("href", "https://www.tn.gov.in/");
  expect(fetchMock.mock.calls.filter(([url]) => String(url).includes("/responses/"))).toHaveLength(3);
});
