import { useEffect, useState, type FormEvent } from "react";
import { AlertCircle, Ban, CheckCircle2, KeyRound, MailCheck, XCircle } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { BrandLogo } from "@/components/common/BrandLogo";
import { LanguageSwitcher } from "@/components/common/LanguageSwitcher";
import { ThemeToggle } from "@/components/common/ThemeToggle";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/contexts/AuthContext";
import { useToast } from "@/contexts/ToastContext";
import { ApiClientError, apiClient } from "@/lib/api-client";

export function RejectedPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const [contactOpen, setContactOpen] = useState(false);

  return (
    <div className="flex min-h-screen flex-col bg-background">
      <header className="flex h-16 items-center justify-between border-b bg-card px-4 sm:px-8">
        <BrandLogo />
        <div className="flex items-center gap-2">
          <LanguageSwitcher />
          <ThemeToggle />
        </div>
      </header>
      <main className="flex flex-1 items-center justify-center px-4 py-12">
        <Card className="w-full max-w-lg">
          <CardHeader>
            <div className="mb-2 flex items-center justify-between">
              <div className="flex h-10 w-10 items-center justify-center rounded-full bg-destructive/10 text-destructive">
                <XCircle className="h-5 w-5" />
              </div>
              <Badge variant="destructive">REJECTED</Badge>
            </div>
            <CardTitle className="text-xl">{t("auth.rejectedTitle")}</CardTitle>
            <CardDescription>
              Your registration was not approved for student workspace access.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="rounded-md border bg-muted/40 p-3 text-xs">
              <p className="text-muted-foreground">Administrator Reason</p>
              <p className="mt-1 font-medium text-foreground">
                {user?.rejection_reason || "No additional details recorded."}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" onClick={() => setContactOpen(true)}>
                {t("auth.contactAdmin")}
              </Button>
              <Button
                variant="accent"
                onClick={async () => {
                  await logout();
                  navigate("/login");
                }}
              >
                {t("common.signOut")}
              </Button>
            </div>
          </CardContent>
        </Card>
      </main>
      <Dialog
        open={contactOpen}
        onOpenChange={setContactOpen}
        title="Contact Administrator"
        footer={<Button onClick={() => setContactOpen(false)}>Close</Button>}
      >
        <p className="text-xs text-muted-foreground">
          Reference <strong>{user?.application_reference ?? user?.email}</strong> when contacting
          academic support at <span className="text-foreground">admissions@tnpsc-academy.local</span>.
        </p>
      </Dialog>
    </div>
  );
}

export function SuspendedPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();

  return (
    <div className="flex min-h-screen flex-col bg-background">
      <header className="flex h-16 items-center justify-between border-b bg-card px-4 sm:px-8">
        <BrandLogo />
        <div className="flex items-center gap-2">
          <LanguageSwitcher />
          <ThemeToggle />
        </div>
      </header>
      <main className="flex flex-1 items-center justify-center px-4 py-12">
        <Card className="w-full max-w-lg">
          <CardHeader>
            <div className="mb-2 flex items-center justify-between">
              <div className="flex h-10 w-10 items-center justify-center rounded-full bg-destructive/10 text-destructive">
                <Ban className="h-5 w-5" />
              </div>
              <Badge variant="destructive">SUSPENDED</Badge>
            </div>
            <CardTitle className="text-xl">{t("auth.suspendedTitle")}</CardTitle>
            <CardDescription>
              Access to TNPSC AI Academy is currently restricted and active sessions have been revoked.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {user?.rejection_reason && (
              <div className="rounded-md border bg-muted/40 p-3 text-xs">
                <p className="text-muted-foreground">Suspension Note</p>
                <p className="mt-1 font-medium text-foreground">{user.rejection_reason}</p>
              </div>
            )}
            <Button
              variant="accent"
              onClick={async () => {
                await logout();
                navigate("/login");
              }}
            >
              {t("common.signOut")}
            </Button>
          </CardContent>
        </Card>
      </main>
    </div>
  );
}

export function VerifyEmailPage() {
  const { t } = useTranslation();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const { user, refreshUser } = useAuth();
  const { toast } = useToast();

  const tokenParam = params.get("token") || "";
  const [token, setToken] = useState(tokenParam);
  const [status, setStatus] = useState<"idle" | "verifying" | "verified" | "error">(
    tokenParam ? "verifying" : "idle"
  );
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [resendEmail, setResendEmail] = useState(user?.email || "");

  const runVerification = async (rawToken: string) => {
    setStatus("verifying");
    setErrorMsg(null);
    try {
      await apiClient.verifyEmail(rawToken);
      await refreshUser();
      setStatus("verified");
      toast({ variant: "success", title: "Email verified successfully" });
    } catch (err) {
      setStatus("error");
      setErrorMsg(err instanceof ApiClientError ? err.message : "Verification failed.");
    }
  };

  useEffect(() => {
    if (tokenParam) {
      void runVerification(tokenParam);
    }
  }, [tokenParam]);

  return (
    <div className="flex min-h-screen flex-col bg-background">
      <header className="flex h-16 items-center justify-between border-b bg-card px-4 sm:px-8">
        <BrandLogo />
        <div className="flex items-center gap-2">
          <LanguageSwitcher />
          <ThemeToggle />
        </div>
      </header>

      <main className="flex flex-1 items-center justify-center px-4 py-12">
        <Card className="w-full max-w-md">
          <CardHeader>
            <div className="mb-2 flex h-10 w-10 items-center justify-center rounded-full bg-accent/10 text-accent">
              <MailCheck className="h-5 w-5" />
            </div>
            <CardTitle className="text-xl">{t("auth.verifyEmailTitle")}</CardTitle>
            <CardDescription>
              Email verification is required alongside administrator approval.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {status === "verified" ? (
              <div className="space-y-3">
                <div className="flex items-center gap-2 rounded-md border border-success/40 bg-success/10 p-3 text-xs text-success">
                  <CheckCircle2 className="h-4 w-4 shrink-0" />
                  <span>Your email address has been verified.</span>
                </div>
                <Button variant="accent" className="w-full" onClick={() => navigate("/login")}>
                  Continue to Sign In
                </Button>
              </div>
            ) : (
              <>
                {errorMsg && (
                  <div className="flex items-start gap-2 rounded-md border border-destructive/40 bg-destructive/10 p-3 text-xs text-destructive">
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                    <span>{errorMsg}</span>
                  </div>
                )}

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void runVerification(token);
                  }}
                  className="space-y-3"
                >
                  <div className="space-y-1.5">
                    <Label htmlFor="verify-token">Verification Token</Label>
                    <Input
                      id="verify-token"
                      required
                      value={token}
                      onChange={(e) => setToken(e.target.value)}
                      placeholder="Paste verification token from email"
                    />
                  </div>
                  <Button
                    type="submit"
                    variant="accent"
                    className="w-full"
                    disabled={status === "verifying"}
                  >
                    {status === "verifying" ? "Verifying..." : "Verify Email"}
                  </Button>
                </form>

                <div className="border-t pt-4">
                  <Label htmlFor="resend-email" className="text-xs">
                    Need a new verification email?
                  </Label>
                  <div className="mt-1.5 flex gap-2">
                    <Input
                      id="resend-email"
                      type="email"
                      value={resendEmail}
                      onChange={(e) => setResendEmail(e.target.value)}
                      placeholder="you@example.com"
                    />
                    <Button
                      variant="outline"
                      onClick={async () => {
                        await apiClient.resendVerification(resendEmail || undefined);
                        toast({
                          variant: "info",
                          title: "Verification link queued if account exists",
                        });
                      }}
                    >
                      Resend
                    </Button>
                  </div>
                </div>
              </>
            )}
          </CardContent>
        </Card>
      </main>
    </div>
  );
}

export function ForgotPasswordPage() {
  const { t } = useTranslation();
  const [email, setEmail] = useState("");
  const [submitted, setSubmitted] = useState(false);
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      await apiClient.forgotPassword(email.trim());
      setSubmitted(true);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-background">
      <header className="flex h-16 items-center justify-between border-b bg-card px-4 sm:px-8">
        <BrandLogo />
        <div className="flex items-center gap-2">
          <LanguageSwitcher />
          <ThemeToggle />
        </div>
      </header>
      <main className="flex flex-1 items-center justify-center px-4 py-12">
        <Card className="w-full max-w-md">
          <CardHeader>
            <div className="mb-2 flex h-10 w-10 items-center justify-center rounded-full bg-accent/10 text-accent">
              <KeyRound className="h-5 w-5" />
            </div>
            <CardTitle className="text-xl">{t("auth.forgotPasswordTitle")}</CardTitle>
            <CardDescription>
              Enter your registered email address to receive a single-use reset link.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {submitted ? (
              <div className="space-y-4">
                <p className="text-xs leading-relaxed text-muted-foreground">
                  If an account exists for <strong>{email}</strong>, password reset instructions have
                  been sent.
                </p>
                <Link to="/login">
                  <Button variant="accent" className="w-full">
                    {t("common.signIn")}
                  </Button>
                </Link>
              </div>
            ) : (
              <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
                <div className="space-y-1.5">
                  <Label htmlFor="fp-email">{t("auth.emailLabel")}</Label>
                  <Input
                    id="fp-email"
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                  />
                </div>
                <Button type="submit" variant="accent" className="w-full" disabled={busy}>
                  {busy ? "Sending..." : "Send Reset Link"}
                </Button>
                <div className="text-center">
                  <Link to="/login" className="text-xs text-accent hover:underline">
                    Back to Sign In
                  </Link>
                </div>
              </form>
            )}
          </CardContent>
        </Card>
      </main>
    </div>
  );
}

export function ResetPasswordPage() {
  const { t } = useTranslation();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const { toast } = useToast();

  const [token, setToken] = useState(params.get("token") || "");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setBusy(true);
    try {
      await apiClient.resetPassword({
        token: token.trim(),
        new_password: newPassword,
        confirm_password: confirmPassword,
      });
      toast({ variant: "success", title: "Password updated. Sign in with your new password." });
      navigate("/login");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Password reset failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-background">
      <header className="flex h-16 items-center justify-between border-b bg-card px-4 sm:px-8">
        <BrandLogo />
        <div className="flex items-center gap-2">
          <LanguageSwitcher />
          <ThemeToggle />
        </div>
      </header>
      <main className="flex flex-1 items-center justify-center px-4 py-12">
        <Card className="w-full max-w-md">
          <CardHeader>
            <CardTitle className="text-xl">{t("auth.resetPasswordTitle")}</CardTitle>
            <CardDescription>
              Resetting your password signs out all existing active sessions.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
              {errorMsg && (
                <div className="rounded-md border border-destructive/40 bg-destructive/10 p-3 text-xs text-destructive">
                  {errorMsg}
                </div>
              )}
              <div className="space-y-1.5">
                <Label htmlFor="rp-token">Reset Token</Label>
                <Input
                  id="rp-token"
                  required
                  value={token}
                  onChange={(e) => setToken(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="rp-new">New Password</Label>
                <Input
                  id="rp-new"
                  type="password"
                  required
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="rp-confirm">Confirm New Password</Label>
                <Input
                  id="rp-confirm"
                  type="password"
                  required
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                />
              </div>
              <Button type="submit" variant="accent" className="w-full" disabled={busy}>
                {busy ? "Updating..." : "Reset Password"}
              </Button>
            </form>
          </CardContent>
        </Card>
      </main>
    </div>
  );
}
