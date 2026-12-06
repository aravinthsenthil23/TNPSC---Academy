import { useCallback, useEffect, useState } from "react";
import { ArrowUpDown, Check, Download, Eye, Inbox, Search, X } from "lucide-react";
import { useTranslation } from "react-i18next";

import { EmptyState } from "@/components/common/EmptyState";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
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
import { useToast } from "@/contexts/ToastContext";
import { API_BASE_URL, ApiClientError, apiClient } from "@/lib/api-client";
import type { TargetExamination, User } from "@/types";

export function PendingApprovalsPage() {
  const { t } = useTranslation();
  const { toast } = useToast();

  const [items, setItems] = useState<User[]>([]);
  const [exams, setExams] = useState<TargetExamination[]>([]);
  const [loading, setLoading] = useState(true);

  const [search, setSearch] = useState("");
  const [examFilter, setExamFilter] = useState("");
  const [sortBy, setSortBy] = useState("created_at");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");

  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [detailUser, setDetailUser] = useState<User | null>(null);
  const [approveTarget, setApproveTarget] = useState<User | null>(null);
  const [rejectTarget, setRejectTarget] = useState<User | null>(null);
  const [rejectReason, setRejectReason] = useState("");
  const [busy, setBusy] = useState(false);

  const loadPending = useCallback(async () => {
    setLoading(true);
    try {
      const page = await apiClient.listPendingUsers({
        search: search.trim() || undefined,
        target_examination_id: examFilter || undefined,
        sort_by: sortBy,
        sort_dir: sortDir,
      });
      setItems(page.items);
      setSelectedIds([]);
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to load pending approvals",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setLoading(false);
    }
  }, [examFilter, search, sortBy, sortDir, toast]);

  useEffect(() => {
    void apiClient.listExaminations().then(setExams).catch(() => setExams([]));
  }, []);

  useEffect(() => {
    void loadPending();
  }, [loadPending]);

  const toggleSort = (col: string) => {
    if (sortBy === col) {
      setSortDir((prev) => (prev === "asc" ? "desc" : "asc"));
    } else {
      setSortBy(col);
      setSortDir("asc");
    }
  };

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const handleConfirmApprove = async () => {
    if (!approveTarget) return;
    setBusy(true);
    try {
      await apiClient.approveUser(approveTarget.id);
      toast({ variant: "success", title: `Approved ${approveTarget.full_name}` });
      setApproveTarget(null);
      await loadPending();
    } catch (err) {
      toast({
        variant: "error",
        title: "Approval failed",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmReject = async () => {
    if (!rejectTarget) return;
    if (rejectReason.trim().length < 5) {
      toast({
        variant: "error",
        title: "Rejection reason required",
        description: "Enter at least 5 characters explaining the decision.",
      });
      return;
    }
    setBusy(true);
    try {
      await apiClient.rejectUser(rejectTarget.id, rejectReason.trim());
      toast({ variant: "info", title: `Rejected ${rejectTarget.full_name}` });
      setRejectTarget(null);
      setRejectReason("");
      await loadPending();
    } catch (err) {
      toast({
        variant: "error",
        title: "Rejection failed",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setBusy(false);
    }
  };

  const handleBulkApprove = async () => {
    if (selectedIds.length === 0) return;
    setBusy(true);
    try {
      const res = await apiClient.bulkApproveUsers(selectedIds);
      toast({
        variant: "success",
        title: `Approved ${res.approved_ids.length} registration(s)`,
      });
      await loadPending();
    } catch (err) {
      toast({
        variant: "error",
        title: "Bulk approval failed",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setBusy(false);
    }
  };

  const handleExportCsv = () => {
    window.open(`${API_BASE_URL}/admin/users/export?status=PENDING_APPROVAL`, "_blank");
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">{t("nav.pendingApprovals")}</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Verify student registration details and manage approval decisions.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {selectedIds.length > 0 && (
            <Button variant="success" size="sm" onClick={() => void handleBulkApprove()} disabled={busy}>
              <Check className="h-4 w-4" />
              {t("admin.bulkApprove")} ({selectedIds.length})
            </Button>
          )}
          <Button variant="outline" size="sm" onClick={handleExportCsv}>
            <Download className="h-4 w-4" />
            {t("common.exportCsv")}
          </Button>
        </div>
      </div>

      {/* Search & Filter Toolbar */}
      <Card>
        <CardContent className="flex flex-wrap items-center gap-3 pt-5">
          <div className="relative min-w-60 flex-1">
            <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by application ID, name, email, or mobile..."
              className="pl-8"
            />
          </div>
          <Select
            value={examFilter}
            onChange={(e) => setExamFilter(e.target.value)}
            className="w-56"
            aria-label="Filter by target examination"
          >
            <option value="">All Examinations</option>
            {exams.map((exam) => (
              <option key={exam.id} value={exam.id}>
                {exam.name_en}
              </option>
            ))}
          </Select>
        </CardContent>
      </Card>

      {/* 11-Column Pending Approvals Data Table */}
      <Card>
        <CardHeader>
          <CardTitle>Approval Queue ({items.length})</CardTitle>
          <CardDescription>
            Transactional row-level locking prevents conflicting concurrent reviews.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {loading ? (
            <div className="space-y-2">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : items.length === 0 ? (
            <EmptyState
              icon={Inbox}
              title="No Pending Registrations"
              description="All student registrations have been reviewed."
            />
          ) : (
            <div className="overflow-hidden rounded-lg border">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead className="w-10">
                      <input
                        type="checkbox"
                        aria-label="Select all pending registrations"
                        checked={selectedIds.length === items.length && items.length > 0}
                        onChange={(e) =>
                          setSelectedIds(e.target.checked ? items.map((u) => u.id) : [])
                        }
                      />
                    </TableHead>
                    <TableHead>Application ID</TableHead>
                    <TableHead>
                      <button
                        type="button"
                        onClick={() => toggleSort("full_name")}
                        className="inline-flex items-center gap-1 hover:text-foreground"
                      >
                        Full Name <ArrowUpDown className="h-3 w-3" />
                      </button>
                    </TableHead>
                    <TableHead>
                      <button
                        type="button"
                        onClick={() => toggleSort("email")}
                        className="inline-flex items-center gap-1 hover:text-foreground"
                      >
                        Email <ArrowUpDown className="h-3 w-3" />
                      </button>
                    </TableHead>
                    <TableHead>Mobile Number</TableHead>
                    <TableHead>District</TableHead>
                    <TableHead>Target Examination</TableHead>
                    <TableHead>Preferred Language</TableHead>
                    <TableHead>
                      <button
                        type="button"
                        onClick={() => toggleSort("created_at")}
                        className="inline-flex items-center gap-1 hover:text-foreground"
                      >
                        Registration Date <ArrowUpDown className="h-3 w-3" />
                      </button>
                    </TableHead>
                    <TableHead>Email Verification</TableHead>
                    <TableHead>Account Status</TableHead>
                    <TableHead>{t("common.actions")}</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {items.map((row) => (
                    <TableRow key={row.id}>
                      <TableCell>
                        <input
                          type="checkbox"
                          aria-label={`Select ${row.full_name}`}
                          checked={selectedIds.includes(row.id)}
                          onChange={() => toggleSelect(row.id)}
                        />
                      </TableCell>
                      <TableCell className="font-mono text-xs">
                        {row.application_reference || "-"}
                      </TableCell>
                      <TableCell className="font-medium">{row.full_name}</TableCell>
                      <TableCell className="text-xs">{row.email}</TableCell>
                      <TableCell className="text-xs tabular-nums">
                        {row.mobile_number || "-"}
                      </TableCell>
                      <TableCell className="text-xs">{row.district || "-"}</TableCell>
                      <TableCell className="text-xs">
                        {row.target_examination?.name_en || "-"}
                      </TableCell>
                      <TableCell className="text-xs uppercase">{row.preferred_language}</TableCell>
                      <TableCell className="text-xs tabular-nums">
                        {new Date(row.created_at).toLocaleDateString()}
                      </TableCell>
                      <TableCell>
                        <Badge variant={row.is_email_verified ? "success" : "warning"}>
                          {row.is_email_verified ? "Verified" : "Unverified"}
                        </Badge>
                      </TableCell>
                      <TableCell>
                        <Badge variant="warning">{row.account_status}</Badge>
                      </TableCell>
                      <TableCell>
                        <div className="flex items-center gap-1">
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() => setDetailUser(row)}
                            title="View Details"
                            aria-label={`View ${row.full_name}`}
                          >
                            <Eye className="h-3.5 w-3.5" />
                          </Button>
                          <Button
                            size="sm"
                            variant="success"
                            onClick={() => setApproveTarget(row)}
                          >
                            <Check className="h-3.5 w-3.5" />
                            {t("admin.approve")}
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => setRejectTarget(row)}
                          >
                            <X className="h-3.5 w-3.5" />
                            {t("admin.reject")}
                          </Button>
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

      {/* Registration Details Drawer/Modal */}
      <Dialog
        open={Boolean(detailUser)}
        onOpenChange={(open) => !open && setDetailUser(null)}
        title="Registration Details"
        description={detailUser?.application_reference ?? undefined}
        footer={<Button onClick={() => setDetailUser(null)}>Close</Button>}
      >
        {detailUser && (
          <div className="grid gap-2 text-xs sm:grid-cols-2">
            <div>
              <span className="text-muted-foreground">Full Name:</span>
              <p className="font-medium">{detailUser.full_name}</p>
            </div>
            <div>
              <span className="text-muted-foreground">Email:</span>
              <p className="font-medium">{detailUser.email}</p>
            </div>
            <div>
              <span className="text-muted-foreground">Mobile:</span>
              <p className="font-medium">{detailUser.mobile_number || "-"}</p>
            </div>
            <div>
              <span className="text-muted-foreground">District:</span>
              <p className="font-medium">{detailUser.district || "-"}</p>
            </div>
            <div>
              <span className="text-muted-foreground">Target Exam:</span>
              <p className="font-medium">{detailUser.target_examination?.name_en || "-"}</p>
            </div>
            <div>
              <span className="text-muted-foreground">Email Verified:</span>
              <p className="font-medium">{detailUser.is_email_verified ? "Yes" : "No"}</p>
            </div>
          </div>
        )}
      </Dialog>

      {/* Approval Confirmation Dialog */}
      <Dialog
        open={Boolean(approveTarget)}
        onOpenChange={(open) => !open && setApproveTarget(null)}
        title={t("admin.confirmApproveTitle")}
        description={t("admin.confirmApproveDesc")}
        footer={
          <>
            <Button variant="outline" onClick={() => setApproveTarget(null)} disabled={busy}>
              {t("common.cancel")}
            </Button>
            <Button variant="success" onClick={() => void handleConfirmApprove()} disabled={busy}>
              {t("common.confirm")}
            </Button>
          </>
        }
      >
        <div className="rounded-md border bg-muted/30 p-3 text-xs">
          <p className="font-semibold text-foreground">{approveTarget?.full_name}</p>
          <p className="text-muted-foreground">
            {approveTarget?.email} · {approveTarget?.application_reference}
          </p>
        </div>
      </Dialog>

      {/* Rejection Confirmation Dialog (Mandatory Reason) */}
      <Dialog
        open={Boolean(rejectTarget)}
        onOpenChange={(open) => !open && setRejectTarget(null)}
        title={t("admin.confirmRejectTitle")}
        description={t("admin.confirmRejectDesc")}
        footer={
          <>
            <Button variant="outline" onClick={() => setRejectTarget(null)} disabled={busy}>
              {t("common.cancel")}
            </Button>
            <Button variant="destructive" onClick={() => void handleConfirmReject()} disabled={busy}>
              {t("admin.reject")}
            </Button>
          </>
        }
      >
        <div className="space-y-3">
          <p className="text-xs font-medium">{rejectTarget?.full_name}</p>
          <div className="space-y-1.5">
            <Label htmlFor="reject-reason">{t("admin.rejectionReasonLabel")}</Label>
            <Input
              id="reject-reason"
              required
              minLength={5}
              value={rejectReason}
              onChange={(e) => setRejectReason(e.target.value)}
              placeholder="Specify reason for audit log and student notification"
            />
          </div>
        </div>
      </Dialog>
    </div>
  );
}
