"use client";

import GoogleOAuthSettings from "@/components/settings/GoogleOAuthSettings";

import React, { useState, useEffect, useCallback } from "react";
import {
 Settings,
 Zap,
 Loader2,
 CheckCircle,
 XCircle,
 AlertCircle,
 RefreshCw,
 Key,
 Shield,
 Globe,
 Image,
 MessageSquare,
 Search,
 FileSearch,
 Send,
 Wifi,
 BarChart3,
 Upload,
 DollarSign,
} from "lucide-react";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "";

/* ═══ Types ═══════════════════════════════════════════════════════════ */

interface ServiceStatus {
 service: string;
 configured: boolean;
 connected: boolean;
 message: string;
 details?: string | null;
}

interface GlobalStatus {
 version: string;
 gemini_configured: boolean;
 gemini_model: string;
 dataforseo_configured: boolean;
 gemini_image_configured: boolean;
 brightdata_configured: boolean;
 google_sa_configured: boolean;
 serpapi_configured: boolean;
 telegram_configured: boolean;
 originality_configured: boolean;
 wp_configured: boolean;
 wp_seo_plugin: string;
 matbao_search_configured: boolean;
 perplexity_configured: boolean;
 dataforseo_balance?: number | null;
}

/* ═══ Service Config ══════════════════════════════════════════════════ */

interface ServiceConfig {
 key: string;
 name: string;
 icon: React.ReactNode;
 envKeys: string[];
 testEndpoint: string;
 description: string;
 setupUrl?: string;
 color: string;
 statusField: keyof GlobalStatus;
}

const SERVICES: ServiceConfig[] = [
 {
 key: "gemini", name: "Google Gemini", icon: <Zap size={18} />,
 envKeys: ["GEMINI_API_KEY", "GEMINI_MODEL"],
 testEndpoint: "/test/gemini",
 description: "AI engine cho content generation, audit analysis, link injection",
 setupUrl: "https://aistudio.google.com/apikey",
 color: "blue", statusField: "gemini_configured",
 },
 {
 key: "dataforseo", name: "DataForSEO", icon: <Search size={18} />,
 envKeys: ["DATAFORSEO_LOGIN", "DATAFORSEO_PASSWORD"],
 testEndpoint: "/test/dataforseo",
 description: "Keyword data, SERP analysis, rank tracking",
 setupUrl: "https://dataforseo.com",
 color: "emerald", statusField: "dataforseo_configured",
 },
 {
 key: "gemini-image", name: "Google Imagen (Gemini 4.0)", icon: <Image size={18} />,
 envKeys: ["IMAGE_MODEL_FEATURED", "IMAGE_MODEL_SECTION", "IMAGE_MODEL_PREMIUM"],
 testEndpoint: "/test/gemini-image",
 description: "AI image generation cho featured images & in-content",
 color: "violet", statusField: "gemini_image_configured",
 },
 {
 key: "brightdata", name: "BrightData", icon: <Globe size={18} />,
 envKeys: ["BRIGHTDATA_USERNAME", "BRIGHTDATA_PASSWORD", "BRIGHTDATA_HOST"],
 testEndpoint: "/test/brightdata",
 description: "Proxy rotation cho crawler (fallback khi không có GSC)",
 setupUrl: "https://brightdata.com",
 color: "orange", statusField: "brightdata_configured",
 },
 {
 key: "serpapi", name: "SerpApi", icon: <FileSearch size={18} />,
 envKeys: ["SERPAPI_KEY"],
 testEndpoint: "/test/serpapi",
 description: "Google SERP scraping cho GEO Monitor & rank check",
 setupUrl: "https://serpapi.com",
 color: "cyan", statusField: "serpapi_configured",
 },
 {
 key: "matbao-search", name: "Matbao Search API", icon: <Search size={18} />,
 envKeys: ["MATBAO_SEARCH_ENABLED", "MATBAO_SEARCH_URL", "MATBAO_SEARCH_KEY"],
 testEndpoint: "/test/matbao-search",
 description: "Unified internal search API với auto-fallback (LangSearch, Tavily, Brave…)",
 setupUrl: "https://search-api.manager.dev.matbao.ai/docs",
 color: "indigo", statusField: "matbao_search_configured",
 },
 {
 key: "telegram", name: "Telegram Bot", icon: <Send size={18} />,
 envKeys: ["TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"],
 testEndpoint: "/test/telegram",
 description: "Push notifications: publish, error, review, weekly report",
 color: "sky", statusField: "telegram_configured",
 },
 {
 key: "google-sa", name: "Google Service Account", icon: <Shield size={18} />,
 envKeys: ["GOOGLE_SERVICE_ACCOUNT_PATH"],
 testEndpoint: "/test/google-sa",
 description: "GSC API access, Google Indexing API",
 color: "amber", statusField: "google_sa_configured",
 },
 {
 key: "originality", name: "Originality.ai", icon: <FileSearch size={18} />,
 envKeys: ["ORIGINALITY_API_KEY"],
 testEndpoint: "/test/originality",
 description: "AI content detection và plagiarism check",
 setupUrl: "https://originality.ai",
 color: "rose", statusField: "originality_configured",
 },
 {
 key: "perplexity", name: "Perplexity (Sonar)", icon: <Search size={18} />,
 envKeys: ["PERPLEXITY_API_KEY"],
 testEndpoint: "/test/perplexity",
 description: "SERP research cho AI Visibility, GEO Monitor, Content Decay",
 setupUrl: "https://www.perplexity.ai/settings/api",
 color: "violet", statusField: "perplexity_configured",
 },
];

/* ═══ Page ════════════════════════════════════════════════════════════ */

export default function SettingsPage() {
 const [globalStatus, setGlobalStatus] = useState<GlobalStatus | null>(null);
 const [statusAuthError, setStatusAuthError] = useState<string | null>(null);
 const [loading, setLoading] = useState(true);
 const [testResults, setTestResults] = useState<Record<string, ServiceStatus>>({});
 const [testingKey, setTestingKey] = useState<string | null>(null);
 const [testingAll, setTestingAll] = useState(false);

 // GA4 batch state
 const [ga4Workspaces, setGa4Workspaces] = useState<any[]>([]);
 const [ga4PropertyIds, setGa4PropertyIds] = useState<Record<number, string>>({});
 const [ga4Json, setGa4Json] = useState("");
 const [ga4JsonName, setGa4JsonName] = useState("");
 const [ga4Connecting, setGa4Connecting] = useState(false);
 const [ga4Results, setGa4Results] = useState<Record<number, {success: boolean; message: string}>>({});

 // Revenue config state
 const [revIndustry, setRevIndustry] = useState("dich_vu");
 const [revConfig, setRevConfig] = useState<Record<string, number>>({
 form_lien_he: 500000,
 dang_ky_tu_van: 1000000,
 tai_tai_lieu: 100000,
 mua_hang: 0,
 });
 const [revSaving, setRevSaving] = useState(false);
 const [revSaved, setRevSaved] = useState(false);

 const fetchStatus = useCallback(async () => {
 try {
 const res = await fetch(`${API_BASE}/api/v1/settings/status`);
 // /settings/status is admin-only. On 401/403 the body is an error object,
 // not the status — rendering it blindly makes every key look "Not Set"
 // even though the keys are configured. Surface the real cause instead.
 if (res.status === 401) {
 setStatusAuthError("Phiên đăng nhập đã hết hạn — hãy đăng xuất rồi đăng nhập lại để xem trạng thái API keys.");
 setGlobalStatus(null);
 return;
 }
 if (res.status === 403) {
 setStatusAuthError("Trang này cần quyền admin/superadmin. Trạng thái API keys chỉ hiển thị cho admin (key vẫn đang hoạt động bình thường).");
 setGlobalStatus(null);
 return;
 }
 if (!res.ok) {
 setStatusAuthError(`Không tải được trạng thái (HTTP ${res.status}).`);
 setGlobalStatus(null);
 return;
 }
 setStatusAuthError(null);
 setGlobalStatus(await res.json());
 } catch (e) { console.error(e); setStatusAuthError("Lỗi kết nối khi tải trạng thái API."); }
 finally { setLoading(false); }
 }, []);

 useEffect(() => { fetchStatus(); }, [fetchStatus]);

 // Fetch workspaces for GA4 — load saved property IDs
 useEffect(() => {
 fetch(`${API_BASE}/api/v1/workspaces/`)
 .then(r => r.json())
 .then(d => {
 const ws = d.workspaces || [];
 setGa4Workspaces(ws);
 // Load all saved property IDs
 const ids: Record<number, string> = {};
 let hasCredentials = false;
 ws.forEach((w: any) => {
 ids[w.id] = w.ga4_property_id || "";
 if (w.ga4_credentials_json) hasCredentials = true;
 });
 setGa4PropertyIds(ids);
 if (hasCredentials) setGa4JsonName("✓ Đã lưu credentials");
 })
 .catch(() => {});
 }, []);

 // GA4 handlers
 const handleGa4FileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
 const file = e.target.files?.[0];
 if (!file) return;
 setGa4JsonName(file.name);
 const reader = new FileReader();
 reader.onload = (ev) => {
 setGa4Json(ev.target?.result as string);
 };
 reader.readAsText(file);
 };

 const handleGa4ConnectAll = async () => {
 // Tìm các workspace có property ID
 const toConnect = ga4Workspaces.filter(ws => ga4PropertyIds[ws.id]?.trim());
 if (toConnect.length === 0) {
 setGa4Results({ 0: { success: false, message: "Chưa nhập Property ID cho site nào" } });
 return;
 }
 // JSON phải có (upload mới hoặc đã lưu trước đó)
 const hasNewJson = ga4Json.trim().length > 0;
 const hasExistingCreds = ga4Workspaces.some(ws => ws.ga4_credentials_json);
 if (!hasNewJson && !hasExistingCreds) {
 setGa4Results({ 0: { success: false, message: "Cần upload file service-account.json" } });
 return;
 }
 setGa4Connecting(true); setGa4Results({});
 const results: Record<number, {success: boolean; message: string}> = {};
 for (const ws of toConnect) {
 try {
 const body: any = {
 workspace_id: ws.id,
 ga4_property_id: ga4PropertyIds[ws.id].trim(),
 };
 // Gửi JSON nếu upload mới, hoặc nếu workspace chưa có credentials
 if (hasNewJson) body.credentials_json = ga4Json;
 else if (ws.ga4_credentials_json) body.credentials_json = "__keep__"; // Signal to keep existing
 else body.credentials_json = "__reuse_existing__"; // Signal to copy from another site
 const res = await fetch(`${API_BASE}/api/v1/ga4/connect`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify(body),
 });
 const data = await res.json();
 results[ws.id] = { success: data.success, message: data.message || data.error || "" };
 } catch {
 results[ws.id] = { success: false, message: "Lỗi kết nối server" };
 }
 }
 setGa4Results(results);
 setGa4Connecting(false);
 };

 const handleTestOne = async (svc: ServiceConfig) => {
 setTestingKey(svc.key);
 try {
 const res = await fetch(`${API_BASE}/api/v1/settings${svc.testEndpoint}`, { method: "POST" });
 const result = await res.json();
 setTestResults(prev => ({ ...prev, [svc.key]: result }));
 } catch {
 setTestResults(prev => ({ ...prev, [svc.key]: { service: svc.name, configured: false, connected: false, message: "❌ Lỗi kết nối" } }));
 }
 finally { setTestingKey(null); }
 };

 const handleTestAll = async () => {
 setTestingAll(true);
 try {
 const res = await fetch(`${API_BASE}/api/v1/settings/test-all`, { method: "POST" });
 const data = await res.json();
 const results: Record<string, ServiceStatus> = {};
 data.services?.forEach((s: ServiceStatus) => {
 const key = SERVICES.find(svc => svc.name.toLowerCase().includes(s.service.toLowerCase().split(" ")[0]))?.key || s.service;
 results[key] = s;
 });
 setTestResults(results);
 } catch (e) { console.error(e); }
 finally { setTestingAll(false); }
 };

 // Computed stats
 const configuredCount = globalStatus ? SERVICES.filter(s => (globalStatus as any)[s.statusField]).length : 0;
 const connectedCount = Object.values(testResults).filter(r => r.connected).length;
 // "Kết nối OK" chỉ có nghĩa SAU khi đã test — trước đó hiện "—" thay vì 0 (tránh hiểu lầm là hỏng hết)
 const hasTested = Object.keys(testResults).length > 0;

 if (loading) return (
 <div className="min-h-screen bg-[#111315] flex items-center justify-center">
 <Loader2 className="text-emerald-400 animate-spin" size={32} />
 </div>
 );

 return (
 <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-3 md:p-6">
 {/* Header */}
 <div className="mb-6 flex items-start justify-between">
 <div>
 <h1 className="text-xl md:text-2xl font-bold text-white flex items-center gap-3">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-gray-600 to-gray-700 flex items-center justify-center">
 <Settings className="text-white" size={22} />
 </div>
 API Connections
 <span className="text-xs bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 px-2 py-0.5 rounded-full font-medium">v5.0</span>
 </h1>
 <p className="text-gray-500 mt-2 text-sm">Quản lý API keys — Nhập vào file <code className="text-amber-400">.env</code> và test kết nối</p>
 </div>
 <button onClick={handleTestAll} disabled={testingAll}
 className="bg-emerald-500 hover:bg-emerald-400 text-white font-bold py-2.5 px-5 rounded-lg flex items-center gap-2 text-sm transition-all active:scale-95 disabled:opacity-50">
 {testingAll ? <Loader2 size={16} className="animate-spin" /> : <RefreshCw size={16} />}
 Test All Connections
 </button>
 </div>

 <GoogleOAuthSettings />

 {/* Auth/session error — explains why statuses look empty (keys are fine) */}
 {statusAuthError && (
 <div className="mb-4 flex items-start gap-2.5 rounded-xl px-4 py-3 bg-amber-500/10 border border-amber-500/30">
 <span className="text-amber-400 mt-0.5">⚠</span>
 <p className="text-sm text-amber-200">{statusAuthError}</p>
 </div>
 )}

 {/* Summary Stats */}
 <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 mb-6">
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 text-center">
 <p className="text-xl md:text-2xl font-bold text-white">{SERVICES.length}</p>
 <p className="text-gray-500 text-xs mt-1">Tổng Services</p>
 </div>
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 text-center">
 <p className="text-xl md:text-2xl font-bold text-emerald-400">{configuredCount}</p>
 <p className="text-gray-500 text-xs mt-1">Đã cấu hình</p>
 </div>
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 text-center">
 <p className="text-xl md:text-2xl font-bold text-cyan-400">
 {hasTested ? connectedCount : "—"}
 </p>
 <p className="text-gray-500 text-xs mt-1">
 {hasTested ? "Kết nối OK" : "Chưa test"}
 </p>
 </div>
 </div>

 {/* Setup Guide */}
 <div className="bg-[#1A1D21] border border-amber-500/20 rounded-xl p-4 mb-6">
 <h3 className="text-amber-400 font-bold text-sm flex items-center gap-2 mb-2"><Key size={14} />Cách thêm API Key</h3>
 <div className="text-gray-400 text-xs space-y-1">
 <p>1. Mở file <code className="text-white bg-gray-800 px-1.5 py-0.5 rounded">.env</code> trong thư mục <code className="text-white bg-gray-800 px-1.5 py-0.5 rounded">backend/</code></p>
 <p>2. Điền API key vào đúng biến môi trường tương ứng</p>
 <p>3. Restart backend: <code className="text-emerald-400 bg-gray-800 px-1.5 py-0.5 rounded">uvicorn app.main:app --reload</code></p>
 <p>4. Bấm <strong className="text-white">"Test Connection"</strong> để kiểm tra</p>
 </div>
 </div>

 {/* Service Cards */}
 <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
 {SERVICES.map(svc => {
 const isConfigured = globalStatus ? (globalStatus as any)[svc.statusField] : false;
 const result = testResults[svc.key];
 const isTesting = testingKey === svc.key;

 const COLORS: Record<string, { border: string; icon: string; badge: string }> = {
 blue: { border: "border-blue-500/20", icon: "text-blue-400", badge: "bg-blue-500/10 text-blue-400" },
 emerald: { border: "border-emerald-500/20", icon: "text-emerald-400", badge: "bg-emerald-500/10 text-emerald-400" },
 violet: { border: "border-violet-500/20", icon: "text-violet-400", badge: "bg-violet-500/10 text-violet-400" },
 orange: { border: "border-orange-500/20", icon: "text-orange-400", badge: "bg-orange-500/10 text-orange-400" },
 cyan: { border: "border-cyan-500/20", icon: "text-cyan-400", badge: "bg-cyan-500/10 text-cyan-400" },
 sky: { border: "border-sky-500/20", icon: "text-sky-400", badge: "bg-sky-500/10 text-sky-400" },
 amber: { border: "border-amber-500/20", icon: "text-amber-400", badge: "bg-amber-500/10 text-amber-400" },
 rose: { border: "border-rose-500/20", icon: "text-rose-400", badge: "bg-rose-500/10 text-rose-400" },
 indigo: { border: "border-indigo-500/20", icon: "text-indigo-400", badge: "bg-indigo-500/10 text-indigo-400" },
 };
 const c = COLORS[svc.color] || COLORS.blue;

 return (
 <div key={svc.key}
 className={`bg-[#1A1D21] border ${result?.connected ? "border-emerald-500/30" : result?.configured === false && result ? "border-red-500/20" : "border-gray-800"} rounded-xl p-5 hover:border-gray-700 transition-all`}>
 <div className="flex items-start justify-between mb-3">
 <div className="flex items-center gap-3">
 <div className={`w-9 h-9 rounded-lg bg-[#111315] flex items-center justify-center ${c.icon}`}>
 {svc.icon}
 </div>
 <div>
 <h3 className="text-white font-bold text-sm">{svc.name}</h3>
 <p className="text-gray-600 text-[10px] mt-0.5">{svc.description}</p>
 </div>
 </div>
 {/* Status Badge */}
 <div className="flex items-center gap-1.5">
 {svc.key === "dataforseo" && globalStatus?.dataforseo_balance != null && (
 <span
 title="Số dư tài khoản DataForSEO — nạp thêm khi gần hết"
 className={`text-[10px] px-2 py-0.5 rounded-full font-semibold ${globalStatus.dataforseo_balance < 5 ? "bg-red-500/15 text-red-400" : "bg-emerald-500/10 text-emerald-400"}`}>
 ${globalStatus.dataforseo_balance}{globalStatus.dataforseo_balance < 5 ? " · nạp thêm" : ""}
 </span>
 )}
 {isConfigured ? (
 <span className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 font-medium flex items-center gap-1">
 <CheckCircle size={10} />Configured
 </span>
 ) : (
 <span className="text-[10px] px-2 py-0.5 rounded-full bg-gray-500/10 text-gray-500 font-medium flex items-center gap-1">
 <AlertCircle size={10} />Not Set
 </span>
 )}
 </div>
 </div>

 {/* Env Keys */}
 <div className="flex flex-wrap gap-1 mb-3">
 {svc.envKeys.map(key => (
 <code key={key} className="text-[9px] px-1.5 py-0.5 rounded bg-[#111315] text-gray-500 font-mono">{key}</code>
 ))}
 </div>

 {/* Test Result */}
 {result && (
 <div className={`text-xs p-2.5 rounded-lg mb-3 ${
 result.connected ? "bg-emerald-500/5 text-emerald-400 border border-emerald-500/10" :
 result.configured ? "bg-red-500/5 text-red-400 border border-red-500/10" :
 "bg-gray-500/5 text-gray-500 border border-gray-500/10"
 }`}>
 <p>{result.message}</p>
 {result.details && <p className="text-gray-500 text-[10px] mt-0.5">{result.details}</p>}
 </div>
 )}

 {/* Actions */}
 <div className="flex items-center justify-between">
 <button onClick={() => handleTestOne(svc)} disabled={isTesting}
 className="text-xs text-gray-400 hover:text-white flex items-center gap-1.5 transition-all disabled:opacity-40">
 {isTesting ? <Loader2 size={12} className="animate-spin" /> : <Wifi size={12} />}
 Test Connection
 </button>
 {svc.setupUrl && (
 <a href={svc.setupUrl} target="_blank" rel="noreferrer"
 className="text-[10px] text-gray-600 hover:text-gray-400 transition-all">
 Đăng ký →
 </a>
 )}
 </div>
 </div>
 );
 })}
 </div>

 {/* WordPress Note */}
 <div className="mt-6 bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <h3 className="text-white font-bold text-sm flex items-center gap-2 mb-2"><Shield size={14} className="text-purple-400" />WordPress & Workspace-specific Keys</h3>
 <p className="text-gray-500 text-xs">
 WordPress credentials (URL, Username, App Password), và Telegram Chat ID
 — được cấu hình <strong className="text-white">per-workspace</strong> qua trang{" "}
 <a href="/workspaces" className="text-violet-400 hover:text-violet-300">Workspaces →</a>
 </p>
 {globalStatus && (
 <div className="flex gap-3 mt-3 text-[10px]">
 <span className={`flex items-center gap-1 ${globalStatus.wp_configured ? "text-emerald-400" : "text-gray-600"}`}>
 {globalStatus.wp_configured ? <CheckCircle size={10} /> : <XCircle size={10} />}
 WP Default: {globalStatus.wp_configured ? "✓" : "✗"}
 </span>
 <span className="text-gray-500">SEO Plugin: <strong className="text-white">{globalStatus.wp_seo_plugin === "rankmath" ? "Rank Math" : "Yoast SEO"}</strong></span>
 </div>
 )}
 </div>

 {/* ═══ GA4 CONNECTION — BATCH ALL SITES ═══ */}
 <div className="mt-6 bg-[#1A1D21] border border-indigo-500/20 rounded-xl p-5">
 <h3 className="text-white font-bold text-sm flex items-center gap-2 mb-1">
 <BarChart3 size={16} className="text-indigo-400" />
 Google Analytics 4 — Kết nối tất cả sites
 </h3>
 <p className="text-gray-600 text-[10px] mb-4">Nhập Property ID cho từng site, upload 1 file JSON dùng chung → nhấn "Kết nối tất cả"</p>

 {/* All workspaces — Property ID inputs */}
 <div className="space-y-3 mb-4">
 {ga4Workspaces.map(ws => (
 <div key={ws.id} className={`flex items-center gap-3 p-3 rounded-lg border transition-all ${
 ga4Results[ws.id]?.success ? "border-emerald-500/30 bg-emerald-500/5" :
 ga4Results[ws.id] && !ga4Results[ws.id].success ? "border-red-500/30 bg-red-500/5" :
 ws.ga4_credentials_json ? "border-indigo-500/20 bg-indigo-500/5" : "border-gray-800 bg-[#111315]"
 }`}>
 {/* Status icon */}
 <div className="w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0" style={{background: ga4Results[ws.id]?.success ? 'rgba(16,185,129,0.15)' : ws.ga4_credentials_json ? 'rgba(99,102,241,0.15)' : 'rgba(75,85,99,0.15)'}}>
 {ga4Results[ws.id]?.success ? <CheckCircle size={14} className="text-emerald-400" /> :
 ws.ga4_credentials_json ? <CheckCircle size={14} className="text-indigo-400" /> :
 <AlertCircle size={14} className="text-gray-500" />}
 </div>

 {/* Site name */}
 <div className="w-40 flex-shrink-0">
 <p className="text-white text-sm font-medium truncate">{ws.name}</p>
 <p className="text-gray-600 text-[10px] truncate">{ws.site_url}</p>
 </div>

 {/* Property ID input */}
 <input
 type="text"
 value={ga4PropertyIds[ws.id] || ""}
 onChange={(e) => setGa4PropertyIds(prev => ({...prev, [ws.id]: e.target.value}))}
 placeholder="GA4 Property ID (vd: 405256251)"
 className="flex-1 bg-[#1A1D21] border border-gray-700 rounded-lg px-3 py-2 text-sm text-white placeholder:text-gray-600 focus:outline-none focus:border-indigo-500/50"
 />

 {/* Result message */}
 {ga4Results[ws.id] && (
 <span className={`text-[10px] flex-shrink-0 ${ga4Results[ws.id].success ? "text-emerald-400" : "text-red-400"}`}>
 {ga4Results[ws.id].message.substring(0, 40)}
 </span>
 )}
 </div>
 ))}
 </div>

 {/* JSON Upload — shared for all */}
 <div className="mb-4">
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-1.5">Service Account JSON <span className="text-gray-600">(dùng chung cho tất cả sites)</span></label>
 <div className="relative">
 <input type="file" accept=".json" onChange={handleGa4FileUpload}
 className="absolute inset-0 opacity-0 cursor-pointer z-10" />
 <div className={`border-2 border-dashed rounded-lg px-4 py-3 text-center transition-all ${
 ga4JsonName ? "border-indigo-500/30 bg-indigo-500/5" : "border-gray-700 hover:border-gray-600"
 }`}>
 {ga4JsonName ? (
 <div className="flex items-center justify-center gap-2">
 <CheckCircle size={14} className="text-indigo-400" />
 <span className="text-indigo-400 text-sm font-medium">{ga4JsonName}</span>
 {ga4Json.length > 0 && <span className="text-gray-500 text-xs">({(ga4Json.length / 1024).toFixed(1)} KB)</span>}
 </div>
 ) : (
 <div>
 <Upload size={18} className="text-gray-600 mx-auto mb-1" />
 <p className="text-gray-500 text-xs">Kéo thả hoặc click để upload <strong className="text-white">service-account.json</strong></p>
 </div>
 )}
 </div>
 </div>
 </div>

 {/* Batch Connect Button */}
 <div className="flex items-center gap-3">
 <button onClick={handleGa4ConnectAll} disabled={ga4Connecting}
 className="bg-indigo-500 hover:bg-indigo-400 text-white font-bold py-2.5 px-6 rounded-lg text-sm flex items-center gap-2 transition-all active:scale-95 disabled:opacity-50">
 {ga4Connecting ? <Loader2 size={14} className="animate-spin" /> : <Wifi size={14} />}
 {ga4Connecting ? "Đang kết nối..." : `Kết nối tất cả (${ga4Workspaces.filter(ws => ga4PropertyIds[ws.id]?.trim()).length} sites)`}
 </button>
 <span className="text-gray-600 text-[10px]">Nhập Property ID → Upload JSON → Nhấn 1 lần → Lưu vĩnh viễn</span>
 </div>

 {/* Global error */}
 {ga4Results[0] && (
 <div className="mt-3 text-xs p-3 rounded-lg bg-red-500/5 text-red-400 border border-red-500/10">
 <XCircle size={12} className="inline mr-1" />{ga4Results[0].message}
 </div>
 )}
 </div>

 {/* ═══ Revenue Config Section ═══════════════════════════════════ */}
 {false && (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <h3 className="text-white font-bold text-sm flex items-center gap-2 mb-1">
 <DollarSign size={16} className="text-amber-400" />
 Cấu hình Giá trị Chuyển đổi
 </h3>
 <p className="text-gray-600 text-[10px] mb-4">Revenue (est.) = Conversions × Giá trị bạn khai — áp dụng cho ROI Dashboard</p>

 {/* Industry */}
 <div className="mb-4">
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-1.5">Ngành của bạn</label>
 <select value={revIndustry} onChange={e => setRevIndustry(e.target.value)}
 className="bg-[#111315] border border-gray-700 text-sm text-white rounded-lg px-3 py-2 w-full focus:outline-none focus:border-amber-500/50">
 <option value="dich_vu">🏢 Dịch vụ</option>
 <option value="ecommerce">🛒 Ecommerce</option>
 <option value="b2b">🤝 B2B</option>
 <option value="saas">💻 SaaS</option>
 <option value="giao_duc">📚 Giáo dục</option>
 <option value="bat_dong_san">🏠 Bất động sản</option>
 </select>
 </div>

 {/* Conversion values */}
 <div className="space-y-3 mb-4">
 {[
 { key: "form_lien_he", label: "📋 Form liên hệ", placeholder: "500,000" },
 { key: "dang_ky_tu_van", label: "📞 Đăng ký tư vấn", placeholder: "1,000,000" },
 { key: "tai_tai_lieu", label: "📥 Tải tài liệu", placeholder: "100,000" },
 { key: "mua_hang", label: "🛒 Mua hàng", placeholder: "Lấy từ GA4" },
 ].map(ct => (
 <div key={ct.key} className="flex items-center gap-3">
 <span className="text-gray-400 text-xs w-40 flex-shrink-0">{ct.label}</span>
 <div className="flex-1 relative">
 <input
 type="number"
 value={revConfig[ct.key] || ""}
 onChange={e => setRevConfig(prev => ({...prev, [ct.key]: parseInt(e.target.value) || 0}))}
 placeholder={ct.placeholder}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-white placeholder:text-gray-600 focus:outline-none focus:border-amber-500/50 pr-10"
 />
 <span className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-600 text-xs">đ</span>
 </div>
 </div>
 ))}
 </div>

 {/* Save button */}
 <div className="flex items-center gap-3">
 <button
 onClick={async () => {
 setRevSaving(true);
 setRevSaved(false);
 try {
 const items = ga4Workspaces.map(ws => ({
 workspace_id: ws.id,
 industry: revIndustry,
 revenue_config: revConfig,
 }));
 await fetch(`${API_BASE}/api/v1/workspaces/revenue-config/batch`, {
 method: "POST",
 headers: {"Content-Type": "application/json"},
 body: JSON.stringify(items),
 });
 setRevSaved(true);
 setTimeout(() => setRevSaved(false), 3000);
 } catch (e) { console.error(e); }
 finally { setRevSaving(false); }
 }}
 disabled={revSaving}
 className="bg-amber-500 hover:bg-amber-400 text-white font-bold py-2.5 px-6 rounded-lg text-sm flex items-center gap-2 transition-all active:scale-95 disabled:opacity-50">
 {revSaving ? <Loader2 size={14} className="animate-spin" /> : <DollarSign size={14} />}
 {revSaving ? "Đang lưu..." : "💾 Lưu cấu hình"}
 </button>
 {revSaved && <span className="text-emerald-400 text-xs flex items-center gap-1"><CheckCircle size={12} />Đã lưu cho tất cả sites!</span>}
 <span className="text-gray-600 text-[10px]">Revenue ước tính dựa trên giá trị bạn cài</span>
 </div>
 </div>
 )}
 </div>
 );
}
