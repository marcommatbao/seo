"use client";

/**
 * Bắt đầu sử dụng (SaaS Phase 4): 1. Thêm website → 2. Kết nối Google → 3. Khoá API.
 * Mockup: screens/ob-website.html, ob-google.html, ob-keys.html. Câu chữ nháp — BA duyệt.
 */
import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";
const authHeaders = () => ({ "Content-Type": "application/json", Authorization: `Bearer ${localStorage.getItem("access_token")}` });

function errText(d: unknown) {
  if (typeof d === "string") return d;
  if (d && typeof d === "object" && "message" in d) return String((d as { message: unknown }).message);
  return "Thao tác thất bại";
}

const STEPS = ["Thêm website", "Kết nối Google", "Khoá API"];

export default function OnboardingPage() {
  const [step, setStep] = useState(1);
  const [wsId, setWsId] = useState<number | null>(null);
  const [site, setSite] = useState({ site_url: "", name: "", platform_type: "wordpress" });
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const q = new URLSearchParams(window.location.search);
    const s = Number(q.get("step"));
    const w = Number(q.get("ws"));
    if (w) setWsId(w);
    if (s >= 1 && s <= 3) setStep(s);
    if (q.get("google") === "connected") toast.success(q.get("missing") === "ga4" ? "Đã kết nối Google (chưa có quyền Analytics)" : "Đã kết nối Google");
    if (q.get("google") === "error") toast.error("Chưa kết nối được Google — bạn có thể thử lại hoặc bỏ qua");
  }, []);

  const addWebsite = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      let url = site.site_url.trim();
      if (!/^https?:\/\//i.test(url)) url = `https://${url}`;
      const res = await fetch(`${API}/api/v1/workspaces/`, {
        method: "POST", headers: authHeaders(),
        body: JSON.stringify({ name: site.name.trim() || new URL(url).hostname, site_url: url, platform_type: site.platform_type }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(errText(data.detail));
      setWsId(data.id);
      setStep(2);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không thêm được website");
    } finally {
      setBusy(false);
    }
  };

  const connectGoogle = async () => {
    setBusy(true);
    try {
      const res = await fetch(`${API}/api/v1/google/oauth/start`, {
        method: "POST", headers: authHeaders(), credentials: "include",
        body: JSON.stringify({ workspace_id: wsId, return_to: `/onboarding?step=3&ws=${wsId ?? ""}` }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || !data.auth_url) throw new Error(errText(data.detail));
      window.location.href = data.auth_url;
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không bắt đầu được kết nối Google");
      setBusy(false);
    }
  };

  const input = "w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-teal-500";
  return (
    <div className="min-h-screen bg-[#111315] text-gray-300 p-4 md:p-6">
      <div className="max-w-2xl mx-auto">
        <div className="flex gap-2 mb-6">
          {STEPS.map((t, i) => (
            <div key={t} className={`flex-1 p-2.5 rounded-lg border text-xs ${i + 1 === step ? "border-teal-500/50 bg-teal-500/10 text-teal-300" : i + 1 < step ? "border-emerald-500/30 text-emerald-400" : "border-gray-800 text-gray-500"}`}>
              {i + 1 < step ? "✓ " : ""}{i + 1}. {t}
            </div>
          ))}
        </div>

        {step === 1 && (
          <form onSubmit={addWebsite} className="bg-[#1A1D21] border border-gray-800 rounded-2xl p-5 space-y-4">
            <div><h1 className="text-lg font-bold text-white">Website bạn muốn tối ưu SEO</h1><p className="text-xs text-gray-500">Có thể thêm website khác sau.</p></div>
            <div><label className="text-xs text-gray-400">Địa chỉ website</label><input className={input} required placeholder="congty.vn" value={site.site_url} onChange={(e) => setSite({ ...site, site_url: e.target.value })} /></div>
            <div><label className="text-xs text-gray-400">Tên hiển thị</label><input className={input} placeholder="Website Công ty ABC" value={site.name} onChange={(e) => setSite({ ...site, name: e.target.value })} /></div>
            <div><label className="text-xs text-gray-400">Nền tảng</label>
              <select className={input} value={site.platform_type} onChange={(e) => setSite({ ...site, platform_type: e.target.value })}><option value="wordpress">WordPress</option><option value="nextjs">Nền tảng khác / tự viết</option></select></div>
            <div className="flex justify-end"><button disabled={busy} className="px-4 py-2 rounded-lg bg-teal-500 text-gray-900 font-semibold disabled:opacity-50 flex items-center gap-2">{busy && <Loader2 size={14} className="animate-spin" />}Tiếp tục</button></div>
          </form>
        )}

        {step === 2 && (
          <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl p-5 space-y-4">
            <div><h1 className="text-lg font-bold text-white">Kết nối Google</h1><p className="text-xs text-gray-500">Một lần kết nối dùng cho cả Search Console và Google Analytics 4 — chỉ đọc, GenSeo AI không sửa gì trong tài khoản Google của bạn.</p></div>
            <button onClick={connectGoogle} disabled={busy} className="w-full py-2.5 rounded-lg bg-teal-500 text-gray-900 font-semibold disabled:opacity-50 flex items-center justify-center gap-2">
              {busy ? <Loader2 size={14} className="animate-spin" /> : <span className="bg-white text-[#4285f4] rounded px-1 font-bold">G</span>} Kết nối với Google
            </button>
            <div className="flex justify-between text-xs"><button onClick={() => setStep(1)} className="text-gray-500">← Quay lại</button><button onClick={() => setStep(3)} className="text-gray-400 underline">Bỏ qua, kết nối sau</button></div>
          </div>
        )}

        {step === 3 && (
          <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl p-5 space-y-4">
            <div><h1 className="text-lg font-bold text-white">Khoá API của bạn</h1><p className="text-xs text-gray-500">GenSeo AI dùng khoá của chính bạn (Google Gemini cho các tính năng AI; DataForSEO, PageSpeed… tuỳ chọn). Khoá được mã hoá và không hiển thị lại.</p></div>
            <Link href="/settings/api-keys" className="block text-center py-2.5 rounded-lg bg-teal-500 text-gray-900 font-semibold">Nhập khoá API</Link>
            <div className="flex justify-between text-xs"><Link href="/settings/google" className="text-gray-500">Xem kết nối Google</Link><Link href="/dashboard" className="text-gray-400 underline">Bỏ qua, vào Dashboard</Link></div>
          </div>
        )}
      </div>
    </div>
  );
}
