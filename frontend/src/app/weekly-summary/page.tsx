"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
 BarChart3, TrendingUp, TrendingDown, Send, RefreshCw, Loader2,
 Globe, Calendar, ArrowUp, ArrowDown, FileText, Zap, MessageCircle,
 CheckCircle, ChevronRight, PenTool, 
} from "lucide-react";
import { WorkspaceSwitcher } from "@/components/WorkspaceSwitcher";

import { WeeklyKnowledgeSection } from "@/components/knowledge/WeeklyKnowledgeSection";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

type Report = {
 workspace: string;
 site_url: string;
 period: string;
 overview: {
 // delta = null nghĩa là CHƯA SO SÁNH ĐƯỢC (lỗi GSC / không có mốc tuần trước),
 // không phải "không đổi" — tuyệt đối không render thành 0%.
 clicks: number; clicks_delta: number | null;
 impressions: number; impressions_delta: number | null;
 avg_ctr: number; ctr_delta: number | null;
 avg_position: number; position_delta: number | null;
 delta_available?: boolean;
 delta_note?: string | null;
 };
 data_status?: {
 overview_comparable: boolean;
 pages_comparable: boolean;
 queries_comparable: boolean;
 issues: string[];
 };
 top_gainers: { url: string; clicks: number; prev_clicks: number; change: string }[];
 top_losers: { url: string; clicks: number; prev_clicks: number; change: string }[];
 top_keywords_gainers?: { query: string; clicks: number; prev_clicks: number; change: string }[];
 top_keywords_losers?: { query: string; clicks: number; prev_clicks: number; change: string }[];
 ai_summary: string;
 telegram_message: string;
};

export default function WeeklySummaryPage() {
 const [workspaces, setWorkspaces] = useState<any[]>([]);
 const [selectedWs, setSelectedWs] = useState(0);
 const [report, setReport] = useState<Report | null>(null);
 const [loading, setLoading] = useState(false);
 const [sending, setSending] = useState(false);
 const [sent, setSent] = useState(false);

 useEffect(() => {
 fetch(`${API}/api/v1/workspaces/`)
 .then(r => r.ok ? r.json() : Promise.reject(`HTTP ${r.status}`))
 .then(d => {
 const ws = d.workspaces || [];
 setWorkspaces(ws);
 if (ws.length > 0 && selectedWs === 0) setSelectedWs(ws[0].id);
 }).catch((err) => console.error("Weekly summary workspaces load failed:", err));
 }, []);

 const handleGenerate = async () => {
 if (!selectedWs || loading) return;
 setLoading(true); setReport(null); setSent(false);
 try {
 const r = await fetch(`${API}/api/v1/weekly-summary/generate/${selectedWs}`, { method: "POST" });
 if (r.ok) {
 const d = await r.json();
 setReport(d.report || null);
 }
 } catch (err) { console.error("Weekly summary generate failed:", err); } finally { setLoading(false); }
 };

 const handleSendTelegram = async () => {
 if (!selectedWs || sending) return;
 setSending(true);
 try {
 const r = await fetch(`${API}/api/v1/weekly-summary/send-telegram/${selectedWs}`, { method: "POST" });
 if (r.ok) setSent(true);
 } catch (err) { console.error("Weekly summary send telegram failed:", err); } finally { setSending(false); }
 };

 const ov = report?.overview;

 return (
 <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-3 md:p-6">
 {/* Header */}
 <div className="flex items-start justify-between mb-6">
 <div>
 <h1 className="text-xl md:text-2xl font-bold text-white flex items-center gap-3">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-teal-500 to-cyan-600 flex items-center justify-center">
 <BarChart3 className="text-white" size={22} />
 </div>
 Weekly SEO Summary
 <span className="text-[10px] bg-teal-500/10 text-teal-400 px-2 py-0.5 rounded-full font-semibold">v1.0</span>
 </h1>
 <p className="text-gray-500 mt-1.5 text-sm">
 Tổng hợp hiệu suất SEO tuần — Gemini AI phân tích + Gửi Telegram tự động
 </p>
 </div>
 <WorkspaceSwitcher value={selectedWs} onChange={setSelectedWs} />
 </div>

 {/* Actions */}
 <div className="flex gap-3 mb-6">
 <button onClick={handleGenerate} disabled={loading}
 className="bg-gradient-to-r from-teal-500 to-cyan-500 hover:from-teal-400 hover:to-cyan-400 disabled:from-gray-700 disabled:to-gray-700 text-white disabled:text-gray-500 font-bold py-2.5 px-6 rounded-lg transition-all flex items-center gap-2 shadow-[0_0_20px_rgba(20,184,166,0.2)] active:scale-95">
 {loading ? <><Loader2 size={18} className="animate-spin" />Đang tạo báo cáo...</>
 : <><Zap size={18} />Tạo Báo Cáo Tuần</>}
 </button>
 {report && (
 <button onClick={handleSendTelegram} disabled={sending || sent}
 className={`flex items-center gap-2 px-5 py-2.5 rounded-lg font-bold text-sm transition-all border ${
 sent
 ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/30"
 : "bg-blue-500/10 text-blue-400 border-blue-500/30 hover:bg-blue-500/20"
 }`}>
 {sent ? <><CheckCircle size={16} />Đã gửi Telegram</>
 : sending ? <><Loader2 size={16} className="animate-spin" />Đang gửi...</>
 : <><Send size={16} />Gửi Telegram</>}
 </button>
 )}
 </div>

 {/* SEO Intelligence OS — weekly knowledge digest (global, always shown) */}
 <WeeklyKnowledgeSection />

 {/* Report */}
 {ov && report && (
 <>
 {/* Period */}
 <div className="flex items-center gap-2 mb-4 text-sm text-gray-400">
 <Calendar size={14} />
 <span className="font-bold text-white">{report.period}</span>
 <span className="mx-2 text-gray-700">|</span>
 <Globe size={14} />
 <span>{report.site_url}</span>
 </div>

 {/* Cảnh báo dữ liệu thiếu — hiện TRƯỚC mọi con số để không ai đọc nhầm */}
 {report.data_status?.issues && report.data_status.issues.length > 0 && (
 <div className="bg-amber-500/10 border border-amber-500/30 rounded-xl p-4 mb-4">
 <h3 className="text-sm font-bold text-amber-400 mb-2">⚠️ Thiếu dữ liệu</h3>
 <ul className="text-xs text-amber-200/80 space-y-1 list-disc list-inside">
 {report.data_status.issues.map((issue, i) => <li key={i}>{issue}</li>)}
 </ul>
 </div>
 )}

 {/* Overview Cards */}
 <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
 <MetricCard label="Clicks" value={ov.clicks.toLocaleString()} delta={ov.clicks_delta} />
 <MetricCard label="Impressions" value={ov.impressions.toLocaleString()} delta={ov.impressions_delta} />
 <MetricCard label="Avg CTR" value={`${ov.avg_ctr.toFixed(2)}%`} delta={ov.ctr_delta} suffix="%" />
 <MetricCard label="Avg Position" value={`#${ov.avg_position.toFixed(1)}`}
 delta={ov.position_delta === null || ov.position_delta === undefined ? null : -ov.position_delta} inverseDelta />
 </div>

 {/* Gainers & Losers */}
 <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
 {/* Top Gainers */}
 <div className="bg-emerald-500/5 border border-emerald-500/20 rounded-xl p-4 flex flex-col gap-4">
 <div>
 <h3 className="text-sm font-bold text-emerald-400 flex items-center gap-2 mb-3">
 <TrendingUp size={16} /> Top URLs Tăng Trưởng
 </h3>
 <div className="space-y-2">
 {report.top_gainers.length === 0 && <p className="text-xs text-gray-500">Không có trang tăng trưởng</p>}
 {report.top_gainers.map((g, i) => (
 <div key={i} className="flex items-center justify-between bg-black/20 rounded-lg px-3 py-2">
 <a href={g.url} target="_blank" rel="noreferrer"
 className="text-[11px] text-gray-300 truncate max-w-[250px] hover:text-emerald-300">
 {g.url.split("/").filter(Boolean).pop() || g.url}
 </a>
 <div className="flex items-center gap-2">
 <span className="text-[10px] text-gray-500">{g.prev_clicks}→{g.clicks}</span>
 <span className="text-xs font-bold text-emerald-400">{g.change}</span>
 </div>
 </div>
 ))}
 </div>
 </div>
 
 {report.top_keywords_gainers && report.top_keywords_gainers.length > 0 && (
 <div>
 <h3 className="text-xs font-bold text-emerald-500/80 mb-2 mt-2 uppercase">🔑 Từ Khóa Tăng Trưởng</h3>
 <div className="space-y-1.5">
 {report.top_keywords_gainers.map((k, i) => (
 <div key={i} className="flex items-center justify-between bg-emerald-500/5 rounded px-3 py-1.5 border border-emerald-500/10">
 <span className="text-[11px] font-medium text-emerald-100 truncate">{k.query}</span>
 <div className="flex items-center gap-2 shrink-0">
 <span className="text-[9px] text-gray-500">{k.prev_clicks}→{k.clicks}</span>
 <span className="text-[10px] font-bold text-emerald-400">{k.change}</span>
 </div>
 </div>
 ))}
 </div>
 </div>
 )}
 </div>

 {/* Top Losers */}
 <div className="bg-red-500/5 border border-red-500/20 rounded-xl p-4 flex flex-col gap-4">
 <div>
 <h3 className="text-sm font-bold text-red-400 flex items-center gap-2 mb-3">
 <TrendingDown size={16} /> Top URLs Suy Giảm
 </h3>
 <div className="space-y-2">
 {report.top_losers.length === 0 && <p className="text-xs text-gray-500">Chưa ghi nhận trang rớt hạng</p>}
 {report.top_losers.map((l, i) => (
 <div key={i} className="flex flex-col bg-black/20 rounded-lg p-2.5 border border-red-500/10">
 <div className="flex items-center justify-between mb-2">
 <a href={l.url} target="_blank" rel="noreferrer"
 className="text-[11px] text-gray-300 truncate max-w-[250px] hover:text-red-300">
 {l.url.split("/").filter(Boolean).pop() || l.url}
 </a>
 <div className="flex items-center gap-2 shrink-0">
 <span className="text-[10px] text-gray-500">{l.prev_clicks}→{l.clicks}</span>
 <span className="text-xs font-bold text-red-400">{l.change}</span>
 </div>
 </div>
 <div className="flex items-center justify-end gap-2 border-t border-white/5 pt-2">
 <button onClick={() => window.location.href = `/content-engine?target_url=${encodeURIComponent(l.url)}`}
 className="px-2 py-1 bg-blue-500/10 text-blue-400 rounded-md text-[10px] hover:bg-blue-500/20 border border-blue-500/20 flex items-center gap-1 transition-colors">
 <PenTool size={10} /> Viết lại
 </button>
 <button onClick={() => window.location.href = `/internal-links?target_url=${encodeURIComponent(l.url)}`}
 className="px-2 py-1 bg-purple-500/10 text-purple-400 rounded-md text-[10px] hover:bg-purple-500/20 border border-purple-500/20 flex items-center gap-1 transition-colors">
 <TrendingUp size={10} /> Bơm Link
 </button>
 </div>
 </div>
 ))}
 </div>
 </div>

 {report.top_keywords_losers && report.top_keywords_losers.length > 0 && (
 <div>
 <h3 className="text-xs font-bold text-red-500/80 mb-2 mt-2 uppercase">⚠️ Từ Khóa Giảm Mạnh</h3>
 <div className="space-y-1.5">
 {report.top_keywords_losers.map((k, i) => (
 <div key={i} className="flex items-center justify-between bg-red-500/5 rounded px-3 py-1.5 border border-red-500/10">
 <span className="text-[11px] font-medium text-red-100 truncate">{k.query}</span>
 <div className="flex items-center gap-2 shrink-0">
 <span className="text-[9px] text-gray-500">{k.prev_clicks}→{k.clicks}</span>
 <span className="text-[10px] font-bold text-red-400">{k.change}</span>
 </div>
 </div>
 ))}
 </div>
 </div>
 )}
 </div>
 </div>

 {/* AI Summary */}
 {report.ai_summary && (
 <div className="bg-gradient-to-r from-purple-500/10 to-blue-500/10 border border-purple-500/20 rounded-xl p-5 mb-6">
 <h3 className="text-sm font-bold text-purple-400 flex items-center gap-2 mb-3">
 <Zap size={16} /> AI Phân Tích (Gemini)
 </h3>
 <div className="text-sm text-gray-300 whitespace-pre-wrap leading-relaxed">
 {report.ai_summary}
 </div>
 </div>
 )}

 {/* Telegram Preview */}
 {report.telegram_message && (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-6 relative overflow-hidden">
 <div className="absolute top-0 left-0 w-full h-1 bg-blue-500"></div>
 <h3 className="text-sm font-bold text-blue-400 flex items-center gap-2 mb-4">
 <MessageCircle size={16} /> Telegram Preview
 </h3>
 {/* Telegram Chat Bubble Simulation */}
 <div className="bg-[#2B5278] text-[#E0E0E0] rounded-2xl rounded-tl-sm p-4 text-[13px] leading-relaxed max-w-2xl shadow-lg border border-[#3C648A]/50 font-sans shadow-black/20">
 <div className="whitespace-pre-wrap">{report.telegram_message}</div>
 <div className="mt-2 text-[10px] text-blue-200/50 flex justify-end">
 Hệ thống tự động • {new Date().toLocaleTimeString("vi-VN", {hour: '2-digit', minute:'2-digit'})}
 </div>
 </div>
 </div>
 )}
 </>
 )}

 {/* Empty state */}
 {!report && !loading && (
 <div className="flex flex-col items-center py-24 text-gray-500 gap-4">
 <BarChart3 size={48} className="text-gray-600" />
 <p>Nhấn &quot;Tạo Báo Cáo Tuần&quot; để bắt đầu.</p>
 <p className="text-xs max-w-md text-center">
 Hệ thống sẽ pull dữ liệu GSC 7 ngày, so sánh WoW, tìm Top Gainers & Losers,
 rồi dùng Gemini AI viết tóm tắt chuyên nghiệp.
 </p>
 </div>
 )}
 </div>
 );
}

function MetricCard({
 label, value, delta, suffix, inverseDelta,
}: { label: string; value: string; delta: number | null; suffix?: string; inverseDelta?: boolean }) {
 // delta null = chưa lấy/chưa so sánh được. KHÔNG rơi về 0 — "0.0% ▲ vs tuần
 // trước" là một tín hiệu bịa, đúng loại lỗi mà backend vừa được vá.
 if (delta === null || delta === undefined) {
 return (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
 <p className="text-[10px] text-gray-500 uppercase tracking-wider">{label}</p>
 <p className="text-xl md:text-2xl font-bold text-white mt-1">{value}</p>
 <div className="flex items-center gap-1 mt-1 text-xs font-bold text-amber-400/80">
 — <span className="text-gray-600 font-normal">chưa so sánh được với tuần trước</span>
 </div>
 </div>
 );
 }
 const isPositive = inverseDelta ? delta > 0 : delta >= 0;
 return (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
 <p className="text-[10px] text-gray-500 uppercase tracking-wider">{label}</p>
 <p className="text-xl md:text-2xl font-bold text-white mt-1">{value}</p>
 <div className={`flex items-center gap-1 mt-1 text-xs font-bold ${isPositive ? "text-emerald-400" : "text-red-400"}`}>
 {isPositive ? <ArrowUp size={12} /> : <ArrowDown size={12} />}
 {Math.abs(delta).toFixed(1)}{suffix || "%"}
 <span className="text-gray-600 font-normal ml-1">vs tuần trước</span>
 </div>
 </div>
 );
}
