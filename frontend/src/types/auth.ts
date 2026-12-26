export type RoleName = "SUPER_ADMIN" | "ADMIN" | "CONTENT_MANAGER" | "STUDENT";
export type AccountStatus = "PENDING_APPROVAL" | "APPROVED" | "REJECTED" | "SUSPENDED";
export type PreferredLanguage = "en" | "ta" | "both";

export interface TargetExamination {
  id: string;
  code: string;
  name_en: string;
  name_ta: string;
  description_en: string | null;
  description_ta: string | null;
  is_active: boolean;
  display_order: number;
}

export interface NotificationPreferences {
  email: boolean;
  in_app: boolean;
  security_alerts: boolean;
}

export interface User {
  id: string;
  application_reference: string | null;
  full_name: string;
  email: string;
  mobile_number: string | null;
  profile_photo_url: string | null;
  district: string | null;
  target_examination_id: string | null;
  target_examination: TargetExamination | null;
  preferred_language: PreferredLanguage;
  account_status: AccountStatus;
  is_email_verified: boolean;
  email_verified_at: string | null;
  last_login_at: string | null;
  rejection_reason: string | null;
  mfa_enabled: boolean;
  notification_preferences: NotificationPreferences;
  roles: RoleName[];
  permissions: string[];
  created_at: string;
  updated_at: string;
}

export interface AuthSessionPayload {
  user: User;
  session_id: string;
  expires_in_minutes: number;
  mfa_required: boolean;
  mfa_setup_required: boolean;
}

export interface AccountStatusReport {
  application_reference: string | null;
  full_name: string;
  email: string;
  account_status: AccountStatus;
  is_email_verified: boolean;
  rejection_reason: string | null;
  registered_at: string;
  estimated_approval_time: string | null;
}

export interface ActiveSession {
  id: string;
  device_information: string | null;
  ip_address: string | null;
  remember_me: boolean;
  expires_at: string;
  last_used_at: string | null;
  created_at: string;
  is_current: boolean;
}

export interface MfaSetupResponse {
  secret: string;
  provisioning_uri: string;
}
