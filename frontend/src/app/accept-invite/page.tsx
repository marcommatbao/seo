"use client";

/** Nhận lời mời (SaaS Phase 4) — công khai: thành viên được mời đặt tên + mật khẩu. Câu chữ nháp — BA duyệt. */
import React, { useState } from "react";
import Link from "next/link";
import { Loader2 } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

export default function AcceptInvitePage() {
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    // token nằm trong #fragment (không đi vào log máy chủ / Referer); vẫn nhận ?token= cũ
    const token = new URLSearchParams(window.location.hash.slice(1)).get("token")
      || new URLSearchParams(window.location.search).get("token");
    if (!token) { setError("Thiếu đường dẫn lời mời — mở lại đường dẫn trong email."); return; }
    setBusy(true);
    setError(null);
    try {
      const res = await fetch(`${API}/api/v1/signup/accept-invite`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token, password, display_name: name }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        const d = data.detail;
        throw new Error(typeof d === "string" ? d : d?.message || "Lời mời không hợp lệ hoặc đã hết hạn");
      }
      setDone(true);
      window.history.replaceState(null, "", "/accept-invite");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không nhận được lời mời");
    } finally {
      setBusy(false);
    }
  };

  const input = "w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-teal-500";
  return (
    <div className="min-h-screen flex items-center justify-center p-4">
      <div className="w-full max-w-md bg-[#1A1D21] border border-gray-800 rounded-2xl p-6">
        {done ? (
          <div className="text-center">
            <p className="text-3xl">✅</p>
            <h1 className="text-lg font-semibold text-white mt-2">Đã nhận lời mời</h1>
            <Link href="/login" className="inline-block mt-4 px-4 py-2 rounded-lg bg-teal-500 text-gray-900 font-semibold">Đăng nhập</Link>
          </div>
        ) : (
          <form onSubmit={submit} className="space-y-4">
            <h1 className="text-lg font-semibold text-white">Tham gia GenSeo AI</h1>
            {error && <div className="bg-red-500/10 border border-red-500/30 rounded-lg p-3 text-sm text-red-300">{error}</div>}
            <div>
              <label className="text-xs text-gray-400">Tên hiển thị</label>
              <input className={input} required value={name} onChange={(e) => setName(e.target.value)} />
            </div>
            <div>
              <label className="text-xs text-gray-400">Mật khẩu</label>
              <input className={input} type="password" required minLength={8} autoComplete="new-password"
                value={password} onChange={(e) => setPassword(e.target.value)} />
            </div>
            <button disabled={busy} className="w-full py-2.5 rounded-lg bg-teal-500 text-gray-900 font-semibold disabled:opacity-50 flex items-center justify-center gap-2">
              {busy && <Loader2 size={15} className="animate-spin" />} Đặt mật khẩu và tham gia
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
