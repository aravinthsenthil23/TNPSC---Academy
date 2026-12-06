import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  Ban,
  CalendarCheck,
  Clock,
  RefreshCw,
  UserCheck,
  Users,
  XCircle,
} from "lucide-react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/contexts/ToastContext";
import { ApiClientError, apiClient } from "@/lib/api-client";
import type { AdminDashboardMetrics } from "@/types";

const CHART_COLORS = ["#4F46E5", "#059669", "#D97706", "#DC2626", "#0F172A"];

export function AdminOverviewPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { toast } = useToast();

  const [metrics, setMetrics] = useState<AdminDashboardMetrics | null>(null);
  const [execDash, setExecDash] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(true);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    try {
      const [data, exec] = await Promise.all([
        apiClient.getAdminDashboard(),
        apiClient.adminEnterpriseExecutiveDashboard().catch(() => null),
      ]);
      setMetrics(data);
      setExecDash(exec);
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to load dashboard metrics",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  const kpiCards = metrics
    ? [
        { label: "Total Registered Users", value: metrics.total_registered_users, icon: Users },
        { label: "Pending Approvals", value: metrics.pending_approvals, icon: Clock },
        { label: "Approved Students", value: metrics.approved_students, icon: UserCheck },
        { label: "Rejected Registrations", value: metrics.rejected_registrations, icon: XCircle },
        { label: "Suspended Users", value: metrics.suspended_users, icon: Ban },
        { label: "Active Sessions", value: metrics.active_sessions, icon: Activity },
        { label: "Today's Registrations", value: metrics.todays_registrations, icon: CalendarCheck },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">{t("admin.consoleTitle")}</h1>
          <p className="mt-1 text-sm text-muted-foreground">{t("admin.consoleSubtitle")}</p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button variant="outline" size="sm" onClick={() => void loadDashboard()}>
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </Button>
          <Button variant="accent" size="sm" onClick={() => navigate("/admin/approvals")}>
            Review Pending Queue
          </Button>
        </div>
      </div>

      {/* 7 Real DB KPI Cards */}
      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 7 }).map((_, i) => (
            <Skeleton key={i} className="h-24 w-full" />
          ))}
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {kpiCards.map((item) => {
            const Icon = item.icon;
            return (
              <Card key={item.label}>
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                  <CardDescription className="text-xs font-medium">{item.label}</CardDescription>
                  <Icon className="h-4 w-4 text-muted-foreground" />
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold tabular-nums">{item.value}</div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      {/* 6 Database-Driven Charts */}
      {metrics && (
        <div className="grid gap-5 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Daily Registration Trends (7 Days)</CardTitle>
            </CardHeader>
            <CardContent className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={metrics.daily_registration_trends}>
                  <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Area
                    type="monotone"
                    dataKey="registrations"
                    stroke="#4F46E5"
                    fill="#4F46E5"
                    fillOpacity={0.15}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Weekly Registration Trends (4 Weeks)</CardTitle>
            </CardHeader>
            <CardContent className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={metrics.weekly_registration_trends}>
                  <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="registrations" fill="#0F172A" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Monthly Registration Trends (6 Months)</CardTitle>
            </CardHeader>
            <CardContent className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={metrics.monthly_registration_trends}>
                  <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="registrations" fill="#059669" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>User Status Distribution</CardTitle>
            </CardHeader>
            <CardContent className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={metrics.status_distribution}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    outerRadius={80}
                    label
                  >
                    {metrics.status_distribution.map((_, idx) => (
                      <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Examination Preference Distribution</CardTitle>
            </CardHeader>
            <CardContent className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={metrics.exam_preference_distribution} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                  <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} />
                  <YAxis type="category" dataKey="name" width={140} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="value" fill="#4F46E5" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Language Preference Distribution</CardTitle>
            </CardHeader>
            <CardContent className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={metrics.language_preference_distribution}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    outerRadius={80}
                    label
                  >
                    {metrics.language_preference_distribution.map((_, idx) => (
                      <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
        </div>
      )}

      {execDash && (
        <div className="grid gap-4 md:grid-cols-3">
          <Card>
            <CardHeader>
              <CardTitle>Education & Content</CardTitle>
              <CardDescription>Live PostgreSQL inventory</CardDescription>
            </CardHeader>
            <CardContent className="space-y-1 text-sm">
              <p>Published Materials: {String((execDash.education as Record<string, unknown>)?.published_study_materials ?? 0)}</p>
              <p>Verified Questions: {String((execDash.education as Record<string, unknown>)?.verified_questions ?? 0)}</p>
              <p>Current Affairs Published: {String((execDash.education as Record<string, unknown>)?.published_current_affairs ?? 0)}</p>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Examinations & AI</CardTitle>
              <CardDescription>Assessment & Gemini usage</CardDescription>
            </CardHeader>
            <CardContent className="space-y-1 text-sm">
              <p>Published Mock Tests: {String((execDash.examinations as Record<string, unknown>)?.published_mock_tests ?? 0)}</p>
              <p>Total Submissions: {String((execDash.examinations as Record<string, unknown>)?.submitted_attempts ?? 0)}</p>
              <p>AI Requests: {String((execDash.ai as Record<string, unknown>)?.total_requests ?? 0)}</p>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>System Health</CardTitle>
              <CardDescription>Infrastructure readiness</CardDescription>
            </CardHeader>
            <CardContent className="space-y-1 text-sm">
              <p>Status: {String((execDash.operations as Record<string, unknown>)?.status ?? "unknown")}</p>
              <p>Version: {String((execDash.operations as Record<string, unknown>)?.app_version ?? "")}</p>
              <p>Active Model: {String((execDash.ai as Record<string, unknown>)?.active_model ?? "")}</p>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
