import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowRight,
  BarChart3,
  BookOpenCheck,
  CheckCircle2,
  FileSearch2,
  Flame,
  ScanLine,
  Sparkles,
  Target,
} from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { apiClient } from "@/lib/api-client";

interface DashboardPayload {
  kpis?: {
    tests_completed?: number;
    overall_accuracy?: number;
    questions_attempted?: number;
    current_streak?: number;
    total_active_study_seconds?: number;
  };
  performance?: {
    score_trend?: Array<{ date: string; test_title: string; score_percentage: number }>;
  };
  readiness?: { readiness_score?: number; readiness_level?: string };
}

const actions = [
  {
    path: "/dashboard/scan-practice",
    title: "Practice from a scan",
    detail: "Upload a paper, review the extracted questions, and check answers with cited evidence.",
    icon: ScanLine,
    tone: "from-sky-500/15 to-blue-500/5 text-sky-700 dark:text-sky-300",
    label: "Start scan practice",
  },
  {
    path: "/dashboard/previous-year-papers",
    title: "Previous year papers",
    detail: "Browse structured papers, official answer keys, and source documents.",
    icon: FileSearch2,
    tone: "from-amber-500/15 to-orange-500/5 text-amber-700 dark:text-amber-300",
    label: "Open paper library",
  },
  {
    path: "/dashboard/analytics",
    title: "Performance",
    detail: "See accuracy, progress, subject strengths, and the topics that need review.",
    icon: BarChart3,
    tone: "from-emerald-500/15 to-teal-500/5 text-emerald-700 dark:text-emerald-300",
    label: "View performance",
  },
];

export function StudentOverviewPage() {
  const navigate = useNavigate();
  const [dashboard, setDashboard] = useState<DashboardPayload | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    void apiClient
      .analyticsMeDashboard()
      .then((result) => {
        if (active) setDashboard(result as DashboardPayload);
      })
      .catch(() => {
        if (active) setDashboard(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const kpis = dashboard?.kpis;
  const scoreTrend = dashboard?.performance?.score_trend ?? [];
  const metrics = [
    { label: "Questions attempted", value: kpis?.questions_attempted ?? 0, icon: BookOpenCheck },
    { label: "Overall accuracy", value: `${Math.round(kpis?.overall_accuracy ?? 0)}%`, icon: Target },
    { label: "Tests completed", value: kpis?.tests_completed ?? 0, icon: CheckCircle2 },
    { label: "Study streak", value: `${kpis?.current_streak ?? 0} days`, icon: Flame },
  ];

  return (
    <div className="space-y-8">
      <section className="relative overflow-hidden rounded-3xl border bg-card px-6 py-8 shadow-sm sm:px-9 sm:py-10">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-y-0 right-0 w-1/2 bg-[radial-gradient(ellipse_at_center,rgba(59,130,246,0.15),transparent_68%)]"
        />
        <div className="relative max-w-3xl">
          <div className="mb-4 inline-flex items-center gap-2 rounded-full border bg-background/80 px-3 py-1 text-xs font-medium text-muted-foreground">
            <Sparkles className="h-3.5 w-3.5 text-primary" />
            TNPSC preparation workspace
          </div>
          <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">Your preparation, in one place.</h1>
          <p className="mt-3 max-w-2xl text-sm leading-6 text-muted-foreground sm:text-base">
            Practice directly from scanned question papers, find properly sourced previous year papers,
            and use your performance data to decide what to study next.
          </p>
          <button
            type="button"
            onClick={() => navigate("/dashboard/scan-practice")}
            className="mt-6 inline-flex h-10 items-center gap-2 rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground transition hover:opacity-90"
          >
            <ScanLine className="h-4 w-4" />
            Start question practice
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
      </section>

      <section aria-label="Learning summary" className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {metrics.map(({ label, value, icon: Icon }) => (
          <Card key={label} className="rounded-2xl">
            <CardContent className="flex items-center justify-between p-5">
              <div>
                <p className="text-xs font-medium text-muted-foreground">{label}</p>
                <p className="mt-2 text-2xl font-semibold tabular-nums">{loading ? "—" : value}</p>
              </div>
              <span className="rounded-xl bg-muted p-3 text-primary">
                <Icon className="h-5 w-5" aria-hidden="true" />
              </span>
            </CardContent>
          </Card>
        ))}
      </section>

      <section>
        <div className="mb-4 flex items-end justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold tracking-tight">Your workspace</h2>
            <p className="mt-1 text-sm text-muted-foreground">The three tools for your preparation.</p>
          </div>
        </div>
        <div className="grid gap-4 lg:grid-cols-3">
          {actions.map(({ path, title, detail, icon: Icon, tone, label }) => (
            <button
              type="button"
              key={path}
              onClick={() => navigate(path)}
              className="group rounded-2xl text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              aria-label={label}
            >
              <Card className="h-full rounded-2xl transition duration-200 group-hover:-translate-y-0.5 group-hover:border-primary/30 group-hover:shadow-md">
                <CardHeader>
                  <span className={`mb-2 inline-flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br ${tone}`}>
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </span>
                  <CardTitle className="flex items-center justify-between text-base">
                    {title}
                    <ArrowRight className="h-4 w-4 text-muted-foreground transition group-hover:translate-x-1 group-hover:text-primary" />
                  </CardTitle>
                  <CardDescription className="leading-5">{detail}</CardDescription>
                </CardHeader>
              </Card>
            </button>
          ))}
        </div>
      </section>

      <section className="grid gap-4 lg:grid-cols-[1.5fr_1fr]">
        <Card className="rounded-2xl">
          <CardHeader>
            <CardTitle className="text-base">Score trend</CardTitle>
            <CardDescription>Results from your completed practice and mock tests.</CardDescription>
          </CardHeader>
          <CardContent>
            {scoreTrend.length ? (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={scoreTrend} margin={{ left: 0, right: 12, top: 8, bottom: 4 }}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Line type="monotone" dataKey="score_percentage" name="Score" stroke="hsl(var(--primary))" strokeWidth={2.5} dot={{ r: 3 }} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="flex min-h-52 flex-col items-center justify-center rounded-xl border border-dashed bg-muted/20 px-5 text-center">
                <BarChart3 className="h-8 w-8 text-muted-foreground/60" />
                <p className="mt-3 text-sm font-medium">Your score trend will appear here</p>
                <p className="mt-1 max-w-sm text-xs leading-5 text-muted-foreground">
                  Finish a practice set or mock test to build your personal progress history.
                </p>
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="rounded-2xl">
          <CardHeader>
            <CardTitle className="text-base">Readiness snapshot</CardTitle>
            <CardDescription>Based on completed assessments and available syllabus coverage.</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="rounded-xl bg-muted/40 p-4">
              <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">Current level</p>
              <p className="mt-2 text-xl font-semibold">
                {dashboard?.readiness?.readiness_level?.replaceAll("_", " ") ?? "Getting started"}
              </p>
              <div className="mt-4 h-2 overflow-hidden rounded-full bg-muted">
                <div
                  className="h-full rounded-full bg-primary transition-all"
                  style={{ width: `${Math.min(100, Math.max(0, dashboard?.readiness?.readiness_score ?? 0))}%` }}
                />
              </div>
              <p className="mt-2 text-right text-xs tabular-nums text-muted-foreground">
                {Math.round(dashboard?.readiness?.readiness_score ?? 0)} / 100
              </p>
            </div>
            <button
              type="button"
              className="mt-4 inline-flex items-center gap-2 text-sm font-semibold text-primary hover:underline"
              onClick={() => navigate("/dashboard/analytics")}
            >
              Explore performance details <ArrowRight className="h-4 w-4" />
            </button>
          </CardContent>
        </Card>
      </section>
    </div>
  );
}
