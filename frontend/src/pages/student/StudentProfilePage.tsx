import { useCallback, useEffect, useState, type ChangeEvent, type FormEvent } from "react";
import { Camera, KeyRound, Laptop, LogOut, Trash2 } from "lucide-react";
import { useTranslation } from "react-i18next";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/contexts/AuthContext";
import { useTheme } from "@/contexts/ThemeContext";
import { useToast } from "@/contexts/ToastContext";
import { API_BASE_URL, ApiClientError, apiClient } from "@/lib/api-client";
import type { ActiveSession, PreferredLanguage, TargetExamination } from "@/types";

export function StudentProfilePage() {
  const { t, i18n } = useTranslation();
  const { user, refreshUser } = useAuth();
  const { theme, setTheme } = useTheme();
  const { toast } = useToast();

  const [exams, setExams] = useState<TargetExamination[]>([]);
  const [sessions, setSessions] = useState<ActiveSession[]>([]);
  const [loadingSessions, setLoadingSessions] = useState(true);

  const [fullName, setFullName] = useState(user?.full_name ?? "");
  const [email, setEmail] = useState(user?.email ?? "");
  const [mobileNumber, setMobileNumber] = useState(user?.mobile_number ?? "");
  const [district, setDistrict] = useState(user?.district ?? "");
  const [targetExamId, setTargetExamId] = useState(user?.target_examination_id ?? "");
  const [preferredLang, setPreferredLang] = useState<PreferredLanguage>(
    user?.preferred_language ?? "en"
  );
  const [emailNotif, setEmailNotif] = useState(user?.notification_preferences?.email ?? true);
  const [inAppNotif, setInAppNotif] = useState(user?.notification_preferences?.in_app ?? true);
  const [secAlerts, setSecAlerts] = useState(
    user?.notification_preferences?.security_alerts ?? true
  );
  const [savingProfile, setSavingProfile] = useState(false);
  const [uploadingPhoto, setUploadingPhoto] = useState(false);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [changingPassword, setChangingPassword] = useState(false);

  const loadSessions = useCallback(async () => {
    setLoadingSessions(true);
    try {
      const list = await apiClient.listMySessions();
      setSessions(list);
    } catch {
      setSessions([]);
    } finally {
      setLoadingSessions(false);
    }
  }, []);

  useEffect(() => {
    void apiClient.listExaminations().then(setExams).catch(() => setExams([]));
    void loadSessions();
  }, [loadSessions]);

  useEffect(() => {
    if (!user) return;
    setFullName(user.full_name);
    setEmail(user.email);
    setMobileNumber(user.mobile_number ?? "");
    setDistrict(user.district ?? "");
    setTargetExamId(user.target_examination_id ?? "");
    setPreferredLang(user.preferred_language);
    setEmailNotif(user.notification_preferences?.email ?? true);
    setInAppNotif(user.notification_preferences?.in_app ?? true);
    setSecAlerts(user.notification_preferences?.security_alerts ?? true);
  }, [user]);

  const handleSaveProfile = async (e: FormEvent) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      const { user: updated, message } = await apiClient.updateOwnProfile({
        full_name: fullName.trim(),
        email: email.trim(),
        mobile_number: mobileNumber.trim() || undefined,
        district: district.trim(),
        target_examination_id: targetExamId || undefined,
        preferred_language: preferredLang,
        notification_preferences: {
          email: emailNotif,
          in_app: inAppNotif,
          security_alerts: secAlerts,
        },
      });
      await refreshUser();
      if (updated.preferred_language === "ta" || updated.preferred_language === "en") {
        void i18n.changeLanguage(updated.preferred_language);
      }
      toast({
        variant: "success",
        title: "Profile updated",
        description: message ?? undefined,
      });
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to update profile",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setSavingProfile(false);
    }
  };

  const handlePhotoChange = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadingPhoto(true);
    try {
      await apiClient.uploadProfilePhoto(file);
      await refreshUser();
      toast({ variant: "success", title: "Profile photo uploaded" });
    } catch (err) {
      toast({
        variant: "error",
        title: "Photo upload failed",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setUploadingPhoto(false);
    }
  };

  const handleChangePassword = async (e: FormEvent) => {
    e.preventDefault();
    setChangingPassword(true);
    try {
      await apiClient.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
        confirm_password: confirmPassword,
      });
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      await loadSessions();
      toast({
        variant: "success",
        title: "Password updated",
        description: "Other active device sessions have been signed out.",
      });
    } catch (err) {
      toast({
        variant: "error",
        title: "Password change failed",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setChangingPassword(false);
    }
  };

  const handleRevokeSession = async (sessionId: string) => {
    try {
      await apiClient.revokeMySession(sessionId);
      setSessions((prev) => prev.filter((s) => s.id !== sessionId));
      toast({ variant: "info", title: "Session revoked" });
    } catch {
      toast({ variant: "error", title: "Unable to revoke session" });
    }
  };

  const handleLogoutOthers = async () => {
    try {
      const count = await apiClient.logoutOtherDevices();
      await loadSessions();
      toast({
        variant: "success",
        title: `Signed out ${count} other session(s)`,
      });
    } catch {
      toast({ variant: "error", title: "Unable to sign out other devices" });
    }
  };

  const resolvedPhotoUrl = user?.profile_photo_url
    ? user.profile_photo_url.startsWith("/api/v1")
      ? `${API_BASE_URL.replace(/\/api\/v1$/, "")}${user.profile_photo_url}`
      : user.profile_photo_url
    : null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{t("nav.settings")}</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Manage your profile, password, preferences, and active device sessions.
        </p>
      </div>

      {/* Account Identity Summary + Photo */}
      <Card>
        <CardContent className="flex flex-wrap items-center justify-between gap-4 pt-5">
          <div className="flex items-center gap-4">
            <div className="relative flex h-16 w-16 items-center justify-center overflow-hidden rounded-full border bg-muted text-lg font-semibold text-foreground">
              {resolvedPhotoUrl ? (
                <img
                  src={resolvedPhotoUrl}
                  alt={user?.full_name ?? "Profile"}
                  className="h-full w-full object-cover"
                />
              ) : (
                user?.full_name?.slice(0, 1).toUpperCase() || "U"
              )}
            </div>
            <div>
              <p className="text-base font-semibold">{user?.full_name}</p>
              <p className="text-xs text-muted-foreground">
                {user?.application_reference ?? "-"} · Registered{" "}
                {user?.created_at ? new Date(user.created_at).toLocaleDateString() : "-"}
              </p>
              <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                <Badge variant="success">{user?.account_status}</Badge>
                <Badge variant={user?.is_email_verified ? "success" : "warning"}>
                  {user?.is_email_verified ? "Email Verified" : "Email Unverified"}
                </Badge>
                {user?.last_login_at && (
                  <span className="text-xs text-muted-foreground">
                    Last login: {new Date(user.last_login_at).toLocaleString()}
                  </span>
                )}
              </div>
            </div>
          </div>

          <label className="inline-flex cursor-pointer items-center gap-2 rounded-md border bg-card px-3 py-2 text-xs font-medium hover:bg-secondary">
            <Camera className="h-4 w-4 text-muted-foreground" />
            <span>{uploadingPhoto ? "Uploading..." : "Upload Photo (JPEG/PNG/WEBP, max 2MB)"}</span>
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={(e) => void handlePhotoChange(e)}
              disabled={uploadingPhoto}
              className="sr-only"
            />
          </label>
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Edit Profile Form */}
        <Card>
          <CardHeader>
            <CardTitle>Profile &amp; Preferences</CardTitle>
            <CardDescription>
              Changing your email address requires re-verification via inbox link.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={(e) => void handleSaveProfile(e)} className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="prof-name">{t("auth.fullNameLabel")}</Label>
                <Input
                  id="prof-name"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                />
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="prof-email">{t("auth.emailLabel")}</Label>
                  <Input
                    id="prof-email"
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="prof-mobile">{t("auth.mobileLabel")}</Label>
                  <Input
                    id="prof-mobile"
                    value={mobileNumber}
                    onChange={(e) => setMobileNumber(e.target.value)}
                  />
                </div>
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="prof-district">{t("auth.districtLabel")}</Label>
                  <Input
                    id="prof-district"
                    value={district}
                    onChange={(e) => setDistrict(e.target.value)}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="prof-exam">{t("auth.targetExamLabel")}</Label>
                  <Select
                    id="prof-exam"
                    value={targetExamId}
                    onChange={(e) => setTargetExamId(e.target.value)}
                  >
                    <option value="">Select examination</option>
                    {exams.map((exam) => (
                      <option key={exam.id} value={exam.id}>
                        {i18n.language === "ta" ? exam.name_ta : exam.name_en}
                      </option>
                    ))}
                  </Select>
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="prof-lang">{t("common.language")}</Label>
                  <Select
                    id="prof-lang"
                    value={preferredLang}
                    onChange={(e) => setPreferredLang(e.target.value as PreferredLanguage)}
                  >
                    <option value="en">{t("common.english")}</option>
                    <option value="ta">{t("common.tamil")}</option>
                    <option value="both">{t("common.bilingual")}</option>
                  </Select>
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="prof-theme">{t("common.theme")}</Label>
                  <Select
                    id="prof-theme"
                    value={theme}
                    onChange={(e) => setTheme(e.target.value === "dark" ? "dark" : "light")}
                  >
                    <option value="light">{t("common.lightMode")}</option>
                    <option value="dark">{t("common.darkMode")}</option>
                  </Select>
                </div>
              </div>

              <div className="space-y-2 rounded-md border bg-muted/20 p-3 text-xs">
                <p className="font-medium text-foreground">Notification Preferences</p>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={emailNotif}
                    onChange={(e) => setEmailNotif(e.target.checked)}
                  />
                  <span>Email notifications</span>
                </label>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={inAppNotif}
                    onChange={(e) => setInAppNotif(e.target.checked)}
                  />
                  <span>In-app notifications</span>
                </label>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={secAlerts}
                    onChange={(e) => setSecAlerts(e.target.checked)}
                  />
                  <span>Security alerts</span>
                </label>
              </div>

              <Button type="submit" variant="accent" disabled={savingProfile}>
                {savingProfile ? "Saving..." : t("common.saveChanges")}
              </Button>
            </form>
          </CardContent>
        </Card>

        {/* Change Password */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <KeyRound className="h-4 w-4 text-accent" />
              Change Password
            </CardTitle>
            <CardDescription>
              Updating your password automatically signs out all other devices.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={(e) => void handleChangePassword(e)} className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="cp-current">Current Password</Label>
                <Input
                  id="cp-current"
                  type="password"
                  required
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="cp-new">New Password</Label>
                <Input
                  id="cp-new"
                  type="password"
                  required
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="cp-confirm">Confirm New Password</Label>
                <Input
                  id="cp-confirm"
                  type="password"
                  required
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                />
              </div>
              <Button type="submit" variant="outline" disabled={changingPassword}>
                {changingPassword ? "Updating..." : "Update Password"}
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>

      {/* Active Sessions */}
      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle>Active Device Sessions</CardTitle>
            <CardDescription>
              Monitor and revoke active login sessions bound to your account.
            </CardDescription>
          </div>
          <Button variant="outline" size="sm" onClick={() => void handleLogoutOthers()}>
            <LogOut className="h-4 w-4" />
            Logout From Other Devices
          </Button>
        </CardHeader>
        <CardContent>
          {loadingSessions ? (
            <div className="space-y-2">
              <Skeleton className="h-12 w-full" />
              <Skeleton className="h-12 w-full" />
            </div>
          ) : sessions.length === 0 ? (
            <p className="text-xs text-muted-foreground">No active sessions recorded.</p>
          ) : (
            <div className="space-y-2">
              {sessions.map((s) => (
                <div
                  key={s.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-md border p-3 text-xs"
                >
                  <div className="flex items-center gap-3">
                    <Laptop className="h-4 w-4 text-muted-foreground" />
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-medium text-foreground">
                          {s.device_information || "Web Browser"}
                        </span>
                        {s.is_current && <Badge variant="success">Current Session</Badge>}
                      </div>
                      <p className="text-muted-foreground">
                        IP: {s.ip_address || "unknown"} · Last used:{" "}
                        {s.last_used_at ? new Date(s.last_used_at).toLocaleString() : "-"}
                      </p>
                    </div>
                  </div>
                  {!s.is_current && (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => void handleRevokeSession(s.id)}
                      className="text-destructive hover:bg-destructive/10"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      Revoke
                    </Button>
                  )}
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
