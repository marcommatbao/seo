"use client";

/**
 * Xác minh email + đặt mật khẩu (SaaS Phase 4) — công khai.
 * Link trong email: /verify-email#token=… (fragment: không đi vào log máy chủ / Referer).
 * KHÔNG tự gọi API khi mở trang — trình quét link của hộp thư không "tiêu" mất link;
 * người dùng đặt mật khẩu rồi bấm. Không có token → form gửi lại email.
 * Mockup: screens/verify-email.html. Câu chữ nháp — BA duyệt.
 */
import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Loader2 } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

type State = "resend" | "set_password" | "ok" | "expired" | "resent";

function readToken(): string | null {
  return new URLSearchParams(window.location.hash.slice(1)).get("token")
    || new URLSearchParams(window.location.search).get("token");
}

export default function VerifyEmailPage() {
  const [state, setState] = useState<State>("resend");
  const [token, setToken] = useState<string | null>(null);
  const [password, setPassword] = useState("");
  const [trialEnds, setTrialEnds] = useState<string | null>(null);
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const t = readToken();
    if (!t) return;
    setToken(t);
    setState("set_password");
    window.history.replaceState(null, "", "/verify-email");  // gỡ token khỏi thanh địa chỉ / lịch sử
  }, []);

  const verify = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await fetch(`${API}/api/v1/signup/verify`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token, password }),
      });
      const data = await res.json().catch(() => ({}));
      if (res.status === 422) { setError("Mật khẩu cần ít nhất 8 ký tự (tối đa 72 byte)."); return; }
      if (!res.ok) { setState("expired"); return; }
      setTrialEnds(data.trial_ends_at);
      setState("ok");
    } catch {
      setError("Không kết nối được máy chủ, vui lòng thử lại");
    } finally {
      setBusy(false);
    }
  };

  const resend = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      await fetch(`${API}/api/v1/signup/resend`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email }),
      });
    } finally {
      setBusy(false);
      setState("resent");
    }
  };

  const card = "bg-[#1A1D21] border border-gray-800 rounded-2xl p-6 text-center";
  const input = "mt-4 w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-teal-500";
  return (
    <div className="min-h-screen flex items-center justify-center p-4">
      <div className="w-full max-w-md">
        {state === "set_password" && (
          <form onSubmit={verify} className={card}>
            <p className="text-3xl">🔐</p>
            <h1 className="text-lg font-semibold text-white mt-2">Đặt mật khẩu để bắt đầu dùng thử</h1>
            <p className="text-sm text-gray-400 mt-2">Ít nhất 8 ký tự, tối đa 72 byte (khoảng 24–72 ký tự tuỳ dấu tiếng Việt).</p>
            {error && <p className="mt-3 text-sm text-red-300">{error}</p>}
            <input type="password" required minLength={8} autoComplete="new-password" value={password}
              onChange={(e) => setPassword(e.target.value)} placeholder="Mật khẩu mới" className={input} />
            <button disabled={busy} className="mt-3 w-full py-2 rounded-lg bg-teal-500 text-gray-900 font-semibold disabled:opacity-50 flex items-center justify-center gap-2">
              {busy && <Loader2 size={14} className="animate-spin" />} Xác minh và bắt đầu
            </button>
          </form>
        )}
        {state === "ok" && (
          <div className={card}>
            <p className="text-3xl">🎉</p>
            <h1 className="text-lg font-semibold text-white mt-2">Email đã được xác minh</h1>
            {trialEnds && <p className="text-sm text-gray-400 mt-2">Dùng thử có hiệu lực tới <b className="text-gray-200">{new Date(trialEnds).toLocaleDateString("vi-VN")}</b>.</p>}
            <Link href="/login?next=/onboarding" className="inline-block mt-4 px-4 py-2 rounded-lg bg-teal-500 text-gray-900 font-semibold">Đăng nhập để bắt đầu</Link>
          </div>
        )}
        {(state === "resend" || state === "expired") && (
          <form onSubmit={resend} className={card}>
            <p className="text-3xl">{state === "expired" ? "⌛" : "📧"}</p>
            <h1 className="text-lg font-semibold text-white mt-2">{state === "expired" ? "Đường dẫn đã hết hạn hoặc đã được dùng" : "Gửi lại email xác minh"}</h1>
            <p className="text-sm text-gray-400 mt-2">Nhập email đã đăng ký để nhận đường dẫn mới (hiệu lực 72 giờ).</p>
            <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="ban@congty.vn" className={input} />
            <button disabled={busy} className="mt-3 w-full py-2 rounded-lg bg-teal-500 text-gray-900 font-semibold disabled:opacity-50">Gửi lại</button>
          </form>
        )}
        {state === "resent" && (
          <div className={card}>
            <p className="text-3xl">✅</p>
            <h1 className="text-lg font-semibold text-white mt-2">Đã gửi yêu cầu</h1>
            <p className="text-sm text-gray-400 mt-2">Nếu email này đang chờ xác minh, đường dẫn mới đã được gửi vào hộp thư.</p>
          </div>
        )}
      </div>
    </div>
  );
}
