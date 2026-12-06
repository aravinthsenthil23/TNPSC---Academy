import { useState, type FormEvent } from "react";
import { AlertCircle, ArrowLeft, Eye, EyeOff } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";

import { BrandLogo } from "@/components/common/BrandLogo";
import { LanguageSwitcher } from "@/components/common/LanguageSwitcher";
import { ThemeToggle } from "@/components/common/ThemeToggle";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/contexts/AuthContext";
import { useToast } from "@/contexts/ToastContext";
import { ApiClientError } from "@/lib/api-client";
import type { User } from "@/types";

export function routeForUser(user: User): string {
  if (user.account_status === "PENDING_APPROVAL") return "/pending-approval";
  if (user.account_status === "REJECTED") return "/rejected";
  if (user.account_status === "SUSPENDED") return "/suspended";
  if (!user.is_email_verified) return "/verify-email";

  if (user.roles.includes("SUPER_ADMIN") || user.roles.includes("ADMIN")) {
    return "/admin";
  }
  if (user.roles.includes("CONTENT_MANAGER")) {
    return "/content-studio";
  }
  return "/dashboard";
}

export function LoginPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { login } = useAuth();
  const { toast } = useToast();

  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [rememberMe, setRememberMe] = useState(false);
  const [mfaCode, setMfaCode] = useState("");
  const [needsMfa, setNeedsMfa] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (submitting) return;
    setErrorMessage(null);
    setSubmitting(true);

    try {
      const session = await login({
        identifier: identifier.trim(),
        password,
        remember_me: rememberMe,
        mfa_code: needsMfa ? mfaCode.trim() : undefined,
      });

      if (session.mfa_setup_required) {
        toast({
          variant: "info",
          title: "MFA Enrollment Required",
          description: "Complete TOTP authenticator enrollment in Admin Settings.",
        });
        navigate("/admin/settings");
        return;
      }

      if (session.mfa_required) {
        setNeedsMfa(true);
        toast({ variant: "info", title: "Enter your 6-digit authenticator code." });
        return;
      }

      toast({ variant: "success", title: "Signed in successfully" });
      navigate(routeForUser(session.user));
    } catch (err) {
      const message =
        err instanceof ApiClientError ? err.message : "Unable to complete sign in.";
      setErrorMessage(message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-background">
      <header className="flex h-16 items-center justify-between border-b bg-card px-4 sm:px-8">
        <div className="flex items-center gap-4">
          <Link
            to="/"
            className="flex items-center gap-2 text-xs text-muted-foreground hover:text-foreground"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>{t("common.backToHome")}</span>
          </Link>
          <BrandLogo />
        </div>
        <div className="flex items-center gap-2">
          <LanguageSwitcher />
          <ThemeToggle />
        </div>
      </header>

      <main className="flex flex-1 items-center justify-center px-4 py-10">
        <Card className="w-full max-w-md">
          <CardHeader>
            <CardTitle className="text-xl">{t("auth.loginTitle")}</CardTitle>
            <CardDescription>{t("auth.loginSubtitle")}</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
              {errorMessage && (
                <div
                  role="alert"
                  className="flex items-start gap-2 rounded-md border border-destructive/40 bg-destructive/10 p-3 text-xs text-destructive"
                >
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                  <span>{errorMessage}</span>
                </div>
              )}

              <div className="space-y-1.5">
                <Label htmlFor="login-identifier">{t("auth.identifierLabel")}</Label>
                <Input
                  id="login-identifier"
                  type="text"
                  autoComplete="username"
                  required
                  value={identifier}
                  onChange={(e) => setIdentifier(e.target.value)}
                  placeholder="aspirant@example.com or 9876543210"
                />
              </div>

              <div className="space-y-1.5">
                <div className="flex items-center justify-between">
                  <Label htmlFor="login-password">{t("auth.passwordLabel")}</Label>
                  <Link
                    to="/forgot-password"
                    className="text-xs font-medium text-accent hover:underline"
                  >
                    {t("auth.forgotPassword")}
                  </Link>
                </div>
                <div className="relative">
                  <Input
                    id="login-password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="current-password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="pr-9"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((v) => !v)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    className="absolute right-2.5 top-2.5 text-muted-foreground hover:text-foreground"
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </div>

              {needsMfa && (
                <div className="space-y-1.5">
                  <Label htmlFor="login-mfa">Authenticator TOTP Code</Label>
                  <Input
                    id="login-mfa"
                    type="text"
                    inputMode="numeric"
                    maxLength={8}
                    required
                    value={mfaCode}
                    onChange={(e) => setMfaCode(e.target.value)}
                    placeholder="123456"
                  />
                </div>
              )}

              <label className="flex items-center gap-2 text-xs text-muted-foreground">
                <input
                  type="checkbox"
                  checked={rememberMe}
                  onChange={(e) => setRememberMe(e.target.checked)}
                  className="h-4 w-4 rounded border-input"
                />
                <span>{t("auth.rememberMe")}</span>
              </label>

              <Button type="submit" variant="accent" className="w-full" disabled={submitting}>
                {submitting ? t("auth.signingIn") : t("common.signIn")}
              </Button>
            </form>

            <p className="mt-4 text-center text-xs text-muted-foreground">
              {t("auth.noAccount")}{" "}
              <Link to="/register" className="font-medium text-accent hover:underline">
                {t("auth.createAccountLink")}
              </Link>
            </p>
          </CardContent>
        </Card>
      </main>
    </div>
  );
}
