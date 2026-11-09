"use client";

/**
 * Cài đặt › Gói & hạn mức (SaaS Phase 4) + mời thành viên.
 * Mockup: screens/plan.html + members.html. Câu chữ nháp — BA duyệt.
 */
import React, { useCallback, useEffect, useState } from "react";
import { ClipboardList, Loader2, AlertTriangle, UserPlus } from "lucide-react";
import { toast } from "sonner";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";
const authHeaders = () => ({ "Content-Type": "application/json", Authorization: `Bearer ${localStorage.getItem("access_token")}` });

interface Metric { used: number | null; limit: number | null }
interface AccountInfo {
  name: string; status: string; plan_code: string; plan_name: string;
  trial_ends_at: string | null; paid_until: string | null; metrics: Record<string, Metric>;
}

const METRIC_LABEL: Record<string, string> = {
  websites: "Website", tracked_keywords: "Từ khoá theo dõi", members: "Thành viên",
  google_connections: "Tài khoản Google kết nối", audit_schedules: "Lịch quét tự động",
};
const STATUS_LABEL: Record<string, string> = { trial: "Dùng thử", active: "Đang hoạt động", suspended: "Tạm ngưng", pending: "Chờ xác minh" };

function fmt(d: string | null) { return d ? new Date(d).toLocaleDateString("vi-VN") : "—"; }

export default function PlanPage() {
  const [acc, setAcc] = useState<AccountInfo | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [invite, setInvite] = useState({ email: "", role: "editor" });
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    try {
      const res = await fetch(`${API}/api/v1/account`, { headers: authHeaders() });
      if (!res.ok) throw new Error("Không tải được thông tin gói");
      setAcc(await res.json());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Không tải được thông tin gói");
    }
  }, []);
  useEffect(() => { load(); }, [load]);

  const sendInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await fetch(`${API}/api/v1/account/members/invite`, {
        method: "POST", headers: authHeaders(), body: JSON.stringify({ ...invite, workspace_ids: [] }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        const d = data.detail;
        throw new Error(typeof d === "string" ? d : d?.message || "Không gửi được lời mời");
      }
      if (data.email_sent) toast.success(`Đã gửi lời mời tới ${data.email}`);
      else toast.warning("Đã tạo thành viên nhưng chưa gửi được email lời mời — liên hệ Mắt Bão để gửi lại");
      setInvite({ email: "", role: "editor" });
      load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không gửi được lời mời");
    } finally {
      setBusy(false);
    }
  };

  const input = "bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-teal-500";
  return (
    <div className="min-h-screen bg-[#111315] text-gray-300 p-4 md:p-6">
      <div className="max-w-3xl mx-auto">
        <div className="flex items-center gap-3 mb-5">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-teal-500 to-cyan-600 flex items-center justify-center"><ClipboardList size={20} className="text-white" /></div>
          <div><h1 className="text-xl font-bold text-white">Gói & hạn mức</h1><p className="text-xs text-gray-500">Chi phí AI/API tính vào khoá của bạn, không nằm trong hạn mức gói.</p></div>
        </div>

        {error && <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-4 flex items-center gap-3"><AlertTriangle size={16} className="text-red-400" /><p className="text-sm text-red-300 flex-1">{error}</p><button onClick={load} className="text-xs px-3 py-1.5 rounded-lg border border-gray-700">Thử lại</button></div>}
        {!acc && !error && <div className="flex justify-center p-8"><Loader2 className="animate-spin text-teal-400" /></div>}

        {acc && (
          <>
            <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl p-5 mb-4 flex flex-wrap gap-4 items-center justify-between">
              <div>
                <p className="text-xs text-gray-500">{acc.name}</p>
                <p className="text-lg font-bold text-white">{acc.plan_name} <span className="text-xs font-normal px-2 py-0.5 rounded-full border border-gray-700 ml-1">{STATUS_LABEL[acc.status] || acc.status}</span></p>
                <p className="text-xs text-gray-500 mt-1">
                  {acc.status === "trial" && `Dùng thử tới ${fmt(acc.trial_ends_at)}`}
                  {acc.status === "active" && (acc.paid_until ? `Gia hạn tiếp theo: ${fmt(acc.paid_until)}` : "Không giới hạn thời gian")}
                </p>
              </div>
              <a href="mailto:support@matbao.com" className="text-sm px-4 py-2 rounded-lg bg-teal-500 text-gray-900 font-semibold">Mua / nâng gói</a>
            </div>

            <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl p-5 space-y-4">
              {Object.entries(acc.metrics).map(([k, m]) => {
                const pct = m.limit ? Math.min(100, Math.round(((m.used || 0) / m.limit) * 100)) : 0;
                const color = pct >= 100 ? "bg-red-500" : pct >= 85 ? "bg-amber-500" : "bg-teal-500";
                return (
                  <div key={k}>
                    <div className="flex justify-between text-sm"><span>{METRIC_LABEL[k] || k}</span><span className="text-gray-400">{m.used ?? "—"} / {m.limit ?? "không giới hạn"}</span></div>
                    {m.limit !== null && <div className="h-1.5 bg-gray-800 rounded-full mt-1"><div className={`h-1.5 rounded-full ${color}`} style={{ width: `${pct}%` }} /></div>}
                  </div>
                );
              })}
            </div>

            <h2 className="text-sm font-semibold text-white mt-8 mb-3">Mời thành viên</h2>
            <form onSubmit={sendInvite} className="bg-[#1A1D21] border border-gray-800 rounded-2xl p-5 flex flex-wrap gap-2">
              <input className={`${input} flex-1 min-w-[200px]`} type="email" required placeholder="ten@congty.vn"
                value={invite.email} onChange={(e) => setInvite({ ...invite, email: e.target.value })} />
              <select className={input} value={invite.role} onChange={(e) => setInvite({ ...invite, role: e.target.value })}>
                <option value="editor">Biên tập</option><option value="viewer">Chỉ xem</option><option value="admin">Quản trị viên</option>
              </select>
              <button disabled={busy} className="text-sm px-4 py-2 rounded-lg bg-teal-500 text-gray-900 font-semibold disabled:opacity-50 flex items-center gap-1"><UserPlus size={14} /> Gửi lời mời</button>
            </form>
            <p className="text-[11px] text-gray-500 mt-2">Quản lý quyền chi tiết theo website ở mục User Management.</p>
          </>
        )}
      </div>
    </div>
  );
}
