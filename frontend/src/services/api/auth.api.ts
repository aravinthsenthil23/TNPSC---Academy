import { request } from "@/services/api/http";
import type {
  AccountStatusReport,
  ActiveSession,
  ApiSuccessResponse,
  AuthSessionPayload,
  MfaSetupResponse,
  NotificationPreferences,
  PreferredLanguage,
  ReadinessReport,
  TargetExamination,
  User,
} from "@/types";

export const authApi = {
  async listExaminations(): Promise<TargetExamination[]> {
    const res = await request<ApiSuccessResponse<TargetExamination[]>>("/examinations", {}, false);
    return res.data;
  },

  async register(payload: {
    full_name: string;
    email: string;
    mobile_number: string;
    password: string;
    confirm_password: string;
    district?: string;
    target_examination_id: string;
    preferred_language: PreferredLanguage;
    accept_terms: boolean;
    accept_privacy: boolean;
  }): Promise<User> {
    const res = await request<ApiSuccessResponse<User>>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async login(payload: {
    identifier: string;
    password: string;
    remember_me: boolean;
    mfa_code?: string;
  }): Promise<AuthSessionPayload> {
    const res = await request<ApiSuccessResponse<AuthSessionPayload>>("/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async logout(): Promise<void> {
    await request<ApiSuccessResponse<{ logged_out: boolean }>>("/auth/logout", {
      method: "POST",
    });
  },

  async getMe(): Promise<User> {
    const res = await request<ApiSuccessResponse<User>>("/auth/me");
    return res.data;
  },

  async getAccountStatus(): Promise<AccountStatusReport> {
    const res = await request<ApiSuccessResponse<AccountStatusReport>>("/auth/account-status");
    return res.data;
  },

  async verifyEmail(token: string): Promise<User> {
    const res = await request<ApiSuccessResponse<User>>("/auth/verify-email", {
      method: "POST",
      body: JSON.stringify({ token }),
    });
    return res.data;
  },

  async resendVerification(email?: string): Promise<void> {
    await request<ApiSuccessResponse<{ sent: boolean }>>("/auth/resend-verification", {
      method: "POST",
      body: JSON.stringify(email ? { email } : {}),
    });
  },

  async forgotPassword(email: string): Promise<void> {
    await request<ApiSuccessResponse<{ accepted: boolean }>>("/auth/forgot-password", {
      method: "POST",
      body: JSON.stringify({ email }),
    });
  },

  async resetPassword(payload: {
    token: string;
    new_password: string;
    confirm_password: string;
  }): Promise<void> {
    await request<ApiSuccessResponse<{ reset: boolean }>>("/auth/reset-password", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async changePassword(payload: {
    current_password: string;
    new_password: string;
    confirm_password: string;
  }): Promise<void> {
    await request<ApiSuccessResponse<{ changed: boolean }>>("/auth/change-password", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async setupMfa(): Promise<MfaSetupResponse> {
    const res = await request<ApiSuccessResponse<MfaSetupResponse>>("/auth/mfa/setup", {
      method: "POST",
    });
    return res.data;
  },

  async verifyMfa(code: string): Promise<void> {
    await request<ApiSuccessResponse<{ mfa_verified: boolean }>>("/auth/mfa/verify", {
      method: "POST",
      body: JSON.stringify({ code }),
    });
  },

  async updateOwnProfile(payload: {
    full_name?: string;
    email?: string;
    mobile_number?: string;
    district?: string;
    target_examination_id?: string;
    preferred_language?: PreferredLanguage;
    notification_preferences?: NotificationPreferences;
  }): Promise<{ user: User; message?: string | null }> {
    const res = await request<ApiSuccessResponse<User>>("/users/me", {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
    return { user: res.data, message: res.message };
  },

  async uploadProfilePhoto(file: File): Promise<User> {
    const form = new FormData();
    form.append("file", file);
    const res = await request<ApiSuccessResponse<User>>("/users/me/profile-photo", {
      method: "POST",
      body: form,
    });
    return res.data;
  },

  async listMySessions(): Promise<ActiveSession[]> {
    const res = await request<ApiSuccessResponse<ActiveSession[]>>("/users/me/sessions");
    return res.data;
  },

  async revokeMySession(sessionId: string): Promise<void> {
    await request<ApiSuccessResponse<{ revoked: boolean }>>(`/users/me/sessions/${sessionId}`, {
      method: "DELETE",
    });
  },

  async logoutOtherDevices(): Promise<number> {
    const res = await request<ApiSuccessResponse<{ revoked_count: number }>>(
      "/users/me/sessions/logout-others",
      { method: "POST" }
    );
    return res.data.revoked_count;
  },

  async getReadiness(): Promise<ReadinessReport> {
    return request<ReadinessReport>("/ready", {}, false);
  },
};
