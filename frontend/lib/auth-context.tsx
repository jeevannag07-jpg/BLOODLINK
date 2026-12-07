"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import {
  ApiClientError,
  getCurrentUser,
  loginUser,
  type TokenResponse,
  type UserLoginPayload,
  type UserResponse,
} from "@/lib/api";

const TOKEN_STORAGE_KEY = "bloodlink_access_token";

interface AuthContextValue {
  user: UserResponse | null;
  token: string | null;
  loading: boolean;
  error: string | null;
  login: (payload: UserLoginPayload) => Promise<TokenResponse>;
  logout: () => void;
  refreshUser: () => Promise<UserResponse | null>;
  clearError: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function getHomeRouteForRole(role: string): string {
  switch (role) {
    case "DONOR":
      return "/donor";
    case "HOSPITAL_STAFF":
      return "/staff/dashboard";
    case "ADMIN":
      return "/shortage";
    case "PATIENT":
    default:
      return "/search";
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserResponse | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const storedToken =
      typeof window !== "undefined"
        ? window.localStorage.getItem(TOKEN_STORAGE_KEY)
        : null;

    if (!storedToken) {
      Promise.resolve().then(() => setLoading(false));
      return;
    }

    const controller = new AbortController();
    getCurrentUser(storedToken, controller.signal)
      .then((me) => {
        setToken(storedToken);
        setUser(me);
        setError(null);
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        if (typeof window !== "undefined") {
          window.localStorage.removeItem(TOKEN_STORAGE_KEY);
        }
        setToken(null);
        setUser(null);
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });

    return () => controller.abort();
  }, []);

  const login = useCallback(async (payload: UserLoginPayload) => {
    setError(null);
    try {
      const result = await loginUser(payload);
      if (typeof window !== "undefined") {
        window.localStorage.setItem(TOKEN_STORAGE_KEY, result.access_token);
      }
      setToken(result.access_token);
      setUser(result.user);
      return result;
    } catch (err: unknown) {
      const message =
        err instanceof ApiClientError
          ? err.message
          : "Authentication failed. Please try again.";
      setError(message);
      throw err;
    }
  }, []);

  const logout = useCallback(() => {
    if (typeof window !== "undefined") {
      window.localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
    setToken(null);
    setUser(null);
    setError(null);
  }, []);

  const refreshUser = useCallback(async () => {
    const activeToken =
      token ??
      (typeof window !== "undefined"
        ? window.localStorage.getItem(TOKEN_STORAGE_KEY)
        : null);
    if (!activeToken) {
      setUser(null);
      return null;
    }
    try {
      const me = await getCurrentUser(activeToken);
      setToken(activeToken);
      setUser(me);
      return me;
    } catch {
      logout();
      return null;
    }
  }, [token, logout]);

  const clearError = useCallback(() => setError(null), []);

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        loading,
        error,
        login,
        logout,
        refreshUser,
        clearError,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside an AuthProvider");
  }
  return ctx;
}
