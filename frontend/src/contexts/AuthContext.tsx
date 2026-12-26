import { createContext, useContext, type ReactNode } from "react";

import type { AuthSessionPayload, PreferredLanguage, User } from "@/types";

/** Stable identity used by the single, shared learning workspace. */
export const WORKSPACE_USER_ID = "00000000-0000-4000-8000-000000000001";

const workspaceUser: User = {
  id: WORKSPACE_USER_ID,
  application_reference: null,
  full_name: "TNPSC Learner",
  email: "workspace@tnpsc.local",
  mobile_number: null,
  profile_photo_url: null,
  district: null,
  target_examination_id: null,
  target_examination: null,
  preferred_language: "en",
  account_status: "APPROVED",
  is_email_verified: true,
  email_verified_at: null,
  last_login_at: null,
  rejection_reason: null,
  mfa_enabled: false,
  notification_preferences: { email: false, in_app: true, security_alerts: false },
  roles: ["STUDENT"],
  permissions: ["student:learning", "student:mock_tests", "student:ai_copilot", "profile:manage_own"],
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

interface AuthContextValue {
  user: User;
  isLoading: false;
  login: (payload: {
    identifier: string;
    password: string;
    remember_me: boolean;
    mfa_code?: string;
  }) => Promise<AuthSessionPayload>;
  register: (payload: {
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
  }) => Promise<User>;
  refreshUser: () => Promise<User>;
  logout: () => Promise<void>;
}

const WorkspaceContext = createContext<AuthContextValue | undefined>(undefined);

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const removed = async (): Promise<never> => {
    throw new Error("Account authentication is not part of the single-workspace application.");
  };

  return (
    <WorkspaceContext.Provider
      value={{
        user: workspaceUser,
        isLoading: false,
        login: removed,
        register: removed,
        refreshUser: async () => workspaceUser,
        logout: async () => undefined,
      }}
    >
      {children}
    </WorkspaceContext.Provider>
  );
}

export function useWorkspace(): AuthContextValue {
  const ctx = useContext(WorkspaceContext);
  if (!ctx) throw new Error("useWorkspace must be used inside the workspace provider");
  return ctx;
}

// Compatibility for dormant account screens and their existing unit fixtures.
export const AuthProvider = WorkspaceProvider;
export const useAuth = useWorkspace;
