"use client";

/**
 * Cài đặt › Kết nối Google (SaaS Phase 3)
 * Một lần "Kết nối Google" cấp quyền CHỈ ĐỌC cho cả Search Console và Analytics.
 * Mỗi website chọn kết nối + property GSC + property GA4.
 * Mockup: factory/genseo-saas/mockup/screens/set-google.html + ws-settings.html. Câu chữ nháp — BA duyệt.
 */
import React, { useCallback, useEffect, useRef, useState } from "react";
import { Link2, Loader2, AlertTriangle, CheckCircle2, RefreshCw, Unplug } from "lucide-react";
import { toast } from "sonner";

import { useAuth } from "@/hooks/useAuth";
import { loadGoogleWorkspaces, type Website } from "@/lib/googleSettingsWorkspaces";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";
const getToken = () => (typeof window !== "undefined" ? localStorage.getItem("access_token") : null);
const authHeaders = () => ({ "Content-Type": "application/json", Authorization: `Bearer ${getToken()}` });

interface Connection {
  id: number;
  google_email: string | null;
  google_name: string | null;
  status: "active" | "needs_reauth" | "revoked";
  last_error: string | null;
  has_gsc: boolean;
  has_ga4: boolean;
  websites: string[];
}
interface GscSite { site_url: string; permission: string }
interface Ga4Prop { property_id: string; display_name: string; account: string }

const REASON_TEXT: Record<string, string> = {
  invalid_state: "Phiên kết nối đã hết hạn hoặc không hợp lệ — vui lòng thử lại.",
  access_denied: "Bạn đã huỷ cấp quyền trên Google.",
  exchange_failed: "Không hoàn tất được kết nối với Google — vui lòng thử lại.",
  scope_denied: "Bạn chưa cấp quyền Search Console hoặc Analytics.",
  browser_mismatch: "Hãy hoàn tất kết nối trên đúng trình duyệt đã bấm “Kết nối Google”.",
  no_code: "Google không trả mã xác thực — vui lòng thử lại.",
  plan_limit: "Gói hiện tại đã đủ số tài khoản Google được kết nối — nâng gói hoặc ngắt một kết nối cũ.",
  server_config: "Máy chủ chưa sẵn sàng lưu kết nối an toàn — vui lòng liên hệ Mắt Bão.",
};

function errText(d: unknown): string {
  if (typeof d === "string") return d;
  if (d && typeof d === "object" && "message" in d) return String((d as { message: unknown }).message);
  return "Đã có lỗi xảy ra";
}

export default function GoogleConnectionsPage() {
  const { user, loading } = useAuth();
  const callbackShown = useRef(false);
  useEffect(() => {
    if (callbackShown.current || loading || !user) return;
    callbackShown.current = true;
    const q = new URLSearchParams(window.location.search);
    if (q.get("google") === "connected") {
      toast.success(q.get("missing") === "ga4"
        ? "Đã kết nối Google — chưa có quyền Analytics, báo cáo GA4 sẽ trống"
        : "Đã kết nối Google");
    } else if (q.get("google") === "error") {
      toast.error(REASON_TEXT[q.get("reason") || ""] || "Không kết nối được Google");
    }
  }, [loading, user]);
  if (loading) return <p role="status">Đang xác thực…</p>;
  if (!user) return <p>Vui lòng đăng nhập để quản lý kết nối Google.</p>;
  return <AuthenticatedGoogleSettings key={`${user.id}:${user.role}`} role={user.role} />;
}

function AuthenticatedGoogleSettings({ role }: { role: string }) {
  const [conns, setConns] = useState<Connection[]>([]);
  const [sites, setSites] = useState<Website[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const controller = useRef<AbortController | null>(null);
  const mounted = useRef(false);

  const load = useCallback(async () => {
    if (!mounted.current) return;
    controller.current?.abort();
    const current = new AbortController();
    controller.current = current;
    setLoading(true);
    setLoadError(null);
    try {
      const [c, websites] = await Promise.all([
        fetch(`${API}/api/v1/google/connections`, { headers: authHeaders(), signal: current.signal, cache: "no-store" }),
        loadGoogleWorkspaces(API, role, authHeaders(), current.signal),
      ]);
      if (!c.ok) throw new Error("Không tải được dữ liệu kết nối");
      const data = await c.json();
      current.signal.throwIfAborted();
      if (!Array.isArray(data?.connections)) throw new Error("Dữ liệu kết nối không hợp lệ");
      setConns(data.connections);
      setSites(websites);
    } catch (e) {
      if (current.signal.aborted) return;
      setLoadError(e instanceof Error ? e.message : "Không tải được dữ liệu");
    } finally {
      if (!current.signal.aborted) setLoading(false);
    }
  }, [role]);

  useEffect(() => {
    mounted.current = true;
    void load();
    return () => { mounted.current = false; controller.current?.abort(); };
  }, [load]);

  const connect = async (workspaceId?: number) => {
    setBusy("connect");
    try {
      const res = await fetch(`${API}/api/v1/google/oauth/start`, {
        method: "POST", headers: authHeaders(), credentials: "include",  // cookie gắn luồng với trình duyệt này
        body: JSON.stringify({ workspace_id: workspaceId ?? null, return_to: "/settings/google" }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || !data.auth_url) throw new Error(errText(data.detail));
      window.location.href = data.auth_url;
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Không bắt đầu được kết nối");
      setBusy(null);
    }
  };

  const disconnect = async (c: Connection) => {
    const list = c.websites.length ? `\nCác website sẽ ngừng cập nhật: ${c.websites.join(", ")}` : "";
    if (!window.confirm(`Ngắt kết nối ${c.google_email || "tài khoản Google"}?${list}\nDữ liệu đã lấy về vẫn được giữ.`)) return;
    setBusy(`del-${c.id}`);
    try {
      const res = await fetch(`${API}/api/v1/google/connections/${c.id}`, { method: "DELETE", headers: authHeaders() });
      if (!res.ok) throw new Error(errText((await res.json().catch(() => ({}))).detail));
      toast.success("Đã ngắt kết nối và thu hồi quyền phía Google");
      await load();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Không ngắt được kết nối");
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-4 md:p-6">
      <div className="max-w-4xl mx-auto">
        <div className="flex flex-wrap items-center gap-3 mb-5">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-teal-500 to-cyan-600 flex items-center justify-center">
            <Link2 size={20} className="text-white" />
          </div>
          <div className="flex-1 min-w-[200px]">
            <h1 className="text-xl font-bold text-white">Kết nối Google</h1>
            <p className="text-xs text-gray-500">Quyền chỉ đọc Search Console và Google Analytics. GenSeo AI không sửa gì trong tài khoản Google của bạn.</p>
          </div>
          <button onClick={() => connect()} disabled={busy === "connect"}
            className="text-sm px-4 py-2 rounded-lg bg-teal-500 text-gray-900 font-semibold hover:bg-teal-400 disabled:opacity-50 flex items-center gap-2">
            {busy === "connect" ? <Loader2 size={14} className="animate-spin" /> : <span className="bg-white text-[#4285f4] rounded px-1 font-bold">G</span>}
            Kết nối tài khoản Google
          </button>
        </div>

        {loading && <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl p-5 space-y-3">
          {[0, 1].map((i) => <div key={i} className="h-4 rounded bg-gray-800 animate-pulse" style={{ width: `${75 - i * 20}%` }} />)}
        </div>}

        {!loading && loadError && (
          <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-4 flex items-center gap-3">
            <AlertTriangle size={18} className="text-red-400 shrink-0" />
            <p className="text-sm text-red-300 flex-1">{loadError}</p>
            <button onClick={() => void load()} className="text-xs px-3 py-1.5 rounded-lg border border-gray-700 hover:bg-gray-800">Thử lại</button>
          </div>
        )}

        {!loading && !loadError && (
          <>
            {conns.length === 0 ? (
              <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl p-8 text-center">
                <Link2 size={28} className="mx-auto text-gray-600 mb-2" />
                <p className="text-sm text-white font-semibold">Chưa kết nối tài khoản Google nào</p>
                <p className="text-xs text-gray-500 mt-1">Báo cáo Search Console và GA4 sẽ trống cho tới khi kết nối.</p>
              </div>
            ) : (
              <div className="space-y-3">
                {conns.map((c) => (
                  <div key={c.id} className={`bg-[#1A1D21] border rounded-2xl p-4 ${c.status === "needs_reauth" ? "border-amber-500/40" : "border-gray-800"}`}>
                    <div className="flex flex-wrap items-center gap-3">
                      <div className="flex-1 min-w-[200px]">
                        <p className="text-sm font-semibold text-white">{c.google_email || "Tài khoản Google (chuyển từ bản cũ)"}</p>
                        <p className="text-[11px] text-gray-500">Website đang dùng: {c.websites.length ? c.websites.join(", ") : "—"}</p>
                      </div>
                      {c.status === "active"
                        ? <span className="text-[11px] px-2 py-0.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 text-emerald-400 flex items-center gap-1"><CheckCircle2 size={11} /> Hoạt động</span>
                        : <span className="text-[11px] px-2 py-0.5 rounded-full border border-amber-500/30 bg-amber-500/10 text-amber-400">⚠ Cần kết nối lại</span>}
                      <span className={`text-[11px] px-2 py-0.5 rounded-full border ${c.has_gsc ? "border-emerald-500/30 text-emerald-400" : "border-gray-700 text-gray-500"}`}>Search Console {c.has_gsc ? "✓" : "✕"}</span>
                      <span className={`text-[11px] px-2 py-0.5 rounded-full border ${c.has_ga4 ? "border-emerald-500/30 text-emerald-400" : "border-gray-700 text-gray-500"}`}>Analytics {c.has_ga4 ? "✓" : "✕"}</span>
                    </div>
                    {(c.status !== "active" || !c.has_ga4) && (
                      <p className="mt-2 text-[11px] text-amber-400/80">
                        {c.status !== "active" ? (c.last_error || "Google đã thu hồi quyền — dữ liệu đang dừng cập nhật.") : "Chưa cấp quyền Google Analytics — báo cáo GA4 sẽ trống."}
                      </p>
                    )}
                    <div className="mt-3 flex gap-2">
                      {(c.status !== "active" || !c.has_ga4 || !c.has_gsc) && (
                        <button onClick={() => connect()} className="text-xs px-3 py-1.5 rounded-lg bg-teal-500 text-gray-900 font-semibold hover:bg-teal-400 flex items-center gap-1"><RefreshCw size={12} /> Kết nối lại</button>
                      )}
                      <button onClick={() => disconnect(c)} disabled={busy === `del-${c.id}`}
                        className="text-xs px-3 py-1.5 rounded-lg border border-gray-700 hover:bg-red-500/10 text-red-400 flex items-center gap-1 disabled:opacity-50">
                        <Unplug size={12} /> Ngắt kết nối
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}

            <h2 className="text-sm font-semibold text-white mt-8 mb-3">Website dùng kết nối nào</h2>
            <p className="text-xs text-gray-500 mb-3">Gán kết nối Google chỉ đọc không kích hoạt website và không cấp quyền xuất bản bài viết.</p>
            <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl divide-y divide-gray-800">
              {sites.length === 0 && <p className="p-4 text-xs text-gray-500">Chưa có website nào.</p>}
              {sites.map((w) => <WebsiteBinding key={w.id} site={w} conns={conns.filter((c) => c.status === "active")} onSaved={load} />)}
            </div>
          </>
        )}
      </div>
    </div>
  );
}

function WebsiteBinding({ site, conns, onSaved }: { site: Website; conns: Connection[]; onSaved: () => void }) {
  const [connId, setConnId] = useState<number | "">(site.google_connection_id ?? "");
  const [gsc, setGsc] = useState(site.gsc_property || "");
  const [ga4, setGa4] = useState(site.ga4_property_id || "");
  const [gscList, setGscList] = useState<GscSite[] | null>(null);
  const [ga4List, setGa4List] = useState<Ga4Prop[] | null>(null);
  const [loadingProps, setLoadingProps] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!connId) { setGscList(null); setGa4List(null); return; }
    const request = new AbortController();
    setLoadingProps(true);
    (async () => {
      const conn = conns.find((c) => c.id === connId);
      const [g, a] = await Promise.all([
        fetch(`${API}/api/v1/google/connections/${connId}/gsc-sites`, { headers: authHeaders(), signal: request.signal }),
        conn?.has_ga4 ? fetch(`${API}/api/v1/google/connections/${connId}/ga4-properties`, { headers: authHeaders(), signal: request.signal }) : Promise.resolve(null),
      ]);
      const gscSites = g.ok ? (await g.json()).sites || [] : [];
      const ga4Properties = a && a.ok ? (await a.json()).properties || [] : null;
      if (request.signal.aborted) return;
      setGscList(gscSites);
      setGa4List(ga4Properties);
      setLoadingProps(false);
    })().catch(() => { if (!request.signal.aborted) { setGscList([]); setLoadingProps(false); } });
    return () => { request.abort(); };
  }, [connId, conns]);

  const save = async () => {
    setSaving(true);
    try {
      const res = await fetch(`${API}/api/v1/google/workspaces/${site.id}`, {
        method: "PUT", headers: authHeaders(),
        body: JSON.stringify({ connection_id: connId || null, gsc_property: gsc || null, ga4_property_id: ga4 || null }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(errText(data.detail));
      toast.success(`Đã lưu kết nối cho ${site.name}`);
      onSaved();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Không lưu được");
    } finally {
      setSaving(false);
    }
  };

  const sel = "bg-[#111315] border border-gray-700 rounded-lg px-2 py-1.5 text-xs text-white focus:outline-none focus:border-teal-500 min-w-[160px] flex-1";
  return (
    <div className="p-4">
      <p className="text-sm text-white font-semibold">{site.name} {site.is_active === false && <span className="text-[11px] text-amber-400 font-normal">Chưa kích hoạt</span>} <span className="text-[11px] text-gray-500 font-normal">{site.site_url}</span></p>
      <div className="mt-2 flex flex-wrap gap-2 items-center">
        <select className={sel} value={connId} onChange={(e) => { setConnId(e.target.value ? Number(e.target.value) : ""); setGsc(""); setGa4(""); }}>
          <option value="">— Chưa chọn kết nối —</option>
          {conns.map((c) => <option key={c.id} value={c.id}>{c.google_email || `Kết nối #${c.id}`}</option>)}
        </select>
        <select className={sel} value={gsc} onChange={(e) => setGsc(e.target.value)} disabled={!connId || loadingProps}>
          <option value="">{loadingProps ? "Đang tải…" : "— Property Search Console —"}</option>
          {site.gsc_property && !gscList?.some((s) => s.site_url === site.gsc_property) && <option value={site.gsc_property}>{site.gsc_property}</option>}
          {(gscList || []).map((s) => <option key={s.site_url} value={s.site_url}>{s.site_url}</option>)}
        </select>
        <select className={sel} value={ga4} onChange={(e) => setGa4(e.target.value)} disabled={!connId || loadingProps || ga4List === null}>
          <option value="">{ga4List === null && connId ? "Chưa có quyền GA4" : "— Property GA4 (không bắt buộc) —"}</option>
          {(ga4List || []).map((p) => <option key={p.property_id} value={p.property_id}>{p.display_name} ({p.property_id})</option>)}
        </select>
        <button onClick={save} disabled={saving}
          className="text-xs px-3 py-1.5 rounded-lg bg-teal-500 text-gray-900 font-semibold hover:bg-teal-400 disabled:opacity-50">
          {saving ? "Đang lưu…" : "Lưu"}
        </button>
      </div>
      {connId && gscList && gscList.length === 0 && !loadingProps && (
        <p className="mt-2 text-[11px] text-amber-400/80">Tài khoản Google này chưa có quyền trên Search Console của website nào. Thêm property trong Search Console rồi tải lại trang.</p>
      )}
    </div>
  );
}
