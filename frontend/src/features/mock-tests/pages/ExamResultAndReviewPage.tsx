import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  Award,
  BookmarkPlus,
  CheckCircle2,
  Download,
  MinusCircle,
  XCircle,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { SafeRichHtml } from "@/components/learning/SafeRichHtml";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useToast } from "@/contexts/ToastContext";
import { apiClient, ApiClientError, API_BASE_URL } from "@/lib/api-client";
import type { ExamResultSummary, ResultQuestionReviewItem } from "@/types";

export function ExamResultAndReviewPage() {
  const { resultId } = useParams<{ resultId: string }>();
  const navigate = useNavigate();
  const { toast } = useToast();

  const [loading, setLoading] = useState(true);
  const [summary, setSummary] = useState<ExamResultSummary | null>(null);
  const [reviewItems, setReviewItems] = useState<ResultQuestionReviewItem[]>([]);
  const [filter, setFilter] = useState<"ALL" | "CORRECT" | "INCORRECT" | "UNANSWERED">("ALL");

  useEffect(() => {
    if (!resultId) return;
    setLoading(true);
    apiClient
      .getMyResultDetail(resultId)
      .then(async (det) => {
        setSummary(det);
        if (det.published) {
          const rev = await apiClient.getMyResultReview(resultId);
          setReviewItems(rev);
        }
      })
      .catch((err) =>
        toast({
          title: "Could not load result",
          description: err instanceof ApiClientError ? err.message : "Error",
          variant: "error",
        })
      )
      .finally(() => setLoading(false));
  }, [resultId, toast]);

  const filteredReview = useMemo(() => {
    if (filter === "ALL") return reviewItems;
    return reviewItems.filter((r) => r.evaluation_status === filter);
  }, [reviewItems, filter]);

  const handleAddMistake = async (questionId: string | null) => {
    if (!questionId || !summary) return;
    try {
      await apiClient.addMistake({ question_id: questionId, attempt_id: summary.attempt_id });
      toast({ title: "Added to Mistake Notebook", variant: "success" });
    } catch (err) {
      toast({
        title: "Could not save mistake",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    }
  };

  if (loading) {
    return <div className="py-16 text-center text-sm text-muted-foreground">Loading examination result...</div>;
  }

  if (!summary) {
    return (
      <Card>
        <CardContent className="py-12 text-center text-sm text-muted-foreground">
          Result not found.
        </CardContent>
      </Card>
    );
  }

  if (!summary.published) {
    return (
      <div className="space-y-4">
        <Button variant="outline" size="sm" onClick={() => navigate("/dashboard/mock-tests")}>
          <ArrowLeft className="mr-1.5 h-4 w-4" /> Back to Mock Tests
        </Button>
        <Card>
          <CardHeader>
            <CardTitle>Result Pending Release</CardTitle>
            <CardDescription>
              Your attempt was submitted and recorded. Scores and protected answer keys will unlock
              once released per the examination policy.
            </CardDescription>
          </CardHeader>
        </Card>
      </div>
    );
  }

  const outcomeData = [
    { name: "Correct", value: summary.correct_count },
    { name: "Incorrect", value: summary.incorrect_count },
    { name: "Unanswered", value: summary.unanswered_count },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Button variant="outline" size="sm" onClick={() => navigate("/dashboard/mock-tests")}>
            <ArrowLeft className="mr-1.5 h-4 w-4" /> Mock Tests
          </Button>
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">{summary.test_title_en}</h1>
            <p className="text-xs text-muted-foreground">
              Result Version v{summary.result_version} · Time Taken:{" "}
              {Math.floor(summary.time_taken_seconds / 60)}m {summary.time_taken_seconds % 60}s
            </p>
          </div>
        </div>
        <a
          href={`${API_BASE_URL}/results/${summary.result_id}/download`}
          className="inline-flex h-9 items-center rounded-md border px-3 text-xs font-medium hover:bg-muted"
        >
          <Download className="mr-1.5 h-4 w-4" /> Download PDF Report
        </a>
      </div>

      {/* KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Marks Obtained</CardDescription>
            <CardTitle className="text-2xl">
              {summary.total_marks} / {summary.maximum_marks}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            Percentage: {summary.percentage}%
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Accuracy</CardDescription>
            <CardTitle className="text-2xl">{summary.accuracy}%</CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            Correct: {summary.correct_count} · Incorrect: {summary.incorrect_count}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Qualification Status</CardDescription>
            <CardTitle className="text-2xl">{summary.qualification_status}</CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            Evaluation: {summary.evaluation_status}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Examination Rank</CardDescription>
            <CardTitle className="flex items-center gap-2 text-2xl">
              <Award className="h-5 w-5 text-accent" />
              {summary.rank ? `#${summary.rank}` : "N/A"}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            Comparable published attempts
          </CardContent>
        </Card>
      </div>

      {/* Recharts Visualizations */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle className="text-base">Response Distribution</CardTitle></CardHeader>
          <CardContent className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={outcomeData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="name" />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="value" fill="#4F46E5" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
        {summary.sections && summary.sections.length > 0 && (
          <Card>
            <CardHeader><CardTitle className="text-base">Section-Wise Marks</CardTitle></CardHeader>
            <CardContent className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={summary.sections}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="section_name" tick={{ fontSize: 10 }} />
                  <YAxis />
                  <Tooltip />
                  <Bar dataKey="marks_awarded" fill="#059669" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
        )}
      </div>

      {/* Question-by-Question Review */}
      <Card>
        <CardHeader className="flex flex-wrap items-center justify-between gap-2">
          <CardTitle className="text-base">Detailed Answer Review ({filteredReview.length})</CardTitle>
          <div className="flex flex-wrap gap-1.5">
            {(["ALL", "CORRECT", "INCORRECT", "UNANSWERED"] as const).map((f) => (
              <Button
                key={f}
                size="sm"
                variant={filter === f ? "default" : "outline"}
                onClick={() => setFilter(f)}
              >
                {f}
              </Button>
            ))}
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {filteredReview.map((item) => (
            <div key={item.question_number} className="space-y-2 rounded-lg border p-4 text-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 font-semibold">
                  {item.evaluation_status === "CORRECT" && (
                    <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  )}
                  {item.evaluation_status === "INCORRECT" && (
                    <XCircle className="h-4 w-4 text-rose-600" />
                  )}
                  {item.evaluation_status === "UNANSWERED" && (
                    <MinusCircle className="h-4 w-4 text-muted-foreground" />
                  )}
                  Question #{item.question_number}
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant={item.evaluation_status === "CORRECT" ? "success" : item.evaluation_status === "INCORRECT" ? "destructive" : "outline"}>
                    {item.evaluation_status} ({item.marks_awarded}/{item.maximum_marks})
                  </Badge>
                  {item.evaluation_status === "INCORRECT" && (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => void handleAddMistake(item.question_id)}
                    >
                      <BookmarkPlus className="mr-1 h-3.5 w-3.5" /> Mistake Notebook
                    </Button>
                  )}
                </div>
              </div>

              {item.question_text_en && <SafeRichHtml htmlContent={item.question_text_en} />}
              <div className="grid gap-1 text-xs sm:grid-cols-2">
                {item.options.map((o) => {
                  const isCorrect = item.correct_answers.includes(o.option_label);
                  const chosen = Array.isArray(item.student_response?.selected_options)
                    ? item.student_response?.selected_options.includes(o.option_label)
                    : false;
                  return (
                    <div
                      key={o.option_label}
                      className={`rounded border p-2 ${
                        isCorrect
                          ? "border-emerald-500 bg-emerald-50/50 dark:bg-emerald-950/30"
                          : chosen
                          ? "border-rose-400 bg-rose-50/40 dark:bg-rose-950/30"
                          : ""
                      }`}
                    >
                      <span className="font-semibold">({o.option_label})</span>{" "}
                      {o.option_text_en || o.option_text_ta}
                    </div>
                  );
                })}
              </div>
              {item.explanation_en && (
                <div className="rounded border bg-muted/30 p-2.5 text-xs">
                  <div className="font-semibold">Explanation:</div>
                  <SafeRichHtml htmlContent={item.explanation_en} />
                </div>
              )}
              {item.topic_id && (
                <Button
                  size="sm"
                  variant="ghost"
                  className="h-7 px-2 text-xs text-accent"
                  onClick={() => navigate("/dashboard/study-materials")}
                >
                  Review Related Study Materials &rarr;
                </Button>
              )}
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
