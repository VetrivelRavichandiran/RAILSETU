"use client";

import {
  useState, useEffect, useCallback, createContext, useContext, ReactNode,
} from "react";
import { useRouter } from "next/navigation";

export interface User {
  id: number;
  email: string;
  username: string;
  full_name: string | null;
  role: string;
  is_active: boolean;
  created_at: string;
  last_login: string | null;
}

interface StoredAuth {
  user: User;
  access_token: string;
  refresh_token?: string;
}

export interface RegisterResult {
  email: string;
  username: string;
  verification_required: boolean;
  message: string;
  delivery: "email" | "console" | "failed" | "none";
  dev_code?: string | null;
}

export class AuthError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "AuthError";
    this.status = status;
  }
}

export interface MessageResult {
  message: string;
  delivery: string;
  dev_code?: string | null;
}

interface AuthContextType {
  user: User | null;
  token: string | null;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, username: string, password: string, full_name?: string) => Promise<RegisterResult>;
  verifyEmail: (email: string, code: string) => Promise<void>;
  resendCode: (email: string) => Promise<RegisterResult>;
  forgotPassword: (email: string) => Promise<MessageResult>;
  resetPassword: (email: string, code: string, newPassword: string) => Promise<MessageResult>;
  logout: () => Promise<void>;
  isLoading: boolean;
}

const STORAGE_KEY = "railsetu_auth";
const AuthContext = createContext<AuthContextType | null>(null);

async function readError(res: Response, fallback: string): Promise<string> {
  try {
    const data = await res.json();
    if (typeof data.detail === "string") return data.detail;
    if (Array.isArray(data.detail) && data.detail[0]?.msg) return data.detail[0].msg;
  } catch {
    // response had no JSON body
  }
  return fallback;
}

function accessTokenExpiresSoon(token: string): boolean {
  try {
    const payload = JSON.parse(atob(token.split(".")[1]));
    // Refresh one minute before expiry.
    return typeof payload.exp === "number" && payload.exp * 1000 - Date.now() < 60_000;
  } catch {
    return true;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [refreshToken, setRefreshToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const router = useRouter();

  const persist = useCallback((next: StoredAuth | null) => {
    if (next) localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    else localStorage.removeItem(STORAGE_KEY);
  }, []);

  const applySession = useCallback(
    (data: StoredAuth) => {
      setUser(data.user);
      setToken(data.access_token);
      setRefreshToken(data.refresh_token ?? null);
      persist(data);
    },
    [persist]
  );

  const clearSession = useCallback(() => {
    setUser(null);
    setToken(null);
    setRefreshToken(null);
    persist(null);
  }, [persist]);

  const rotate = useCallback(async (): Promise<string | null> => {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (!stored) return null;
    let refresh: string | undefined;
    try {
      refresh = JSON.parse(stored).refresh_token;
    } catch {
      clearSession();
      return null;
    }
    if (!refresh) return null;
    let res: Response;
    try {
      res = await fetch("/api/v1/auth/refresh", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refresh }),
      });
    } catch {
      // Network hiccup: keep the stored session and try again later.
      return null;
    }
    if (res.status === 401 || res.status === 403) {
      clearSession();
      return null;
    }
    if (!res.ok) return null;
    const data = await res.json();
    applySession(data);
    return data.access_token ?? null;
  }, [applySession, clearSession]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      const stored = localStorage.getItem(STORAGE_KEY);
      if (!stored) {
        setIsLoading(false);
        return;
      }
      try {
        const parsed: StoredAuth = JSON.parse(stored);
        setUser(parsed.user);
        setToken(parsed.access_token);
        setRefreshToken(parsed.refresh_token ?? null);
        if (accessTokenExpiresSoon(parsed.access_token)) {
          await rotate();
        }
      } catch {
        clearSession();
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [rotate, clearSession]);

  // Keep other tabs in step with sign-in and sign-out.
  useEffect(() => {
    const onStorage = (event: StorageEvent) => {
      if (event.key !== STORAGE_KEY) return;
      if (!event.newValue) {
        setUser(null);
        setToken(null);
        setRefreshToken(null);
        return;
      }
      try {
        const parsed: StoredAuth = JSON.parse(event.newValue);
        setUser(parsed.user);
        setToken(parsed.access_token);
        setRefreshToken(parsed.refresh_token ?? null);
      } catch {
        // ignore a broken value
      }
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  // Access tokens last 15 minutes. Keep the session alive in the background.
  useEffect(() => {
    if (!token) return;
    const id = setInterval(() => {
      if (accessTokenExpiresSoon(token)) void rotate();
    }, 60_000);
    return () => clearInterval(id);
  }, [token, rotate]);

  const login = async (email: string, password: string) => {
    const res = await fetch("/api/v1/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });
    if (!res.ok) {
      throw new AuthError(await readError(res, "Login failed."), res.status);
    }
    applySession(await res.json());
    router.push("/passenger");
  };

  const register = async (
    email: string, username: string, password: string, full_name?: string
  ): Promise<RegisterResult> => {
    const res = await fetch("/api/v1/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, username, password, full_name }),
    });
    if (!res.ok) {
      throw new AuthError(await readError(res, "Registration failed."), res.status);
    }
    return res.json();
  };

  const verifyEmail = async (email: string, code: string) => {
    const res = await fetch("/api/v1/auth/verify-email", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, code }),
    });
    if (!res.ok) {
      throw new AuthError(await readError(res, "Verification failed."), res.status);
    }
    applySession(await res.json());
    router.push("/passenger");
  };

  const resendCode = async (email: string): Promise<RegisterResult> => {
    const res = await fetch("/api/v1/auth/resend-verification", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email }),
    });
    if (!res.ok) {
      throw new AuthError(await readError(res, "Could not resend the code."), res.status);
    }
    return res.json();
  };

  const forgotPassword = async (email: string): Promise<MessageResult> => {
    const res = await fetch("/api/v1/auth/forgot-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email }),
    });
    if (!res.ok) {
      throw new AuthError(await readError(res, "Could not send the reset code."), res.status);
    }
    return res.json();
  };

  const resetPassword = async (
    email: string, code: string, newPassword: string
  ): Promise<MessageResult> => {
    const res = await fetch("/api/v1/auth/reset-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, code, new_password: newPassword }),
    });
    if (!res.ok) {
      throw new AuthError(await readError(res, "Could not reset the password."), res.status);
    }
    return res.json();
  };

  const logout = async () => {
    if (refreshToken) {
      try {
        await fetch("/api/v1/auth/logout", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ refresh_token: refreshToken }),
        });
      } catch {
        // local session is cleared even if the server call fails
      }
    }
    clearSession();
    router.push("/");
  };

  return (
    <AuthContext.Provider
      value={{
        user, token, login, register, verifyEmail, resendCode,
        forgotPassword, resetPassword, logout, isLoading,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
