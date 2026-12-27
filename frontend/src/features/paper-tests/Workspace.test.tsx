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

it("renames a history item and only deletes it after confirmation", async () => {
  Object.defineProperties(HTMLDialogElement.prototype, {
    showModal: { configurable: true, value(this: HTMLDialogElement) { this.setAttribute("open", ""); } },
    close: { configurable: true, value(this: HTMLDialogElement) {
      this.removeAttribute("open");
      this.dispatchEvent(new Event("close"));
    } },
  });
  let title = "Practice test";
  let deleted = false;
  const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = String(input);
    if (url.endsWith("/mock-tests/history-test")) {
      if (init?.method === "PATCH") {
        title = JSON.parse(String(init.body)).name;
        return Response.json({ title });
      }
      if (init?.method === "DELETE") {
        deleted = true;
        return new Response(null, { status: 204 });
      }
    }
    return Response.json({ documents: [], mock_tests: deleted ? [] : [{ mock_test_id: "history-test", title, status: "EVALUATED" }] });
  });

  render(<App />);
  fireEvent.click(screen.getByRole("button", { name: "Open Her Victory" }));
  fireEvent.click(await screen.findByRole("button", { name: "Rename Practice test" }));
  const rename = screen.getByRole("dialog", { name: "Rename mock test?" });
  fireEvent.change(within(rename).getByRole("textbox", { name: "New name" }), { target: { value: "Renamed test" } });
  fireEvent.click(within(rename).getByRole("button", { name: "Save" }));
  const remove = await screen.findByRole("button", { name: "Delete Renamed test" });
  fireEvent.click(remove);
  const confirm = screen.getByRole("dialog", { name: "Delete mock test?" });
  fireEvent.click(within(confirm).getByRole("button", { name: "Cancel" }));
  expect(fetchMock.mock.calls.some(([, init]) => init?.method === "DELETE")).toBe(false);
  fireEvent.click(remove);
  fireEvent.click(within(screen.getByRole("dialog", { name: "Delete mock test?" })).getByRole("button", { name: "Delete" }));
  await waitFor(() => expect(screen.queryByRole("button", { name: "Delete Renamed test" })).not.toBeInTheDocument());
  expect(fetchMock.mock.calls.filter(([, init]) => init?.method === "DELETE")).toHaveLength(1);
});

it("uploads a paper, reviews OCR, resumes saved CBT responses, submits, and filters sourced results", async () => {
  Object.defineProperties(HTMLDialogElement.prototype, {
    showModal: { configurable: true, value(this: HTMLDialogElement) { this.setAttribute("open", ""); } },
    close: { configurable: true, value(this: HTMLDialogElement) { this.removeAttribute("open"); } },
  });
  const questions: Question[] = [
    { id: "q1", question_number: 1, page_number: 1, references_figure: true, question_text: "What is the capital of Tamil Nadu?\n\n" + String.raw`தமிழ்நாட்டின் தலைநகரம் எது? $$\frac{8.94-3.56}{8.94+3.56}$$`, options: [{ label: "A", text: "Chennai" }, { label: "B", text: "Madurai\nமதுரை" }], needs_review: true },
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
    if (url.endsWith("/mock-tests")) return reply({ documents: [paper], mock_tests: [] });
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
        explanation: index === 0 ? "Chennai is the capital." : String.raw`The square root symbol is \u221a. For example, \(\sqrt{49} = 7\).`,
        sources: [{ title: "Government of Tamil Nadu", url: "https://www.tn.gov.in/", snippet: "Chennai" }],
      })),
    });
    return reply({ detail: "Unexpected test request" }, 500);
  });
  const { unmount } = render(<App />);
  fireEvent.click(screen.getByRole("button", { name: "Open Her Victory" }));
  fireEvent.drop(screen.getByText("Drag and Drop"), {
    dataTransfer: { files: [new File(["%PDF-"], "paper.pdf", { type: "application/pdf" })] },
  });
  fireEvent.click(screen.getByRole("button", { name: "Upload & Extract" }));
  expect(await screen.findByText(/Extracted 2 questions from 2 pages/)).toBeInTheDocument();
  expect(screen.getByText(/Review suggested/)).toBeInTheDocument();
  expect(screen.getByText("2 / 2 in detected sequence")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Needs review (1)" }));
  expect(screen.queryByText(questions[1].question_text)).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Needs review (1)" }));
  fireEvent.click(screen.getByLabelText("Untimed"));
  fireEvent.click(screen.getByRole("button", { name: "Start Mock Test (2 Questions)" }));
  fireEvent.click(await screen.findByRole("radio", { name: "(A) Chennai" }));
  const figure = screen.getByRole("img", { name: "Original figure for question 1" });
  expect(figure).toHaveAttribute("src", expect.stringContaining("/documents/doc/questions/q1/figure"));
  fireEvent.load(figure);
  fireEvent.click(screen.getByRole("button", { name: "Expand source figure" }));
  fireEvent.click(within(screen.getByRole("dialog", { name: "Original figure for question 1" })).getByRole("button", { name: "Close" }));
  const englishStem = screen.getByText("What is the capital of Tamil Nadu?");
  expect(englishStem).toHaveAttribute("lang", "en");
  expect(englishStem.closest('[role="heading"]')?.querySelector('[lang="ta"]')).toHaveTextContent("தமிழ்நாட்டின் தலைநகரம் எது?");
  expect(screen.getByText("மதுரை")).toHaveAttribute("lang", "ta");
  expect(document.querySelector(".katex mfrac")).not.toBeNull();
  await waitFor(() => expect(screen.getByRole("radio", { name: "(A) Chennai" })).toBeChecked());
  fireEvent.click(screen.getByRole("button", { name: "Mark for Review & Next" }));
  expect(await screen.findByRole("heading", { name: questions[1].question_text })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Question 1: Answered & Marked" })).toBeInTheDocument();
  fireEvent.click(screen.getByRole("radio", { name: "(B) Salem" }));
  await waitFor(() => expect(screen.getByRole("radio", { name: "(B) Salem" })).toBeChecked());
  fireEvent.click(screen.getByRole("button", { name: "Expand window" }));
  const testUrl = window.location.search;
  fireEvent.click(screen.getByRole("button", { name: "Minimize window" }));
  expect(screen.queryByRole("main")).not.toBeInTheDocument();
  expect(window.location.search).toBe(testUrl);
  fireEvent.click(screen.getByRole("button", { name: "Open Her Victory" }));
  expect(screen.getByRole("heading", { name: questions[1].question_text })).toBeInTheDocument();
  expect(screen.getByRole("radio", { name: "(B) Salem" })).toBeChecked();
  expect(screen.getByRole("button", { name: "Restore window" })).toBeInTheDocument();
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
  expect(await screen.findByText("Verification Results", { selector: "h1" })).toBeInTheDocument();
  expect(screen.getByRole("progressbar")).toBeInTheDocument();
  await waitFor(() => expect(screen.queryByRole("progressbar")).not.toBeInTheDocument(), { timeout: 3500 });
  expect(within(screen.getAllByRole("article")[0]).getByText("Correct")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Wrong Answers" }));
  expect(screen.getAllByRole("article")).toHaveLength(1);
  const explanation = screen.getByRole("heading", { name: "Explanation" }).closest("section");
  expect(explanation).toHaveTextContent("The square root symbol is √.");
  expect(explanation?.querySelector(".katex")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Government of Tamil Nadu" })).toHaveAttribute("href", "https://www.tn.gov.in/");
  expect(fetchMock.mock.calls.filter(([url]) => String(url).includes("/responses/"))).toHaveLength(3);
}, 15_000);
