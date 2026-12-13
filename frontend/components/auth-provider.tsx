"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { useRouter } from "next/navigation";
import { api, getAccessToken, setAccessToken } from "@/lib/api";
import type { User } from "@/lib/types";

type AuthContextValue = {
  user: User | null;
  authenticated: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const router = useRouter();

  useEffect(() => {
    const expire = () => {
      setUser(null);
      setAccessToken(null);
      router.replace("/login");
    };
    window.addEventListener("auth:expired", expire);
    return () => window.removeEventListener("auth:expired", expire);
  }, [router]);

  const login = useCallback(async (email: string, password: string) => {
    const form = new URLSearchParams({ username: email, password });
    const token = await api<{ access_token: string }>("/auth/token", {
      method: "POST",
      body: form,
    });
    setAccessToken(token.access_token);
    try {
      const currentUser = await api<User>("/auth/me");
      setUser(currentUser);
    } catch (error) {
      setAccessToken(null);
      throw error;
    }
  }, []);

  const register = useCallback(async (email: string, password: string) => {
    await api<User>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
  }, []);

  const logout = useCallback(async () => {
    try {
      if (getAccessToken()) await api<void>("/auth/logout", { method: "POST" });
    } finally {
      setAccessToken(null);
      setUser(null);
      router.replace("/login");
    }
  }, [router]);

  const value = useMemo(
    () => ({
      user,
      authenticated: Boolean(user && getAccessToken()),
      login,
      register,
      logout,
    }),
    [user, login, register, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used within AuthProvider");
  return context;
}
