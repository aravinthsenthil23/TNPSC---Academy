import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Download, Plus, RefreshCw, ShieldCheck } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useAuth } from "@/contexts/AuthContext";
import { useToast } from "@/contexts/ToastContext";
import { API_BASE_URL, ApiClientError, apiClient } from "@/lib/api-client";
import type { AuditLogItem, MfaSetupResponse, ReadinessReport, TargetExamination } from "@/types";

export function AdminExamManagementPage() {
  const { t } = useTranslation();
  const { toast } = useToast();
  const [exams, setExams] = useState<TargetExamination[]>([]);
  const [code, setCode] = useState("");
  const [nameEn, setNameEn] = useState("");
  const [nameTa, setNameTa] = useState("");
  const [busy, setBusy] = useState(false);

  const load = async () => {
    const list = await apiClient.listExaminations();
    setExams(list);
  };

  useEffect(() => {
    void load();
  }, []);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      await apiClient.createExamination({ code, name_en: nameEn, name_ta: nameTa });
      setCode("");
      setNameEn("");
      setNameTa("");
      toast({ variant: "success", title: "Examination track added" });
      await load();
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to create examination",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{t("nav.examManagement")}</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Configure target TNPSC examination options stored in PostgreSQL.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Active Examination Tracks ({exams.length})</CardTitle>
          </CardHeader>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Code</TableHead>
                  <TableHead>English Title</TableHead>
                  <TableHead>Tamil Title</TableHead>
                  <TableHead>Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {exams.map((ex) => (
                  <TableRow key={ex.id}>
                    <TableCell className="font-mono text-xs">{ex.code}</TableCell>
                    <TableCell className="font-medium">{ex.name_en}</TableCell>
                    <TableCell>{ex.name_ta}</TableCell>
                    <TableCell>
                      <Badge variant="success">Active</Badge>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Add Examination Track</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={(e) => void handleCreate(e)} className="space-y-3">
              <div className="space-y-1">
                <Label htmlFor="ex-code">Code</Label>
                <Input
                  id="ex-code"
                  required
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                  placeholder="GROUP_3"
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="ex-en">Name (English)</Label>
                <Input
                  id="ex-en"
                  required
                  value={nameEn}
                  onChange={(e) => setNameEn(e.target.value)}
                  placeholder="TNPSC Group III"
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="ex-ta">Name (Tamil)</Label>
                <Input
                  id="ex-ta"
                  required
                  value={nameTa}
                  onChange={(e) => setNameTa(e.target.value)}
                  placeholder="TNPSC குரூப் III"
                />
              </div>
              <Button type="submit" variant="accent" className="w-full" disabled={busy}>
                <Plus className="h-4 w-4" />
                Add Track
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

export function AdminAuditLogsPage() {
  const { t } = useTranslation();
  const [logs, setLogs] = useState<AuditLogItem[]>([]);
  const [actionFilter, setActionFilter] = useState("");
  const [loading, setLoading] = useState(true);

  const loadLogs = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiClient.listAuditLogs({
        action: actionFilter.trim() || undefined,
        limit: 100,
      });
      setLogs(res.items);
    } finally {
      setLoading(false);
    }
  }, [actionFilter]);

  useEffect(() => {
    void loadLogs();
  }, [loadLogs]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">{t("nav.auditLogs")}</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Immutable security, authentication, and governance event log.
          </p>
        </div>
        <Input
          value={actionFilter}
          onChange={(e) => setActionFilter(e.target.value)}
          placeholder="Filter by action (e.g. USER_APPROVED)"
          className="w-64"
        />
      </div>

      <Card>
        <CardContent className="pt-5">
          {loading ? (
            <Skeleton className="h-48 w-full" />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Timestamp</TableHead>
                  <TableHead>Action</TableHead>
                  <TableHead>Resource</TableHead>
                  <TableHead>Actor ID</TableHead>
                  <TableHead>Metadata</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {logs.map((log) => (
                  <TableRow key={log.id}>
                    <TableCell className="text-xs tabular-nums">
                      {new Date(log.created_at).toLocaleString()}
                    </TableCell>
                    <TableCell className="font-mono text-xs font-medium">{log.action}</TableCell>
                    <TableCell className="text-xs">
                      {log.resource_type}: {log.resource_id.slice(0, 8)}...
                    </TableCell>
                    <TableCell className="font-mono text-xs">
                      {log.actor_user_id ? `${log.actor_user_id.slice(0, 8)}...` : "system"}
                    </TableCell>
                    <TableCell className="font-mono text-xs text-muted-foreground">
                      {log.sanitized_metadata ? JSON.stringify(log.sanitized_metadata) : "-"}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

export function AdminSettingsPage() {
  const { user, refreshUser } = useAuth();
  const { toast } = useToast();
  const isSuperAdmin = user?.roles.includes("SUPER_ADMIN") ?? false;

  const [readiness, setReadiness] = useState<ReadinessReport | null>(null);
  const [waitText, setWaitText] = useState("");
  const [mfaSetup, setMfaSetup] = useState<MfaSetupResponse | null>(null);
  const [mfaCode, setMfaCode] = useState("");

  useEffect(() => {
    void apiClient.getReadiness().then(setReadiness).catch(() => setReadiness(null));
    if (isSuperAdmin) {
      void apiClient
        .getPlatformSetting("approval_estimated_time_text")
        .then((res) => setWaitText(res.value))
        .catch(() => {});
    }
  }, [isSuperAdmin]);

  const handleSaveSetting = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await apiClient.updatePlatformSetting("approval_estimated_time_text", waitText);
      toast({ variant: "success", title: "Approval notice updated" });
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to save setting",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">System Settings &amp; Security</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Infrastructure readiness, MFA enrollment, and optional approval review notice.
        </p>
      </div>

      {/* Infrastructure Health */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <div>
            <CardTitle>Infrastructure Readiness</CardTitle>
            <CardDescription>Live probe from /api/v1/ready</CardDescription>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={() => void apiClient.getReadiness().then(setReadiness)}
          >
            <RefreshCw className="h-4 w-4" />
            Refresh
          </Button>
        </CardHeader>
        <CardContent>
          {readiness ? (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {Object.entries(readiness.dependencies).map(([name, info]) => (
                <div key={name} className="rounded-md border p-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold uppercase">{name}</span>
                    <Badge
                      variant={
                        info.status === "up" || info.status === "configured" ? "success" : "warning"
                      }
                    >
                      {info.status}
                    </Badge>
                  </div>
                  <p className="mt-1 truncate text-xs text-muted-foreground">{info.detail}</p>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-muted-foreground">Unable to fetch readiness report.</p>
          )}
        </CardContent>
      </Card>

      {/* MFA Setup */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-accent" />
            Administrator TOTP MFA
          </CardTitle>
          <CardDescription>
            Required in production environments before administrator access.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex items-center gap-2 text-xs">
            <span>Status:</span>
            <Badge variant={user?.mfa_enabled ? "success" : "warning"}>
              {user?.mfa_enabled ? "Enabled" : "Not Enrolled"}
            </Badge>
          </div>
          {!mfaSetup ? (
            <Button
              variant="outline"
              size="sm"
              onClick={async () => {
                const res = await apiClient.setupMfa();
                setMfaSetup(res);
              }}
            >
              Generate TOTP Secret
            </Button>
          ) : (
            <div className="space-y-3 rounded-md border bg-muted/30 p-3 text-xs">
              <p>
                <strong>Secret:</strong> <span className="font-mono">{mfaSetup.secret}</span>
              </p>
              <p className="break-all text-muted-foreground">{mfaSetup.provisioning_uri}</p>
              <div className="flex gap-2">
                <Input
                  value={mfaCode}
                  onChange={(e) => setMfaCode(e.target.value)}
                  placeholder="Enter 6-digit code"
                  className="max-w-44"
                />
                <Button
                  size="sm"
                  variant="accent"
                  onClick={async () => {
                    await apiClient.verifyMfa(mfaCode);
                    await refreshUser();
                    setMfaSetup(null);
                    toast({ variant: "success", title: "MFA verified & enabled" });
                  }}
                >
                  Verify &amp; Enable
                </Button>
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {isSuperAdmin && (
        <Card>
          <CardHeader>
            <CardTitle>Pending Approval Notice (Optional)</CardTitle>
            <CardDescription>
              Leave blank to hide estimated approval timelines on the Pending Approval page.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={(e) => void handleSaveSetting(e)} className="flex flex-wrap gap-2">
              <Input
                value={waitText}
                onChange={(e) => setWaitText(e.target.value)}
                placeholder="e.g., Reviews are processed Monday–Saturday"
                className="max-w-md"
              />
              <Button type="submit" variant="accent">
                Save Notice
              </Button>
            </form>
          </CardContent>
        </Card>
      )}
    </div>
  );
}

export function AdminReportsPage() {
  const { t } = useTranslation();
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{t("nav.reports")}</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Download permitted registration and user governance reports.
        </p>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>Permitted User Exports</CardTitle>
          <CardDescription>
            Exports exclude password hashes, MFA secrets, and internal tokens.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-2">
          <Button
            variant="accent"
            size="sm"
            onClick={() => window.open(`${API_BASE_URL}/admin/users/export`, "_blank")}
          >
            <Download className="h-4 w-4" />
            Export All Users (CSV)
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() =>
              window.open(`${API_BASE_URL}/admin/users/export?status=PENDING_APPROVAL`, "_blank")
            }
          >
            <Download className="h-4 w-4" />
            Export Pending Queue (CSV)
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}

export function ContentStudioOverviewPage() {
  const { user } = useAuth();
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Content Manager Studio</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Signed in as {user?.full_name} · Scoped strictly to educational content ingestion,
          syllabus structuring, and review workflows (no user governance or public publishing
          without Admin approval).
        </p>
      </div>
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Study Materials &amp; KB</CardTitle>
            <CardDescription>
              Author structured study notes, run grounded Gemini drafts, upload PDFs, and verify drafts.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Link
              to="/content-studio/study-materials"
              className="text-sm font-medium text-accent hover:underline"
            >
              Open Study Materials Studio &rarr;
            </Link>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Previous Year Papers</CardTitle>
            <CardDescription>
              Upload TNPSC PYQ papers, extract questions, manage official keys, and draft explanations.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Link
              to="/content-studio/previous-year-papers"
              className="text-sm font-medium text-accent hover:underline"
            >
              Open PYQ Archive &rarr;
            </Link>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Syllabus Architecture</CardTitle>
            <CardDescription>
              Author draft syllabus versions, subjects, units, topics, and compare changes.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Link
              to="/content-studio/syllabus"
              className="text-sm font-medium text-accent hover:underline"
            >
              Open Syllabus Catalog &rarr;
            </Link>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">AI &amp; RAG Playground</CardTitle>
            <CardDescription>
              Test hybrid retrieval across draft/published chunks and run Recall@5 evaluation.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Link
              to="/content-studio/ai-management"
              className="text-sm font-medium text-accent hover:underline"
            >
              Open Retrieval Playground &rarr;
            </Link>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
