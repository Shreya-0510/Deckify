import { createContext, useContext, useEffect, useMemo, useState } from "react";

import { clearStoredToken, getStoredToken, setStoredToken } from "@/lib/auth-token";

export type AuthUser = {
  id: number;
  email: string;
  role: "admin" | "user";
  provider?: string | null;
  firstName?: string;
  lastName?: string;
  profileImageUrl?: string;
};

type AuthContextValue = {
  user: AuthUser | null;
  token: string | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  isAdmin: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string) => Promise<void>;
  logout: () => void;
  loginWithGoogle: () => void;
};

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

const API_BASE = "/api/v1/auth";
const GOOGLE_LOGIN_URL = "http://localhost:8000/api/v1/auth/oauth/google/login";

async function fetchMe(token: string): Promise<AuthUser> {
  const response = await fetch(`${API_BASE}/me`, {
    headers: {
      Authorization: `Bearer ${token}`,
    },
  });

  if (!response.ok) {
    throw new Error("Unauthorized");
  }

  return response.json();
}

function normalizeUser(user: AuthUser): AuthUser {
  if (user.firstName) {
    return user;
  }

  const fallbackName = user.email.split("@")[0] || "User";
  return {
    ...user,
    role: user.role || "user",
    firstName: fallbackName,
  };
}

function decodeRoleFromToken(token: string): "admin" | "user" | null {
  try {
    const payloadSegment = token.split(".")[1];
    if (!payloadSegment) return null;

    const base64 = payloadSegment.replace(/-/g, "+").replace(/_/g, "/");
    const padded = base64.padEnd(Math.ceil(base64.length / 4) * 4, "=");
    const json = window.atob(padded);
    const payload = JSON.parse(json) as { role?: string };

    if (payload.role === "admin") return "admin";
    if (payload.role === "user") return "user";
    return null;
  } catch {
    return null;
  }
}

function applyRoleFallback(user: AuthUser, token: string): AuthUser {
  if (user.role === "admin" || user.role === "user") {
    return user;
  }
  const roleFromToken = decodeRoleFromToken(token) || "user";
  return {
    ...user,
    role: roleFromToken,
  };
}

async function authRequest(path: string, body: { email: string; password: string }) {
  const response = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || payload.message || "Authentication failed");
  }

  return payload as { access_token: string; user: AuthUser };
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    const hydrate = async () => {
      setIsLoading(true);

      let nextToken = getStoredToken();
      const params = new URLSearchParams(window.location.search);
      const oauthToken = params.get("token");

      if (oauthToken) {
        setStoredToken(oauthToken);
        nextToken = oauthToken;

        params.delete("token");
        const query = params.toString();
        const cleanUrl = `${window.location.pathname}${query ? `?${query}` : ""}`;
        window.history.replaceState({}, "", cleanUrl);
      }

      if (!nextToken) {
        setToken(null);
        setUser(null);
        setIsLoading(false);
        return;
      }

      try {
        const me = await fetchMe(nextToken);
        setToken(nextToken);
        setUser(normalizeUser(applyRoleFallback(me, nextToken)));
      } catch {
        clearStoredToken();
        setToken(null);
        setUser(null);
      } finally {
        setIsLoading(false);
      }
    };

    hydrate();
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      token,
      isLoading,
      isAuthenticated: !!user && !!token,
      isAdmin: user?.role === "admin",
      login: async (email: string, password: string) => {
        const payload = await authRequest("/login", { email, password });
        setStoredToken(payload.access_token);
        setToken(payload.access_token);
        setUser(normalizeUser(applyRoleFallback(payload.user, payload.access_token)));
      },
      register: async (email: string, password: string) => {
        const payload = await authRequest("/register", { email, password });
        setStoredToken(payload.access_token);
        setToken(payload.access_token);
        setUser(normalizeUser(applyRoleFallback(payload.user, payload.access_token)));
      },
      logout: () => {
        clearStoredToken();
        setToken(null);
        setUser(null);
      },
      loginWithGoogle: () => {
        window.location.href = GOOGLE_LOGIN_URL;
      },
    }),
    [user, token, isLoading],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuthContext() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuthContext must be used inside AuthProvider");
  }
  return context;
}
