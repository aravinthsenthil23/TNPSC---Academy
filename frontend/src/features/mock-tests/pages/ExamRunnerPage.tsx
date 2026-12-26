import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  AlertTriangle,
  BookmarkCheck,
  CheckCircle2,
  Clock,
  Flag,
  Maximize2,
  Minimize2,
  PanelRight,
  Wifi,
  WifiOff,
} from "lucide-react";

import { SafeRichHtml } from "@/components/learning/SafeRichHtml";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useWorkspace } from "@/contexts/AuthContext";
import { useToast } from "@/contexts/ToastContext";
import { apiClient, ApiClientError } from "@/lib/api-client";
import type { AttemptQuestionItem, AttemptRunnerPayload } from "@/types";

type SyncState = "saved" | "saving" | "queued_offline" | "error";

function formatDuration(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds));
  const hrs = Math.floor(s / 3600);
  const mins = Math.floor((s % 3600) / 60);
  const secs = s % 60;
  return [hrs, mins, secs].map((n) => String(n).padStart(2, "0")).join(":");
}

export function ExamRunnerPage() {
  const { attemptId } = useParams<{ attemptId: string }>();
  const navigate = useNavigate();
  const { user } = useWorkspace();
  const { toast } = useToast();

  const [loading, setLoading] = useState(true);
  const [runner, setRunner] = useState<AttemptRunnerPayload | null>(null);
  const [questions, setQuestions] = useState<AttemptQuestionItem[]>([]);
  const [currentIdx, setCurrentIdx] = useState(0);
  const [remainingSeconds, setRemainingSeconds] = useState(0);
  const [syncState, setSyncState] = useState<SyncState>("saved");
  const [isOnline, setIsOnline] = useState(typeof navigator !== "undefined" ? navigator.onLine : true);
  const [langMode, setLangMode] = useState<"en" | "ta">("en");
  const [fullscreen, setFullscreen] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  // Offline queue stores ONLY question response payloads (never answer keys or tokens)
  const pendingQueueRef = useRef<
    Record<
      string,
      {
        response_data?: Record<string, unknown>;
        is_marked_for_review?: boolean;
        response_version: number;
      }
    >
  >({});

  const loadAttempt = useCallback(async () => {
    if (!attemptId) return;
    setLoading(true);
    try {
      const data = await apiClient.getAttemptQuestions(attemptId);
      setRunner(data);
      setQuestions(data.questions);
      setRemainingSeconds(data.remaining_seconds);
      if (data.status !== "IN_PROGRESS") {
        toast({ title: "Attempt already submitted", variant: "info" });
        navigate("/dashboard/mock-tests");
      }
    } catch (err) {
      toast({
        title: "Failed to load examination",
        description: err instanceof ApiClientError ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  }, [attemptId, navigate, toast]);

  useEffect(() => {
    void loadAttempt();
  }, [loadAttempt]);

  const flushPendingQueue = useCallback(async () => {
    if (!attemptId) return;
    const entries = Object.entries(pendingQueueRef.current);
    if (entries.length === 0) return;
    setSyncState("saving");
    let anyFail = false;
    for (const [qId, payload] of entries) {
      try {
        const res = await apiClient.saveAttemptAnswer(attemptId, qId, payload);
        setQuestions((prev) =>
          prev.map((q) =>
            q.attempt_question_id === qId ? { ...q, response_version: res.response_version } : q
          )
        );
        delete pendingQueueRef.current[qId];
      } catch {
        anyFail = true;
      }
    }
    setSyncState(anyFail ? "queued_offline" : "saved");
  }, [attemptId]);

  useEffect(() => {
    const onOnline = () => {
      setIsOnline(true);
      void flushPendingQueue();
      if (attemptId) void apiClient.logAttemptActivity(attemptId, "NETWORK_RECONNECT").catch(() => {});
    };
    const onOffline = () => {
      setIsOnline(false);
      setSyncState("queued_offline");
    };
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
    };
  }, [attemptId, flushPendingQueue]);

  // Tab visibility signal (non-punitive review event)
  useEffect(() => {
    if (!attemptId) return;
    const onVis = () => {
      if (document.hidden) {
        void apiClient.logAttemptActivity(attemptId, "TAB_HIDDEN").catch(() => {});
      }
    };
    document.addEventListener("visibilitychange", onVis);
    return () => document.removeEventListener("visibilitychange", onVis);
  }, [attemptId]);

  const handleSubmit = useCallback(
    async (isAuto = false) => {
      if (!attemptId || submitting) return;
      setSubmitting(true);
      try {
        await flushPendingQueue();
        const res = await apiClient.submitAttempt(attemptId);
        toast({
          title: isAuto ? "Time expired — Examination auto-submitted" : "Examination submitted",
          variant: "success",
        });
        navigate(`/dashboard/results/${res.result_id}`);
      } catch (err) {
        toast({
          title: "Submission failed",
          description: err instanceof ApiClientError ? err.message : "Error",
          variant: "error",
        });
      } finally {
        setSubmitting(false);
      }
    },
    [attemptId, flushPendingQueue, navigate, submitting, toast]
  );

  // Server-authoritative timer tick + 25s server sync
  useEffect(() => {
    if (!attemptId || loading || !runner) return;
    const tick = window.setInterval(() => {
      setRemainingSeconds((prev) => {
        if (prev <= 1) {
          window.clearInterval(tick);
          void handleSubmit(true);
          return 0;
        }
        return prev - 1;
      });
    }, 1000);

    const syncTimer = window.setInterval(() => {
      apiClient
        .getAttemptTimer(attemptId)
        .then((t) => {
          setRemainingSeconds(t.remaining_seconds);
          if (t.status !== "IN_PROGRESS" || t.remaining_seconds <= 0) {
            void handleSubmit(true);
          }
        })
        .catch(() => {});
    }, 25000);

    return () => {
      window.clearInterval(tick);
      window.clearInterval(syncTimer);
    };
  }, [attemptId, handleSubmit, loading, runner]);

  const persistAnswer = async (
    q: AttemptQuestionItem,
    nextResponse: AttemptQuestionItem["saved_response"],
    nextMarked: boolean
  ) => {
    if (!attemptId) return;
    const nextVer = (q.response_version || 0) + 1;
    setQuestions((prev) =>
      prev.map((item) =>
        item.attempt_question_id === q.attempt_question_id
          ? {
              ...item,
              saved_response: nextResponse,
              is_marked_for_review: nextMarked,
              is_visited: true,
              response_version: nextVer,
            }
          : item
      )
    );

    const payload = {
      response_data: nextResponse || {},
      is_marked_for_review: nextMarked,
      response_version: nextVer,
    };

    if (!isOnline) {
      pendingQueueRef.current[q.attempt_question_id] = payload;
      setSyncState("queued_offline");
      return;
    }

    setSyncState("saving");
    try {
      const saved = await apiClient.saveAttemptAnswer(attemptId, q.attempt_question_id, payload);
      setQuestions((prev) =>
        prev.map((item) =>
          item.attempt_question_id === q.attempt_question_id
            ? { ...item, response_version: saved.response_version }
            : item
        )
      );
      setSyncState("saved");
    } catch {
      pendingQueueRef.current[q.attempt_question_id] = payload;
      setSyncState("queued_offline");
    }
  };

  const currentQ = questions[currentIdx] || null;

  const summaryCounts = useMemo(() => {
    let answered = 0;
    let marked = 0;
    for (const q of questions) {
      const hasAns = Boolean(
        q.saved_response?.selected_options?.length ||
          q.saved_response?.numerical_value ||
          q.saved_response?.descriptive_text
      );
      if (hasAns) answered += 1;
      if (q.is_marked_for_review) marked += 1;
    }
    return {
      total: questions.length,
      answered,
      unanswered: questions.length - answered,
      marked,
      unsynced: Object.keys(pendingQueueRef.current).length,
    };
  }, [questions]);

  const toggleFullscreen = async () => {
    try {
      if (!document.fullscreenElement) {
        await document.documentElement.requestFullscreen();
        setFullscreen(true);
      } else {
        await document.exitFullscreen();
        setFullscreen(false);
      }
    } catch {
      // Ignore fullscreen denial
    }
  };

  if (loading || !runner || !currentQ) {
    return <div className="py-20 text-center text-sm text-muted-foreground">Loading CBT Examination Interface...</div>;
  }

  const activeSection = runner.sections.find((s) => s.id === currentQ.section_id);
  const selectedOpts = currentQ.saved_response?.selected_options || [];

  const handleOptionSelect = (label: string) => {
    let nextOpts: string[];
    if (currentQ.question_type === "MULTIPLE_ANSWER") {
      nextOpts = selectedOpts.includes(label)
        ? selectedOpts.filter((l) => l !== label)
        : [...selectedOpts, label];
    } else {
      nextOpts = [label];
    }
    void persistAnswer(
      currentQ,
      { ...currentQ.saved_response, selected_options: nextOpts },
      currentQ.is_marked_for_review
    );
  };

  const renderPalette = () => (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-1.5 text-[11px]">
        <div className="flex items-center gap-1.5"><span className="h-3 w-3 rounded bg-emerald-600" /> Answered</div>
        <div className="flex items-center gap-1.5"><span className="h-3 w-3 rounded bg-amber-500" /> Marked</div>
        <div className="flex items-center gap-1.5"><span className="h-3 w-3 rounded border bg-card" /> Not Visited</div>
        <div className="flex items-center gap-1.5"><span className="h-3 w-3 rounded bg-rose-500" /> Unanswered</div>
      </div>
      <div className="grid grid-cols-5 gap-2">
        {questions.map((q, idx) => {
          const hasAns = Boolean(
            q.saved_response?.selected_options?.length ||
              q.saved_response?.numerical_value ||
              q.saved_response?.descriptive_text
          );
          let colorCls = "border bg-card text-foreground";
          let statusLabel = "Not visited";
          if (hasAns && q.is_marked_for_review) {
            colorCls = "bg-indigo-600 text-white";
            statusLabel = "Answered & Marked";
          } else if (q.is_marked_for_review) {
            colorCls = "bg-amber-500 text-white";
            statusLabel = "Marked for review";
          } else if (hasAns) {
            colorCls = "bg-emerald-600 text-white";
            statusLabel = "Answered";
          } else if (q.is_visited) {
            colorCls = "bg-rose-500 text-white";
            statusLabel = "Not answered";
          }
          return (
            <button
              key={q.attempt_question_id}
              type="button"
              aria-label={`Question ${q.display_order}: ${statusLabel}`}
              onClick={() => {
                setCurrentIdx(idx);
                setMobileNavOpen(false);
              }}
              className={`h-9 rounded text-xs font-semibold transition ${colorCls} ${
                idx === currentIdx ? "ring-2 ring-primary ring-offset-2" : ""
              }`}
            >
              {q.display_order}
            </button>
          );
        })}
      </div>
    </div>
  );

  return (
    <div className="space-y-4">
      {/* Top CBT Header */}
      <div className="sticky top-0 z-30 flex flex-wrap items-center justify-between gap-3 rounded-lg border bg-card px-4 py-3 shadow-sm">
        <div>
          <div className="font-semibold text-sm sm:text-base">{runner.test_title_en}</div>
          <div className="text-xs text-muted-foreground">
            {user?.full_name} · {activeSection?.section_name_en || "Main Section"}
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant={isOnline ? "success" : "destructive"}>
            {isOnline ? <Wifi className="mr-1 h-3 w-3" /> : <WifiOff className="mr-1 h-3 w-3" />}
            {isOnline ? "Online" : "Offline"}
          </Badge>
          <Badge variant={syncState === "saved" ? "outline" : "warning"}>
            {syncState === "saved" && "Saved"}
            {syncState === "saving" && "Saving..."}
            {syncState === "queued_offline" && "Queued Locally"}
            {syncState === "error" && "Retry Needed"}
          </Badge>
          <div
            aria-label="Server synchronized countdown timer"
            className={`flex items-center gap-1.5 rounded-md border px-3 py-1 font-mono text-sm font-bold ${
              remainingSeconds < 300 ? "border-rose-500 text-rose-600" : "bg-muted/40"
            }`}
          >
            <Clock className="h-4 w-4" />
            {formatDuration(remainingSeconds)}
          </div>
          <Button size="sm" variant="outline" onClick={() => void toggleFullscreen()} aria-label="Toggle Fullscreen">
            {fullscreen ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
          </Button>
          <Button
            size="sm"
            variant="outline"
            className="lg:hidden"
            onClick={() => setMobileNavOpen((v) => !v)}
          >
            <PanelRight className="h-4 w-4" />
          </Button>
        </div>
      </div>

      {/* Section Tabs */}
      {runner.sections.length > 1 && (
        <div className="flex flex-wrap gap-2">
          {runner.sections.map((sec) => (
            <Button
              key={sec.id}
              size="sm"
              variant={currentQ.section_id === sec.id ? "default" : "outline"}
              onClick={() => {
                const firstIdx = questions.findIndex((q) => q.section_id === sec.id);
                if (firstIdx >= 0) setCurrentIdx(firstIdx);
              }}
            >
              {sec.section_name_en}
            </Button>
          ))}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Main Question Area */}
        <Card className="lg:col-span-8">
          <CardHeader className="flex flex-row items-center justify-between border-b pb-3">
            <div className="flex flex-wrap items-center gap-2">
              <CardTitle className="text-base">Question {currentQ.display_order}</CardTitle>
              <Badge variant="outline">+{currentQ.marks} marks</Badge>
              {currentQ.negative_marks > 0 && (
                <Badge variant="destructive">-{currentQ.negative_marks} negative</Badge>
              )}
            </div>
            <div className="flex gap-1">
              <Button
                size="sm"
                variant={langMode === "en" ? "default" : "outline"}
                onClick={() => setLangMode("en")}
              >
                EN
              </Button>
              {currentQ.question_text_ta && (
                <Button
                  size="sm"
                  variant={langMode === "ta" ? "default" : "outline"}
                  onClick={() => setLangMode("ta")}
                >
                  தமிழ்
                </Button>
              )}
            </div>
          </CardHeader>
          <CardContent className="space-y-5 pt-5">
            {langMode === "ta" && currentQ.question_text_ta ? (
              <SafeRichHtml htmlContent={currentQ.question_text_ta} className="font-tamil text-base" />
            ) : (
              <SafeRichHtml htmlContent={currentQ.question_text_en || currentQ.question_text_ta} className="text-base" />
            )}

            {currentQ.question_type === "DESCRIPTIVE" ? (
              <textarea
                rows={8}
                value={currentQ.saved_response?.descriptive_text || ""}
                onChange={(e) =>
                  void persistAnswer(
                    currentQ,
                    { ...currentQ.saved_response, descriptive_text: e.target.value },
                    currentQ.is_marked_for_review
                  )
                }
                placeholder="Type your detailed answer in Tamil or English..."
                className="w-full rounded-md border bg-background p-3 text-sm"
              />
            ) : currentQ.question_type === "NUMERICAL" ? (
              <input
                type="text"
                value={currentQ.saved_response?.numerical_value || ""}
                onChange={(e) =>
                  void persistAnswer(
                    currentQ,
                    { ...currentQ.saved_response, numerical_value: e.target.value },
                    currentQ.is_marked_for_review
                  )
                }
                placeholder="Enter exact numerical answer..."
                className="w-full max-w-xs rounded-md border bg-background px-3 py-2 text-sm"
              />
            ) : (
              <div className="space-y-2.5">
                {currentQ.options.map((opt) => {
                  const checked = selectedOpts.includes(opt.option_label);
                  const txt =
                    langMode === "ta" && opt.option_text_ta
                      ? opt.option_text_ta
                      : opt.option_text_en || opt.option_text_ta;
                  return (
                    <label
                      key={opt.option_label}
                      className={`flex cursor-pointer items-start gap-3 rounded-lg border p-3.5 transition ${
                        checked
                          ? "border-indigo-500 bg-indigo-50/40 dark:bg-indigo-950/30"
                          : "hover:bg-muted/40"
                      }`}
                    >
                      <input
                        type={currentQ.question_type === "MULTIPLE_ANSWER" ? "checkbox" : "radio"}
                        name={`q-${currentQ.attempt_question_id}`}
                        checked={checked}
                        onChange={() => handleOptionSelect(opt.option_label)}
                        className="mt-1"
                      />
                      <span className="font-semibold">({opt.option_label})</span>
                      <span className={langMode === "ta" ? "font-tamil text-sm" : "text-sm"}>
                        {txt}
                      </span>
                    </label>
                  );
                })}
              </div>
            )}

            {/* Question Action Bar */}
            <div className="flex flex-wrap items-center justify-between gap-2 border-t pt-4">
              <div className="flex flex-wrap gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  disabled={currentIdx === 0}
                  onClick={() => setCurrentIdx((i) => Math.max(0, i - 1))}
                >
                  Previous
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    void persistAnswer(currentQ, {}, currentQ.is_marked_for_review)
                  }
                >
                  Clear Response
                </Button>
                <Button
                  size="sm"
                  variant={currentQ.is_marked_for_review ? "default" : "outline"}
                  onClick={() =>
                    void persistAnswer(
                      currentQ,
                      currentQ.saved_response,
                      !currentQ.is_marked_for_review
                    )
                  }
                >
                  <Flag className="mr-1.5 h-3.5 w-3.5" />
                  {currentQ.is_marked_for_review ? "Unmark Review" : "Mark for Review"}
                </Button>
              </div>
              <div className="flex gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    void persistAnswer(currentQ, currentQ.saved_response, true);
                    if (currentIdx + 1 < questions.length) setCurrentIdx(currentIdx + 1);
                  }}
                >
                  <BookmarkCheck className="mr-1.5 h-3.5 w-3.5" /> Save &amp; Mark
                </Button>
                <Button
                  size="sm"
                  onClick={() => {
                    if (currentIdx + 1 < questions.length) setCurrentIdx(currentIdx + 1);
                  }}
                >
                  Save &amp; Next
                </Button>
              </div>
            </div>
          </CardContent>
        </Card>

        {/* Desktop Navigator */}
        <div className="hidden space-y-4 lg:col-span-4 lg:block">
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-sm">Question Navigator</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              {renderPalette()}
              <Button
                className="w-full"
                variant="destructive"
                onClick={() => setConfirmOpen(true)}
              >
                Submit Examination
              </Button>
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Mobile Navigator Drawer */}
      {mobileNavOpen && (
        <Card className="lg:hidden">
          <CardHeader><CardTitle className="text-sm">Question Navigator</CardTitle></CardHeader>
          <CardContent className="space-y-4">
            {renderPalette()}
            <Button className="w-full" variant="destructive" onClick={() => setConfirmOpen(true)}>
              Submit Examination
            </Button>
          </CardContent>
        </Card>
      )}

      {/* Submission Confirmation Modal */}
      {confirmOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <Card className="w-full max-w-md">
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-lg">
                <AlertTriangle className="h-5 w-5 text-amber-500" /> Confirm Examination Submission
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4 text-sm">
              <div className="grid grid-cols-2 gap-2 rounded border bg-muted/30 p-3 text-xs">
                <div>Total Questions: <strong>{summaryCounts.total}</strong></div>
                <div>Answered: <strong>{summaryCounts.answered}</strong></div>
                <div>Unanswered: <strong>{summaryCounts.unanswered}</strong></div>
                <div>Marked for Review: <strong>{summaryCounts.marked}</strong></div>
                <div>Remaining Time: <strong>{formatDuration(remainingSeconds)}</strong></div>
                <div>Unsynced Local: <strong>{summaryCounts.unsynced}</strong></div>
              </div>
              <div className="flex justify-end gap-2">
                <Button variant="outline" onClick={() => setConfirmOpen(false)} disabled={submitting}>
                  Return to Test
                </Button>
                <Button onClick={() => void handleSubmit(false)} disabled={submitting}>
                  <CheckCircle2 className="mr-1.5 h-4 w-4" />
                  {submitting ? "Submitting..." : "Confirm & Submit"}
                </Button>
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
