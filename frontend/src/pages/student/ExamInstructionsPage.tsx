import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, CheckCircle2, Clock, Loader2, ShieldCheck } from "lucide-react";

import { SafeRichHtml } from "@/components/learning/SafeRichHtml";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useToast } from "@/contexts/ToastContext";
import { apiClient, ApiClientError } from "@/lib/api-client";
import type { TestInstructionsPayload } from "@/types";

export function ExamInstructionsPage() {
  const { testId } = useParams<{ testId: string }>();
  const navigate = useNavigate();
  const { toast } = useToast();

  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [acknowledged, setAcknowledged] = useState(false);
  const [info, setInfo] = useState<TestInstructionsPayload | null>(null);

  useEffect(() => {
    if (!testId) return;
    setLoading(true);
    apiClient
      .getTestInstructions(testId)
      .then(setInfo)
      .catch((err) =>
        toast({
          title: "Could not load instructions",
          description: err instanceof ApiClientError ? err.message : "Error",
          variant: "error",
        })
      )
      .finally(() => setLoading(false));
  }, [testId, toast]);

  const handleStart = async () => {
    if (!testId || !acknowledged) return;
    setStarting(true);
    try {
      const attempt = await apiClient.startTestAttempt(testId);
      navigate(`/dashboard/exam-runner/${attempt.attempt_id}`);
    } catch (err) {
      toast({
        title: "Cannot start examination",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setStarting(false);
    }
  };

  if (loading) {
    return <div className="py-16 text-center text-sm text-muted-foreground">Loading instructions...</div>;
  }

  if (!info) {
    return (
      <Card>
        <CardContent className="py-12 text-center text-sm text-muted-foreground">
          Examination instructions unavailable.
        </CardContent>
      </Card>
    );
  }

  const negEnabled = Boolean(info.scoring_configuration?.negative_marking_enabled);
  const negPenalty = String(info.scoring_configuration?.negative_marks_per_wrong ?? "0");

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <Button variant="outline" size="sm" onClick={() => navigate("/dashboard/mock-tests")}>
        <ArrowLeft className="mr-1.5 h-4 w-4" /> Back to Mock Tests
      </Button>

      <Card>
        <CardHeader>
          <div className="flex flex-wrap gap-2">
            <Badge variant="outline">{info.test_type}</Badge>
            <Badge variant="accent">Result Policy: {info.result_release_policy}</Badge>
          </div>
          <CardTitle className="mt-2 text-2xl">{info.title_en}</CardTitle>
          {info.title_ta && (
            <CardDescription className="font-tamil text-sm">{info.title_ta}</CardDescription>
          )}
        </CardHeader>
        <CardContent className="space-y-6">
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="rounded-lg border p-3">
              <div className="text-xs text-muted-foreground">Total Questions</div>
              <div className="text-xl font-semibold">{info.total_questions}</div>
            </div>
            <div className="rounded-lg border p-3">
              <div className="text-xs text-muted-foreground">Maximum Marks</div>
              <div className="text-xl font-semibold">{info.total_marks}</div>
            </div>
            <div className="rounded-lg border p-3">
              <div className="text-xs text-muted-foreground">Server-Controlled Duration</div>
              <div className="flex items-center gap-1.5 text-xl font-semibold">
                <Clock className="h-4 w-4 text-accent" /> {info.duration_minutes} mins
              </div>
            </div>
          </div>

          <div>
            <h3 className="mb-2 text-sm font-semibold">Sections</h3>
            <div className="space-y-2">
              {info.sections.map((s) => (
                <div key={s.id} className="flex items-center justify-between rounded border px-3 py-2 text-xs">
                  <span className="font-medium">{s.section_name_en}</span>
                  <span className="text-muted-foreground">
                    {s.question_count} Questions · {s.maximum_marks} Marks
                  </span>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-lg border bg-muted/30 p-4 text-xs space-y-2">
            <div className="flex items-center gap-2 font-semibold text-sm">
              <ShieldCheck className="h-4 w-4 text-emerald-600" /> Examination Rules &amp; Recovery Policy
            </div>
            <ul className="list-disc space-y-1 pl-5 text-muted-foreground">
              <li>
                <strong>Marking Scheme:</strong>{" "}
                {negEnabled
                  ? `Negative marking enabled (-${negPenalty} marks for incorrect responses).`
                  : "No negative marking for incorrect responses."}
              </li>
              <li>
                <strong>Server Timer:</strong> Your deadline is enforced by the server. Refreshing or
                reconnecting restores your saved answers and remaining server time.
              </li>
              <li>
                <strong>Auto-Submission:</strong> Unsubmitted attempts are automatically evaluated
                when the server deadline is reached.
              </li>
            </ul>
            {info.instructions_en && <SafeRichHtml htmlContent={info.instructions_en} />}
            {info.instructions_ta && (
              <SafeRichHtml htmlContent={info.instructions_ta} className="font-tamil" />
            )}
          </div>

          <label className="flex items-start gap-2.5 rounded-lg border p-3 text-sm">
            <input
              type="checkbox"
              checked={acknowledged}
              onChange={(e) => setAcknowledged(e.target.checked)}
              className="mt-1"
            />
            <span>
              I have read and understood the examination instructions, marking scheme, and
              server-controlled submission policy.
            </span>
          </label>

          <div className="flex justify-end">
            <Button size="lg" disabled={!acknowledged || starting} onClick={() => void handleStart()}>
              {starting ? (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              ) : (
                <CheckCircle2 className="mr-2 h-4 w-4" />
              )}
              Begin Examination
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
