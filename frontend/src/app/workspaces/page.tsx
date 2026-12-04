"use client";

import { useAuth, type User } from "@/hooks/useAuth";

import React, { useState, useEffect, useCallback, useRef } from "react";
import {
 Building2,
 Plus,
 Settings,
 BarChart3,
 Globe,
 Plug,
 CheckCircle,
 AlertCircle,
 Loader2,
 X,
 Send,
 ExternalLink,
 Wifi,
} from "lucide-react";

import { useWorkspaceStore } from "@/store/workspaceStore";
import { publishingText as copy, publicationLabel, supportsPublicationGuard, canChangeWorkspace, canSubmitAction, matchesAction, confirmationPhrase, performWorkspaceAction, readWorkspace, type WorkspaceAction, type PublicationWorkspace } from "@/lib/workspacePublishing";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "";

interface Workspace {
 id: number;
 name: string;
 site_url: string;
 platform_type: string;
 public_url_pattern: string | null;
 wp_api_url: string | null;
 nextjs_api_url: string | null;
 nextjs_configured: boolean;
 news_api_url: string | null;
 news_configured: boolean;
 news_default_machuyenmuc: number | null;
 news_default_servicetype: number | null;
 wp_username: string | null;
 wp_connected: boolean;
 wp_app_password_set: boolean;
 cms_username: string | null;
 cms_password_set: boolean;
 cms_default_category_id: string | null;
 seo_plugin: string;
 gsc_property: string | null;
 niche: string | null;
 language: string;
 timezone: string;
 brand_colors: string | null;
 telegram_configured: boolean;
 nano_banana_configured: boolean;
 monthly_target: number;
 published_count: number;
 pending_count: number;
 avg_seo_score: number;
 is_active: boolean;
 publishing_enabled?: boolean | null;
 anomaly_click_drop_threshold: number | null;
 anomaly_position_drop_threshold: number | null;
 anomaly_ctr_drop_threshold: number | null;
 anomaly_impression_drop_threshold: number | null;
 anomaly_notify_telegram: boolean;
 serp_alert_notify_telegram: boolean;
 geo_scan_enabled: boolean;
}

interface Dashboard {
 total_workspaces: number;
 active_workspaces: number;
 total_published_month: number;
 total_pending: number;
 workspaces: Workspace[];
}

export default function WorkspacesPage() {
 const { user, loading: authLoading } = useAuth();
 return <WorkspaceManagement key={`${user?.id ?? ""}:${user?.role ?? ""}:${authLoading}`} user={user} authLoading={authLoading} />;
}

function WorkspaceManagement({ user, authLoading }: { user: User | null; authLoading: boolean }) {
 const canManageInactive = user?.role === "admin" || user?.role === "superadmin";
 const [statusFilter, setStatusFilter] = useState<"all" | "active" | "inactive">("all");
 const requestSequence = useRef(0);
 const [loadError, setLoadError] = useState(false);
 const [dashboard, setDashboard] = useState<Dashboard | null>(null);
 const [loading, setLoading] = useState(true);
 const [showModal, setShowModal] = useState(false);
 const [editingWs, setEditingWs] = useState<Workspace | null>(null);
 const [testingId, setTestingId] = useState<number | null>(null);
 const [testResult, setTestResult] = useState<any>(null);

 const [action, setAction] = useState<WorkspaceAction | null>(null);
 const [siteConfirmation, setSiteConfirmation] = useState("");
 const [phrase, setPhrase] = useState("");
 const [actionPhase, setActionPhase] = useState<"ready" | "pending" | "unknown" | "observed">("ready");
 const [actionMessage, setActionMessage] = useState("");
 const [observed, setObserved] = useState<PublicationWorkspace | null>(null);
 const actionBusy = useRef(false);
 const actionController = useRef<AbortController | null>(null);
 const dialogRef = useRef<HTMLDialogElement | null>(null);
 const identity = `${user?.id ?? ""}:${user?.role ?? ""}`;
 const currentIdentity = useRef(identity);
 useEffect(() => { currentIdentity.current = identity; }, [identity]);
 useEffect(() => {
  const sequence = requestSequence;
  return () => { actionController.current?.abort(); sequence.current++; };
 }, []);
 useEffect(() => {
  if (action && !dialogRef.current?.open) dialogRef.current?.showModal();
 }, [action]);
 const openAction = (ws: Workspace, kind: WorkspaceAction["kind"]) => {
  if (actionBusy.current || actionPhase === "unknown") return;
  setAction({workspace: {...ws}, kind, enabled: kind === "activation" ? !ws.is_active : ws.publishing_enabled === false});
  setSiteConfirmation(""); setPhrase(""); setActionMessage(""); setObserved(null); setActionPhase("ready");
 };

 // Form state
 const [form, setForm] = useState({
 name: "", site_url: "",
 platform_type: "wordpress",
 public_url_pattern: "", wp_api_url: "",
 nextjs_api_url: "", nextjs_api_key: "",
 cms_username: "", cms_password: "", cms_default_category_id: "",
 news_api_url: "", news_api_key: "",
 news_default_machuyenmuc: "", news_default_servicetype: "",
 wp_username: "", wp_app_password: "",
 seo_plugin: "rankmath", gsc_property: "", niche: "", language: "vi",
 timezone: "Asia/Ho_Chi_Minh", brand_colors: "",
 telegram_bot_token: "", telegram_chat_id: "",
 nano_banana_api_key: "", nano_banana_project_id: "",
 monthly_target: 20,
 anomaly_click_drop_threshold: "",
 anomaly_position_drop_threshold: "",
 anomaly_ctr_drop_threshold: "",
 anomaly_impression_drop_threshold: "",
 anomaly_notify_telegram: false,
 serp_alert_notify_telegram: false,
 geo_scan_enabled: false,
 });

 const fetchDashboard = useCallback(async () => {
 const requestId = ++requestSequence.current;
 if (authLoading || !user) { setDashboard(null); setLoading(false); return; }
 setLoadError(false);
 try {
 const res = await fetch(`${API_BASE}/api/v1/workspaces/${canManageInactive ? "?include_inactive=true" : ""}`);
 if (!res.ok) throw new Error("Workspace list unavailable");
 const data = await res.json();
 if (requestId === requestSequence.current) setDashboard(data);
 } catch (e) { if (requestId === requestSequence.current) { setDashboard(null); setLoadError(true); } console.error(e); }
 finally { if (requestId === requestSequence.current) setLoading(false); }
 }, [authLoading, user, canManageInactive]);

 useEffect(() => { fetchDashboard(); }, [fetchDashboard]);

  const UNCHANGED_SENTINEL = "__UNCHANGED__";


 const handleSave = async () => {
  if (!form.name || !form.site_url) {
    alert("Vui lòng nhập Tên site và Site URL");
    return;
  }
  
  const method = editingWs ? "PATCH" : "POST";
  const url = editingWs ? `${API_BASE}/api/v1/workspaces/${editingWs.id}` : `${API_BASE}/api/v1/workspaces/`;
  const body: any = {};
  Object.entries(form).forEach(([k, v]) => { if (v !== "" && v !== null && v !== UNCHANGED_SENTINEL) body[k] = v; });
  // Parse threshold strings to floats
  const THRESHOLD_KEYS = ["anomaly_click_drop_threshold","anomaly_position_drop_threshold","anomaly_ctr_drop_threshold","anomaly_impression_drop_threshold"];
  THRESHOLD_KEYS.forEach(k => { if (k in body) { const n = parseFloat(body[k]); if (!isNaN(n)) body[k] = n; else delete body[k]; } });
  try {
  const res = await fetch(url, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!res.ok) {
  const err = await res.json();
  let errMsg = "Có lỗi xảy ra khi lưu Workspace";
  if (Array.isArray(err.detail)) {
    errMsg = err.detail.map((e: any) => `${e.loc?.join('.')} - ${e.msg}`).join('\n');
  } else if (err.detail) {
    errMsg = err.detail;
  }
  alert(errMsg);
  return;
  }
  setShowModal(false); setEditingWs(null); fetchDashboard();
  resetForm();
  } catch (e) { console.error(e); alert("Lỗi kết nối server"); }
  };

 const handleTest = async (wsId: number) => {
 setTestingId(wsId); setTestResult(null);
 try {
 const res = await fetch(`${API_BASE}/api/v1/workspaces/${wsId}/test-connection`, { method: "POST" });
 setTestResult(await res.json());
 } catch { setTestResult({ wp_connected: false, wp_error: "Lỗi kết nối" }); }
 finally { setTestingId(null); }
 };

 const refreshConfirmed = async () => {
 await useWorkspaceStore.getState().loadWorkspaces();
 await fetchDashboard();
 };
 const submitAction = async (reconcile = false) => {
 if (!action || !canSubmitAction(actionPhase, actionBusy.current, reconcile)) return;
 if (!canChangeWorkspace(user?.role, action)) return;
 actionBusy.current = true;
 const owner = identity;
 const controller = new AbortController(); actionController.current = controller;
 setActionPhase("pending");
 try {
  const ws = reconcile ? await readWorkspace(action, controller.signal) : await performWorkspaceAction(user?.role, action, siteConfirmation, phrase, controller.signal, async () => {
   if (currentIdentity.current === owner && !controller.signal.aborted) await refreshConfirmed();
  });
  if (controller.signal.aborted || currentIdentity.current !== owner) return;
  if (reconcile && matchesAction(ws, action)) await refreshConfirmed();
  if (controller.signal.aborted || currentIdentity.current !== owner) return;
  setObserved(ws); setActionPhase("observed"); setActionMessage(copy.observed);
 } catch {
  if (!controller.signal.aborted && currentIdentity.current === owner) {
   setActionPhase("unknown"); setActionMessage(copy.unknownMutation);
  }
 } finally { if (currentIdentity.current === owner) actionBusy.current = false; }
 };

 const openEdit = (ws: Workspace) => {
 setEditingWs(ws);
 setForm({
 name: ws.name, site_url: ws.site_url,
 platform_type: ws.platform_type || "wordpress",
 public_url_pattern: ws.public_url_pattern || "",
 wp_api_url: ws.wp_api_url || "",
 nextjs_api_url: ws.nextjs_api_url || "", nextjs_api_key: "",
 cms_username: ws.cms_username || "",
 cms_password: ws.cms_password_set ? UNCHANGED_SENTINEL : "",
 cms_default_category_id: ws.cms_default_category_id || "",
 news_api_url: ws.news_api_url || "", news_api_key: "",
 news_default_machuyenmuc: ws.news_default_machuyenmuc != null ? String(ws.news_default_machuyenmuc) : "",
 news_default_servicetype: ws.news_default_servicetype != null ? String(ws.news_default_servicetype) : "",
 wp_username: ws.wp_username || "",
 wp_app_password: ws.wp_app_password_set ? UNCHANGED_SENTINEL : "", seo_plugin: ws.seo_plugin, gsc_property: ws.gsc_property || "",
 niche: ws.niche || "", language: ws.language, timezone: ws.timezone,
 brand_colors: ws.brand_colors || "", telegram_bot_token: "", telegram_chat_id: "",
 nano_banana_api_key: "", nano_banana_project_id: "", monthly_target: ws.monthly_target,
 anomaly_click_drop_threshold: ws.anomaly_click_drop_threshold != null ? String(ws.anomaly_click_drop_threshold) : "",
 anomaly_position_drop_threshold: ws.anomaly_position_drop_threshold != null ? String(ws.anomaly_position_drop_threshold) : "",
 anomaly_ctr_drop_threshold: ws.anomaly_ctr_drop_threshold != null ? String(ws.anomaly_ctr_drop_threshold) : "",
 anomaly_impression_drop_threshold: ws.anomaly_impression_drop_threshold != null ? String(ws.anomaly_impression_drop_threshold) : "",
 anomaly_notify_telegram: ws.anomaly_notify_telegram ?? false,
 serp_alert_notify_telegram: ws.serp_alert_notify_telegram ?? false,
 geo_scan_enabled: ws.geo_scan_enabled ?? false,
 });
 setShowModal(true);
 };

 const resetForm = () => {
 setForm({
 name: "", site_url: "", platform_type: "wordpress", public_url_pattern: "", wp_api_url: "",
 nextjs_api_url: "", nextjs_api_key: "",
 cms_username: "", cms_password: "", cms_default_category_id: "",
 news_api_url: "", news_api_key: "",
 news_default_machuyenmuc: "", news_default_servicetype: "",
 wp_username: "", wp_app_password: "", seo_plugin: "rankmath",
 gsc_property: "", niche: "", language: "vi", timezone: "Asia/Ho_Chi_Minh", brand_colors: "",
 telegram_bot_token: "", telegram_chat_id: "", nano_banana_api_key: "",
 nano_banana_project_id: "", monthly_target: 20,
 anomaly_click_drop_threshold: "",
 anomaly_position_drop_threshold: "",
 anomaly_ctr_drop_threshold: "",
 anomaly_impression_drop_threshold: "",
 anomaly_notify_telegram: false,
 serp_alert_notify_telegram: false,
 geo_scan_enabled: false,
 });
 };

 const visibleWorkspaces = (dashboard?.workspaces ?? []).filter(w =>
 canManageInactive ? statusFilter === "all" || (statusFilter === "active" ? w.is_active : !w.is_active) : w.is_active);

 if (loading || authLoading) return (
 <div className="min-h-screen bg-[#111315] flex items-center justify-center">
 <Loader2 className="text-emerald-400 animate-spin" size={32} />
 </div>
 );

 return (
 <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-3 md:p-6">
 {/* Header */}
 <div className="mb-8 flex items-start justify-between">
 <div>
 <h1 className="text-xl md:text-2xl font-bold text-white flex items-center gap-3">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-violet-500 to-purple-500 flex items-center justify-center">
 <Building2 className="text-white" size={22} />
 </div>
 Multi-site Workspaces
 <span className="text-xs bg-violet-500/10 text-violet-400 border border-violet-500/30 px-2 py-0.5 rounded-full font-medium">v5.0</span>
 </h1>
 <p className="text-gray-500 mt-2 text-sm">Quản lý tất cả WordPress sites từ một nơi</p>
 </div>
 <button disabled={actionPhase === "pending" || actionPhase === "unknown"} onClick={() => { resetForm(); setEditingWs(null); setShowModal(true); }}
 className="bg-violet-500 hover:bg-violet-400 text-white font-bold py-2.5 px-5 rounded-lg flex items-center gap-2 text-sm transition-all active:scale-95">
 <Plus size={16} />Thêm Site
 </button>
 </div>

 {/* Stats */}
 {dashboard && (
 <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
 <StatCard label="Tổng Sites" value={dashboard.total_workspaces} color="violet" />
 <StatCard label="Active" value={dashboard.active_workspaces} color="emerald" />
 <StatCard label="Published/Tháng" value={dashboard.total_published_month} color="cyan" />
 <StatCard label="Chờ duyệt" value={dashboard.total_pending} color="amber" />
 </div>
 )}

 {loadError && <p role="alert">Không tải được danh sách workspace. <button onClick={fetchDashboard} className="underline">Thử lại</button></p>}
 {canManageInactive && <div className="mb-4">
 <label>Trạng thái <select value={statusFilter} onChange={e => setStatusFilter(e.target.value as "all" | "active" | "inactive")} className="bg-gray-800 rounded p-2 ml-2">
 <option value="all">Tất cả</option><option value="active">Đang hoạt động</option><option value="inactive">Vô hiệu hóa</option>
 </select></label>
 <p className="text-xs text-gray-500 mt-2">Vô hiệu hóa gồm cả workspace đã lưu trữ/xóa mềm, không chỉ bản nhập. Mở cài đặt hoặc lưu kết nối không kích hoạt workspace.</p>
 <p className="text-xs text-gray-500">Số liệu phía trên tính toàn bộ danh sách được tải, gồm workspace vô hiệu hóa; bộ lọc chỉ đổi các thẻ bên dưới.</p>
 </div>}
 {!loadError && dashboard && visibleWorkspaces.length === 0 && <p role="status">Không có workspace phù hợp.</p>}
 {/* Workspace Cards */}
 <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
 {visibleWorkspaces.map(ws => (
 <div key={ws.id} className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5 hover:border-violet-500/30 transition-all group">
 <div className="flex items-start justify-between mb-3">
 <div>
 <h3 className="text-white font-bold text-base">{ws.name}</h3>
 <a href={ws.site_url} target="_blank" rel="noreferrer"
 className="text-gray-500 text-xs hover:text-violet-400 flex items-center gap-1 mt-0.5">
 <ExternalLink size={10} />{ws.site_url.replace("https://", "")}
 </a>
 </div>
 <div className="flex gap-1">
 <button disabled={actionPhase === "pending" || actionPhase === "unknown"} onClick={() => openEdit(ws)} title="Cài đặt"
 className="p-1.5 rounded-lg text-gray-500 hover:text-violet-400 hover:bg-violet-500/10 transition-all">
 <Settings size={14} />
 </button>

 </div>
 </div>

 <p className="text-xs text-gray-400">{ws.is_active ? copy.active : copy.inactive} · {publicationLabel(ws)}</p>
 {canManageInactive && <div className="flex flex-wrap gap-2 my-3 text-xs">
 <button className="ds-focus border border-gray-700 rounded px-2 py-2 disabled:opacity-50" disabled={actionPhase === "pending" || actionPhase === "unknown" || !supportsPublicationGuard(ws)} onClick={() => openAction(ws, "activation")}>{ws.is_active ? copy.deactivate : copy.activate}</button>
 <button className="ds-focus border border-gray-700 rounded px-2 py-2 disabled:opacity-50" disabled={actionPhase === "pending" || actionPhase === "unknown" || !ws.is_active || !supportsPublicationGuard(ws)} onClick={() => openAction(ws, "publication")}>{ws.publishing_enabled === true ? copy.hold : copy.allow}</button>
 {!supportsPublicationGuard(ws) && <p>{copy.prerequisite}</p>}
 </div>}
 {/* Platform + Niche + Plugin */}
 <div className="flex flex-wrap gap-1.5 mb-3">
 {ws.platform_type === "nextjs" ? (
 <span className="text-[10px] px-1.5 py-0.5 rounded bg-violet-500/20 text-violet-300 font-semibold">Next.js</span>
 ) : ws.platform_type === "matbao_news" ? (
 <span className="text-[10px] px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-300 font-semibold">📰 matbao.net News</span>
 ) : ws.platform_type === "cms_headless" ? (
 <span className="text-[10px] px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-300 font-semibold">🧩 CMS headless</span>
 ) : (
 <span className="text-[10px] px-1.5 py-0.5 rounded bg-blue-500/20 text-blue-300 font-semibold">WordPress</span>
 )}
 {ws.niche && <span className="text-[10px] px-1.5 py-0.5 rounded bg-gray-700/50 text-gray-400">{ws.niche}</span>}
 {ws.platform_type === "wordpress" && (
 <span className="text-[10px] px-1.5 py-0.5 rounded bg-purple-500/10 text-purple-400">{ws.seo_plugin === "rankmath" ? "Rank Math" : "Yoast"}</span>
 )}
 </div>

 {/* Stats Grid */}
 <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 mb-3">
 <div className="bg-[#111315] rounded-lg p-2 text-center">
 <p className="text-white text-lg font-bold">{ws.published_count}</p>
 <p className="text-gray-600 text-[9px]">Published</p>
 </div>
 <div className="bg-[#111315] rounded-lg p-2 text-center">
 <p className="text-amber-400 text-lg font-bold">{ws.pending_count}</p>
 <p className="text-gray-600 text-[9px]">Pending</p>
 </div>
 <div className="bg-[#111315] rounded-lg p-2 text-center">
 <p className={`text-lg font-bold ${ws.avg_seo_score >= 70 ? "text-emerald-400" : ws.avg_seo_score >= 50 ? "text-amber-400" : "text-red-400"}`}>
 {ws.avg_seo_score}
 </p>
 <p className="text-gray-600 text-[9px]">SEO Score</p>
 </div>
 </div>

 {/* Connection Status */}
 <div className="flex items-center gap-3 text-[10px]">
 {ws.platform_type === "nextjs" ? (
 <span className={`flex items-center gap-1 ${ws.nextjs_configured ? "text-violet-400" : "text-gray-600"}`}>
 <Plug size={10} />{ws.nextjs_configured ? "API ✓" : "API ✗"}
 </span>
 ) : ws.platform_type === "matbao_news" ? (
 <span className={`flex items-center gap-1 ${ws.news_configured ? "text-amber-400" : "text-gray-600"}`}>
 <Plug size={10} />{ws.news_configured ? "News ✓" : "News ✗"}
 </span>
 ) : ws.platform_type === "cms_headless" ? (
 <span className={`flex items-center gap-1 ${ws.nextjs_configured ? "text-emerald-400" : "text-gray-600"}`}>
 <Plug size={10} />{ws.nextjs_configured ? "API ✓" : "API ✗"}
 </span>
 ) : (
 <span className={`flex items-center gap-1 ${ws.wp_connected ? "text-emerald-400" : "text-gray-600"}`}>
 <Plug size={10} />{ws.wp_connected ? "WP ✓" : "WP ✗"}
 </span>
 )}
 <span className={`flex items-center gap-1 ${ws.telegram_configured ? "text-cyan-400" : "text-gray-600"}`}>
 <Send size={10} />{ws.telegram_configured ? "TG ✓" : "TG ✗"}
 </span>
 <button onClick={() => handleTest(ws.id)} disabled={testingId === ws.id || actionPhase === "pending" || actionPhase === "unknown"}
 className="ml-auto text-gray-500 hover:text-emerald-400 flex items-center gap-1 transition-all">
 {testingId === ws.id ? <Loader2 size={10} className="animate-spin" /> : <Wifi size={10} />}
 Test
 </button>
 </div>

 {/* Test Result */}
 {testResult && testResult.workspace_id === ws.id && (
 <div className={`mt-2 text-[10px] p-2 rounded-lg ${
 (testResult.wp_connected || testResult.nextjs_connected || testResult.news_connected)
 ? "bg-emerald-500/10 text-emerald-400"
 : "bg-red-500/10 text-red-400"
 }`}>
 {testResult.platform_type === "nextjs" ? (
 <>Next.js: {testResult.nextjs_connected ? "✅ Kết nối OK" : `❌ ${testResult.nextjs_error || "Lỗi"}`}</>
 ) : testResult.platform_type === "cms_headless" ? (
 <>CMS: {testResult.nextjs_connected ? "✅ Kết nối OK" : `❌ ${testResult.nextjs_error || "Lỗi"}`}</>
 ) : testResult.platform_type === "matbao_news" ? (
 <>News: {testResult.news_connected ? "✅ Kết nối OK" : `❌ ${testResult.news_error || "Lỗi"}`}</>
 ) : (
 <>WP: {testResult.wp_connected ? `✅ Kết nối OK (${testResult.wp_user})` : `❌ ${testResult.wp_error}`}</>
 )}
 {testResult.telegram_connected !== undefined && (
 <span className="ml-2">TG: {testResult.telegram_connected ? "✅" : `❌ ${testResult.telegram_error || ""}`}</span>
 )}
 </div>
 )}
 </div>
 ))}
 </div>

 {action && <dialog ref={dialogRef} aria-labelledby="workspace-action-title" onCancel={e => { if (actionPhase === "pending" || actionPhase === "unknown") e.preventDefault(); else setAction(null); }} className="m-auto bg-[#1A1D21] text-gray-300 border border-gray-700 rounded-xl p-5 w-[calc(100%-2rem)] max-w-lg backdrop:bg-black/70">
 <h2 id="workspace-action-title" className="text-white font-bold">{copy.title}</h2>
 <p className="mt-2 break-words">{action.workspace.name} · #{action.workspace.id}<br />{action.workspace.site_url}</p>
 <p className="my-3">{action.kind === "activation" ? copy.activationNotice : copy.publicationNotice}</p>
 <p>{action.kind === "activation" ? `${action.workspace.is_active ? copy.active : copy.inactive} → ${action.enabled ? copy.active : copy.inactive}` : `${publicationLabel(action.workspace)} → ${action.enabled ? copy.allowed : copy.locked}`}</p>
 {actionPhase === "ready" && <div className="space-y-3 my-3">
 <label className="block">{copy.site}<input autoFocus className="block w-full bg-gray-900 border border-gray-600 rounded p-2" value={siteConfirmation} onChange={e => setSiteConfirmation(e.target.value)} /></label>
 {action.kind === "publication" && <label className="block">{copy.phrase}: <code>{confirmationPhrase(action)}</code><input className="block w-full bg-gray-900 border border-gray-600 rounded p-2" value={phrase} onChange={e => setPhrase(e.target.value)} /></label>}
 </div>}
 <p role="status" className="my-3">{actionMessage}</p>
 {observed && <p>{observed.is_active ? copy.active : copy.inactive} · {publicationLabel(observed)}</p>}
 <div className="flex flex-wrap gap-3 mt-4">
 {actionPhase === "ready" && <button className="ds-focus rounded bg-violet-600 px-4 py-2 disabled:opacity-50" disabled={!canChangeWorkspace(user?.role, action) || siteConfirmation !== action.workspace.site_url || phrase !== confirmationPhrase(action)} onClick={() => submitAction()}>{copy.confirm}</button>}
 {actionPhase === "unknown" && <button className="ds-focus border rounded px-4 py-2" onClick={() => submitAction(true)}>{copy.read}</button>}
 {actionPhase === "pending" && <Loader2 aria-label="Đang xác minh" className="animate-spin" />}
 <button className="ds-focus border rounded px-4 py-2 disabled:opacity-50" disabled={actionPhase === "pending" || actionPhase === "unknown"} onClick={() => setAction(null)}>{copy.close}</button>
 </div>
 </dialog>}
 {/* Modal */}
 {showModal && (
 <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex items-center justify-center p-4">
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl w-full max-w-2xl max-h-[85vh] overflow-y-auto">
 <div className="flex items-center justify-between p-4 border-b border-gray-800">
 <h2 className="text-white font-bold">{editingWs ? "Chỉnh sửa" : "Thêm"} Workspace</h2>
 <button onClick={() => { setShowModal(false); setEditingWs(null); }}
 className="text-gray-500 hover:text-white"><X size={18} /></button>
 </div>
 <div className="p-4 space-y-4">
 {editingWs && !editingWs.is_active && <p role="status" className="text-sm text-gray-400">Workspace đang vô hiệu hóa. Lưu cấu hình giữ nguyên trạng thái này.</p>}
 {/* Basic */}
 <Section title="Thông tin cơ bản">
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
 <Input label="Tên site *" value={form.name} onChange={(v) => setForm({ ...form, name: v })} placeholder="My Website" />
 <Input label="Site URL *" value={form.site_url} onChange={(v) => setForm({ ...form, site_url: v })} placeholder="https://domain.vn" />
 <div className="sm:col-span-2">
 <Input label="Mẫu URL công khai của bài viết" value={form.public_url_pattern}
 onChange={(v) => setForm({ ...form, public_url_pattern: v })}
 placeholder="https://matbao.in/articles/{slug}" />
 <p className="text-[10px] text-gray-600 mt-1">
 Chỉ điền khi địa chỉ bạn đọc nhìn thấy KHÁC với địa chỉ WordPress trả về (site headless).
 Dùng <code className="text-gray-400">{"{slug}"}</code> làm chỗ thay tên bài.
 Để trống nếu WordPress và website là một.
 </p>
 </div>
 <Input label="Niche" value={form.niche} onChange={(v) => setForm({ ...form, niche: v })} placeholder="SEO, Marketing..." />
 <Input label="Mục tiêu bài/tháng" value={String(form.monthly_target)} onChange={(v) => setForm({ ...form, monthly_target: parseInt(v) || 0 })} placeholder="20" />
 </div>
 </Section>

 {/* Platform Type */}
 <Section title="Nền tảng website" icon="🌐">
 <div className="flex flex-wrap gap-3">
 {(["wordpress", "nextjs", "matbao_news", "cms_headless"] as const).map((p) => (
 <button key={p} type="button"
 onClick={() => setForm({ ...form, platform_type: p })}
 className={`flex-1 min-w-[150px] py-2.5 rounded-lg border text-sm font-semibold transition-all ${
 form.platform_type === p
 ? p === "nextjs"
 ? "bg-violet-500/20 border-violet-500 text-violet-300"
 : p === "matbao_news"
 ? "bg-amber-500/20 border-amber-500 text-amber-300"
 : p === "cms_headless"
 ? "bg-emerald-500/20 border-emerald-500 text-emerald-300"
 : "bg-blue-500/20 border-blue-500 text-blue-300"
 : "bg-[#111315] border-gray-700 text-gray-500 hover:border-gray-600"
 }`}>
 {p === "wordpress" ? "🔌 WordPress"
 : p === "nextjs" ? "⚡ Next.js + MySQL"
 : p === "matbao_news" ? "📰 matbao.net News"
 : "🧩 CMS headless"}
 </button>
 ))}
 </div>
 </Section>

 {/* WordPress fields — hiện với MỌI nền tảng: Internal Links và auto-fix
     đều đọc WordPress bất kể platform_type. */}
 <Section title="WordPress REST API" icon="🔌">
 <p className="text-[10px] text-gray-600 mb-2">
 Internal Links và Auto-fix đọc/ghi bài qua WordPress REST, kể cả khi website chạy nền tảng khác.
 </p>
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
 <div className="sm:col-span-2">
 <Input label="WordPress API URL" value={form.wp_api_url}
 onChange={(v) => setForm({ ...form, wp_api_url: v })}
 placeholder="https://image-wp.matbao.in" />
 <p className="text-[10px] text-gray-600 mt-1">
 Chỉ điền khi WordPress nằm ở địa chỉ KHÁC với Site URL. Để trống = dùng Site URL.
 </p>
 </div>
 <Input label="WP Username" value={form.wp_username} onChange={(v) => setForm({ ...form, wp_username: v })} placeholder="admin" />
 <div>
 <label className="block text-[10px] text-gray-500 uppercase mb-1">App Password</label>
 <div className="relative">
 <input
   type="password"
   value={form.wp_app_password === UNCHANGED_SENTINEL ? "" : form.wp_app_password}
   onChange={(e) => setForm({ ...form, wp_app_password: e.target.value })}
   placeholder={form.wp_app_password === UNCHANGED_SENTINEL ? "••••••••••• (đã lưu)" : "XXXX XXXX XXXX"}
   className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm placeholder:text-gray-600 focus:border-violet-500/50 focus:outline-none transition-all"
 />
 {form.wp_app_password === UNCHANGED_SENTINEL && (
   <span className="absolute right-3 top-1/2 -translate-y-1/2 text-[10px] text-emerald-400 flex items-center gap-1">
     <CheckCircle size={12} /> Đã lưu
   </span>
 )}
 </div>
 {editingWs && form.wp_app_password === UNCHANGED_SENTINEL && (
   <p className="text-[10px] text-gray-600 mt-1">Nhập mật khẩu mới để thay đổi, hoặc để trống giữ nguyên.</p>
 )}
 </div>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase mb-1">SEO Plugin</label>
 <div className="flex gap-2 items-center">
 <select value={form.seo_plugin} onChange={(e) => setForm({ ...form, seo_plugin: e.target.value })}
 className="flex-1 bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-violet-500/50 focus:outline-none">
 <option value="rankmath">Rank Math</option>
 <option value="yoast">Yoast SEO</option>
 </select>
 {editingWs && (
 <button
 type="button"
 onClick={async () => {
 try {
 const r = await fetch(`${API_BASE}/api/v1/workspaces/${editingWs.id}/detect-seo-plugin`, { method: "POST" });
 const d = await r.json();
 if (d.detected) {
 setForm((f: any) => ({ ...f, seo_plugin: d.seo_plugin }));
 alert(`✅ ${d.message}`);
 } else {
 alert(`ℹ️ ${d.message}`);
 }
 } catch { alert("Không thể kết nối tới site để detect plugin."); }
 }}
 className="shrink-0 px-3 py-2 text-[11px] font-semibold rounded-lg bg-blue-600/20 hover:bg-blue-600/40 text-blue-300 border border-blue-600/30 transition-colors whitespace-nowrap"
 >
 🔍 Auto-detect
 </button>
 )}
 </div>
 </div>
 <Input label="GSC Property" value={form.gsc_property} onChange={(v) => setForm({ ...form, gsc_property: v })} placeholder="sc-domain:example.com" />
 </div>
 </Section>

 {/* Next.js fields */}
 {form.platform_type === "nextjs" && (
 <Section title="Next.js API Connection" icon="⚡">
 <div className="p-3 bg-violet-500/5 border border-violet-500/20 rounded-lg text-[11px] text-violet-300 mb-2">
 Cài API endpoint trên Next.js site theo hướng dẫn trong thư mục <code className="bg-violet-500/10 px-1 rounded">nextjs-api-templates/</code>. Sau đó nhập thông tin kết nối bên dưới.
 </div>
 <div className="grid grid-cols-1 gap-3">
 <Input label="Next.js API URL (base URL của site)" value={form.nextjs_api_url} onChange={(v) => setForm({ ...form, nextjs_api_url: v })} placeholder="https://matbao.net" />
 <Input label="API Key (GENSEO_API_KEY trong .env.local)" value={form.nextjs_api_key} onChange={(v) => setForm({ ...form, nextjs_api_key: v })} placeholder="your-secret-api-key" type="password" />
 </div>
 </Section>
 )}

 {/* Headless CMS fields */}
 {form.platform_type === "cms_headless" && (
 <Section title="CMS headless (chỉ đọc)" icon="🧩">
 <div className="p-3 bg-emerald-500/5 border border-emerald-500/20 rounded-lg text-[11px] text-emerald-300 mb-2">
 Dành cho site đã rời WordPress: giao diện là Next.js, dữ liệu nằm ở một API riêng (VD <code className="bg-emerald-500/10 px-1 rounded">https://cms-backend.matbao.in</code>). Nhập <b>base URL của API</b>, tool sẽ đọc <code className="bg-emerald-500/10 px-1 rounded">/api/v1/articles</code> và <code className="bg-emerald-500/10 px-1 rounded">/api/v1/categories</code>.
 </div>
 <div className="grid grid-cols-1 gap-3">
 <Input label="CMS API base URL" value={form.nextjs_api_url} onChange={(v) => setForm({ ...form, nextjs_api_url: v })} placeholder="https://cms-backend.matbao.in" />
 <Input label="API Key (để trống nếu API đọc công khai)" value={form.nextjs_api_key} onChange={(v) => setForm({ ...form, nextjs_api_key: v })} placeholder="không bắt buộc" type="password" />
 </div>

 <div className="mt-3 p-3 bg-amber-500/5 border border-amber-500/20 rounded-lg text-[11px] text-amber-300">
 <b>Tài khoản đăng bài</b> — chỉ cần nếu muốn <b>đăng bài lên</b> (kéo bài về thì không cần). CMS này không có API key cho việc ghi, chỉ đăng nhập được bằng email + mật khẩu, nên mọi bài GenSeo đăng sẽ đứng tên tài khoản này. Nên tạo một tài khoản riêng cho tool thay vì dùng tài khoản cá nhân.
 {editingWs && form.cms_password === UNCHANGED_SENTINEL && (
   <span className="block mt-1 text-amber-400/80">Để trống ô mật khẩu khi sửa = giữ nguyên mật khẩu đã lưu.</span>
 )}
 </div>
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mt-3">
 <Input label="Email đăng nhập CMS" value={form.cms_username} onChange={(v) => setForm({ ...form, cms_username: v })} placeholder="tool@matbao.com" />
 <div>
 <label className="block text-[10px] text-gray-500 uppercase mb-1">Mật khẩu CMS</label>
 <div className="relative">
 <input
   type="password"
   value={form.cms_password === UNCHANGED_SENTINEL ? "" : form.cms_password}
   onChange={(e) => setForm({ ...form, cms_password: e.target.value })}
   placeholder={form.cms_password === UNCHANGED_SENTINEL ? "••••••••••• (đã lưu)" : "mật khẩu tài khoản CMS"}
   className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm placeholder:text-gray-600 focus:border-violet-500/50 focus:outline-none transition-all"
 />
 {form.cms_password === UNCHANGED_SENTINEL && (
   <span className="absolute right-3 top-1/2 -translate-y-1/2 text-[10px] text-emerald-400 flex items-center gap-1">
     <CheckCircle size={12} /> Đã lưu
   </span>
 )}
 </div>
 </div>
 </div>
 <div className="mt-3">
 <Input label="Chuyên mục mặc định khi đăng (ObjectId — để trống nếu không cần)" value={form.cms_default_category_id} onChange={(v) => setForm({ ...form, cms_default_category_id: v })} placeholder="6a45da361f9780dd5a68aca5" />
 </div>
 </Section>
 )}

 {/* matbao.net News (Tin tức) fields */}
 {form.platform_type === "matbao_news" && (
 <Section title="matbao.net News (Tin tức)" icon="📰">
 <div className="p-3 bg-amber-500/5 border border-amber-500/20 rounded-lg text-[11px] text-amber-300 mb-2">
 Đăng bài qua NewsController của matbao.net (bảng MB_TinTuc). <b>API key do dev matbao.net cấp khi go-live</b> — dán vào ô bên dưới rồi bấm “Test kết nối” để kiểm tra.
 {editingWs && form.platform_type === "matbao_news" && (
   <span className="block mt-1 text-amber-400/80">Để trống ô API key khi sửa = giữ nguyên key đã lưu.</span>
 )}
 </div>
 <div className="grid grid-cols-1 gap-3">
 <Input label="News API URL" value={form.news_api_url} onChange={(v) => setForm({ ...form, news_api_url: v })} placeholder="https://api-ai.matbao.com/api/News" />
 <Input label="X-Api-Key (dev cấp khi go-live)" value={form.news_api_key} onChange={(v) => setForm({ ...form, news_api_key: v })} placeholder="••• dán key khi có •••" type="password" />
 <div className="grid grid-cols-2 gap-3">
 <div>
 <label className="block text-[10px] text-gray-500 uppercase mb-1">Chuyên mục mặc định</label>
 <select value={form.news_default_machuyenmuc} onChange={(e) => setForm({ ...form, news_default_machuyenmuc: e.target.value })}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-amber-500/50 focus:outline-none">
 <option value="">— Chọn —</option>
 <option value="1">1 · Tin công ty</option>
 <option value="2">2 · Tin công nghệ</option>
 <option value="3">3 · Thông báo</option>
 </select>
 </div>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase mb-1">Loại dịch vụ mặc định</label>
 <select value={form.news_default_servicetype} onChange={(e) => setForm({ ...form, news_default_servicetype: e.target.value })}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-amber-500/50 focus:outline-none">
 <option value="">— Không —</option>
 <option value="1">1 · Tên miền chung</option>
 <option value="2">2 · Tên miền .VN</option>
 <option value="3">3 · WordPress</option>
 <option value="4">4 · Hosting</option>
 <option value="5">5 · Server</option>
 <option value="6">6 · EmailPro</option>
 <option value="7">7 · Chữ ký số</option>
 <option value="8">8 · Bảo mật SSL</option>
 <option value="9">9 · Bảo vệ email</option>
 <option value="10">10 · Microsoft 365</option>
 <option value="11">11 · Google Workspace</option>
 <option value="12">12 · Mắt Bão Workspace</option>
 </select>
 </div>
 </div>
 </div>
 </Section>
 )}

 {/* Telegram */}
 <Section title="Telegram Bot" icon="📱">
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
 <Input label="Bot Token" value={form.telegram_bot_token} onChange={(v) => setForm({ ...form, telegram_bot_token: v })} placeholder="123456:ABC-DEF..." type="password" />
 <Input label="Chat ID" value={form.telegram_chat_id} onChange={(v) => setForm({ ...form, telegram_chat_id: v })} placeholder="-100123456789" />
 </div>
 </Section>

 {/* Alert Thresholds */}
 <Section title="Ngưỡng cảnh báo Traffic Anomaly" icon="🔔">
 <p className="text-[11px] text-gray-500 mb-2">Để trống = dùng mặc định hệ thống. Nhập % giảm để trigger cảnh báo (vd: 25 = giảm 25%).</p>
 <div className="grid grid-cols-2 gap-3">
 <Input label="Click giảm (%, mặc định 25%)" value={form.anomaly_click_drop_threshold} onChange={(v) => setForm({ ...form, anomaly_click_drop_threshold: v })} placeholder="25" />
 <Input label="Position tụt (bậc, mặc định 3)" value={form.anomaly_position_drop_threshold} onChange={(v) => setForm({ ...form, anomaly_position_drop_threshold: v })} placeholder="3" />
 <Input label="CTR giảm (%, mặc định 20%)" value={form.anomaly_ctr_drop_threshold} onChange={(v) => setForm({ ...form, anomaly_ctr_drop_threshold: v })} placeholder="20" />
 <Input label="Impression giảm (%, mặc định 20%)" value={form.anomaly_impression_drop_threshold} onChange={(v) => setForm({ ...form, anomaly_impression_drop_threshold: v })} placeholder="20" />
 </div>
 <div className="flex flex-col gap-2 mt-2">
 <label className="flex items-center gap-2 cursor-pointer text-sm text-gray-300">
 <input type="checkbox" checked={form.anomaly_notify_telegram} onChange={(e) => setForm({ ...form, anomaly_notify_telegram: e.target.checked })}
 className="w-4 h-4 rounded accent-violet-500" />
 Gửi cảnh báo Traffic Anomaly qua Telegram
 </label>
 <label className="flex items-center gap-2 cursor-pointer text-sm text-gray-300">
 <input type="checkbox" checked={form.serp_alert_notify_telegram} onChange={(e) => setForm({ ...form, serp_alert_notify_telegram: e.target.checked })}
 className="w-4 h-4 rounded accent-violet-500" />
 Gửi cảnh báo SERP (Rank Tracker) qua Telegram
 </label>
 </div>
 </Section>

 {/* GEO Visibility Auto-Scan */}
 <Section title="GEO Visibility Auto-Scan" icon="🌐">
 <p className="text-[11px] text-gray-500 mb-2">Tự động quét thứ hạng thương hiệu trên Google AI Overview / ChatGPT / Perplexity theo lịch (Thứ 2 + Thứ 5, 08:00). Tốn Gemini quota thật mỗi lần quét — chỉ bật cho site cần theo dõi.</p>
 <label className="flex items-center gap-2 cursor-pointer text-sm text-gray-300">
 <input type="checkbox" checked={form.geo_scan_enabled} onChange={(e) => setForm({ ...form, geo_scan_enabled: e.target.checked })}
 className="w-4 h-4 rounded accent-violet-500" />
 Bật GEO Visibility auto-scan cho workspace này
 </label>
 </Section>

 {/* Nano Banana */}
 <Section title="AI Image Generation" icon="🎨">
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
 <Input label="API Key" value={form.nano_banana_api_key} onChange={(v) => setForm({ ...form, nano_banana_api_key: v })} placeholder="nb-..." type="password" />
 <Input label="Project ID" value={form.nano_banana_project_id} onChange={(v) => setForm({ ...form, nano_banana_project_id: v })} placeholder="proj_..." />
 </div>
 <Input label="Brand Colors (hex, comma-separated)" value={form.brand_colors} onChange={(v) => setForm({ ...form, brand_colors: v })} placeholder="#1a1a2e, #16213e, #0f3460" />
 </Section>
 </div>
 <div className="flex justify-end gap-2 p-4 border-t border-gray-800">
 <button onClick={() => { setShowModal(false); setEditingWs(null); }}
 className="px-4 py-2 text-sm text-gray-400 hover:text-white transition-all">Hủy</button>
 <button disabled={actionPhase === "pending" || actionPhase === "unknown"} onClick={handleSave}
 className="bg-violet-500 hover:bg-violet-400 text-white font-bold py-2 px-5 rounded-lg text-sm transition-all active:scale-95">
 {editingWs ? "Cập nhật" : "Tạo mới"}
 </button>
 </div>
 </div>
 </div>
 )}
 </div>
 );
}

/* ── Sub Components ──────────────────────────────────────────────────── */

function StatCard({ label, value, color }: { label: string; value: number; color: string }) {
 const colors: Record<string, string> = { violet: "text-violet-400", emerald: "text-emerald-400", cyan: "text-cyan-400", amber: "text-amber-400" };
 return (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 text-center">
 <p className={`text-2xl font-bold ${colors[color]}`}>{value}</p>
 <p className="text-gray-500 text-xs mt-1">{label}</p>
 </div>
 );
}

function Section({ title, icon, children }: { title: string; icon?: string; children: React.ReactNode }) {
 return (
 <div>
 <h3 className="text-gray-400 text-xs font-bold uppercase tracking-wider mb-2">{icon} {title}</h3>
 <div className="space-y-3">{children}</div>
 </div>
 );
}

function Input({ label, value, onChange, placeholder, type = "text" }: { label: string; value: string; onChange: (v: string) => void; placeholder: string; type?: string }) {
 return (
 <div>
 <label className="block text-[10px] text-gray-500 uppercase mb-1">{label}</label>
 <input type={type} value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm placeholder:text-gray-600 focus:border-violet-500/50 focus:outline-none transition-all" />
 </div>
 );
}
