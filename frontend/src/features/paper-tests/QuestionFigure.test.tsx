import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { QuestionFigure } from "./QuestionFigure";
import type { Question } from "./api";

const question: Question = {
  id: "question-7",
  question_number: 7,
  question_text: "Read the graph and choose the correct value.",
  options: [],
  page_number: 3,
  needs_review: false,
  references_figure: true,
};

it("offers the original page when the figure fails to load", () => {
  render(<QuestionFigure documentId="paper" question={question} />);

  fireEvent.error(screen.getByRole("img", { name: "Original figure for question 7" }));

  expect(screen.getByRole("link", { name: "Open original page" }))
    .toHaveAttribute("href", expect.stringContaining("/documents/paper/pages/3"));
  expect(screen.queryByRole("button", { name: "Expand source figure" })).not.toBeInTheDocument();
  expect(screen.getByText("Open the original page to view the figure.")).toBeVisible();
});

it("keeps an automatic probe hidden until a figure actually loads", () => {
  const { container } = render(<QuestionFigure documentId="paper" question={{ ...question, references_figure: false }} probe />);

  expect(screen.queryByRole("figure")).not.toBeInTheDocument();
  fireEvent.load(container.querySelector("img")!);

  expect(screen.getByRole("figure")).toBeVisible();
  expect(screen.getByRole("button", { name: "Expand source figure" })).toBeEnabled();
});

it("does not render a broken figure link when the question has no known page", () => {
  render(<QuestionFigure documentId="paper" question={{ ...question, page_number: undefined }} />);

  expect(screen.queryByRole("img")).not.toBeInTheDocument();
  expect(screen.queryByRole("link")).not.toBeInTheDocument();
});
