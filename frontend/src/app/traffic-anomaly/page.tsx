"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
 AlertTriangle, TrendingDown, TrendingUp, Eye, ArrowDown, ArrowUp,
 BarChart3, CheckCircle, XCircle, RefreshCw, Loader2, Activity,
 Globe, Shield, Zap, Clock, ChevronLeft, ChevronRight, Search,
 MousePointer, Monitor, Settings, Save, Send, Sparkles, Users
} from "lucide-react";
import { toast } from "sonner";
import { useWorkspaceContextSync } from "@/hooks/useWorkspaceContextSync";
import { WorkspaceSwitcher } from "@/components/WorkspaceSwitcher";
import { apiFetch } from "@/lib/apiFetch";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

type Anomaly = {
 id: number;
 workspace_id: number;
 page_url: string;
 keyword: string | null;
 clicks_current: number;
 clicks_previous: number;
 impressions_current: number;
 impressions_previous: number;
 ctr_current: number;
 ctr_previous: number;
 position_current: number;
 position_previous: number;
 clicks_change_pct: number;
 impressions_change_pct: number;
 ctr_change_pct: number;
 position_change: number;
 severity: string;
 diagnosis_code: string;
 diagnosis_reason: string;
 sessions_current?: number | null;
 sessions_previous?: number | null;
 users_current?: number | null;
 bounce_rate_current?: number | null;
 bounce_rate_previous?: number | null;
 sessions_change_pct?: number | null;
 ai_summary: string | null;
 recurrence_count?: number;
 is_resolved: boolean;
 detected_at: string;
 period_start: string;
 period_end: string;
};

type Summary = {
 this_week: { critical: number; warning: number; positive: number; total: number };
 this_month: { critical: number; warning: number; positive: number; total: number; resolved: number };
 last_detection: string | null;
};

const SEVERITY_CONFIG: Record<string, { label: string; color: string; bg: string; icon: React.ElementType }> = {
 critical: { label: "Nghiêm trọng", color: "text-red-400", bg: "from-red-500/20 to-red-600/5 border-red-500/30", icon: XCircle },
 warning: { label: "Cảnh báo", color: "text-amber-400", bg: "from-amber-500/20 to-amber-600/5 border-amber-500/30", icon: AlertTriangle },
 positive: { label: "Tích cực", color: "text-emerald-400", bg: "from-emerald-500/20 to-emerald-600/5 border-emerald-500/30", icon: TrendingUp },
 info: { label: "Thông tin", color: "text-cyan-400", bg: "from-cyan-500/20 to-cyan-600/5 border-cyan-500/30", icon: Eye },
};

const DIAGNOSIS_CONFIG: Record<string, { label: string; icon: React.ElementType }> = {
 rank_drop: { label: "Tụt thứ hạng", icon: ArrowDown },
 trend_decline: { label: "Xu hướng giảm", icon: TrendingDown },
 ctr_loss: { label: "Mất CTR", icon: MousePointer },
 general_drop: { label: "Giảm chung", icon: Activity },
 rank_boost: { label: "Tăng thứ hạng", icon: ArrowUp },
 trend_surge: { label: "Trend tăng", icon: TrendingUp },
 traffic_spike: { label: "Traffic spike", icon: Zap },
};

export default function TrafficAnomalyPage() {
 const [workspaces, setWorkspaces] = useState<any[]>([]);
 const [selectedWs, setSelectedWs] = useState(0);
 useWorkspaceContextSync(workspaces, selectedWs, setSelectedWs);
 const [summary, setSummary] = useState<Summary | null>(null);
 const [anomalies, setAnomalies] = useState<Anomaly[]>([]);
 const [pagination, setPagination] = useState({ page: 1, total: 0, total_pages: 0 });
 const [filter, setFilter] = useState<string>("all");
 const [loading, setLoading] = useState(false);
 const [detecting, setDetecting] = useState(false);
 const [error, setError] = useState<string | null>(null);
 const [loadError, setLoadError] = useState<string | null>(null);
 const [summaryError, setSummaryError] = useState<string | null>(null);
 const [workspacesError, setWorkspacesError] = useState<string | null>(null);

 // Settings Modal State
 const [showSettings, setShowSettings] = useState(false);
 const [settingsLoaded, setSettingsLoaded] = useState(false);
 const [settingsSaving, setSettingsSaving] = useState(false);
 const [settingsError, setSettingsError] = useState<string | null>(null);
 const [settings, setSettings] = useState({
 clickDropThreshold: 25,
 posDropThreshold: 3,
 ctrDropThreshold: 20,
 impressionDropThreshold: 20,
 notifyTelegram: true,
 });

 const loadSettings = useCallback(async () => {
 if (!selectedWs) return;
 setSettingsLoaded(false);
 setSettingsError(null);
 const result = await apiFetch<any>(`${API}/api/v1/anomaly/settings/${selectedWs}`);
 if (result.ok) {
 setSettings({
 clickDropThreshold: result.data.clickDropThreshold ?? 25,
 posDropThreshold: result.data.posDropThreshold ?? 3,
 ctrDropThreshold: result.data.ctrDropThreshold ?? 20,
 impressionDropThreshold: result.data.impressionDropThreshold ?? 20,
 notifyTelegram: result.data.notifyTelegram ?? true,
 });
 } else {
 console.error("Load anomaly settings failed:", result.error);
 setSettingsError(result.error);
 }
 setSettingsLoaded(true);
 }, [selectedWs]);

 const saveSettings = useCallback(async () => {
 if (!selectedWs) return;
 setSettingsSaving(true);
 try {
 await fetch(`${API}/api/v1/anomaly/settings/${selectedWs}`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify(settings),
 });
 setShowSettings(false);
 } catch (err) { console.error("Save anomaly settings failed:", err); }
 finally { setSettingsSaving(false); }
 }, [selectedWs, settings]);

 // Load workspaces
 useEffect(() => {
 apiFetch<{ workspaces: any[] }>(`${API}/api/v1/workspaces/`).then(result => {
 if (result.ok) {
 setWorkspacesError(null);
 const ws = result.data.workspaces || [];
 setWorkspaces(ws);
 if (ws.length > 0 && selectedWs === 0) setSelectedWs(ws[0].id);
 } else {
 setWorkspacesError(result.error);
 }
 });
 }, []);

 // Load dashboard when workspace changes
 useEffect(() => {
 if (!selectedWs) return;
 // Load settings first so thresholds are applied to newly loaded anomalies
 loadSettings().then(() => {
   loadSummary();
   loadAnomalies(1);
 });
 }, [selectedWs]);

 const loadSummary = useCallback(async () => {
 if (!selectedWs) return;
 const result = await apiFetch<Summary>(`${API}/api/v1/anomaly/summary/${selectedWs}`);
 if (result.ok) {
 setSummaryError(null);
 setSummary(result.data);
 } else {
 setSummaryError(result.error);
 }
 }, [selectedWs]);

 const loadAnomalies = useCallback(async (page = 1) => {
 if (!selectedWs) return;
 setLoading(true);
 setLoadError(null);
 const params = new URLSearchParams({ page: String(page), per_page: "15", days: "30" });
 if (filter !== "all") params.set("severity", filter);
 const result = await apiFetch<{ anomalies: Anomaly[]; pagination: typeof pagination }>(
   `${API}/api/v1/anomaly/list/${selectedWs}?${params}`
 );
 if (result.ok) {
 setAnomalies(result.data.anomalies || []);
 setPagination(result.data.pagination || { page: 1, total: 0, total_pages: 0 });
 } else {
 setLoadError(result.error);
 }
 setLoading(false);
 }, [selectedWs, filter]);

 useEffect(() => {
 if (selectedWs) {
   setPagination(prev => ({ ...prev, page: 1 }));
   loadAnomalies(1);
 }
 }, [filter]);

 const handleDetect = useCallback(async () => {
 if (!selectedWs || detecting) return;
 setDetecting(true); setError(null);
 try {
 const res = await fetch(`${API}/api/v1/anomaly/detect/${selectedWs}`, { method: "POST" });
 const data = await res.json();
 if (!res.ok) throw new Error(data.detail || "Detection failed");
 loadSummary();
 loadAnomalies(1);
 } catch (e: any) { setError(e.message); }
 finally { setDetecting(false); }
 }, [selectedWs, detecting, loadSummary, loadAnomalies]);

 const handleResolve = useCallback(async (id: number) => {
 try {
 const res = await fetch(`${API}/api/v1/anomaly/resolve/${id}`, { method: "POST" });
 if (!res.ok) throw new Error(`HTTP ${res.status}`);
 loadAnomalies(pagination.page);
 loadSummary();
 } catch (err) {
 console.error("Resolve anomaly failed:", err);
 toast.error("Không thể đánh dấu đã xử lý — vui lòng thử lại");
 }
 }, [pagination.page, loadAnomalies, loadSummary]);

 return (
 <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-3 md:p-6">
 {/* Header */}
 <div className="flex items-start justify-between mb-6">
 <div>
 <h1 className="text-xl md:text-2xl font-bold text-white flex items-center gap-3">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-red-500 to-amber-500 flex items-center justify-center">
 <Activity className="text-white" size={22} />
 </div>
 Traffic Anomaly Detection
 <span className="text-[10px] bg-red-500/10 text-red-400 px-2 py-0.5 rounded-full font-semibold">v1.0</span>
 </h1>
 <p className="text-gray-500 mt-1.5 text-sm">
 Giám sát biến động Traffic theo tuần — Chẩn đoán bằng dữ liệu GSC thực (không AI đoán mò)
 </p>
 </div>
 <div className="flex items-center gap-3">
 <WorkspaceSwitcher value={selectedWs} onChange={setSelectedWs} />
 </div>
 </div>

 {/* Action Bar */}
 <div className="flex items-center gap-3 mb-5">
 <button onClick={handleDetect} disabled={detecting}
 className="bg-gradient-to-r from-red-500 to-amber-500 hover:from-red-400 hover:to-amber-400 disabled:from-gray-700 disabled:to-gray-700 text-white disabled:text-gray-500 font-bold py-2.5 px-6 rounded-lg transition-all flex items-center gap-2 shadow-[0_0_20px_rgba(239,68,68,0.2)] active:scale-95 disabled:shadow-none">
 {detecting ? <><Loader2 size={18} className="animate-spin" />Đang quét...</>
 : <><Shield size={18} />Quét Anomaly Ngay</>}
 </button>
 <button onClick={() => { loadSummary(); loadAnomalies(1); }}
 className="px-3 py-2.5 bg-[#1A1D21] border border-gray-700 rounded-lg text-gray-400 hover:text-white transition-all" title="Làm mới">
 <RefreshCw size={16} />
 </button>
 <button onClick={() => setShowSettings(true)}
 className="px-3 py-2.5 bg-[#1A1D21] border border-gray-700 rounded-lg text-gray-400 hover:text-white transition-all flex items-center gap-2" title="Cấu hình Alert Rules">
 <Settings size={16} />
 <span className="text-sm font-medium hidden sm:inline">Alert Rules</span>
 </button>
 {summary?.last_detection && (
 <span className="ml-auto text-xs text-gray-500 flex items-center gap-1.5 hidden md:flex">
 <Clock size={12} /> Quét gần nhất: {new Date(summary.last_detection).toLocaleDateString("vi-VN")}
 </span>
 )}
 </div>

 {error && (
 <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-4 mb-5 flex items-start gap-3">
 <AlertTriangle className="text-red-400 shrink-0" size={18} />
 <p className="text-red-400 text-sm">{error}</p>
 <button onClick={() => setError(null)} className="ml-auto text-red-400 hover:text-red-300">✕</button>
 </div>
 )}

 {workspacesError && (
 <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-4 mb-5 flex items-start gap-3">
 <AlertTriangle className="text-red-400 shrink-0" size={18} />
 <p className="text-red-400 text-sm flex-1">Không thể tải danh sách workspace — {workspacesError}</p>
 <button onClick={() => window.location.reload()}
 className="text-[10px] bg-red-500/10 text-red-400 border border-red-500/30 px-3 py-1.5 rounded-lg flex items-center gap-1 hover:bg-red-500/20 transition-all shrink-0">
 <RefreshCw size={9} /> Thử lại
 </button>
 </div>
 )}

 {settingsError && (
 <div className="bg-amber-500/10 border border-amber-500/30 rounded-xl p-4 mb-5 flex items-start gap-3">
 <AlertTriangle className="text-amber-400 shrink-0" size={18} />
 <p className="text-amber-400 text-sm flex-1">Không thể tải cấu hình Alert Rules đã lưu — đang dùng ngưỡng mặc định ({settingsError})</p>
 <button onClick={loadSettings}
 className="text-[10px] bg-amber-500/10 text-amber-400 border border-amber-500/30 px-3 py-1.5 rounded-lg flex items-center gap-1 hover:bg-amber-500/20 transition-all shrink-0">
 <RefreshCw size={9} /> Thử lại
 </button>
 </div>
 )}

 {/* Summary Cards */}
 {summaryError ? (
 <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-4 mb-5 flex items-start gap-3">
 <AlertTriangle className="text-red-400 shrink-0" size={18} />
 <p className="text-red-400 text-sm flex-1">Không thể tải số liệu tổng quan — {summaryError}</p>
 <button onClick={loadSummary}
 className="text-[10px] bg-red-500/10 text-red-400 border border-red-500/30 px-3 py-1.5 rounded-lg flex items-center gap-1 hover:bg-red-500/20 transition-all shrink-0">
 <RefreshCw size={9} /> Thử lại
 </button>
 </div>
 ) : summary && (
 <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-3 mb-5">
 <SummaryCard label="Tuần này" value={summary.this_week.total} color="gray" icon={BarChart3} />
 <SummaryCard label="Nghiêm trọng" value={summary.this_week.critical} color="red" icon={XCircle} />
 <SummaryCard label="Cảnh báo" value={summary.this_week.warning} color="amber" icon={AlertTriangle} />
 <SummaryCard label="Tích cực" value={summary.this_week.positive} color="emerald" icon={TrendingUp} />
 <SummaryCard label="30 ngày" value={summary.this_month.total} color="cyan" icon={Monitor} />
 <SummaryCard label="Đã xử lý" value={summary.this_month.resolved} color="blue" icon={CheckCircle} />
 </div>
 )}

 {/* Filter Buttons */}
 <div className="flex gap-2 mb-5 overflow-x-auto pb-2 scrollbar-hide">
 {[
 { key: "all", label: "Tất cả" },
 { key: "critical", label: "🔴 Nghiêm trọng" },
 { key: "warning", label: "⚠️ Cảnh báo" },
 { key: "positive", label: "📈 Tích cực" },
 ].map(f => (
 <button key={f.key} onClick={() => setFilter(f.key)}
 className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all ${
 filter === f.key
 ? "bg-red-500/10 text-red-400 border border-red-500/30"
 : "text-gray-500 hover:text-gray-300 border border-gray-800"
 }`}>{f.label}</button>
 ))}
 </div>

 {/* Anomalies List */}
 <div className="space-y-3">
 {loading && (
 <div className="flex items-center justify-center py-20 gap-3 text-gray-500">
 <Loader2 className="animate-spin" size={24} />
 <span>Đang tải dữ liệu...</span>
 </div>
 )}

 {!loading && loadError && (
 <div className="flex flex-col items-center py-20 gap-3 text-gray-500">
 <AlertTriangle size={40} className="text-red-400" />
 <p className="text-red-400">Không thể tải danh sách anomaly — {loadError}</p>
 <button onClick={() => loadAnomalies(pagination.page || 1)}
 className="mt-1 px-4 py-2 bg-[#1A1D21] border border-gray-700 rounded-lg text-gray-300 hover:text-white transition-all flex items-center gap-2 text-sm">
 <RefreshCw size={14} /> Thử lại
 </button>
 </div>
 )}

 {!loading && !loadError && anomalies.length === 0 && (
 <div className="flex flex-col items-center py-20 gap-4 text-gray-500">
 <Shield size={40} className="text-gray-600" />
 <p>Chưa có anomaly nào được phát hiện.</p>
 <p className="text-xs">Nhấn &quot;Quét Anomaly Ngay&quot; để bắt đầu phân tích GSC data.</p>
 </div>
 )}

 {!loading && !loadError && anomalies.map(a => {
 const sev = SEVERITY_CONFIG[a.severity] || SEVERITY_CONFIG.info;
 const diag = DIAGNOSIS_CONFIG[a.diagnosis_code] || { label: a.diagnosis_code, icon: Activity };
 const SevIcon = sev.icon;
 const DiagIcon = diag.icon;

 return (
 <div key={a.id}
 className={`bg-gradient-to-r ${sev.bg} border rounded-xl p-5 transition-all hover:scale-[1.005] ${a.is_resolved ? "opacity-60" : ""}`}>
 <div className="flex items-start justify-between gap-4">
 {/* Left: Info */}
 <div className="flex-1 min-w-0">
 <div className="flex items-center gap-2.5 mb-2">
 <SevIcon size={16} className={sev.color} />
 <span className={`text-xs font-bold uppercase tracking-wider ${sev.color}`}>{sev.label}</span>
 <span className={`px-2 py-0.5 rounded text-[10px] font-bold bg-gray-800/50 ${sev.color}`}>
 <DiagIcon size={10} className="inline mr-1" />{diag.label}
 </span>
 {(a.recurrence_count ?? 0) >= 2 && !a.is_resolved && (
 <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-orange-500/10 text-orange-400 border border-orange-500/20">
   🔁 {(a.recurrence_count ?? 0) + 1} tuần
 </span>
 )}
 {a.is_resolved && (
 <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-500/10 text-emerald-400">✓ Đã xử lý</span>
 )}
 </div>

 {/* URL */}
 <a href={a.page_url} target="_blank" rel="noreferrer"
 className="font-mono text-sm text-gray-200 hover:text-red-400 transition-colors truncate block max-w-[600px]"
 title={a.page_url}>
 {a.page_url}
 </a>

 {/* Diagnosis */}
 <p className="text-sm text-gray-400 mt-2">{a.diagnosis_reason}</p>

 {/* AI Summary */}
 {a.ai_summary && (
 <div className="mt-2 p-3 bg-violet-500/10 border border-violet-500/20 rounded-lg">
 <p className="text-[10px] text-violet-400 font-bold uppercase tracking-wider mb-1 flex items-center gap-1">
 <Sparkles size={10} /> AI Analysis
 </p>
 <p className="text-xs text-gray-300 leading-relaxed">{a.ai_summary}</p>
 </div>
 )}

 {/* Metrics Grid */}
 <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mt-3">
 <MetricPill
 label="Clicks" current={a.clicks_current} previous={a.clicks_previous}
 changePct={a.clicks_change_pct} />
 <MetricPill
 label="Impressions" current={a.impressions_current} previous={a.impressions_previous}
 changePct={a.impressions_change_pct} />
 <MetricPill
 label="CTR" current={`${a.ctr_current}%`} previous={`${a.ctr_previous}%`}
 changePct={a.ctr_change_pct} />
 <MetricPill
 label="Position" current={`#${a.position_current}`} previous={`#${a.position_previous}`}
 changePct={-a.position_change} inverted />
 {a.sessions_current != null && (
 <MetricPill
 label="GA4 Sessions" current={a.sessions_current} previous={a.sessions_previous ?? 0}
 changePct={a.sessions_change_pct ?? 0} />
 )}
 {a.bounce_rate_current != null && (
 <MetricPill
 label="Bounce Rate"
 current={`${a.bounce_rate_current.toFixed(0)}%`}
 previous={`${(a.bounce_rate_previous ?? 0).toFixed(0)}%`}
 changePct={a.bounce_rate_previous != null
 ? ((a.bounce_rate_current - a.bounce_rate_previous) / Math.max(a.bounce_rate_previous, 1)) * 100
 : 0}
 inverted />
 )}
 </div>
 </div>

 {/* Right: Actions */}
 <div className="flex flex-col items-end gap-2 shrink-0">
 <span className="text-[10px] text-gray-500">
 {new Date(a.detected_at).toLocaleDateString("vi-VN")}
 </span>
 <span className="text-[10px] text-gray-600">{a.period_start} → {a.period_end}</span>
 {!a.is_resolved && (
 <button onClick={() => handleResolve(a.id)}
 className="mt-2 px-3 py-1 bg-emerald-500/10 text-emerald-400 rounded-lg text-[11px] hover:bg-emerald-500/20 transition-all">
 ✓ Đã xử lý
 </button>
 )}
 </div>
 </div>
 </div>
 );
 })}
 </div>

 {/* Pagination */}
 {pagination.total_pages > 1 && (
 <div className="mt-5 flex items-center justify-between">
 <span className="text-xs text-gray-500">
 {pagination.total} anomalies — Trang {pagination.page}/{pagination.total_pages}
 </span>
 <div className="flex gap-1">
 <button onClick={() => loadAnomalies(pagination.page - 1)} disabled={pagination.page <= 1}
 className="p-1.5 rounded bg-gray-800 text-gray-400 disabled:opacity-30 hover:bg-gray-700">
 <ChevronLeft size={14} />
 </button>
 <button onClick={() => loadAnomalies(pagination.page + 1)} disabled={pagination.page >= pagination.total_pages}
 className="p-1.5 rounded bg-gray-800 text-gray-400 disabled:opacity-30 hover:bg-gray-700">
 <ChevronRight size={14} />
 </button>
 </div>
 </div>
 )}

 {/* Algorithm Info */}
 <div className="mt-8 bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <h3 className="text-white text-sm font-bold mb-3 flex items-center gap-2">
 <Shield size={16} className="text-red-400" />
 Thuật toán Chẩn đoán (100% Hard Data)
 </h3>
 <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs text-gray-400">
 <div className="bg-[#111315] rounded-lg p-3 border border-gray-800/50">
 <p className="text-red-400 font-bold mb-1">Bước 1: Position Check</p>
 <p>Nếu thứ hạng tụt ≥ 3 vị trí → <strong className="text-red-400">Tụt hạng</strong></p>
 <p className="text-gray-600 mt-1">Nguyên nhân: Đối thủ lên hoặc Google update</p>
 </div>
 <div className="bg-[#111315] rounded-lg p-3 border border-gray-800/50">
 <p className="text-amber-400 font-bold mb-1">Bước 2: Impressions Check</p>
 <p>Nếu Position ổn nhưng Impressions giảm ≥ 20% → <strong className="text-amber-400">Trend giảm</strong></p>
 <p className="text-gray-600 mt-1">Nguyên nhân: Mùa vụ / Trend hết hot</p>
 </div>
 <div className="bg-[#111315] rounded-lg p-3 border border-gray-800/50">
 <p className="text-cyan-400 font-bold mb-1">Bước 3: CTR Check</p>
 <p>Nếu cả hai ổn nhưng CTR giảm ≥ {settings.ctrDropThreshold}% → <strong className="text-cyan-400">Mất CTR</strong></p>
 <p className="text-gray-600 mt-1">Nguyên nhân: Đối thủ có Title hấp dẫn hơn</p>
 </div>
 </div>
 </div>

 {/* Settings Modal */}
 {showSettings && (
 <div className="fixed inset-0 bg-black/60 z-50 flex items-center justify-center p-4">
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl shadow-2xl w-full max-w-lg overflow-hidden">
 <div className="flex justify-between items-center p-5 border-b border-gray-800 bg-[#111315]">
 <h3 className="font-bold text-white text-lg flex items-center gap-2"><Settings size={18} className="text-violet-400"/> Cấu hình Alert Rules</h3>
 <button onClick={() => setShowSettings(false)} className="text-gray-400 hover:text-white transition-colors">✕</button>
 </div>
 <div className="p-6 space-y-5">
 <div>
 <h4 className="text-sm font-bold text-gray-300 mb-3 uppercase tracking-wider">Ngưỡng cảnh báo (Thresholds)</h4>
 <div className="space-y-4">
 <div>
 <label className="text-xs text-gray-400 mb-1.5 block">Click Drop Threshold (%)</label>
 <input type="number" value={settings.clickDropThreshold} onChange={e => setSettings({...settings, clickDropThreshold: Number(e.target.value)})}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-white focus:border-red-500 focus:outline-none" />
 <p className="text-[10px] text-gray-500 mt-1">Cảnh báo khi lượt click tụt quá ngưỡng này.</p>
 </div>
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
 <div>
 <label className="text-xs text-gray-400 mb-1.5 block">Position Drop (vị trí)</label>
 <input type="number" value={settings.posDropThreshold} onChange={e => setSettings({...settings, posDropThreshold: Number(e.target.value)})}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-white focus:border-red-500 focus:outline-none" />
 </div>
 <div>
 <label className="text-xs text-gray-400 mb-1.5 block">CTR Drop (%)</label>
 <input type="number" value={settings.ctrDropThreshold} onChange={e => setSettings({...settings, ctrDropThreshold: Number(e.target.value)})}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-white focus:border-red-500 focus:outline-none" />
 </div>
 </div>
 </div>
 </div>
 <hr className="border-gray-800" />
 <div>
 <h4 className="text-sm font-bold text-gray-300 mb-3 uppercase tracking-wider">Kênh thông báo (Channels)</h4>
 <label className="flex items-center gap-3 cursor-pointer">
 <input type="checkbox" checked={settings.notifyTelegram} onChange={e => setSettings({...settings, notifyTelegram: e.target.checked})}
 className="w-4 h-4 rounded bg-gray-800 border-gray-700 text-red-500 focus:ring-red-500 focus:bg-red-500" />
 <div className="flex flex-col">
 <span className="text-sm text-white flex items-center gap-2"><Send size={14} className="text-blue-400"/> Gửi cảnh báo qua Telegram</span>
 <span className="text-xs text-gray-500">Nhận tin nhắn tự động khi phát hiện anomaly nghiêm trọng.</span>
 </div>
 </label>
 </div>
 <div className="pt-4 flex justify-end gap-3">
 <button onClick={() => setShowSettings(false)} className="px-4 py-2 text-sm text-gray-400 hover:text-white transition-colors">Hủy</button>
 <button onClick={saveSettings} disabled={settingsSaving} className="px-5 py-2 text-sm font-bold text-white bg-red-600 hover:bg-red-500 disabled:bg-gray-700 disabled:text-gray-500 rounded-lg transition-colors flex items-center gap-2">
 {settingsSaving ? <Loader2 size={14} className="animate-spin" /> : <Save size={14} />} Lưu Cấu Hình
 </button>
 </div>
 </div>
 </div>
 </div>
 )}
 </div>
 );
}

// ═══════════════════════════════════════════
// COMPONENTS
// ═══════════════════════════════════════════

function SummaryCard({ label, value, color, icon: Icon }: { label: string; value: number; color: string; icon: React.ElementType }) {
 const colorMap: Record<string, string> = {
 gray: "from-gray-500/20 to-gray-600/5 border-gray-700 text-white",
 red: "from-red-500/20 to-red-600/5 border-red-500/30 text-red-400",
 amber: "from-amber-500/20 to-amber-600/5 border-amber-500/30 text-amber-400",
 emerald: "from-emerald-500/20 to-emerald-600/5 border-emerald-500/30 text-emerald-400",
 cyan: "from-cyan-500/20 to-cyan-600/5 border-cyan-500/30 text-cyan-400",
 blue: "from-blue-500/20 to-blue-600/5 border-blue-500/30 text-blue-400",
 };
 const cls = colorMap[color] || colorMap.gray;
 return (
 <div className={`bg-gradient-to-br ${cls} border rounded-xl p-4 text-center transition-all hover:scale-[1.02]`}>
 <Icon size={20} className="mx-auto mb-2 opacity-60" />
 <p className="text-xl md:text-2xl font-bold">{value}</p>
 <p className="text-gray-500 text-[10px] mt-1 uppercase tracking-wider">{label}</p>
 </div>
 );
}

function MetricPill({ label, current, previous, changePct, inverted = false }: {
 label: string; current: any; previous: any; changePct: number; inverted?: boolean;
}) {
 const isPositive = inverted ? changePct < 0 : changePct > 0;
 const isNegative = inverted ? changePct > 0 : changePct < 0;
 const color = isPositive ? "text-emerald-400" : isNegative ? "text-red-400" : "text-gray-400";
 const arrow = changePct > 0 ? "↑" : changePct < 0 ? "↓" : "→";

 return (
 <div className="bg-black/20 rounded-lg px-3 py-2">
 <p className="text-[9px] text-gray-500 uppercase tracking-wider">{label}</p>
 <div className="flex items-baseline gap-1.5 mt-0.5">
 <span className="text-sm font-bold text-white">{current}</span>
 <span className={`text-[10px] font-bold ${color}`}>{arrow} {Math.abs(changePct).toFixed(0)}%</span>
 </div>
 <p className="text-[9px] text-gray-600">prev: {previous}</p>
 </div>
 );
}
