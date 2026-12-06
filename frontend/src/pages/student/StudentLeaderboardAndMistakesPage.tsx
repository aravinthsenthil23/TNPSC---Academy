import { useEffect, useState } from "react";
import { Award, BookX } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useToast } from "@/contexts/ToastContext";
import { apiClient, ApiClientError } from "@/lib/api-client";
import type { StudentMockTestSummary } from "@/types";

export function StudentLeaderboardPage() {
  const { toast } = useToast();
  const [tests, setTests] = useState<StudentMockTestSummary[]>([]);
  const [selectedTestId, setSelectedTestId] = useState("");
  const [entries, setEntries] = useState<
    Array<{ rank: number; display_name: string; total_marks: number; accuracy: number; time_taken_seconds: number }>
  >([]);

  useEffect(() => {
    apiClient
      .listStudentTests()
      .then((list) => {
        setTests(list);
        if (list.length > 0) setSelectedTestId(list[0].id);
      })
      .catch((err) =>
        toast({
          title: "Failed to load examinations",
          description: err instanceof ApiClientError ? err.message : "Error",
          variant: "error",
        })
      );
  }, [toast]);

  useEffect(() => {
    if (!selectedTestId) return;
    apiClient
      .getTestLeaderboard(selectedTestId)
      .then(setEntries)
      .catch(() => setEntries([]));
  }, [selectedTestId]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Examination Leaderboard</h1>
          <p className="text-sm text-muted-foreground">
            Comparable rankings scoped strictly to identical examination versions and scoring rules.
          </p>
        </div>
        <select
          value={selectedTestId}
          onChange={(e) => setSelectedTestId(e.target.value)}
          className="rounded-md border bg-background px-3 py-2 text-sm"
        >
          {tests.map((t) => (
            <option key={t.id} value={t.id}>
              {t.title_en}
            </option>
          ))}
        </select>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Award className="h-4 w-4 text-accent" /> Published Rankings
          </CardTitle>
        </CardHeader>
        <CardContent>
          {entries.length === 0 ? (
            <p className="py-8 text-center text-sm text-muted-foreground">
              No comparable published rankings available for this examination yet.
            </p>
          ) : (
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b bg-muted/40">
                  <th className="p-2">Rank</th>
                  <th className="p-2">Aspirant</th>
                  <th className="p-2">Score</th>
                  <th className="p-2">Accuracy</th>
                  <th className="p-2">Time</th>
                </tr>
              </thead>
              <tbody>
                {entries.map((e) => (
                  <tr key={e.rank} className="border-b">
                    <td className="p-2 font-bold">#{e.rank}</td>
                    <td className="p-2">{e.display_name}</td>
                    <td className="p-2">{e.total_marks}</td>
                    <td className="p-2">{e.accuracy}%</td>
                    <td className="p-2">{e.time_taken_seconds}s</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

export function StudentMistakeNotebookPage() {
  const { toast } = useToast();
  const [mistakes, setMistakes] = useState<
    Array<{ id: string; question_id: string; question_code: string; notes: string | null; is_resolved: boolean; created_at: string }>
  >([]);

  useEffect(() => {
    apiClient
      .listMistakes()
      .then(setMistakes)
      .catch((err) =>
        toast({
          title: "Could not load mistake notebook",
          description: err instanceof ApiClientError ? err.message : "Error",
          variant: "error",
        })
      );
  }, [toast]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Question Bank &amp; Mistake Notebook</h1>
        <p className="text-sm text-muted-foreground">
          Review questions missed during mock examinations and track conceptual weak areas.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <BookX className="h-4 w-4 text-rose-500" /> Saved Mistakes ({mistakes.length})
          </CardTitle>
          <CardDescription>
            Incorrect answers from evaluated tests are tracked here for focused revision.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-2 text-sm">
          {mistakes.length === 0 ? (
            <p className="py-8 text-center text-muted-foreground">
              No mistakes logged yet. Complete a mock test to review missed questions.
            </p>
          ) : (
            mistakes.map((m) => (
              <div key={m.id} className="flex items-center justify-between rounded border p-3">
                <div>
                  <div className="font-semibold">{m.question_code}</div>
                  {m.notes && <div className="text-xs text-muted-foreground">{m.notes}</div>}
                </div>
                <Badge variant={m.is_resolved ? "success" : "outline"}>
                  {m.is_resolved ? "Resolved" : "Needs Revision"}
                </Badge>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
