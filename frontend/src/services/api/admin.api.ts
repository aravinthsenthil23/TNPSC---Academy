import { request, toQueryString } from "@/services/api/http";
import type {
  AdminDashboardMetrics,
  AdminUserDetail,
  ApiSuccessResponse,
  AuditLogItem,
  PaginatedData,
  PreferredLanguage,
  TargetExamination,
  User,
} from "@/types";

export const adminApi = {
  async getAdminDashboard(): Promise<AdminDashboardMetrics> {
    const res = await request<ApiSuccessResponse<AdminDashboardMetrics>>("/admin/dashboard");
    return res.data;
  },

  async listUsers(params: {
    search?: string;
    status?: string;
    role?: string;
    target_examination_id?: string;
    registered_from?: string;
    registered_to?: string;
    sort_by?: string;
    sort_dir?: string;
    limit?: number;
    offset?: number;
  } = {}): Promise<PaginatedData<User>> {
    const res = await request<ApiSuccessResponse<PaginatedData<User>>>(
      `/admin/users${toQueryString(params)}`
    );
    return res.data;
  },

  async listPendingUsers(params: {
    search?: string;
    target_examination_id?: string;
    sort_by?: string;
    sort_dir?: string;
    limit?: number;
    offset?: number;
  } = {}): Promise<PaginatedData<User>> {
    const res = await request<ApiSuccessResponse<PaginatedData<User>>>(
      `/admin/users/pending${toQueryString(params)}`
    );
    return res.data;
  },

  async getAdminUserDetail(userId: string): Promise<AdminUserDetail> {
    const res = await request<ApiSuccessResponse<AdminUserDetail>>(`/admin/users/${userId}`);
    return res.data;
  },

  async updateAdminUser(
    userId: string,
    payload: {
      full_name?: string;
      district?: string;
      target_examination_id?: string;
      preferred_language?: PreferredLanguage;
      roles?: string[];
    }
  ): Promise<User> {
    const res = await request<ApiSuccessResponse<User>>(`/admin/users/${userId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async approveUser(userId: string, note?: string): Promise<User> {
    const res = await request<ApiSuccessResponse<User>>(`/admin/users/${userId}/approve`, {
      method: "POST",
      body: JSON.stringify({ note: note || null }),
    });
    return res.data;
  },

  async rejectUser(userId: string, reason: string): Promise<User> {
    const res = await request<ApiSuccessResponse<User>>(`/admin/users/${userId}/reject`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
    return res.data;
  },

  async bulkApproveUsers(userIds: string[]): Promise<{ approved_ids: string[]; skipped_ids: string[] }> {
    const res = await request<
      ApiSuccessResponse<{ approved_ids: string[]; skipped_ids: string[] }>
    >("/admin/users/bulk-approve", {
      method: "POST",
      body: JSON.stringify({ user_ids: userIds }),
    });
    return res.data;
  },

  async suspendUser(userId: string, reason: string): Promise<User> {
    const res = await request<ApiSuccessResponse<User>>(`/admin/users/${userId}/suspend`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
    return res.data;
  },

  async reactivateUser(userId: string): Promise<User> {
    const res = await request<ApiSuccessResponse<User>>(`/admin/users/${userId}/reactivate`, {
      method: "POST",
    });
    return res.data;
  },

  async revokeUserSession(userId: string, sessionId: string): Promise<void> {
    await request<ApiSuccessResponse<{ revoked: boolean }>>(
      `/admin/users/${userId}/sessions/${sessionId}`,
      { method: "DELETE" }
    );
  },

  async listUserActivity(userId: string): Promise<PaginatedData<AuditLogItem>> {
    const res = await request<ApiSuccessResponse<PaginatedData<AuditLogItem>>>(
      `/admin/users/${userId}/activity`
    );
    return res.data;
  },

  async listAuditLogs(
    params: { action?: string; limit?: number; offset?: number } = {}
  ): Promise<PaginatedData<AuditLogItem>> {
    const res = await request<ApiSuccessResponse<PaginatedData<AuditLogItem>>>(
      `/admin/audit-logs${toQueryString(params)}`
    );
    return res.data;
  },

  async createExamination(payload: {
    code: string;
    name_en: string;
    name_ta: string;
    description_en?: string;
    display_order?: number;
  }): Promise<TargetExamination> {
    const res = await request<ApiSuccessResponse<TargetExamination>>("/admin/examinations", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async getPlatformSetting(key: string): Promise<{ key: string; value: string }> {
    const res = await request<ApiSuccessResponse<{ key: string; value: string }>>(
      `/admin/settings/${key}`
    );
    return res.data;
  },

  async updatePlatformSetting(key: string, value: string): Promise<{ key: string; value: string }> {
    const res = await request<ApiSuccessResponse<{ key: string; value: string }>>(
      `/admin/settings/${key}`,
      { method: "PATCH", body: JSON.stringify({ value }) }
    );
    return res.data;
  },

  async adminEnterpriseExecutiveDashboard(): Promise<Record<string, unknown>> {
    return request("/admin/enterprise/executive-dashboard");
  },

  async adminEnterpriseRolesPermissions(): Promise<Array<Record<string, unknown>>> {
    return request("/admin/enterprise/roles-permissions");
  },

  async adminEnterpriseAuditLogs(): Promise<Array<Record<string, unknown>>> {
    return request("/admin/enterprise/audit-logs");
  },
};
