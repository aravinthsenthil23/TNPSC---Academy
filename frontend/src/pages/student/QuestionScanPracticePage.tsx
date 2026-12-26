import { useMemo, useRef, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  CircleAlert,
  ExternalLink,
  FileImage,
  LoaderCircle,
  RotateCcw,
  ScanLine,
  Sparkles,
  UploadCloud,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { ApiClientError } from "@/lib/api-client";
import { practiceApi, type AnswerCheck, type ScanQuestion } from "@/services/api/practice.api";

type PracticeStep = "upload" | "review" | "practice" | "complete";
const MAX_FILE_BYTES = 50 * 1024 * 1024;

export function QuestionScanPracticePage() {
  const fileInput = useRef<HTMLInputElement>(null);
  const [step, setStep] = useState<PracticeStep>("upload");
  const [fileName, setFileName] = useState("");
  const [questions, setQuestions] = useState<ScanQuestion[]>([]);
  const [pageCount, setPageCount] = useState(0);
  const [ocrConfidence, setOcrConfidence] = useState<number | null>(null);
  const [questionIndex, setQuestionIndex] = useState(0);
  const [selectedOption, setSelectedOption] = useState("");
  const [answerCheck, setAnswerCheck] = useState<AnswerCheck | null>(null);
  const [answers, setAnswers] = useState<Array<AnswerCheck | null>>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const currentQuestion = questions[questionIndex];
  const correctCount = useMemo(() => answers.filter((answer) => answer?.is_correct === true).length, [answers]);

  const updateQuestion = (index: number, update: Partial<ScanQuestion>) => {
    setQuestions((current) => current.map((question, itemIndex) =>
      itemIndex === index ? { ...question, ...update } : question
    ));
  };

  const updateOption = (questionIndexValue: number, optionIndex: number, text: string) => {
    setQuestions((current) => current.map((question, itemIndex) => itemIndex === questionIndexValue
      ? { ...question, options: question.options.map((option, itemOptionIndex) =>
          itemOptionIndex === optionIndex ? { ...option, text } : option
        ) }
      : question
    ));
  };

  const handleUpload = async (file?: File) => {
    setError(null);
    if (!file) return;
    if (file.size > MAX_FILE_BYTES) {
      setError("This scan is larger than 50 MB. Compress the PDF or upload a smaller image.");
      return;
    }
    if (!/\.(pdf|png|jpe?g)$/i.test(file.name)) {
      setError("Choose a scanned PDF, PNG, or JPEG file.");
      return;
    }
    setLoading(true);
    try {
      const extracted = await practiceApi.extractQuestions(file);
      setFileName(extracted.filename);
      setQuestions(extracted.questions);
      setPageCount(extracted.page_count);
      setOcrConfidence(extracted.ocr_average_confidence);
      setAnswers([]);
      setQuestionIndex(0);
      setSelectedOption("");
      setAnswerCheck(null);
      setStep("review");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "The paper could not be read. Check the file and retry.");
    } finally {
      setLoading(false);
      if (fileInput.current) fileInput.current.value = "";
    }
  };

  const submitAnswer = async () => {
    if (!currentQuestion || !selectedOption || answerCheck) return;
    setError(null);
    setLoading(true);
    try {
      const result = await practiceApi.validateAnswer(currentQuestion, selectedOption);
      setAnswerCheck(result);
      setAnswers((current) => [...current, result]);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Answer validation failed. Check your connection and retry.");
    } finally {
      setLoading(false);
    }
  };

  const continuePractice = () => {
    if (questionIndex + 1 >= questions.length) {
      setStep("complete");
      return;
    }
    setQuestionIndex((index) => index + 1);
    setSelectedOption("");
    setAnswerCheck(null);
    setError(null);
  };

  const resetPractice = () => {
    setStep("upload");
    setFileName("");
    setQuestions([]);
    setAnswers([]);
    setQuestionIndex(0);
    setSelectedOption("");
    setAnswerCheck(null);
    setError(null);
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3 border-b pb-5">
        <div>
          <div className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.14em] text-primary">
            <ScanLine className="h-4 w-4" />
            Paper-based practice
          </div>
          <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">Practice from a question scan</h1>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-muted-foreground">
            Upload a scan, review the OCR, answer one question at a time, and get an evidence-aware explanation.
          </p>
        </div>
        {step !== "upload" && step !== "complete" && (
          <Badge variant="outline">{step === "review" ? "Review extraction" : "Practice in progress"}</Badge>
        )}
      </div>

      {error && (
        <div role="alert" className="flex items-start gap-2 rounded-xl border border-destructive/30 bg-destructive/5 px-4 py-3 text-sm text-destructive">
          <CircleAlert className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {step === "upload" && (
        <div className="grid gap-4 lg:grid-cols-[1.35fr_1fr]">
          <Card className="rounded-2xl">
            <CardHeader>
              <CardTitle className="text-base">Upload your paper</CardTitle>
              <CardDescription>Scanned PDF or image · up to 50 MB · Tamil and English OCR</CardDescription>
            </CardHeader>
            <CardContent>
              <input
                ref={fileInput}
                type="file"
                accept="application/pdf,image/png,image/jpeg,.pdf,.png,.jpg,.jpeg"
                className="sr-only"
                onChange={(event) => void handleUpload(event.target.files?.[0])}
              />
              <button
                type="button"
                onClick={() => fileInput.current?.click()}
                disabled={loading}
                className="flex min-h-64 w-full flex-col items-center justify-center rounded-2xl border-2 border-dashed border-border bg-muted/20 px-6 text-center transition hover:border-primary/50 hover:bg-primary/[0.03] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60"
              >
                <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-primary/10 text-primary">
                  {loading ? <LoaderCircle className="h-7 w-7 animate-spin" /> : <UploadCloud className="h-7 w-7" />}
                </span>
                <span className="mt-4 text-sm font-semibold">{loading ? "Reading your question paper…" : "Choose a file to upload"}</span>
                <span className="mt-1 text-xs text-muted-foreground">PDF, PNG, or JPEG</span>
              </button>
            </CardContent>
          </Card>

          <Card className="rounded-2xl">
            <CardHeader>
              <CardTitle className="text-base">How the practice flow works</CardTitle>
              <CardDescription>OCR is shown for your review before questions start.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-5">
              {[
                [FileImage, "Read the scan", "Tamil and English text is extracted from PDF pages and images."],
                [CheckCircle2, "Review the questions", "Correct OCR mistakes in the question or options before you begin."],
                [Sparkles, "Check with evidence", "Each answer is checked against verified local sources and official web references."],
              ].map(([Icon, title, detail], index) => {
                const StepIcon = Icon as typeof FileImage;
                return (
                  <div key={String(title)} className="flex gap-3">
                    <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-muted text-xs font-semibold">{index + 1}</span>
                    <div>
                      <p className="text-sm font-medium">{String(title)}</p>
                      <p className="mt-1 text-xs leading-5 text-muted-foreground">{String(detail)}</p>
                    </div>
                    <StepIcon className="ml-auto mt-1 h-4 w-4 shrink-0 text-primary" />
                  </div>
                );
              })}
            </CardContent>
          </Card>
        </div>
      )}

      {step === "review" && (
        <div className="space-y-4">
          <Card className="rounded-2xl">
            <CardContent className="flex flex-wrap items-center justify-between gap-3 p-4">
              <div className="flex min-w-0 items-center gap-3">
                <span className="rounded-xl bg-primary/10 p-2.5 text-primary"><FileImage className="h-5 w-5" /></span>
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold">{fileName}</p>
                  <p className="text-xs text-muted-foreground">{pageCount} pages · {questions.length} questions extracted</p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                {ocrConfidence != null && (
                  <Badge variant={ocrConfidence >= 75 ? "success" : "warning"}>OCR confidence {Math.round(ocrConfidence)}%</Badge>
                )}
                <Button variant="outline" size="sm" onClick={resetPractice}>Choose another file</Button>
              </div>
            </CardContent>
          </Card>

          <div className="space-y-3">
            {questions.map((question, questionIndexValue) => (
              <Card key={`${question.question_number}-${questionIndexValue}`} className="rounded-2xl">
                <CardHeader className="pb-3">
                  <div className="flex items-center justify-between gap-2">
                    <CardTitle className="text-sm">Question {question.question_number}</CardTitle>
                    <div className="flex items-center gap-2">
                      {question.page_number != null && <Badge variant="outline">Page {question.page_number}</Badge>}
                      {question.extraction_confidence != null && (
                        <Badge variant={question.extraction_confidence >= 75 ? "success" : "warning"}>
                          OCR {Math.round(question.extraction_confidence)}%
                        </Badge>
                      )}
                    </div>
                  </div>
                </CardHeader>
                <CardContent className="space-y-3">
                  <label className="block space-y-1.5 text-xs font-medium">
                    Question text
                    <textarea
                      value={question.question_text}
                      onChange={(event) => updateQuestion(questionIndexValue, { question_text: event.target.value })}
                      rows={3}
                      className="w-full resize-y rounded-lg border border-input bg-background px-3 py-2 text-sm font-normal leading-5 outline-none focus-visible:ring-2 focus-visible:ring-ring"
                    />
                  </label>
                  <div className="grid gap-2 sm:grid-cols-2">
                    {question.options.map((option, optionIndex) => (
                      <label key={`${option.label}-${optionIndex}`} className="flex items-start gap-2 rounded-lg border bg-muted/20 p-2.5 text-xs">
                        <Badge variant="outline">{option.label}</Badge>
                        <Input
                          value={option.text}
                          onChange={(event) => updateOption(questionIndexValue, optionIndex, event.target.value)}
                          aria-label={`Question ${question.question_number}, option ${option.label}`}
                          className="h-8 border-0 bg-transparent px-1 text-xs shadow-none focus-visible:ring-1"
                        />
                      </label>
                    ))}
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border bg-card p-4">
            <p className="text-xs text-muted-foreground">Review any low-confidence text before starting. Your edits stay in this practice session.</p>
            <Button
              onClick={() => { setQuestionIndex(0); setAnswers([]); setSelectedOption(""); setStep("practice"); }}
              disabled={questions.some((question) => question.question_text.trim().length < 3 || question.options.some((option) => !option.text.trim()))}
            >
              Begin practice <ArrowRight className="h-4 w-4" />
            </Button>
          </div>
        </div>
      )}

      {step === "practice" && currentQuestion && (
        <div className="mx-auto max-w-3xl space-y-4">
          <div className="flex items-center justify-between text-xs text-muted-foreground">
            <span>Question {questionIndex + 1} of {questions.length}</span>
            <span>{correctCount} correct so far</span>
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-muted">
            <div className="h-full rounded-full bg-primary transition-all" style={{ width: `${((questionIndex + 1) / questions.length) * 100}%` }} />
          </div>
          <Card className="rounded-2xl shadow-sm">
            <CardHeader>
              <div className="flex items-center justify-between gap-3">
                <Badge variant="outline">Question {currentQuestion.question_number}</Badge>
                {currentQuestion.page_number != null && <span className="text-xs text-muted-foreground">Scanned page {currentQuestion.page_number}</span>}
              </div>
              <CardTitle className="pt-2 text-lg leading-7">{currentQuestion.question_text}</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {currentQuestion.options.map((option) => (
                <label
                  key={option.label}
                  className={`flex cursor-pointer items-start gap-3 rounded-xl border p-3.5 transition ${
                    selectedOption === option.label ? "border-primary bg-primary/[0.04] ring-1 ring-primary/30" : "hover:border-primary/30 hover:bg-muted/30"
                  } ${answerCheck?.correct_option === option.label ? "border-emerald-500 bg-emerald-500/5" : ""}`}
                >
                  <input
                    type="radio"
                    name={`question-${questionIndex}`}
                    value={option.label}
                    checked={selectedOption === option.label}
                    disabled={Boolean(answerCheck) || loading}
                    onChange={() => setSelectedOption(option.label)}
                    className="mt-0.5 accent-primary"
                  />
                  <span className="inline-flex min-w-7 items-center justify-center rounded-md border bg-background px-1.5 py-0.5 text-xs font-semibold">{option.label}</span>
                  <span className="text-sm leading-6">{option.text}</span>
                </label>
              ))}

              {answerCheck && (
                <div className={`mt-5 rounded-xl border p-4 ${answerCheck.is_correct === true ? "border-emerald-500/30 bg-emerald-500/5" : answerCheck.is_correct === false ? "border-amber-500/30 bg-amber-500/5" : "border-border bg-muted/30"}`}>
                  <div className="flex flex-wrap items-center gap-2">
                    {answerCheck.is_correct === true ? <CheckCircle2 className="h-5 w-5 text-emerald-600" /> : <CircleAlert className="h-5 w-5 text-amber-600" />}
                    <p className="text-sm font-semibold">
                      {answerCheck.is_correct === true
                        ? "Correct answer"
                        : answerCheck.is_correct === false
                          ? "Review this answer"
                          : "The answer could not be confirmed"}
                    </p>
                    {answerCheck.correct_option && <Badge variant="outline">Answer {answerCheck.correct_option}</Badge>}
                    <Badge variant={answerCheck.answer_verified ? "success" : "warning"}>
                      {answerCheck.answer_verified ? "Source verified" : "AI assessment"}
                    </Badge>
                  </div>
                  <p className="mt-3 text-sm leading-6 text-muted-foreground">{answerCheck.explanation}</p>
                  {answerCheck.sources.length > 0 && (
                    <div className="mt-4 border-t pt-3">
                      <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Sources checked</p>
                      <ul className="space-y-1.5">
                        {answerCheck.sources.map((source) => (
                          <li key={`${source.url}-${source.page ?? ""}`}>
                            <a href={source.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-xs text-primary hover:underline">
                              {source.title}{source.page ? ` · page ${source.page}` : ""}<ExternalLink className="h-3 w-3" />
                            </a>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {answerCheck.search_providers.length > 0 && (
                    <p className="mt-3 text-[11px] text-muted-foreground">Web research: {answerCheck.search_providers.join(" · ")}</p>
                  )}
                </div>
              )}

              <div className="flex justify-end gap-2 border-t pt-4">
                {!answerCheck ? (
                  <Button onClick={() => void submitAnswer()} disabled={!selectedOption || loading}>
                    {loading ? <LoaderCircle className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
                    {loading ? "Checking sources…" : "Check answer"}
                  </Button>
                ) : (
                  <Button onClick={continuePractice}>
                    {questionIndex + 1 === questions.length ? "See results" : "Next question"}
                    <ArrowRight className="h-4 w-4" />
                  </Button>
                )}
              </div>
            </CardContent>
          </Card>
          <button type="button" onClick={() => setStep("review")} className="inline-flex items-center gap-1.5 text-xs text-muted-foreground hover:text-foreground">
            <ArrowLeft className="h-3.5 w-3.5" /> Return to question review
          </button>
        </div>
      )}

      {step === "complete" && (
        <div className="mx-auto max-w-2xl">
          <Card className="rounded-2xl text-center">
            <CardContent className="px-6 py-10 sm:px-12">
              <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-emerald-500/10 text-emerald-600"><CheckCircle2 className="h-7 w-7" /></span>
              <p className="mt-5 text-xs font-semibold uppercase tracking-[0.14em] text-muted-foreground">Practice complete</p>
              <h2 className="mt-2 text-2xl font-semibold">You finished {questions.length} questions</h2>
              <p className="mt-2 text-sm text-muted-foreground">{fileName}</p>
              <div className="mt-6 grid grid-cols-2 gap-3">
                <div className="rounded-xl bg-muted/50 p-4"><p className="text-xs text-muted-foreground">Correct</p><p className="mt-1 text-2xl font-semibold">{correctCount} / {questions.length}</p></div>
                <div className="rounded-xl bg-muted/50 p-4"><p className="text-xs text-muted-foreground">Accuracy</p><p className="mt-1 text-2xl font-semibold">{answers.length ? Math.round((correctCount / answers.length) * 100) : 0}%</p></div>
              </div>
              <p className="mt-4 text-xs leading-5 text-muted-foreground">This practice has been added to your performance record. Answers without authoritative sources are marked as AI assessments.</p>
              <div className="mt-6 flex flex-wrap justify-center gap-2">
                <Button variant="outline" onClick={() => { setStep("review"); setQuestionIndex(0); setAnswers([]); setAnswerCheck(null); setSelectedOption(""); }}><RotateCcw className="h-4 w-4" /> Practice again</Button>
                <Button onClick={resetPractice}>Upload another paper <ArrowRight className="h-4 w-4" /></Button>
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
