"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";

const API = process.env.NEXT_PUBLIC_API_URL
  ?? "";

export interface User {
  id: number;
  email: string;
  display_name: string;
  role: string;
  avatar_url?: string;
}

/** ?next= chỉ được là đường dẫn CÙNG trang (phân giải thật bằng URL — chặn //evil, /\tab/evil…). */
function safeNext(next: string | null): string {
  if (!next) return "/dashboard";
  try {
    const u = new URL(next, window.location.origin);
    if (u.origin !== window.location.origin || !/^\/[A-Za-z0-9_-]/.test(u.pathname)) return "/dashboard";
    return u.pathname + u.search;
  } catch {
    return "/dashboard";
  }
}

export function useAuth() {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const router = useRouter();

  useEffect(() => {
    // Check localStorage on mount
    const token = localStorage.getItem("access_token");
    const storedUser = localStorage.getItem("user");
    if (token && storedUser) {
      try {
        setUser(JSON.parse(storedUser));
      } catch {
        localStorage.removeItem("user");
      }
    }
    setLoading(false);
    if (!token) return;

    // localStorage alone only proves a token was stored once, never that it is
    // still valid — an expired token left the app looking logged in while every
    // API call quietly 401'd. Revalidate in the background so the session state
    // matches the server. Kept off the loading path to avoid a spinner on each
    // navigation; a network blip leaves the optimistic session untouched.
    let cancelled = false;
    (async () => {
      try {
        const res = await fetch(`${API}/api/v1/auth/me`);
        if (cancelled) return;
        if (res.status === 423) {
          // SaaS Phase 4: chưa xác minh email / tài khoản tạm ngưng → trang giải thích
          const body = await res.json().catch(() => ({}));
          const code = body?.detail?.code || "ACCOUNT_SUSPENDED";
          if (!window.location.pathname.startsWith("/account-status")) {
            window.location.href = `/account-status?code=${encodeURIComponent(code)}`;
          }
          return;
        }
        if (res.status === 401 || res.status === 403) {
          localStorage.removeItem("access_token");
          localStorage.removeItem("user");
          setUser(null);
        } else if (res.ok) {
          const fresh = await res.json();
          if (cancelled) return;
          setUser(fresh);
          localStorage.setItem("user", JSON.stringify(fresh));
        }
      } catch {
        /* offline / transient — keep the stored session */
      }
    })();
    return () => { cancelled = true; };
  }, []);

  const login = (token: string, userData: User) => {
    localStorage.setItem("access_token", token);
    localStorage.setItem("user", JSON.stringify(userData));
    setUser(userData);
    // ?next=/duong-dan-noi-bo (vd sau khi xác minh email → /onboarding). Chỉ đường dẫn nội bộ.
    router.push(safeNext(new URLSearchParams(window.location.search).get("next")));
  };

  const logout = () => {
    localStorage.removeItem("access_token");
    localStorage.removeItem("user");
    setUser(null);
    router.push("/login");
  };

  const getToken = () => localStorage.getItem("access_token");

  return { user, loading, login, logout, getToken };
}
