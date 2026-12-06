import { useEffect, useState } from "react";
import { AlertTriangle, BarChart3, CheckCircle2, RefreshCw, ShieldCheck, Users } from "lucide-react";
import { apiClient } from "../../lib/api-client";

export function AdminAnalyticsPage() {
  const [dashboard, setDashboard] = useState<Record<string, unknown> | null>(null);
  const [students, setStudents] = useState<Array<Record<string, unknown>>>([]);
  const [cohorts, setCohorts] = useState<Array<Record<string, unknown>>>([]);
  const [contentEff, setContentEff] = useState<Array<Record<string, unknown>>>([]);
  const [questionQual, setQuestionQual] = useState<Array<Record<string, unknown>>>([]);
  const [dataQuality, setDataQuality] = useState<Record<string, unknown> | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const loadAll = async () => {
    try {
      const [d, s, c, ce, qq, dq] = await Promise.all([
        apiClient.adminAnalyticsDashboard(),
        apiClient.adminAnalyticsStudents(),
        apiClient.adminAnalyticsCohorts(),
        apiClient.adminAnalyticsContentEffectiveness(),
        apiClient.adminAnalyticsQuestionQuality(),
        apiClient.adminAnalyticsDataQuality(),
      ]);
      setDashboard(d);
      setStudents(s);
      setCohorts(c);
      setContentEff(ce);
      setQuestionQual(qq);
      setDataQuality(dq);
    } catch {
      // handled gracefully
    }
  };

  useEffect(() => {
    void loadAll();
  }, []);

  const kpis = (dashboard?.kpis as Record<string, number>) || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 dark:text-slate-100">
            Administrator Student & Learning Intelligence
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Cohort analytics, content effectiveness, question quality, and data governance checks.
          </p>
        </div>

        <button
          onClick={async () => {
            const res = await apiClient.adminAnalyticsRecalculate();
            setStatusMsg(`Recalculated metrics for ${res.recalculated_students} student(s).`);
            await loadAll();
          }}
          className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-medium text-white hover:bg-indigo-700"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Recalculate Analytics
        </button>
      </div>

      {statusMsg && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-700">
          {statusMsg}
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[
          { label: "Approved Students", value: kpis.total_approved_students ?? 0 },
          { label: "Students With Exams", value: kpis.students_with_completed_examinations ?? 0 },
          { label: "Avg Normalized Score", value: `${kpis.average_normalized_score ?? 0}%` },
          { label: "Avg Objective Accuracy", value: `${kpis.average_objective_accuracy ?? 0}%` },
        ].map((card) => (
          <div key={card.label} className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <p className="text-xs text-slate-500">{card.label}</p>
            <p className="mt-1 text-xl font-semibold">{String(card.value)}</p>
          </div>
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Student Performance Register */}
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="mb-3 flex items-center gap-1.5 text-sm font-semibold">
            <Users className="h-4 w-4 text-indigo-600" />
            Student Performance Register
          </h2>
          {students.length === 0 ? (
            <p className="text-xs text-slate-500">No approved students recorded.</p>
          ) : (
            <div className="max-h-64 overflow-y-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-slate-800">
                    <th className="py-1.5">Student</th>
                    <th className="py-1.5">Tests</th>
                    <th className="py-1.5">Avg %</th>
                    <th className="py-1.5">Acc %</th>
                  </tr>
                </thead>
                <tbody>
                  {students.map((st) => (
                    <tr key={String(st.student_id)} className="border-b border-slate-100 dark:border-slate-800">
                      <td className="py-1.5 font-medium">{String(st.full_name)}</td>
                      <td className="py-1.5">{String(st.tests_completed)}</td>
                      <td className="py-1.5">{String(st.average_score)}%</td>
                      <td className="py-1.5">{String(st.overall_accuracy)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Data Quality Governance */}
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="mb-3 flex items-center gap-1.5 text-sm font-semibold">
            <ShieldCheck className="h-4 w-4 text-emerald-600" />
            Analytics Data Quality Governance
          </h2>
          <div className="space-y-2">
            {((dataQuality?.checks as Array<Record<string, unknown>>) || []).map((chk) => (
              <div key={String(chk.check)} className="flex items-center justify-between rounded-lg border border-slate-200 p-2.5 text-xs dark:border-slate-800">
                <span className="font-medium">{String(chk.check)}</span>
                <span className="inline-flex items-center gap-1">
                  {chk.status === "WARNING" ? (
                    <AlertTriangle className="h-3.5 w-3.5 text-amber-500" />
                  ) : (
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                  )}
                  {String(chk.count)}
                </span>
              </div>
            ))}
          </div>
          <div className="mt-4">
            <h3 className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-slate-600">
              <BarChart3 className="h-3.5 w-3.5" />
              Cohort Privacy Summary ({cohorts.length} tracks) • Content ({contentEff.length}) • Question Stats ({questionQual.length})
            </h3>
          </div>
        </div>
      </div>
    </div>
  );
}
