"use client";

/**
 * Cài đặt › Khoá API (SaaS Phase 2)
 * Khách tự nhập khoá cho từng nhà cung cấp; GenSeo AI kiểm tra thật rồi lưu mã hoá.
 * Khoá KHÔNG BAO GIỜ được trả lại — chỉ hiện 4 ký tự cuối (fingerprint).
 * Mockup: factory/genseo-saas/mockup/screens/set-keys.html. Câu chữ là bản nháp — BA duyệt.
 */
import { IS_TEMPLATE } from "@/lib/deployMode";
import React, { useEffect, useState } from "react";
import { KeyRound, Loader2, Check, X, AlertTriangle, RefreshCw, Trash2 } from "lucide-react";
import { toast } from "sonner";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";
const getToken = () => (typeof window !== "undefined" ? localStorage.getItem("access_token") : null);
const authHeaders = () => ({ "Content-Type": "application/json", Authorization: `Bearer ${getToken()}` });

interface ProviderRow {
  provider: string;
  label: string;
  used_by: string;
  fields: string[];            // ["secret"] hoặc ["login","password"] / ["email","key"]
  configured: boolean;
  fingerprint: string | null;
  status: "valid" | "invalid" | "quota_exceeded" | "unverified" | null;
  last_verified_at: string | null;
  last_error: string | null;
  source: "tenant" | "platform" | null;
}

const FIELD_LABEL: Record<string, string> = {
  secret: "Khoá API", login: "Login", password: "Password", email: "Email", key: "Khoá API",
};

function errorText(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (detail && typeof detail === "object" && "message" in detail) return String((detail as { message: unknown }).message);
  return "Không lưu được khoá";
}

function StatusChip({ row }: { row: ProviderRow }) {
  if (!row.configured) {
    return row.source === "platform"
      ? <span className="text-[11px] px-2 py-0.5 rounded-full border border-gray-700 text-gray-400">{IS_TEMPLATE ? "Dùng khoá cấu hình máy chủ" : "Dùng khoá Mắt Bão"}</span>
      : <span className="text-[11px] px-2 py-0.5 rounded-full border border-gray-700 text-gray-500">Chưa nhập</span>;
  }
  const map = {
    valid: ["border-emerald-500/30 bg-emerald-500/10 text-emerald-400", "✓ Hợp lệ"],
    invalid: ["border-red-500/30 bg-red-500/10 text-red-400", "✕ Không hợp lệ"],
    quota_exceeded: ["border-amber-500/30 bg-amber-500/10 text-amber-400", "⚠ Hết hạn mức/số dư"],
    unverified: ["border-gray-600 text-gray-400", "Đã lưu — chưa kiểm tra được"],
  } as const;
  const [cls, text] = map[row.status || "unverified"];
  return <span className={`text-[11px] px-2 py-0.5 rounded-full border ${cls}`}>{text}</span>;
}

export default function ApiKeysPage() {
  const [rows, setRows] = useState<ProviderRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [editing, setEditing] = useState<string | null>(null);
  const [form, setForm] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const res = await fetch(`${API}/api/v1/account/credentials`, { headers: authHeaders() });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(res.status === 403 ? "Chỉ Quản trị viên của tài khoản xem được mục này" : errorText(data.detail));
      setRows(data.providers || []);
    } catch (e) {
      setLoadError(e instanceof Error ? e.message : "Không tải được danh sách khoá");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const save = async (row: ProviderRow) => {
    setBusy(row.provider);
    try {
      const body = row.fields.length === 1 && row.fields[0] === "secret" ? { secret: form.secret } : form;
      const res = await fetch(`${API}/api/v1/account/credentials/${row.provider}`, {
        method: "PUT", headers: authHeaders(), body: JSON.stringify(body),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(errorText(data.detail));
      toast.success(data.status === "valid" ? `Đã lưu — khoá ${row.label} hợp lệ` : `Đã lưu khoá ${row.label}`);
      setEditing(null);
      setForm({});
      await load();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Không lưu được khoá");
    } finally {
      setBusy(null);
    }
  };

  const recheck = async (row: ProviderRow) => {
    setBusy(row.provider);
    try {
      const res = await fetch(`${API}/api/v1/account/credentials/${row.provider}/verify`, { method: "POST", headers: authHeaders() });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(errorText(data.detail));
      toast.info(`${row.label}: ${data.status === "valid" ? "hợp lệ" : data.last_error || data.status}`);
      await load();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Không kiểm tra được");
    } finally {
      setBusy(null);
    }
  };

  const remove = async (row: ProviderRow) => {
    if (!window.confirm(`Xoá khoá ${row.label}? Các tính năng dùng khoá này sẽ chuyển sang "chưa cấu hình".`)) return;
    setBusy(row.provider);
    try {
      const res = await fetch(`${API}/api/v1/account/credentials/${row.provider}`, { method: "DELETE", headers: authHeaders() });
      if (!res.ok) throw new Error("Không xoá được khoá");
      toast.success(`Đã xoá khoá ${row.label}`);
      await load();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Không xoá được khoá");
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-4 md:p-6">
      <div className="max-w-4xl mx-auto">
        <div className="flex items-center gap-3 mb-2">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-teal-500 to-cyan-600 flex items-center justify-center">
            <KeyRound size={20} className="text-white" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white">Khoá API</h1>
            <p className="text-xs text-gray-500">
              GenSeo AI dùng khoá của chính bạn — chi phí do nhà cung cấp tính vào tài khoản của bạn.
              Khoá được mã hoá; sau khi lưu chỉ hiện 4 ký tự cuối.
            </p>
          </div>
        </div>

        {loading && (
          <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl p-5 mt-5 space-y-3">
            {[0, 1, 2].map((i) => <div key={i} className="h-4 rounded bg-gray-800 animate-pulse" style={{ width: `${80 - i * 15}%` }} />)}
          </div>
        )}

        {!loading && loadError && (
          <div className="mt-5 bg-red-500/10 border border-red-500/30 rounded-xl p-4 flex items-center gap-3">
            <AlertTriangle size={18} className="text-red-400 shrink-0" />
            <p className="text-sm text-red-300 flex-1">{loadError}</p>
            <button onClick={load} className="text-xs px-3 py-1.5 rounded-lg border border-gray-700 hover:bg-gray-800">Thử lại</button>
          </div>
        )}

        {!loading && !loadError && (
          <div className="mt-5 bg-[#1A1D21] border border-gray-800 rounded-2xl divide-y divide-gray-800">
            {rows.map((row) => (
              <div key={row.provider} id={row.provider} className="p-4">
                <div className="flex flex-wrap items-center gap-3">
                  <div className="flex-1 min-w-[200px]">
                    <p className="text-sm font-semibold text-white">{row.label}</p>
                    <p className="text-[11px] text-gray-500">{row.used_by}</p>
                  </div>
                  <span className="text-xs font-mono text-gray-400 w-28">{row.fingerprint ? `••••${row.fingerprint.split("·")[0]}` : "—"}</span>
                  <StatusChip row={row} />
                  <div className="flex gap-2">
                    {busy === row.provider ? <Loader2 size={16} className="animate-spin text-teal-400" /> : (
                      <>
                        <button onClick={() => { setEditing(editing === row.provider ? null : row.provider); setForm({}); }}
                          className={`text-xs px-3 py-1.5 rounded-lg ${row.configured ? "border border-gray-700 hover:bg-gray-800" : "bg-teal-500 text-gray-900 font-semibold hover:bg-teal-400"}`}>
                          {row.configured ? "Thay" : "Nhập"}
                        </button>
                        {row.configured && (
                          <>
                            <button onClick={() => recheck(row)} title="Kiểm tra lại" className="text-xs p-1.5 rounded-lg border border-gray-700 hover:bg-gray-800"><RefreshCw size={13} /></button>
                            <button onClick={() => remove(row)} title="Xoá khoá" className="text-xs p-1.5 rounded-lg border border-gray-700 hover:bg-red-500/10 text-red-400"><Trash2 size={13} /></button>
                          </>
                        )}
                      </>
                    )}
                  </div>
                </div>
                {row.last_error && row.configured && (
                  <p className="mt-2 text-[11px] text-amber-400/80">{row.last_error}</p>
                )}
                {editing === row.provider && (
                  <form onSubmit={(e) => { e.preventDefault(); save(row); }} className="mt-3 flex flex-wrap gap-2 items-center">
                    {row.fields.map((f) => (
                      <input key={f} required type={f === "login" || f === "email" ? "text" : "password"}
                        autoComplete="off" placeholder={FIELD_LABEL[f] || f}
                        value={form[f] || ""} onChange={(e) => setForm({ ...form, [f]: e.target.value })}
                        className="flex-1 min-w-[180px] bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-teal-500" />
                    ))}
                    <button type="submit" className="text-xs px-3 py-2 rounded-lg bg-teal-500 text-gray-900 font-semibold hover:bg-teal-400 flex items-center gap-1">
                      <Check size={13} /> Lưu và kiểm tra
                    </button>
                    <button type="button" onClick={() => { setEditing(null); setForm({}); }} className="text-xs px-3 py-2 rounded-lg border border-gray-700 hover:bg-gray-800 flex items-center gap-1">
                      <X size={13} /> Huỷ
                    </button>
                  </form>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
