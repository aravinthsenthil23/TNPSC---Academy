import type { ActiveSession, User } from "@/types/auth";
import type { DistributionPoint, TrendPoint } from "@/types/common";

export interface ApprovalHistoryItem {
  id: string;
  user_id: string;
  previous_status: string;
  new_status: string;
  action_by: string | null;
  reason: string | null;
  created_at: string;
}

export interface AuditLogItem {
  id: string;
  actor_user_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string;
  sanitized_metadata: Record<string, unknown> | null;
  created_at: string;
}

export interface AdminUserDetail {
  user: User;
  approval_history: ApprovalHistoryItem[];
  active_sessions: ActiveSession[];
}

export interface AdminDashboardMetrics {
  total_registered_users: number;
  pending_approvals: number;
  approved_students: number;
  rejected_registrations: number;
  suspended_users: number;
  active_sessions: number;
  todays_registrations: number;
  daily_registration_trends: TrendPoint[];
  weekly_registration_trends: TrendPoint[];
  monthly_registration_trends: TrendPoint[];
  status_distribution: DistributionPoint[];
  exam_preference_distribution: DistributionPoint[];
  language_preference_distribution: DistributionPoint[];
}
