import { useEffect, useState } from "react";
import {
  Award,
  BookOpen,
  CheckCircle2,
  Flame,
  ShieldCheck,
  Sparkles,
  Target,
  TrendingUp,
  UserCheck,
} from "lucide-react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/contexts/AuthContext";
import { apiClient } from "@/lib/api-client";

interface StudentDashboardPayload {
  kpis?: {
    tests_completed: number;
    average_score: number;
    highest_score: number;
    overall_accuracy: number;
    questions_attempted: number;
    total_active_study_seconds: number;
    syllabus_completion: number;
    current_streak: number;
  };
  performance?: {
    score_trend: Array<{ date: string; test_title: string; score_percentage: number }>;
  };
  readiness?: {
    readiness_score: number;
    readiness_level: string;
    evidence_limitations: string;
  };
  recommendations?: Array<{
    id: string;
    title: string;
    reason: string;
    action_path: string;
  }>;
  achievements?: Array<{
    achievement_type: string;
    achievement_name: string;
  }>;
}

export function StudentOverviewPage() {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const { user } = useAuth();
  const [backendVerified, setBackendVerified] = useState<boolean | null>(null);
  const [dash, setDash] = useState<StudentDashboardPayload | null>(null);

  useEffect(() => {
    void apiClient
      .listNotifications()
      .then(() => setBackendVerified(true))
      .catch(() => setBackendVerified(false));
    void apiClient
      .analyticsMeDashboard()
      .then((res) => setDash(res as StudentDashboardPayload))
      .catch(() => setDash(null));
  }, []);

  const isTamil = i18n.language === "ta";
  const examName = user?.target_examination
    ? isTamil
      ? user.target_examination.name_ta
      : user.target_examination.name_en
    : "Unassigned";

  const kpis = dash?.kpis;
  const studyMinutes = Math.round((kpis?.total_active_study_seconds ?? 0) / 60);

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            {t("dashboard.welcomeBack")}, {user?.full_name}
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {t("dashboard.studentWorkspace")} · {user?.application_reference ?? "-"}
          </p>
        </div>

        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={() => navigate("/dashboard/analytics")}>
            Performance Analytics
          </Button>
          <Button variant="accent" size="sm" onClick={() => navigate("/dashboard/settings")}>
            {t("nav.settings")}
          </Button>
        </div>
      </div>

      {/* Account & Target Exam Status Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardDescription className="text-xs font-medium">Account Status</CardDescription>
            <UserCheck className="h-4 w-4 text-success" />
          </CardHeader>
          <CardContent>
            <Badge variant="success">{user?.account_status}</Badge>
            <p className="mt-2 text-xs text-muted-foreground">Approved by academy governance</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardDescription className="text-xs font-medium">Email Verification</CardDescription>
            <ShieldCheck className="h-4 w-4 text-success" />
          </CardHeader>
          <CardContent>
            <Badge variant={user?.is_email_verified ? "success" : "warning"}>
              {user?.is_email_verified ? "Verified" : "Unverified"}
            </Badge>
            <p className="mt-2 truncate text-xs text-muted-foreground">{user?.email}</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardDescription className="text-xs font-medium">Target Examination</CardDescription>
            <BookOpen className="h-4 w-4 text-accent" />
          </CardHeader>
          <CardContent>
            <p className="text-sm font-semibold">{examName}</p>
            <p className="mt-1 text-xs text-muted-foreground">
              Preferred medium: {user?.preferred_language?.toUpperCase()}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardDescription className="text-xs font-medium">Educational Readiness</CardDescription>
            <Target className="h-4 w-4 text-indigo-600" />
          </CardHeader>
          <CardContent>
            <p className="text-sm font-semibold">
              {dash?.readiness?.readiness_level?.replace(/_/g, " ") ??
                (backendVerified ? "Connected" : "Checking...")}
            </p>
            <p className="mt-1 text-[11px] text-muted-foreground">
              {dash?.readiness?.evidence_limitations ?? "Live backend telemetry active"}
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Live Phase 7 Performance KPIs */}
      {kpis && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader className="pb-1">
              <CardDescription className="text-xs">Tests Completed</CardDescription>
            </CardHeader>
            <CardContent className="text-2xl font-semibold">{kpis.tests_completed}</CardContent>
          </Card>
          <Card>
            <CardHeader className="pb-1">
              <CardDescription className="text-xs">Average / Highest Score</CardDescription>
            </CardHeader>
            <CardContent className="text-2xl font-semibold">
              {kpis.average_score}% <span className="text-sm text-muted-foreground">/ {kpis.highest_score}%</span>
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="pb-1">
              <CardDescription className="text-xs">Objective Accuracy</CardDescription>
            </CardHeader>
            <CardContent className="text-2xl font-semibold">{kpis.overall_accuracy}%</CardContent>
          </Card>
          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-1">
              <CardDescription className="text-xs">Active Study / Streak</CardDescription>
              <Flame className="h-4 w-4 text-amber-500" />
            </CardHeader>
            <CardContent className="text-2xl font-semibold">
              {studyMinutes}m · {kpis.current_streak}d
            </CardContent>
          </Card>
        </div>
      )}

      {/* Score Trend + Recommendations */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle className="text-base">Score Trend</CardTitle>
              <CardDescription>Eligible released mock examination results</CardDescription>
            </div>
            <TrendingUp className="h-4 w-4 text-indigo-600" />
          </CardHeader>
          <CardContent className="h-56">
            {dash?.performance?.score_trend && dash.performance.score_trend.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={dash.performance.score_trend}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Line type="monotone" dataKey="score_percentage" stroke="#4F46E5" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full flex-col items-center justify-center text-center text-xs text-muted-foreground">
                <CheckCircle2 className="mb-2 h-6 w-6 text-slate-400" />
                <p>No completed mock tests yet. Attend a mock test to view your score trend.</p>
                <Button
                  variant="outline"
                  size="sm"
                  className="mt-3"
                  onClick={() => navigate("/dashboard/mock-tests")}
                >
                  Browse Mock Tests
                </Button>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle className="text-base">Recommended Next Actions</CardTitle>
              <CardDescription>Prioritized from your syllabus & assessment history</CardDescription>
            </div>
            <Sparkles className="h-4 w-4 text-indigo-600" />
          </CardHeader>
          <CardContent className="space-y-3">
            {(dash?.recommendations ?? []).slice(0, 4).map((r) => (
              <div
                key={r.id}
                onClick={() => navigate(r.action_path)}
                className="cursor-pointer rounded-lg border p-3 text-xs transition hover:border-indigo-400"
              >
                <p className="font-semibold">{r.title}</p>
                <p className="mt-0.5 text-muted-foreground">{r.reason}</p>
              </div>
            ))}
            {(dash?.achievements?.length ?? 0) > 0 && (
              <div className="flex flex-wrap gap-1.5 pt-2">
                {dash!.achievements!.map((a) => (
                  <Badge key={a.achievement_type} variant="outline" className="gap-1 text-[11px]">
                    <Award className="h-3 w-3 text-emerald-600" />
                    {a.achievement_name}
                  </Badge>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
