"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
 TrendingDown, TrendingUp, ArrowDown, BarChart3, CheckCircle,
 XCircle, RefreshCw, Loader2, Shield, Clock, ChevronLeft,
 ChevronRight, Globe, AlertTriangle, Zap, PenTool, Eye,
 RotateCcw, Filter,
} from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

type DecayItem = {
 id: number;
 page_url: string;
 page_title: string | null;
 clicks_p1: number; clicks_p2: number; clicks_p3: number;
 impressions_p1: number; impressions_p2: number; impressions_p3: number;
 avg_position_p1: number; avg_position_p3: number;
 avg_ctr_p1: number; avg_ctr_p3: number;
 clicks_trend_pct: number;
 impressions_trend_pct: number;
 decay_score: number;
 severity: string;
 diagnosis: string;
 top_keyword: string | null;
 status: string;
 is_resolved: boolean;
 detected_at: string;
 recovery_status?: string;
 recovery_data?: string;
};

type Summary = {
 total: number; critical: number; warning: number; moderate: number;
 resolved: number; avg_decay_score: number;
};

const SEV = {
 critical: { label: "Khẩn cấp", color: "red", icon: XCircle },
 warning: { label: "Cảnh báo", color: "amber", icon: AlertTriangle },
 moderate: { label: "Theo dõi", color: "cyan", icon: Eye },
};

export default function ContentDecayPage() {
 const [workspaces, setWorkspaces] = useState<any[]>([]);
 const [selectedWs, setSelectedWs] = useState(0);
 const [summary, setSummary] = useState<Summary | null>(null);
 const [items, setItems] = useState<DecayItem[]>([]);
 const [pagination, setPagination] = useState({ page: 1, total: 0, total_pages: 0 });
 const [filter, setFilter] = useState("all");
 const [loading, setLoading] = useState(false);
 const [detecting, setDetecting] = useState(false);
 const [aiAnalysis, setAiAnalysis] = useState<Record<number, { loading: boolean; data?: string; error?: string }>>({});
 const [autoRewriting, setAutoRewriting] = useState(false);
 const [autoRefreshing, setAutoRefreshing] = useState(false);
 const [trackingImpact, setTrackingImpact] = useState<Record<number, boolean>>({});
 const [error, setError] = useState<string>("");

 useEffect(() => {
 fetch(`${API}/api/v1/workspaces/`)
 .then(r => r.json())
 .then(d => {
 const ws = d.workspaces || [];
 setWorkspaces(ws);
 if (ws.length > 0 && selectedWs === 0) setSelectedWs(ws[0].id);
 }).catch(() => {});
 }, []);

 useEffect(() => { if (selectedWs) { loadSummary(); loadItems(1); } }, [selectedWs]);
 useEffect(() => { if (selectedWs) loadItems(1); }, [filter]);

 const loadSummary = useCallback(async () => {
 if (!selectedWs) return;
 try {
 const r = await fetch(`${API}/api/v1/content-decay/summary/${selectedWs}`);
 if (!r.ok) throw new Error(`Không tải được tổng quan (HTTP ${r.status})`);
 setSummary(await r.json());
 setError("");
 } catch (e: any) { setError(e.message || "Không tải được tổng quan"); }
 }, [selectedWs]);

 const loadItems = useCallback(async (page = 1) => {
 if (!selectedWs) return;
 setLoading(true);
 try {
 const params = new URLSearchParams({ page: String(page), per_page: "15" });
 if (filter !== "all") params.set("severity", filter);
 const r = await fetch(`${API}/api/v1/content-decay/list/${selectedWs}?${params}`);
 if (!r.ok) throw new Error(`Không tải được danh sách (HTTP ${r.status})`);
 const d = await r.json();
 setItems(d.items || []);
 setPagination(d.pagination || { page: 1, total: 0, total_pages: 0 });
 setError("");
 } catch (e: any) { setError(e.message || "Không tải được danh sách"); }
 finally { setLoading(false); }
 }, [selectedWs, filter]);

 const handleDetect = async () => {
 if (!selectedWs || detecting) return;
 setDetecting(true);
 try {
 const r = await fetch(`${API}/api/v1/content-decay/detect/${selectedWs}`, { method: "POST" });
 if (!r.ok) throw new Error(`Quét suy giảm thất bại (HTTP ${r.status})`);
 setError("");
 loadSummary(); loadItems(1);
 } catch (e: any) { setError(e.message || "Quét suy giảm thất bại"); }
 finally { setDetecting(false); }
 };

 const handleUpdate = async (id: number, status: string) => {
 try {
 const r = await fetch(`${API}/api/v1/content-decay/update/${id}?status=${status}`, { method: "POST" });
 if (!r.ok) throw new Error(`Không đổi được trạng thái (HTTP ${r.status})`);
 setError("");
 } catch (e: any) {
 setError(e.message || "Không đổi được trạng thái");
 return;
 }
 loadItems(pagination.page); loadSummary();
 };

 const handleAiAnalyze = async (id: number) => {
 if (aiAnalysis[id]?.loading) return;
 setAiAnalysis(prev => ({ ...prev, [id]: { loading: true } }));
 try {
 const r = await fetch(`${API}/api/v1/content-decay/ai-analysis`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ decay_id: id })
 });
 const d = await r.json();
 if (!r.ok) throw new Error(d.detail || "Lỗi phân tích AI");
 setAiAnalysis(prev => ({ ...prev, [id]: { loading: false, data: d.ai_suggestion } }));
 } catch (err: any) {
 setAiAnalysis(prev => ({ ...prev, [id]: { loading: false, error: err.message } }));
 }
 };

 const handleAutoRewrite = async () => {
 if (!selectedWs || autoRewriting) return;
 setAutoRewriting(true);
 try {
 const r = await fetch(`${API}/api/v1/content-decay/auto-rewrite/${selectedWs}`, { method: "POST" });
 const d = await r.json();
 alert(d.message || "Done!");
 loadSummary(); loadItems(1);
 } catch { alert("Lỗi Auto-Rewrite"); } finally { setAutoRewriting(false); }
 };

 const handleAutoRefresh = async () => {
 if (!selectedWs || autoRefreshing) return;
 setAutoRefreshing(true);
 try {
 const r = await fetch(`${API}/api/v1/content-decay/auto-refresh/${selectedWs}`, { method: "POST" });
 const d = await r.json();
 alert(d.message || "Done!");
 loadSummary(); loadItems(1);
 } catch { alert("Lỗi Smart Refresh"); } finally { setAutoRefreshing(false); }
 };

 const handleTrackImpact = async (id: number) => {
 setTrackingImpact(prev => ({ ...prev, [id]: true }));
 try {
 const r = await fetch(`${API}/api/v1/content-decay/track-impact/${id}`, { method: "POST" });
 const d = await r.json();
 alert(d.message || d.status || JSON.stringify(d));
 loadItems(pagination.page);
 } catch { alert("Lỗi tracking"); } finally { setTrackingImpact(prev => ({ ...prev, [id]: false })); }
 };

 return (
 <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-3 md:p-6">
 {/* Error banner — this page used to swallow every failure, so a dead API
     looked identical to "không có bài nào suy giảm". */}
 {error && (
 <div className="mb-4 flex items-center justify-between gap-3 rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-2.5 text-xs text-red-300">
 <span>⚠️ {error}</span>
 <button
 onClick={() => { setError(""); loadSummary(); loadItems(pagination.page); }}
 className="shrink-0 rounded-md border border-red-500/40 px-2.5 py-1 text-[11px] font-semibold text-red-200 hover:bg-red-500/20 transition-colors"
 >
 Thử lại
 </button>
 </div>
 )}

 {/* Header */}
 <div className="flex items-start justify-between mb-6">
 <div>
 <h1 className="text-xl md:text-2xl font-bold text-white flex items-center gap-3">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-orange-500 to-red-600 flex items-center justify-center">
 <TrendingDown className="text-white" size={22} />
 </div>
 Content Decay Detection
 <span className="text-[10px] bg-orange-500/10 text-orange-400 px-2 py-0.5 rounded-full font-semibold">v1.0</span>
 </h1>
 <p className="text-gray-500 mt-1.5 text-sm">
 Phát hiện bài viết đang suy giảm hiệu suất — Phân tích 90 ngày GSC (3 giai đoạn x 30 ngày)
 </p>
 </div>
 <select value={selectedWs} onChange={e => setSelectedWs(Number(e.target.value))}
 className="bg-[#1A1D21] border border-gray-700 rounded-lg px-3 py-2 text-white text-sm focus:border-orange-500/50 focus:outline-none min-w-[200px]">
 <option value={0} disabled>Chọn Workspace</option>
 {workspaces.map(ws => (<option key={ws.id} value={ws.id}>{ws.name}</option>))}
 </select>
 </div>

 {/* Action */}
 <div className="flex items-center gap-3 mb-5 flex-wrap">
 <button onClick={handleDetect} disabled={detecting}
 className="bg-gradient-to-r from-orange-500 to-red-500 hover:from-orange-400 hover:to-red-400 disabled:from-gray-700 disabled:to-gray-700 text-white disabled:text-gray-500 font-bold py-2.5 px-6 rounded-lg transition-all flex items-center gap-2 shadow-[0_0_20px_rgba(249,115,22,0.2)] active:scale-95">
 {detecting ? <><Loader2 size={18} className="animate-spin" />Đang phân tích...</>
 : <><Shield size={18} />Quét Content Decay</>}
 </button>
 <button onClick={handleAutoRewrite} disabled={autoRewriting}
 className="bg-gradient-to-r from-red-600 to-pink-600 hover:from-red-500 hover:to-pink-500 disabled:from-gray-700 disabled:to-gray-700 text-white disabled:text-gray-500 font-bold py-2.5 px-5 rounded-lg transition-all flex items-center gap-2 text-sm active:scale-95">
 {autoRewriting ? <><Loader2 size={16} className="animate-spin" />Đang queue...</>
 : <><RotateCcw size={16} />Auto-Rewrite Critical</>}
 </button>
 <button onClick={handleAutoRefresh} disabled={autoRefreshing}
 className="bg-gradient-to-r from-amber-500 to-yellow-500 hover:from-amber-400 hover:to-yellow-400 disabled:from-gray-700 disabled:to-gray-700 text-white disabled:text-gray-500 font-bold py-2.5 px-5 rounded-lg transition-all flex items-center gap-2 text-sm active:scale-95">
 {autoRefreshing ? <><Loader2 size={16} className="animate-spin" />Đang lên lịch...</>
 : <><Zap size={16} />Smart Refresh</>}
 </button>
 <button onClick={() => { loadSummary(); loadItems(1); }}
 className="p-2.5 bg-[#1A1D21] border border-gray-700 rounded-lg text-gray-400 hover:text-white transition-all">
 <RefreshCw size={16} />
 </button>
 </div>

 {/* Summary */}
 {summary && (
 <div className="grid grid-cols-2 md:grid-cols-6 gap-3 mb-5">
 <Card label="Tổng suy giảm" value={summary.total} color="orange" />
 <Card label="Khẩn cấp" value={summary.critical} color="red" />
 <Card label="Cảnh báo" value={summary.warning} color="amber" />
 <Card label="Theo dõi" value={summary.moderate} color="cyan" />
 <Card label="Đã xử lý" value={summary.resolved} color="emerald" />
 <div className="bg-gradient-to-br from-purple-500/20 to-purple-600/5 border border-purple-500/30 rounded-xl p-4 text-center">
 <BarChart3 size={20} className="mx-auto mb-2 opacity-60 text-purple-400" />
 <p className="text-xl md:text-2xl font-bold text-purple-400">{summary.avg_decay_score}</p>
 <p className="text-gray-500 text-[10px] mt-1 uppercase tracking-wider">Avg Decay Score</p>
 </div>
 </div>
 )}

 {/* Filter */}
 <div className="flex gap-2 mb-5 overflow-x-auto pb-2 scrollbar-hide">
 {[
 { key: "all", label: "Tất cả" },
 { key: "critical", label: "🔴 Khẩn cấp" },
 { key: "warning", label: "⚠️ Cảnh báo" },
 { key: "moderate", label: "👁 Theo dõi" },
 ].map(f => (
 <button key={f.key} onClick={() => setFilter(f.key)}
 className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all ${
 filter === f.key
 ? "bg-orange-500/10 text-orange-400 border border-orange-500/30"
 : "text-gray-500 hover:text-gray-300 border border-gray-800"
 }`}>{f.label}</button>
 ))}
 </div>

 {/* Items */}
 <div className="space-y-3">
 {loading && (
 <div className="flex items-center justify-center py-20 gap-3 text-gray-500">
 <Loader2 className="animate-spin" size={24} /><span>Đang tải...</span>
 </div>
 )}

 {!loading && items.length === 0 && (
 <div className="flex flex-col items-center py-20 gap-4 text-gray-500">
 <TrendingDown size={40} className="text-gray-600" />
 <p>Chưa phát hiện content decay nào.</p>
 <p className="text-xs">Nhấn &quot;Quét Content Decay&quot; để phân tích 90 ngày GSC.</p>
 </div>
 )}

 {!loading && items.map(item => {
 const sev = SEV[item.severity as keyof typeof SEV] || SEV.moderate;
 const SevIcon = sev.icon;
 const colorMap: Record<string, string> = {
 red: "from-red-500/15 to-red-600/5 border-red-500/30",
 amber: "from-amber-500/15 to-amber-600/5 border-amber-500/30",
 cyan: "from-cyan-500/15 to-cyan-600/5 border-cyan-500/30",
 };

 return (
 <div key={item.id}
 className={`bg-gradient-to-r ${colorMap[sev.color] || colorMap.cyan} border rounded-xl p-5 transition-all hover:scale-[1.003] ${item.is_resolved ? "opacity-50" : ""}`}>
 <div className="flex items-start justify-between gap-4">
 <div className="flex-1 min-w-0">
 {/* Severity + Score */}
 <div className="flex items-center gap-2.5 mb-2">
 <SevIcon size={16} className={`text-${sev.color}-400`} />
 <span className={`text-xs font-bold uppercase text-${sev.color}-400`}>{sev.label}</span>
 <span className="bg-gray-800/50 px-2 py-0.5 rounded text-[10px] font-mono text-white">
 Score: {item.decay_score}
 </span>
 {item.top_keyword && (
 <span className="bg-orange-500/10 text-orange-300 text-[10px] px-2 py-0.5 rounded-full border border-orange-500/20">
 🔑 {item.top_keyword}
 </span>
 )}
 </div>

 {/* URL */}
 <a href={item.page_url} target="_blank" rel="noreferrer"
 className="font-mono text-sm text-gray-200 hover:text-orange-400 transition-colors truncate block max-w-[600px]">
 {item.page_url}
 </a>

 {/* Diagnosis */}
 <p className="text-sm text-gray-400 mt-2">{item.diagnosis}</p>

 {/* 3-Period Trend */}
 <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mt-3">
 <TrendCell label="Clicks" p1={item.clicks_p1} p2={item.clicks_p2} p3={item.clicks_p3} pct={item.clicks_trend_pct} />
 <TrendCell label="Impressions" p1={item.impressions_p1} p2={item.impressions_p2} p3={item.impressions_p3} pct={item.impressions_trend_pct} />
 <div className="bg-black/20 rounded-lg px-3 py-2">
 <p className="text-[9px] text-gray-500 uppercase">Position</p>
 <div className="flex items-baseline gap-1.5 mt-0.5">
 <span className="text-sm font-bold text-white">#{item.avg_position_p3.toFixed(1)}</span>
 <span className={`text-[10px] font-bold ${item.avg_position_p3 > item.avg_position_p1 ? "text-red-400" : "text-emerald-400"}`}>
 {item.avg_position_p3 > item.avg_position_p1 ? "↓" : "↑"} vs #{item.avg_position_p1.toFixed(1)}
 </span>
 </div>
 </div>
 <div className="bg-black/20 rounded-lg px-3 py-2">
 <p className="text-[9px] text-gray-500 uppercase">CTR</p>
 <div className="flex items-baseline gap-1.5 mt-0.5">
 <span className="text-sm font-bold text-white">{item.avg_ctr_p3.toFixed(1)}%</span>
 <span className={`text-[10px] font-bold ${item.avg_ctr_p3 < item.avg_ctr_p1 ? "text-red-400" : "text-emerald-400"}`}>
 vs {item.avg_ctr_p1.toFixed(1)}%
 </span>
 </div>
 </div>
 </div>

 {/* AI Analysis Block */}
 {aiAnalysis[item.id] && (
 <div className="mt-4 bg-[#1A1D21]/80 border border-orange-500/20 rounded-lg p-4">
 <div className="flex items-center gap-2 mb-2 text-sm font-bold text-orange-400">
 <Zap size={16} /> AI Chẩn Đoán &amp; Chiến Lược
 </div>
 {aiAnalysis[item.id].loading ? (
 <div className="flex items-center gap-2 text-xs text-gray-400">
 <Loader2 size={14} className="animate-spin" /> Đang lấy dữ liệu GSC và phân tích chiến lược...
 </div>
 ) : aiAnalysis[item.id].error ? (
 <div className="text-xs text-red-400">❌ {aiAnalysis[item.id].error}</div>
 ) : (
 <div className="text-sm text-gray-300 leading-relaxed space-y-2 whitespace-pre-wrap">
 {aiAnalysis[item.id].data}
 </div>
 )}
 </div>
 )}

 {/* Recovery Status Badge */}
 {item.recovery_status && item.recovery_status !== "pending" && (
 <div className={`mt-3 inline-flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-bold border ${
 item.recovery_status === "success" ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/30" :
 item.recovery_status === "tracking" ? "bg-blue-500/10 text-blue-400 border-blue-500/30" :
 item.recovery_status === "failed" ? "bg-red-500/10 text-red-400 border-red-500/30" :
 "bg-gray-500/10 text-gray-400 border-gray-500/30"
 }`}>
 {item.recovery_status === "success" ? <><CheckCircle size={12} /> Phục hồi thành công</> :
 item.recovery_status === "tracking" ? <><Clock size={12} /> Đang theo dõi (14 ngày)</> :
 item.recovery_status === "failed" ? <><XCircle size={12} /> Chưa phục hồi</> :
 item.recovery_status}
 </div>
 )}
 {item.status === "rewrite_queued" && (
 <div className="mt-2 inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[10px] font-bold bg-purple-500/10 text-purple-400 border border-purple-500/20">
 <Loader2 size={10} className="animate-spin" /> Đã queue Auto-Rewrite
 </div>
 )}
 </div>

 {/* Actions */}
 <div className="flex flex-col gap-1.5 shrink-0 items-end">
 <span className="text-[10px] text-gray-500">{new Date(item.detected_at).toLocaleDateString("vi-VN")}</span>
 {!item.is_resolved && (
 <>
 <button onClick={() => window.location.href = `/content-engine?target_url=${encodeURIComponent(item.page_url)}`}
 className="mt-2 px-3 py-1 bg-blue-500/10 text-blue-400 rounded-lg text-[11px] hover:bg-blue-500/20 border border-blue-500/20 flex items-center gap-1">
 <PenTool size={10} /> Viết lại
 </button>
 <button onClick={() => window.location.href = `/internal-links?target_url=${encodeURIComponent(item.page_url)}`}
 className="px-3 py-1 bg-purple-500/10 text-purple-400 rounded-lg text-[11px] hover:bg-purple-500/20 border border-purple-500/20 flex items-center gap-1">
 <TrendingUp size={10} /> Bơm Link
 </button>
 <button onClick={() => handleAiAnalyze(item.id)} disabled={aiAnalysis[item.id]?.loading}
 className="px-3 py-1 bg-orange-500/10 text-orange-400 rounded-lg text-[11px] hover:bg-orange-500/20 border border-orange-500/20 flex items-center gap-1">
 <Zap size={10} /> Phân tích AI
 </button>
 {(item.status === "refreshed" || item.status === "rewritten") && (
 <button onClick={() => handleTrackImpact(item.id)} disabled={trackingImpact[item.id]}
 className="px-3 py-1 bg-emerald-500/10 text-emerald-400 rounded-lg text-[11px] hover:bg-emerald-500/20 border border-emerald-500/20 flex items-center gap-1">
 {trackingImpact[item.id] ? <Loader2 size={10} className="animate-spin" /> : <BarChart3 size={10} />} Track Impact
 </button>
 )}
 <button onClick={() => handleUpdate(item.id, "ignored")}
 className="px-3 py-1 bg-gray-800 text-gray-400 rounded-lg text-[11px] hover:text-gray-300 flex items-center gap-1">
 <XCircle size={10} /> Bỏ qua
 </button>
 </>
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
 <span className="text-xs text-gray-500">{pagination.total} items — Trang {pagination.page}/{pagination.total_pages}</span>
 <div className="flex gap-1">
 <button onClick={() => loadItems(pagination.page - 1)} disabled={pagination.page <= 1}
 className="p-1.5 rounded bg-gray-800 text-gray-400 disabled:opacity-30"><ChevronLeft size={14} /></button>
 <button onClick={() => loadItems(pagination.page + 1)} disabled={pagination.page >= pagination.total_pages}
 className="p-1.5 rounded bg-gray-800 text-gray-400 disabled:opacity-30"><ChevronRight size={14} /></button>
 </div>
 </div>
 )}

 {/* Algorithm */}
 <div className="mt-8 bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <h3 className="text-white text-sm font-bold mb-3 flex items-center gap-2">
 <Shield size={16} className="text-orange-400" /> Công thức Decay Score
 </h3>
 <div className="text-xs text-gray-400 space-y-1">
 <p><strong className="text-orange-400">Decay Score</strong> = Clicks decline × <strong>40%</strong> + Impressions decline × <strong>30%</strong> + Position drop × <strong>20%</strong> + CTR decline × <strong>10%</strong></p>
 <div className="flex gap-4 mt-2">
 <span className="text-red-400">≥70 → Khẩn cấp</span>
 <span className="text-amber-400">≥40 → Cảnh báo</span>
 <span className="text-cyan-400">≥20 → Theo dõi</span>
 <span className="text-emerald-400">&lt;20 → Bình thường</span>
 </div>
 </div>
 </div>
 </div>
 );
}

function Card({ label, value, color }: { label: string; value: number; color: string }) {
 const cls: Record<string, string> = {
 orange: "from-orange-500/20 to-orange-600/5 border-orange-500/30 text-orange-400",
 red: "from-red-500/20 to-red-600/5 border-red-500/30 text-red-400",
 amber: "from-amber-500/20 to-amber-600/5 border-amber-500/30 text-amber-400",
 cyan: "from-cyan-500/20 to-cyan-600/5 border-cyan-500/30 text-cyan-400",
 emerald: "from-emerald-500/20 to-emerald-600/5 border-emerald-500/30 text-emerald-400",
 };
 return (
 <div className={`bg-gradient-to-br ${cls[color]} border rounded-xl p-4 text-center`}>
 <p className="text-xl md:text-2xl font-bold">{value}</p>
 <p className="text-gray-500 text-[10px] mt-1 uppercase tracking-wider">{label}</p>
 </div>
 );
}

function TrendCell({ label, p1, p2, p3, pct }: { label: string; p1: number; p2: number; p3: number; pct: number }) {
 const declining = pct < 0;
 return (
 <div className="bg-black/20 rounded-lg px-3 py-2">
 <p className="text-[9px] text-gray-500 uppercase">{label}</p>
 <div className="flex items-baseline gap-1.5 mt-0.5">
 <span className="text-sm font-bold text-white">{p3.toLocaleString()}</span>
 <span className={`text-[10px] font-bold ${declining ? "text-red-400" : "text-emerald-400"}`}>
 {pct > 0 ? "+" : ""}{pct.toFixed(0)}%
 </span>
 </div>
 <div className="flex items-center gap-1 mt-1">
 <div className="flex-1 h-1 bg-gray-800 rounded-full overflow-hidden flex">
 <div className="h-full bg-gray-600 rounded-full" style={{ width: `${Math.min(100, (p1 / Math.max(p1, p3)) * 100)}%` }} />
 </div>
 <div className="flex-1 h-1 bg-gray-800 rounded-full overflow-hidden flex">
 <div className="h-full bg-gray-500 rounded-full" style={{ width: `${Math.min(100, (p2 / Math.max(p1, p3)) * 100)}%` }} />
 </div>
 <div className={`flex-1 h-1 ${declining ? "bg-red-900/50" : "bg-emerald-900/50"} rounded-full overflow-hidden flex`}>
 <div className={`h-full ${declining ? "bg-red-500" : "bg-emerald-500"} rounded-full`} style={{ width: `${Math.min(100, (p3 / Math.max(p1, p3)) * 100)}%` }} />
 </div>
 </div>
 <p className="text-[8px] text-gray-600 mt-0.5">P1:{p1} → P2:{p2} → P3:{p3}</p>
 </div>
 );
}
