import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";

import { apiClient } from "@/lib/api-client";
import type { AuthSessionPayload, PreferredLanguage, User } from "@/types";

interface AuthContextValue {
  user: User | null;
  isLoading: boolean;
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
  refreshUser: () => Promise<User | null>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  const hydrateSession = useCallback(async () => {
    setIsLoading(true);
    try {
      const currentUser = await apiClient.getMe();
      setUser(currentUser);
    } catch {
      setUser(null);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void hydrateSession();
  }, [hydrateSession]);

  const login = useCallback(
    async (payload: {
      identifier: string;
      password: string;
      remember_me: boolean;
      mfa_code?: string;
    }): Promise<AuthSessionPayload> => {
      const result = await apiClient.login(payload);
      setUser(result.user);
      return result;
    },
    []
  );

  const register = useCallback(
    async (payload: {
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
    }): Promise<User> => {
      const created = await apiClient.register(payload);
      return created;
    },
    []
  );

  const refreshUser = useCallback(async (): Promise<User | null> => {
    try {
      const latest = await apiClient.getMe();
      setUser(latest);
      return latest;
    } catch {
      setUser(null);
      return null;
    }
  }, []);

  const logout = useCallback(async () => {
    try {
      await apiClient.logout();
    } catch {
      // Clear local user state even if session already expired
    } finally {
      setUser(null);
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        isLoading,
        login,
        register,
        refreshUser,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
