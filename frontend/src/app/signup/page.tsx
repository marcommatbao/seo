"use client";

/**
 * Đăng ký dùng thử (SaaS Phase 4) — công khai.
 * Mockup: factory/genseo-saas/mockup/screens/signup.html. Câu chữ nháp — BA duyệt.
 */
import React, { useState } from "react";
import Link from "next/link";
import { Loader2, Zap } from "lucide-react";
import { IS_TEMPLATE } from "@/lib/deployMode";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

function errText(d: unknown): string {
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return "Thông tin chưa hợp lệ — kiểm tra lại email và tên công ty";
  if (d && typeof d === "object" && "message" in d) return String((d as { message: unknown }).message);
  return "Không đăng ký được, vui lòng thử lại";
}

export default function SignupPage() {
  // Bản template (khách tự cài): không có đăng ký công khai — người quản trị tạo thành viên
  if (IS_TEMPLATE) {
    return (
      <div className="min-h-screen flex items-center justify-center p-4">
        <div className="w-full max-w-md bg-[#1A1D21] border border-gray-800 rounded-2xl p-6 text-center">
          <h1 className="text-lg font-semibold text-white">Bản cài này không mở đăng ký</h1>
          <p className="text-sm text-gray-400 mt-2">Liên hệ người quản trị của tổ chức để được mời tham gia.</p>
          <Link href="/login" className="inline-block mt-4 px-4 py-2 rounded-lg bg-teal-500 text-gray-900 font-semibold">Đăng nhập</Link>
        </div>
      </div>
    );
  }
  return <SignupForm />;
}

function SignupForm() {
  // Không hỏi mật khẩu ở đây: người mở link xác minh trong hộp thư mới đặt mật khẩu
  // (kẻ xấu đăng ký bằng email người khác sẽ không bao giờ biết mật khẩu).
  const [form, setForm] = useState({ email: "", company: "", plan_code: "starter", accept_terms: false });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await fetch(`${API}/api/v1/signup`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(form),
      });
      const data = await res.json().catch(() => ({}));
      if (res.status === 429) throw new Error("Bạn thử đăng ký quá nhiều lần. Vui lòng thử lại sau.");
      if (!res.ok) throw new Error(errText(data.detail));
      setDone(form.email);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không đăng ký được");
    } finally {
      setBusy(false);
    }
  };

  const input = "w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-teal-500";
  return (
    <div className="min-h-screen flex items-center justify-center p-4">
      <div className="w-full max-w-md">
        <div className="text-center mb-6">
          <div className="w-12 h-12 mx-auto rounded-xl bg-gradient-to-br from-teal-400 to-sky-500 flex items-center justify-center mb-3">
            <Zap size={22} className="text-gray-900" />
          </div>
          <h1 className="text-2xl font-bold text-white">Dùng thử GenSeo AI 14 ngày</h1>
          <p className="text-xs text-gray-500 mt-1">Không cần thẻ thanh toán</p>
        </div>

        {done ? (
          <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl p-6 text-center">
            <p className="text-3xl mb-2">📧</p>
            <h2 className="text-lg font-semibold text-white">Kiểm tra hộp thư của bạn</h2>
            <p className="text-sm text-gray-400 mt-2">Nếu email <b className="text-gray-200">{done}</b> hợp lệ, chúng tôi đã gửi đường dẫn xác minh (hiệu lực 72 giờ). Mở đường dẫn để đặt mật khẩu. Không thấy thư? Xem thư mục Spam.</p>
            <Link href="/verify-email" className="inline-block mt-4 text-xs text-teal-400 underline">Gửi lại email xác minh</Link>
          </div>
        ) : (
          <form onSubmit={submit} className="bg-[#1A1D21] border border-gray-800 rounded-2xl p-6 space-y-4">
            {error && <div className="bg-red-500/10 border border-red-500/30 rounded-lg p-3 text-sm text-red-300">{error}</div>}
            <div>
              <label className="text-xs text-gray-400">Email công việc</label>
              <input className={input} type="email" required autoComplete="email" placeholder="ban@congty.vn"
                value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
            </div>
            <div>
              <label className="text-xs text-gray-400">Tên công ty / thương hiệu</label>
              <input className={input} required minLength={2} placeholder="Công ty ABC"
                value={form.company} onChange={(e) => setForm({ ...form, company: e.target.value })} />
            </div>
            <div>
              <label className="text-xs text-gray-400">Gói muốn dùng thử</label>
              <select className={input} value={form.plan_code} onChange={(e) => setForm({ ...form, plan_code: e.target.value })}>
                <option value="starter">Starter — doanh nghiệp (1–3 website)</option>
                <option value="agency">Agency — nhiều website</option>
              </select>
            </div>
            <label className="flex gap-2 items-start text-xs text-gray-400">
              <input type="checkbox" required className="mt-0.5" checked={form.accept_terms}
                onChange={(e) => setForm({ ...form, accept_terms: e.target.checked })} />
              <span>Tôi đồng ý với Điều khoản dịch vụ và Chính sách bảo mật của GenSeo AI</span>
            </label>
            <button type="submit" disabled={busy}
              className="w-full py-2.5 rounded-lg bg-teal-500 text-gray-900 font-semibold hover:bg-teal-400 disabled:opacity-50 flex items-center justify-center gap-2">
              {busy && <Loader2 size={15} className="animate-spin" />} Tạo tài khoản dùng thử
            </button>
            <p className="text-center text-xs text-gray-500">Đã có tài khoản? <Link href="/login" className="text-teal-400 underline">Đăng nhập</Link></p>
          </form>
        )}
      </div>
    </div>
  );
}
