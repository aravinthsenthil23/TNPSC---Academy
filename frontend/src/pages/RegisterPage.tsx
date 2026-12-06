import { useEffect, useMemo, useState, type FormEvent } from "react";
import { AlertCircle, ArrowLeft, CheckCircle2, Eye, EyeOff } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";

import { BrandLogo } from "@/components/common/BrandLogo";
import { LanguageSwitcher } from "@/components/common/LanguageSwitcher";
import { ThemeToggle } from "@/components/common/ThemeToggle";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { useAuth } from "@/contexts/AuthContext";
import { useToast } from "@/contexts/ToastContext";
import { ApiClientError, apiClient } from "@/lib/api-client";
import type { PreferredLanguage, TargetExamination } from "@/types";

function computePasswordStrength(pw: string): { score: number; label: string; color: string } {
  let score = 0;
  if (pw.length >= 8) score += 1;
  if (/[A-Z]/.test(pw)) score += 1;
  if (/[a-z]/.test(pw)) score += 1;
  if (/\d/.test(pw)) score += 1;
  if (/[^A-Za-z0-9]/.test(pw)) score += 1;

  if (score <= 2) return { score, label: "Weak", color: "bg-destructive" };
  if (score <= 4) return { score, label: "Moderate", color: "bg-amber-500" };
  return { score, label: "Strong", color: "bg-success" };
}

const INDIAN_MOBILE_RE = /^(?:\+91|91|0)?[6-9]\d{9}$/;

export function RegisterPage() {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const { register } = useAuth();
  const { toast } = useToast();

  const [exams, setExams] = useState<TargetExamination[]>([]);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [mobileNumber, setMobileNumber] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [district, setDistrict] = useState("");
  const [targetExamId, setTargetExamId] = useState("");
  const [preferredLanguage, setPreferredLanguage] = useState<PreferredLanguage>(
    i18n.language === "ta" ? "ta" : "en"
  );
  const [acceptTerms, setAcceptTerms] = useState(false);
  const [acceptPrivacy, setAcceptPrivacy] = useState(false);

  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submittedEmail, setSubmittedEmail] = useState<string | null>(null);

  useEffect(() => {
    void apiClient
      .listExaminations()
      .then((list) => {
        setExams(list);
        if (list.length > 0) {
          setTargetExamId((prev) => prev || list[0].id);
          setFieldErrors((prev) => {
            if (!prev.target_examination_id) return prev;
            const next = { ...prev };
            delete next.target_examination_id;
            return next;
          });
        }
      })
      .catch(() => {
        setFormError("Unable to load examination options from server.");
      });
  }, []);

  const effectiveTargetExamId = targetExamId || exams[0]?.id || "";

  const strength = useMemo(() => computePasswordStrength(password), [password]);

  const validateClient = (): boolean => {
    const errs: Record<string, string> = {};
    if (fullName.trim().length < 2) errs.full_name = "Full name must be at least 2 characters.";
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      errs.email = "Enter a valid email address.";
    }
    const cleanedPhone = mobileNumber.replace(/[\s\-()]+/g, "");
    if (!INDIAN_MOBILE_RE.test(cleanedPhone)) {
      errs.mobile_number = "Enter a valid 10-digit Indian mobile number (e.g. 9876543210).";
    }
    if (strength.score < 5) {
      errs.password =
        "Password must be 8+ chars with uppercase, lowercase, number, and special symbol.";
    }
    if (password !== confirmPassword) {
      errs.confirm_password = "Passwords do not match.";
    }
    if (!effectiveTargetExamId) {
      errs.target_examination_id = "Select a target TNPSC examination.";
    }
    if (!acceptTerms) errs.accept_terms = "You must accept the Terms and Conditions.";
    if (!acceptPrivacy) errs.accept_privacy = "You must accept the Privacy Policy.";

    setFieldErrors(errs);
    return Object.keys(errs).length === 0;
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (submitting) return;
    setFormError(null);
    if (!validateClient()) return;

    setSubmitting(true);
    try {
      await register({
        full_name: fullName.trim(),
        email: email.trim(),
        mobile_number: mobileNumber.trim(),
        password,
        confirm_password: confirmPassword,
        district: district.trim() || undefined,
        target_examination_id: effectiveTargetExamId,
        preferred_language: preferredLanguage,
        accept_terms: acceptTerms,
        accept_privacy: acceptPrivacy,
      });
      toast({
        variant: "success",
        title: "Registration submitted",
        description: "Please verify your email and sign in to view your approval status.",
      });
      setSubmittedEmail(email.trim());
    } catch (err) {
      const msg =
        err instanceof ApiClientError ? err.message : "Unable to submit registration.";
      setFormError(msg);
    } finally {
      setSubmitting(false);
    }
  };

  const isTamil = i18n.language === "ta";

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
        {submittedEmail ? (
          <Card className="w-full max-w-lg">
            <CardHeader>
              <div className="mb-2 flex h-10 w-10 items-center justify-center rounded-full bg-success/10 text-success">
                <CheckCircle2 className="h-5 w-5" />
              </div>
              <CardTitle className="text-xl">{t("auth.pendingTitle")}</CardTitle>
              <CardDescription>{t("auth.pendingMessage")}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <p className="text-xs text-muted-foreground">
                A verification email has been queued for <strong>{submittedEmail}</strong>. Sign in
                to check your approval timeline and verification status.
              </p>
              <div className="flex gap-2">
                <Button variant="accent" onClick={() => navigate("/login")}>
                  {t("common.signIn")}
                </Button>
                <Button variant="outline" onClick={() => navigate("/")}>
                  {t("common.backToHome")}
                </Button>
              </div>
            </CardContent>
          </Card>
        ) : (
          <Card className="w-full max-w-xl">
            <CardHeader>
              <CardTitle className="text-xl">{t("auth.registerTitle")}</CardTitle>
              <CardDescription>{t("auth.registerSubtitle")}</CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={(e) => void handleSubmit(e)} noValidate className="space-y-4">
                {formError && (
                  <div
                    role="alert"
                    className="flex items-start gap-2 rounded-md border border-destructive/40 bg-destructive/10 p-3 text-xs text-destructive"
                  >
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                    <span>{formError}</span>
                  </div>
                )}

                <div className="space-y-1.5">
                  <Label htmlFor="reg-name">{t("auth.fullNameLabel")} *</Label>
                  <Input
                    id="reg-name"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Ananya Krishnan"
                  />
                  {fieldErrors.full_name && (
                    <p className="text-xs text-destructive">{fieldErrors.full_name}</p>
                  )}
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-1.5">
                    <Label htmlFor="reg-email">{t("auth.emailLabel")} *</Label>
                    <Input
                      id="reg-email"
                      type="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="ananya@example.com"
                    />
                    {fieldErrors.email && (
                      <p className="text-xs text-destructive">{fieldErrors.email}</p>
                    )}
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="reg-mobile">{t("auth.mobileLabel")} *</Label>
                    <Input
                      id="reg-mobile"
                      type="tel"
                      required
                      value={mobileNumber}
                      onChange={(e) => setMobileNumber(e.target.value)}
                      placeholder="+91 9876543210"
                    />
                    {fieldErrors.mobile_number && (
                      <p className="text-xs text-destructive">{fieldErrors.mobile_number}</p>
                    )}
                  </div>
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-1.5">
                    <Label htmlFor="reg-password">{t("auth.passwordLabel")} *</Label>
                    <div className="relative">
                      <Input
                        id="reg-password"
                        type={showPassword ? "text" : "password"}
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
                    {password && (
                      <div className="space-y-1 pt-1">
                        <div className="flex h-1.5 w-full overflow-hidden rounded-full bg-muted">
                          <div
                            className={`h-full transition-all ${strength.color}`}
                            style={{ width: `${(strength.score / 5) * 100}%` }}
                          />
                        </div>
                        <p className="text-[11px] text-muted-foreground">
                          Strength: <span className="font-medium text-foreground">{strength.label}</span>
                        </p>
                      </div>
                    )}
                    {fieldErrors.password && (
                      <p className="text-xs text-destructive">{fieldErrors.password}</p>
                    )}
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="reg-confirm">{t("auth.confirmPasswordLabel")} *</Label>
                    <div className="relative">
                      <Input
                        id="reg-confirm"
                        type={showConfirm ? "text" : "password"}
                        required
                        value={confirmPassword}
                        onChange={(e) => setConfirmPassword(e.target.value)}
                        className="pr-9"
                      />
                      <button
                        type="button"
                        onClick={() => setShowConfirm((v) => !v)}
                        aria-label={showConfirm ? "Hide confirm password" : "Show confirm password"}
                        className="absolute right-2.5 top-2.5 text-muted-foreground hover:text-foreground"
                      >
                        {showConfirm ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                      </button>
                    </div>
                    {fieldErrors.confirm_password && (
                      <p className="text-xs text-destructive">{fieldErrors.confirm_password}</p>
                    )}
                  </div>
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-1.5">
                    <Label htmlFor="reg-exam">{t("auth.targetExamLabel")} *</Label>
                    <Select
                      id="reg-exam"
                      value={effectiveTargetExamId}
                      onChange={(e) => setTargetExamId(e.target.value)}
                      disabled={exams.length === 0}
                    >
                      {exams.length === 0 ? (
                        <option value="">Loading examinations...</option>
                      ) : (
                        exams.map((exam) => (
                          <option key={exam.id} value={exam.id}>
                            {isTamil ? exam.name_ta : exam.name_en}
                          </option>
                        ))
                      )}
                    </Select>
                    {fieldErrors.target_examination_id && (
                      <p className="text-xs text-destructive">
                        {fieldErrors.target_examination_id}
                      </p>
                    )}
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="reg-lang">{t("auth.preferredLangLabel")} *</Label>
                    <Select
                      id="reg-lang"
                      value={preferredLanguage}
                      onChange={(e) => setPreferredLanguage(e.target.value as PreferredLanguage)}
                    >
                      <option value="ta">{t("common.tamil")}</option>
                      <option value="en">{t("common.english")}</option>
                      <option value="both">{t("common.bilingual")}</option>
                    </Select>
                  </div>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="reg-district">{t("auth.districtLabel")}</Label>
                  <Input
                    id="reg-district"
                    value={district}
                    onChange={(e) => setDistrict(e.target.value)}
                    placeholder="Chennai / Madurai / Coimbatore"
                  />
                </div>

                <div className="space-y-2 rounded-md border bg-muted/30 p-3 text-xs">
                  <label className="flex items-start gap-2">
                    <input
                      type="checkbox"
                      checked={acceptTerms}
                      onChange={(e) => setAcceptTerms(e.target.checked)}
                      className="mt-0.5 h-4 w-4 rounded border-input"
                    />
                    <span>{t("auth.acceptTerms")} *</span>
                  </label>
                  {fieldErrors.accept_terms && (
                    <p className="text-xs text-destructive">{fieldErrors.accept_terms}</p>
                  )}

                  <label className="flex items-start gap-2">
                    <input
                      type="checkbox"
                      checked={acceptPrivacy}
                      onChange={(e) => setAcceptPrivacy(e.target.checked)}
                      className="mt-0.5 h-4 w-4 rounded border-input"
                    />
                    <span>{t("auth.acceptPrivacy")} *</span>
                  </label>
                  {fieldErrors.accept_privacy && (
                    <p className="text-xs text-destructive">{fieldErrors.accept_privacy}</p>
                  )}
                </div>

                <Button type="submit" variant="accent" className="w-full" disabled={submitting}>
                  {submitting ? t("auth.submitting") : t("common.register")}
                </Button>
              </form>

              <p className="mt-4 text-center text-xs text-muted-foreground">
                {t("auth.alreadyHaveAccount")}{" "}
                <Link to="/login" className="font-medium text-accent hover:underline">
                  {t("auth.signInLink")}
                </Link>
              </p>
            </CardContent>
          </Card>
        )}
      </main>
    </div>
  );
}
