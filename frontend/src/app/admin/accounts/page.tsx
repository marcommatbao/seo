"use client";

/**
 * Console Mắt Bão › Tài khoản khách (SaaS Phase 4) — chỉ superadmin (backend kiểm + 2FA).
 * Không có đường nào xem khoá API / token Google của khách.
 * Mockup: screens/admin-accounts.html. Câu chữ nháp — BA duyệt.
 */
import React, { useCallback, useEffect, useState } from "react";
import { Building2, Loader2, AlertTriangle, Copy, Plus } from "lucide-react";
import { toast } from "sonner";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";
const authHeaders = () => ({ "Content-Type": "application/json", Authorization: `Bearer ${localStorage.getItem("access_token")}` });

interface Acc {
  id: number; name: string; status: string; plan_code: string; owner_email: string | null; owner_verified: boolean;
  trial_ends_at: string | null; paid_until: string | null; billing_ref: string | null;
  usage: { websites: number; members: number; google_connections: number };
}
const STATUS: Record<string, string> = { pending: "Chờ xác minh", trial: "Dùng thử", active: "Đã mua", suspended: "Tạm ngưng", closed: "Đã đóng" };

function errText(d: unknown) {
  if (typeof d === "string") return d;
  if (d && typeof d === "object" && "message" in d) return String((d as { message: unknown }).message);
  return "Thao tác thất bại";
}

export default function AdminAccountsPage() {
  const [rows, setRows] = useState<Acc[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState("");
  const [form, setForm] = useState({ name: "", owner_email: "", plan_code: "starter", status: "trial" });
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const res = await fetch(`${API}/api/v1/admin/accounts`, { headers: authHeaders() });
      const data = await res.json().catch(() => ({}));
      if (res.status === 403) throw new Error(errText(data.detail) || "Chỉ superadmin (phiên 2FA) xem được mục này");
      if (!res.ok) throw new Error("Không tải được danh sách tài khoản");
      setRows(data.accounts);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Không tải được");
    }
  }, []);
  useEffect(() => { load(); }, [load]);

  const call = async (key: string, url: string, method: string, body?: object) => {
    setBusy(key);
    try {
      const res = await fetch(url, { method, headers: authHeaders(), body: body ? JSON.stringify(body) : undefined });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(errText(data.detail));
      return data;
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Thao tác thất bại");
      return null;
    } finally {
      setBusy(null);
    }
  };

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    const data = await call("create", `${API}/api/v1/admin/accounts`, "POST", form);
    if (!data) return;
    if (data.owner_link) { navigator.clipboard.writeText(data.owner_link).catch(() => {}); toast.info("Chưa gửi được email — đã chép đường dẫn lời mời"); }
    else toast.success("Đã tạo và gửi email lời mời");
    setForm({ name: "", owner_email: "", plan_code: "starter", status: "trial" });
    load();
  };

  const patch = async (a: Acc, body: object, msg: string) => {
    if (await call(`p${a.id}`, `${API}/api/v1/admin/accounts/${a.id}`, "PATCH", body)) { toast.success(msg); load(); }
  };

  const copyOwnerLink = async (a: Acc) => {
    const data = await call(`l${a.id}`, `${API}/api/v1/admin/accounts/${a.id}/owner-link`, "POST");
    if (data?.link) { await navigator.clipboard.writeText(data.link).catch(() => {}); toast.success("Đã chép đường dẫn cho chủ tài khoản"); }
  };

  const input = "bg-[#111315] border border-gray-700 rounded-lg px-2 py-1.5 text-xs text-white focus:outline-none focus:border-teal-500";
  const shown = (rows || []).filter((r) => !filter || r.status === filter);
  return (
    <div className="min-h-screen bg-[#111315] text-gray-300 p-4 md:p-6">
      <div className="max-w-6xl mx-auto">
        <div className="flex items-center gap-3 mb-5">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-violet-600 to-indigo-600 flex items-center justify-center"><Building2 size={20} className="text-white" /></div>
          <div><h1 className="text-xl font-bold text-white">Tài khoản khách</h1><p className="text-xs text-gray-500">Chỉ Mắt Bão. Không xem được khoá API hay dữ liệu Google của khách.</p></div>
        </div>

        <form onSubmit={create} className="bg-[#1A1D21] border border-gray-800 rounded-2xl p-4 mb-4 flex flex-wrap gap-2 items-center">
          <input className={`${input} flex-1 min-w-[160px]`} required placeholder="Tên khách / công ty" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <input className={`${input} flex-1 min-w-[180px]`} required type="email" placeholder="Email chủ tài khoản" value={form.owner_email} onChange={(e) => setForm({ ...form, owner_email: e.target.value })} />
          <select className={input} value={form.plan_code} onChange={(e) => setForm({ ...form, plan_code: e.target.value })}><option value="starter">Starter</option><option value="agency">Agency</option></select>
          <select className={input} value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}><option value="trial">Dùng thử</option><option value="active">Đã mua</option></select>
          <button disabled={busy === "create"} className="text-xs px-3 py-1.5 rounded-lg bg-teal-500 text-gray-900 font-semibold flex items-center gap-1 disabled:opacity-50"><Plus size={12} /> Tạo + gửi lời mời</button>
        </form>

        <div className="flex gap-2 mb-3 text-xs">
          {["", "pending", "trial", "active", "suspended"].map((s) => (
            <button key={s} onClick={() => setFilter(s)} className={`px-3 py-1 rounded-full border ${filter === s ? "border-teal-500 text-teal-400" : "border-gray-700"}`}>{s ? STATUS[s] : "Tất cả"}</button>
          ))}
        </div>

        {error && <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-4 flex items-center gap-3"><AlertTriangle size={16} className="text-red-400" /><p className="text-sm text-red-300">{error}</p></div>}
        {!rows && !error && <div className="flex justify-center p-8"><Loader2 className="animate-spin text-teal-400" /></div>}
        {rows && (
          <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="text-gray-500 text-left"><tr>{["Khách", "Gói", "Trạng thái", "Website / TV / Google", "Hết hạn", ""].map((h) => <th key={h} className="p-3 font-medium">{h}</th>)}</tr></thead>
              <tbody className="divide-y divide-gray-800">
                {shown.map((a) => (
                  <tr key={a.id}>
                    <td className="p-3"><p className="text-white font-semibold">{a.name}</p><p className="text-gray-500">{a.owner_email || "—"} {a.owner_email && !a.owner_verified && <span className="text-amber-400">· chưa xác minh</span>}</p></td>
                    <td className="p-3">
                      <select className={input} value={a.plan_code} disabled={a.id === 1} onChange={(e) => patch(a, { plan_code: e.target.value }, "Đã đổi gói")}>
                        <option value="starter">Starter</option><option value="agency">Agency</option><option value="internal">Nội bộ</option>
                      </select>
                    </td>
                    <td className="p-3">{STATUS[a.status] || a.status}</td>
                    <td className="p-3">{a.usage.websites} / {a.usage.members} / {a.usage.google_connections}</td>
                    <td className="p-3">{a.status === "trial" ? (a.trial_ends_at ? new Date(a.trial_ends_at).toLocaleDateString("vi-VN") : "—") : (a.paid_until ? new Date(a.paid_until).toLocaleDateString("vi-VN") : "—")}</td>
                    <td className="p-3 whitespace-nowrap">
                      {a.id !== 1 && (a.status === "suspended"
                        ? <button onClick={() => patch(a, { status: "active" }, "Đã khôi phục")} className="px-2 py-1 rounded border border-gray-700 mr-1">Khôi phục</button>
                        : <button onClick={() => { if (window.confirm(`Tạm ngưng ${a.name}?`)) patch(a, { status: "suspended" }, "Đã tạm ngưng"); }} className="px-2 py-1 rounded border border-red-500/40 text-red-400 mr-1">Tạm ngưng</button>)}
                      {a.id !== 1 && a.status !== "active" && <button onClick={() => patch(a, { status: "active" }, "Đã kích hoạt gói")} className="px-2 py-1 rounded bg-teal-500 text-gray-900 font-semibold mr-1">Kích hoạt</button>}
                      {a.owner_email && !a.owner_verified && <button onClick={() => copyOwnerLink(a)} title="Chép đường dẫn xác minh / lời mời" className="p-1 rounded border border-gray-700"><Copy size={12} /></button>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
