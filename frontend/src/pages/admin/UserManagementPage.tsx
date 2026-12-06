import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Ban,
  Check,
  Download,
  Eye,
  RotateCcw,
  Search,
  Trash2,
  Users,
  X,
} from "lucide-react";
import { useTranslation } from "react-i18next";

import { EmptyState } from "@/components/common/EmptyState";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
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
import type {
  AdminUserDetail,
  AuditLogItem,
  PreferredLanguage,
  TargetExamination,
  User,
} from "@/types";

export function UserManagementPage() {
  const { t } = useTranslation();
  const { user: currentUser } = useAuth();
  const { toast } = useToast();

  const isSuperAdmin = currentUser?.roles.includes("SUPER_ADMIN") ?? false;

  const [users, setUsers] = useState<User[]>([]);
  const [total, setTotal] = useState(0);
  const [exams, setExams] = useState<TargetExamination[]>([]);
  const [loading, setLoading] = useState(true);

  const [search, setSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [examFilter, setExamFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");

  const [drawerDetail, setDrawerDetail] = useState<AdminUserDetail | null>(null);
  const [drawerActivity, setDrawerActivity] = useState<AuditLogItem[]>([]);
  const [editName, setEditName] = useState("");
  const [editDistrict, setEditDistrict] = useState("");
  const [editRole, setEditRole] = useState("");
  const [editLang, setEditLang] = useState<PreferredLanguage>("en");

  const [suspendTarget, setSuspendTarget] = useState<User | null>(null);
  const [suspendReason, setSuspendReason] = useState("");
  const [busy, setBusy] = useState(false);

  const loadUsers = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiClient.listUsers({
        search: search.trim() || undefined,
        role: roleFilter || undefined,
        status: statusFilter || undefined,
        target_examination_id: examFilter || undefined,
        registered_from: dateFrom ? new Date(dateFrom).toISOString() : undefined,
      });
      setUsers(res.items);
      setTotal(res.total);
    } catch (err) {
      toast({
        variant: "error",
        title: "Unable to load users",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setLoading(false);
    }
  }, [dateFrom, examFilter, roleFilter, search, statusFilter, toast]);

  useEffect(() => {
    void apiClient.listExaminations().then(setExams).catch(() => setExams([]));
  }, []);

  useEffect(() => {
    void loadUsers();
  }, [loadUsers]);

  const openDetailDrawer = async (userId: string) => {
    try {
      const [detail, activity] = await Promise.all([
        apiClient.getAdminUserDetail(userId),
        apiClient.listUserActivity(userId).catch(() => ({ items: [], total: 0, limit: 50, offset: 0 })),
      ]);
      setDrawerDetail(detail);
      setDrawerActivity(activity.items);
      setEditName(detail.user.full_name);
      setEditDistrict(detail.user.district ?? "");
      setEditRole(detail.user.roles[0] ?? "STUDENT");
      setEditLang(detail.user.preferred_language);
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to load user details",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    }
  };

  const handleSaveDrawerEdits = async (e: FormEvent) => {
    e.preventDefault();
    if (!drawerDetail) return;
    setBusy(true);
    try {
      await apiClient.updateAdminUser(drawerDetail.user.id, {
        full_name: editName.trim(),
        district: editDistrict.trim(),
        preferred_language: editLang,
        roles: isSuperAdmin ? [editRole] : undefined,
      });
      toast({ variant: "success", title: "User updated" });
      await openDetailDrawer(drawerDetail.user.id);
      await loadUsers();
    } catch (err) {
      toast({
        variant: "error",
        title: "Update failed",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setBusy(false);
    }
  };

  const handleSuspend = async () => {
    if (!suspendTarget || suspendReason.trim().length < 5) {
      toast({ variant: "error", title: "Enter a suspension reason (min 5 chars)" });
      return;
    }
    setBusy(true);
    try {
      await apiClient.suspendUser(suspendTarget.id, suspendReason.trim());
      toast({ variant: "info", title: `Suspended ${suspendTarget.full_name}` });
      setSuspendTarget(null);
      setSuspendReason("");
      await loadUsers();
    } catch (err) {
      toast({
        variant: "error",
        title: "Suspension failed",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setBusy(false);
    }
  };

  const handleReactivate = async (target: User) => {
    setBusy(true);
    try {
      await apiClient.reactivateUser(target.id);
      toast({ variant: "success", title: `Reactivated ${target.full_name}` });
      await loadUsers();
      if (drawerDetail?.user.id === target.id) {
        await openDetailDrawer(target.id);
      }
    } catch (err) {
      toast({
        variant: "error",
        title: "Reactivation failed",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setBusy(false);
    }
  };

  const handleRevokeSession = async (userId: string, sessionId: string) => {
    try {
      await apiClient.revokeUserSession(userId, sessionId);
      toast({ variant: "info", title: "Session revoked" });
      await openDetailDrawer(userId);
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to revoke session",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">{t("nav.userManagement")}</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Search, filter, inspect sessions, manage roles, and enforce account status controls.
          </p>
        </div>

        <Button
          variant="outline"
          size="sm"
          onClick={() => window.open(`${API_BASE_URL}/admin/users/export`, "_blank")}
        >
          <Download className="h-4 w-4" />
          {t("common.exportCsv")}
        </Button>
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="grid gap-3 pt-5 sm:grid-cols-2 lg:grid-cols-5">
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Name, email, or mobile"
              className="pl-8"
            />
          </div>
          <Select value={roleFilter} onChange={(e) => setRoleFilter(e.target.value)}>
            <option value="">All Roles</option>
            <option value="SUPER_ADMIN">SUPER_ADMIN</option>
            <option value="ADMIN">ADMIN</option>
            <option value="CONTENT_MANAGER">CONTENT_MANAGER</option>
            <option value="STUDENT">STUDENT</option>
          </Select>
          <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All Statuses</option>
            <option value="PENDING_APPROVAL">PENDING_APPROVAL</option>
            <option value="APPROVED">APPROVED</option>
            <option value="REJECTED">REJECTED</option>
            <option value="SUSPENDED">SUSPENDED</option>
          </Select>
          <Select value={examFilter} onChange={(e) => setExamFilter(e.target.value)}>
            <option value="">All Examinations</option>
            {exams.map((exam) => (
              <option key={exam.id} value={exam.id}>
                {exam.name_en}
              </option>
            ))}
          </Select>
          <Input
            type="date"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            aria-label="Registered from date"
          />
        </CardContent>
      </Card>

      {/* Users Table */}
      <Card>
        <CardHeader>
          <CardTitle>Directory ({total})</CardTitle>
        </CardHeader>
        <CardContent>
          {loading ? (
            <div className="space-y-2">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : users.length === 0 ? (
            <EmptyState
              icon={Users}
              title={t("common.emptyResults")}
              description="Adjust your search or filters to find matching user accounts."
            />
          ) : (
            <div className="overflow-hidden rounded-lg border">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>User</TableHead>
                    <TableHead>Mobile</TableHead>
                    <TableHead>Role</TableHead>
                    <TableHead>Exam</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Last Login</TableHead>
                    <TableHead>{t("common.actions")}</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {users.map((row) => (
                    <TableRow key={row.id}>
                      <TableCell>
                        <p className="font-medium">{row.full_name}</p>
                        <p className="text-xs text-muted-foreground">{row.email}</p>
                      </TableCell>
                      <TableCell className="text-xs tabular-nums">
                        {row.mobile_number || "-"}
                      </TableCell>
                      <TableCell>
                        <Badge variant="outline">{row.roles[0] ?? "STUDENT"}</Badge>
                      </TableCell>
                      <TableCell className="text-xs">
                        {row.target_examination?.code || "-"}
                      </TableCell>
                      <TableCell>
                        <Badge
                          variant={
                            row.account_status === "APPROVED"
                              ? "success"
                              : row.account_status === "PENDING_APPROVAL"
                              ? "warning"
                              : "destructive"
                          }
                        >
                          {row.account_status}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-xs text-muted-foreground">
                        {row.last_login_at
                          ? new Date(row.last_login_at).toLocaleString()
                          : "Never"}
                      </TableCell>
                      <TableCell>
                        <div className="flex items-center gap-1">
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() => void openDetailDrawer(row.id)}
                            aria-label={`Inspect ${row.full_name}`}
                          >
                            <Eye className="h-3.5 w-3.5" />
                          </Button>
                          {row.account_status === "APPROVED" ? (
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => setSuspendTarget(row)}
                            >
                              <Ban className="h-3.5 w-3.5" />
                              {t("admin.suspend")}
                            </Button>
                          ) : row.account_status === "SUSPENDED" ||
                            row.account_status === "REJECTED" ? (
                            <Button
                              size="sm"
                              variant="success"
                              onClick={() => void handleReactivate(row)}
                              disabled={busy}
                            >
                              <RotateCcw className="h-3.5 w-3.5" />
                              {t("admin.reactivate")}
                            </Button>
                          ) : (
                            <Button
                              size="sm"
                              variant="success"
                              onClick={async () => {
                                await apiClient.approveUser(row.id);
                                toast({ variant: "success", title: "Approved" });
                                await loadUsers();
                              }}
                            >
                              <Check className="h-3.5 w-3.5" />
                              {t("admin.approve")}
                            </Button>
                          )}
                        </div>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Slide-over User Detail Drawer */}
      {drawerDetail && (
        <div
          className="fixed inset-0 z-50 flex justify-end bg-black/50"
          role="dialog"
          aria-modal="true"
          onClick={() => setDrawerDetail(null)}
        >
          <div
            className="flex h-full w-full max-w-xl flex-col overflow-y-auto border-l bg-card p-6 shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between border-b pb-4">
              <div>
                <h2 className="text-lg font-semibold">{drawerDetail.user.full_name}</h2>
                <p className="text-xs text-muted-foreground">
                  {drawerDetail.user.application_reference} · {drawerDetail.user.email}
                </p>
              </div>
              <Button variant="ghost" size="icon" onClick={() => setDrawerDetail(null)}>
                <X className="h-4 w-4" />
              </Button>
            </div>

            <div className="mt-5 space-y-6">
              {/* Edit Profile & Role */}
              <form onSubmit={(e) => void handleSaveDrawerEdits(e)} className="space-y-3">
                <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                  Account Profile &amp; Role Assignment
                </h3>
                <div className="grid gap-3 sm:grid-cols-2">
                  <div className="space-y-1">
                    <Label htmlFor="edit-name">Full Name</Label>
                    <Input
                      id="edit-name"
                      value={editName}
                      onChange={(e) => setEditName(e.target.value)}
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="edit-district">District</Label>
                    <Input
                      id="edit-district"
                      value={editDistrict}
                      onChange={(e) => setEditDistrict(e.target.value)}
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="edit-lang">Language</Label>
                    <Select
                      id="edit-lang"
                      value={editLang}
                      onChange={(e) => setEditLang(e.target.value as PreferredLanguage)}
                    >
                      <option value="en">English</option>
                      <option value="ta">Tamil</option>
                      <option value="both">Both</option>
                    </Select>
                  </div>
                  {isSuperAdmin && (
                    <div className="space-y-1">
                      <Label htmlFor="edit-role">Assigned Role</Label>
                      <Select
                        id="edit-role"
                        value={editRole}
                        onChange={(e) => setEditRole(e.target.value)}
                      >
                        <option value="STUDENT">STUDENT</option>
                        <option value="CONTENT_MANAGER">CONTENT_MANAGER</option>
                        <option value="ADMIN">ADMIN</option>
                        <option value="SUPER_ADMIN">SUPER_ADMIN</option>
                      </Select>
                    </div>
                  )}
                </div>
                <Button type="submit" size="sm" variant="accent" disabled={busy}>
                  {t("common.saveChanges")}
                </Button>
              </form>

              {/* Active Sessions */}
              <div className="space-y-2 border-t pt-4">
                <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                  Active Sessions ({drawerDetail.active_sessions.length})
                </h3>
                {drawerDetail.active_sessions.length === 0 ? (
                  <p className="text-xs text-muted-foreground">No active sessions.</p>
                ) : (
                  drawerDetail.active_sessions.map((s) => (
                    <div
                      key={s.id}
                      className="flex items-center justify-between rounded border p-2.5 text-xs"
                    >
                      <div>
                        <p className="font-medium">{s.device_information || "Browser"}</p>
                        <p className="text-muted-foreground">IP: {s.ip_address || "-"}</p>
                      </div>
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => void handleRevokeSession(drawerDetail.user.id, s.id)}
                        className="text-destructive"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        Revoke
                      </Button>
                    </div>
                  ))
                )}
              </div>

              {/* Approval History */}
              <div className="space-y-2 border-t pt-4">
                <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                  Approval History
                </h3>
                {drawerDetail.approval_history.map((h) => (
                  <div key={h.id} className="rounded border p-2.5 text-xs">
                    <div className="flex justify-between font-medium">
                      <span>
                        {h.previous_status} → {h.new_status}
                      </span>
                      <span className="text-muted-foreground">
                        {new Date(h.created_at).toLocaleString()}
                      </span>
                    </div>
                    {h.reason && <p className="mt-1 text-muted-foreground">{h.reason}</p>}
                  </div>
                ))}
              </div>

              {/* Recent Activity */}
              <div className="space-y-2 border-t pt-4">
                <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                  Account Activity
                </h3>
                {drawerActivity.slice(0, 8).map((a) => (
                  <div key={a.id} className="flex justify-between border-b py-1.5 text-xs">
                    <span className="font-mono">{a.action}</span>
                    <span className="text-muted-foreground">
                      {new Date(a.created_at).toLocaleString()}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Suspend Modal */}
      <Dialog
        open={Boolean(suspendTarget)}
        onOpenChange={(open) => !open && setSuspendTarget(null)}
        title="Suspend User Account"
        description="Suspending an account immediately revokes all active sessions."
        footer={
          <>
            <Button variant="outline" onClick={() => setSuspendTarget(null)} disabled={busy}>
              {t("common.cancel")}
            </Button>
            <Button variant="destructive" onClick={() => void handleSuspend()} disabled={busy}>
              {t("admin.suspend")}
            </Button>
          </>
        }
      >
        <div className="space-y-3">
          <p className="text-xs font-medium">{suspendTarget?.full_name}</p>
          <div className="space-y-1.5">
            <Label htmlFor="suspend-reason">{t("admin.suspendReasonLabel")}</Label>
            <Input
              id="suspend-reason"
              required
              minLength={5}
              value={suspendReason}
              onChange={(e) => setSuspendReason(e.target.value)}
            />
          </div>
        </div>
      </Dialog>
    </div>
  );
}
