import { useEffect, useState } from "react";
import { CheckCircle2, Clock, LogOut, Mail, RefreshCw } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { BrandLogo } from "@/components/common/BrandLogo";
import { LanguageSwitcher } from "@/components/common/LanguageSwitcher";
import { ThemeToggle } from "@/components/common/ThemeToggle";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/contexts/AuthContext";
import { useToast } from "@/contexts/ToastContext";
import { apiClient } from "@/lib/api-client";
import type { AccountStatusReport } from "@/types";

export function PendingApprovalPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { user, refreshUser, logout } = useAuth();
  const { toast } = useToast();

  const [report, setReport] = useState<AccountStatusReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [checking, setChecking] = useState(false);
  const [resending, setResending] = useState(false);
  const [contactOpen, setContactOpen] = useState(false);

  const loadStatus = async () => {
    setLoading(true);
    try {
      const data = await apiClient.getAccountStatus();
      setReport(data);
    } catch {
      setReport(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadStatus();
  }, []);

  const handleRefreshStatus = async () => {
    setChecking(true);
    try {
      const [latestUser, latestReport] = await Promise.all([
        refreshUser(),
        apiClient.getAccountStatus().catch(() => null),
      ]);
      if (latestReport) setReport(latestReport);

      if (latestUser?.account_status === "APPROVED" && latestUser.is_email_verified) {
        toast({ variant: "success", title: "Account approved!" });
        navigate("/dashboard");
      } else if (latestUser?.account_status === "REJECTED") {
        navigate("/rejected");
      } else if (latestUser?.account_status === "SUSPENDED") {
        navigate("/suspended");
      } else {
        toast({
          variant: "info",
          title: "Still awaiting administrator review",
        });
      }
    } finally {
      setChecking(false);
    }
  };

  const handleResendVerification = async () => {
    setResending(true);
    try {
      await apiClient.resendVerification();
      toast({
        variant: "success",
        title: "Verification email queued",
        description: "Check your inbox for the verification link.",
      });
    } catch {
      toast({ variant: "error", title: "Unable to resend verification email" });
    } finally {
      setResending(false);
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  const displayName = report?.full_name || user?.full_name || "Applicant";
  const displayEmail = report?.email || user?.email || "-";
  const appRef = report?.application_reference || user?.application_reference || "Pending";
  const verified = report?.is_email_verified ?? user?.is_email_verified ?? false;
  const regDate = report?.registered_at || user?.created_at;

  return (
    <div className="flex min-h-screen flex-col bg-background">
      <header className="flex h-16 items-center justify-between border-b bg-card px-4 sm:px-8">
        <BrandLogo />
        <div className="flex items-center gap-2">
          <LanguageSwitcher />
          <ThemeToggle />
        </div>
      </header>

      <main className="flex flex-1 items-center justify-center px-4 py-10">
        <Card className="w-full max-w-2xl">
          <CardHeader>
            <div className="mb-2 flex items-center justify-between">
              <div className="flex h-10 w-10 items-center justify-center rounded-full bg-amber-500/10 text-amber-600 dark:text-amber-300">
                <Clock className="h-5 w-5" />
              </div>
              <Badge variant="warning">{report?.account_status ?? "PENDING_APPROVAL"}</Badge>
            </div>
            <CardTitle className="text-xl">{t("auth.pendingTitle")}</CardTitle>
            <CardDescription className="leading-relaxed text-foreground/90">
              {t("auth.pendingMessage")}
            </CardDescription>
          </CardHeader>

          <CardContent className="space-y-6">
            {loading ? (
              <div className="space-y-2">
                <Skeleton className="h-16 w-full" />
                <Skeleton className="h-24 w-full" />
              </div>
            ) : (
              <>
                <div className="grid gap-3 rounded-lg border bg-muted/30 p-4 text-xs sm:grid-cols-2">
                  <div>
                    <p className="text-muted-foreground">Student Name</p>
                    <p className="mt-0.5 font-semibold text-foreground">{displayName}</p>
                  </div>
                  <div>
                    <p className="text-muted-foreground">Application Reference Number</p>
                    <p className="mt-0.5 font-mono font-semibold text-foreground">{appRef}</p>
                  </div>
                  <div>
                    <p className="text-muted-foreground">Registration Date</p>
                    <p className="mt-0.5 font-medium text-foreground">
                      {regDate ? new Date(regDate).toLocaleString() : "-"}
                    </p>
                  </div>
                  <div>
                    <p className="text-muted-foreground">Email Verification Status</p>
                    <div className="mt-0.5 flex items-center gap-2">
                      <Badge variant={verified ? "success" : "warning"}>
                        {verified ? "Verified" : "Unverified"}
                      </Badge>
                      <span className="truncate text-muted-foreground">{displayEmail}</span>
                    </div>
                  </div>
                </div>

                {report?.estimated_approval_time && (
                  <div className="rounded-md border border-accent/25 bg-accent/5 px-3.5 py-2.5 text-xs text-foreground">
                    <strong>Configured Review Window:</strong> {report.estimated_approval_time}
                  </div>
                )}

                {/* Approval Process Timeline */}
                <div className="space-y-2.5">
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                    Approval Process Timeline
                  </h3>
                  <ol className="space-y-2 text-xs">
                    <li className="flex items-center gap-2.5 text-foreground">
                      <CheckCircle2 className="h-4 w-4 shrink-0 text-success" />
                      <span>1. Registration submitted &amp; application reference assigned</span>
                    </li>
                    <li className="flex items-center gap-2.5 text-foreground">
                      <CheckCircle2
                        className={`h-4 w-4 shrink-0 ${
                          verified ? "text-success" : "text-muted-foreground"
                        }`}
                      />
                      <span>
                        2. Email verification {verified ? "(Completed)" : "(Action required — verify inbox link)"}
                      </span>
                    </li>
                    <li className="flex items-center gap-2.5 text-foreground">
                      <Clock className="h-4 w-4 shrink-0 text-amber-600 dark:text-amber-300" />
                      <span>3. Administrator account review &amp; approval</span>
                    </li>
                    <li className="flex items-center gap-2.5 text-muted-foreground">
                      <Clock className="h-4 w-4 shrink-0" />
                      <span>4. Full TNPSC AI Academy student workspace activation</span>
                    </li>
                  </ol>
                </div>
              </>
            )}

            <div className="flex flex-wrap items-center gap-2 border-t pt-4">
              <Button
                variant="accent"
                onClick={() => void handleRefreshStatus()}
                disabled={checking}
              >
                <RefreshCw className={`h-4 w-4 ${checking ? "animate-spin" : ""}`} />
                {t("auth.refreshStatus")}
              </Button>
              {!verified && (
                <Button
                  variant="outline"
                  onClick={() => void handleResendVerification()}
                  disabled={resending}
                >
                  <Mail className="h-4 w-4" />
                  {t("auth.resendVerification")}
                </Button>
              )}
              <Button variant="outline" onClick={() => setContactOpen(true)}>
                {t("auth.contactAdmin")}
              </Button>
              <Button variant="ghost" onClick={() => void handleLogout()}>
                <LogOut className="h-4 w-4" />
                {t("common.signOut")}
              </Button>
            </div>
          </CardContent>
        </Card>
      </main>

      <Dialog
        open={contactOpen}
        onOpenChange={setContactOpen}
        title="Contact Academic Administrator"
        description="Include your Application Reference Number when requesting review assistance."
        footer={<Button onClick={() => setContactOpen(false)}>Close</Button>}
      >
        <div className="space-y-2 text-xs text-muted-foreground">
          <p>
            <strong>Application Reference:</strong> {appRef}
          </p>
          <p>
            <strong>Registered Email:</strong> {displayEmail}
          </p>
          <p>
            <strong>Administrator Desk:</strong> Contact your academy coordinator or email{" "}
            <span className="font-medium text-foreground">admissions@tnpsc-academy.local</span>.
          </p>
        </div>
      </Dialog>
    </div>
  );
}
