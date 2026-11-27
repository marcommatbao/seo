"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
 DollarSign, TrendingUp, Users, Eye, BarChart3,
 Loader2, RefreshCw, FileText, Award, ArrowDown,
 Zap, Target, Layers, Clock, FileStack, ArrowUpRight, ArrowDownRight,
 X, ExternalLink, Edit3, Send, Trophy, AlertTriangle, Flame,
 Calendar, Settings, Save,
} from "lucide-react";
import { MetricLegend } from "@/components/MetricLegend";
import { glossaryTitle } from "@/lib/metric-glossary";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

/* ═══ Mini Sparkline SVG ══════════════════════════════════════════════ */
function Sparkline({ data, color }: { data: number[]; color: string }) {
 if (!data || data.length < 2) return null;
 const max = Math.max(...data, 1);
 const min = Math.min(...data, 0);
 const range = max - min || 1;
 const w = 60, h = 20;
 const points = data.map((v, i) => `${(i / (data.length - 1)) * w},${h - ((v - min) / range) * h}`).join(" ");
 return (
 <svg width={w} height={h} className="opacity-60">
 <polyline fill="none" stroke={color} strokeWidth="1.5" strokeLinejoin="round" strokeLinecap="round" points={points} />
 </svg>
 );
}

/* ═══ Format helpers ══════════════════════════════════════════════════ */
const fmtNum = (n: number) => n >= 1_000_000 ? `${(n / 1_000_000).toFixed(1)}M` : n >= 1_000 ? `${(n / 1_000).toFixed(1)}K` : String(n);
const fmtVND = (n: number) => n >= 1_000_000 ? `${(n / 1_000_000).toFixed(0)}M đ` : n >= 1_000 ? `${(n / 1_000).toFixed(0)}K đ` : `${n} đ`;
const fmtTime = (secs: number) => {
 if (!secs || secs <= 0) return "0:00";
 const m = Math.floor(secs / 60);
 const s = Math.floor(secs % 60);
 return `${m}:${s.toString().padStart(2, "0")}`;
};

/* ═══ Stat Card ═══════════════════════════════════════════════════════ */
function StatCard({ label, value, sub, icon, color, sparkData, tooltip, onClick, warning }: {
 label: string; value: string; sub: string;
 icon: React.ReactNode; color: string;
 sparkData?: number[]; tooltip?: string;
 onClick?: () => void; warning?: boolean;
}) {
 const colorMap: Record<string, { text: string; bg: string; spark: string }> = {
 blue: { text: "text-blue-400", bg: "bg-blue-500/10", spark: "#60A5FA" },
 cyan: { text: "text-cyan-400", bg: "bg-cyan-500/10", spark: "#22D3EE" },
 emerald: { text: "text-emerald-400", bg: "bg-emerald-500/10", spark: "#34D399" },
 amber: { text: "text-amber-400", bg: "bg-amber-500/10", spark: "#FBBF24" },
 red: { text: "text-red-400", bg: "bg-red-500/10", spark: "#F87171" },
 violet: { text: "text-violet-400", bg: "bg-violet-500/10", spark: "#A78BFA" },
 indigo: { text: "text-indigo-400", bg: "bg-indigo-500/10", spark: "#818CF8" },
 rose: { text: "text-rose-400", bg: "bg-rose-500/10", spark: "#FB7185" },
 };
 const c = colorMap[color] || colorMap.blue;

 const isPositive = sub.startsWith("+");
 const isNegative = sub.startsWith("-");

 return (
 <div className={`bg-[#1A1D21] border rounded-xl p-4 hover:border-gray-700 transition-all group relative ${warning ? "border-amber-500/30" : "border-gray-800"} ${onClick ? "cursor-pointer" : ""}`}
 title={tooltip} onClick={onClick}>
 <div className="flex items-center justify-between mb-2">
 <div className={`w-7 h-7 rounded-lg ${c.bg} flex items-center justify-center ${c.text}`}>{icon}</div>
 {sparkData && sparkData.length > 1 && <Sparkline data={sparkData} color={c.spark} />}
 </div>
 <p className={`text-xl font-bold ${c.text} mt-1`}>{value}</p>
 <p className="text-gray-500 text-[10px] mt-1 font-medium uppercase tracking-wider">{label}</p>
 <div className="flex items-center gap-1 mt-1.5">
 {isPositive && <ArrowUpRight size={10} className="text-emerald-400" />}
 {isNegative && <ArrowDownRight size={10} className="text-red-400" />}
 <span className={`text-[10px] ${isPositive ? "text-emerald-400" : isNegative ? "text-red-400" : "text-gray-600"}`}>{sub}</span>
 </div>
 </div>
 );
}

/* ═══ Page ════════════════════════════════════════════════════════════ */
export default function ROIDashboardPage() {
 const [workspaceId, setWorkspaceId] = useState(1);
 const [workspaces, setWorkspaces] = useState<any[]>([]);
 const [traffic, setTraffic] = useState<any>(null);
 const [funnel, setFunnel] = useState<any>(null);
 const [topContent, setTopContent] = useState<any[]>([]);
 const [clusters, setClusters] = useState<any[]>([]);
 const [contentTotal, setContentTotal] = useState(0);
 const [contentSummary, setContentSummary] = useState<any>({});
 const [loading, setLoading] = useState(true);
 const [generating, setGenerating] = useState(false);
 const [activeTab, setActiveTab] = useState<"overview" | "content" | "cluster">("overview");
 const [contentSort, setContentSort] = useState<"roi" | "traffic" | "revenue" | "newest" | "improve">("roi");
 const [selectedArticle, setSelectedArticle] = useState<any>(null);
 const [dateRange, setDateRange] = useState("30d");

 // Conversion Config state
 const [showConfigModal, setShowConfigModal] = useState(false);
 const [convConfig, setConvConfig] = useState({
 value_per_lead: 500_000,
 value_per_sale: 2_000_000,
 value_per_signup: 200_000,
 value_per_pageview: 500,
 close_rate: 0.3,
 config_set: false,
 });
 const [savingConfig, setSavingConfig] = useState(false);

 // Fetch workspace list
 useEffect(() => {
 fetch(`${API}/api/v1/workspaces/`)
 .then(r => r.json())
 .then(d => {
 const ws = d.workspaces || [];
 setWorkspaces(ws);
 if (ws.length > 0) setWorkspaceId(ws[0].id);
 })
 .catch(() => {});
 }, []);

 const fetchData = useCallback(async () => {
 setLoading(true);
 try {
 // Convert dateRange to period param
 let periodParam = "";
 if (dateRange === "7d") {
 periodParam = "?period=7d";
 } else if (dateRange === "30d") {
 periodParam = "?period=30d";
 } else if (dateRange === "90d") {
 periodParam = "?period=90d";
 } else if (dateRange === "this_month") {
 const now = new Date();
 periodParam = `?period=${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
 } else if (dateRange === "last_month") {
 const lm = new Date(new Date().getFullYear(), new Date().getMonth() - 1, 1);
 periodParam = `?period=${lm.getFullYear()}-${String(lm.getMonth() + 1).padStart(2, "0")}`;
 }
 const res = await fetch(`${API}/api/v1/roi/dashboard/${workspaceId}${periodParam}`);
 const data = await res.json();
 setTraffic(data.traffic);
 setFunnel(data.funnel);
 setTopContent(data.top_content || []);
 setContentTotal(data.content_total || 0);
 setContentSummary(data.content_summary || {});
 setClusters(data.cluster_roi || []);
 } catch (e) { console.error(e); }
 finally { setLoading(false); }
 }, [workspaceId, dateRange]);

 useEffect(() => { fetchData(); }, [fetchData]);

 // Fetch conversion config when workspace changes
 useEffect(() => {
 fetch(`${API}/api/v1/roi/conversion-config/${workspaceId}`)
 .then(r => r.json())
 .then(d => {
 setConvConfig({
 value_per_lead: d.value_per_lead ?? 500_000,
 value_per_sale: d.value_per_sale ?? 2_000_000,
 value_per_signup: d.value_per_signup ?? 200_000,
 value_per_pageview: d.value_per_pageview ?? 500,
 close_rate: d.close_rate ?? 0.3,
 config_set: d.config_set ?? false,
 });
 })
 .catch(() => {});
 }, [workspaceId]);

 const saveConfig = async () => {
 setSavingConfig(true);
 try {
 await fetch(`${API}/api/v1/roi/conversion-config/${workspaceId}`, {
 method: "PUT",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify(convConfig),
 });
 setConvConfig(prev => ({ ...prev, config_set: true }));
 setShowConfigModal(false);
 fetchData(); // Refresh dashboard with new estimates
 } catch (e) { console.error(e); }
 finally { setSavingConfig(false); }
 };

 const genReport = async () => {
 setGenerating(true);
 try {
 const res = await fetch(`${API}/api/v1/roi/report`, {
 method: "POST", headers: {"Content-Type": "application/json"},
 body: JSON.stringify({ workspace_id: workspaceId }),
 });
 const data = await res.json();
 alert(`📊 Report:\n${data.executive_summary || "Report generated"}`);
 } catch (e) { console.error(e); }
 finally { setGenerating(false); }
 };

 if (loading) return <div className="min-h-screen bg-[#111315] flex items-center justify-center"><Loader2 className="text-emerald-400 animate-spin" size={32} /></div>;

 // Compute metrics
 const sessions = traffic?.sessions ?? null;
 const users = traffic?.users ?? null;
 const avgTime = traffic?.avg_session_duration ?? null;
 const pagesPerSession = traffic?.pages_per_session ?? null;
 const conversions = traffic?.total_conversions ?? null;
 const convRate = traffic?.conversion_rate ?? (sessions > 0 ? Math.min((conversions / sessions * 100), 100).toFixed(2) : "0.00");
 const convRateNum = Number(convRate);
 const convQuality = convRateNum < 1 ? { label: "Thấp — cần cải thiện", color: "red" }
 : convRateNum < 3 ? { label: "Trung bình", color: "amber" }
 : convRateNum < 8 ? { label: "Tốt ✅", color: "emerald" }
 : { label: "Xuất sắc 🏆", color: "emerald" };
 const revenue = traffic?.total_revenue ?? null;
 const bounceRate = typeof traffic?.bounce_rate === "number" ? parseFloat(traffic.bounce_rate.toFixed(2)) : 0;

 // Real GA4 daily breakdown (empty arrays if GA4 not connected — Sparkline
 // renders nothing rather than a fabricated trend).
 const ds = traffic?.daily_series;
 const dailySessions: number[] = ds?.sessions || [];
 const dailyUsers: number[] = ds?.users || [];
 const dailyAvgTime: number[] = ds?.avg_session_duration || [];
 const dailyPageviews: number[] = ds?.pageviews || [];
 const dailyPagesPerSession = dailySessions.map((s, i) => s > 0 ? (dailyPageviews[i] || 0) / s : 0);
 const dailyConversions: number[] = ds?.conversions || [];
 const dailyConvRate = dailySessions.map((s, i) => s > 0 ? ((dailyConversions[i] || 0) / s) * 100 : 0);
 const dailyRevenue: number[] = ds?.revenue || [];
 const dailyBounceRate: number[] = ds?.bounce_rate || [];

 return (
 <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-3 md:p-6">
 {/* Header */}
 <div className="mb-6 flex items-start justify-between">
 <div>
 <h1 className="text-xl md:text-2xl font-bold text-white flex items-center gap-3">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-emerald-500 to-teal-600 flex items-center justify-center"><DollarSign size={20} className="text-white" /></div>
 ROI Intelligence
 <span className="text-xs bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 px-2 py-0.5 rounded-full">Module 9 v7.0</span>
 </h1>
 <p className="text-gray-500 mt-1 text-sm">Traffic → Engagement → Leads → Revenue — Kết nối SEO với kinh doanh thực</p>
 </div>
 <div className="flex gap-2 items-center overflow-x-auto pb-1">
 {/* Date range picker - quick select */}
 <div className="flex bg-[#1A1D21] border border-gray-700 rounded-lg overflow-hidden shrink-0">
 {[
 { key: "7d", label: "7D" },
 { key: "30d", label: "30D" },
 { key: "90d", label: "90D" },
 { key: "this_month", label: "Tháng này" },
 { key: "last_month", label: "Tháng trước" },
 ].map(d => (
 <button key={d.key} onClick={() => setDateRange(d.key)}
 className={`px-2.5 py-1.5 text-[10px] font-medium transition-all whitespace-nowrap shrink-0 ${dateRange === d.key ? "bg-emerald-500/20 text-emerald-400" : "text-gray-500 hover:text-white"}`}>
 {d.label}
 </button>
 ))}
 </div>
 <select value={workspaceId} onChange={e => { setWorkspaceId(+e.target.value); }} className="bg-[#1A1D21] border border-gray-700 text-sm text-white rounded-lg px-3 py-2 shrink-0">
 {workspaces.map(ws => (
 <option key={ws.id} value={ws.id}>{ws.name}</option>
 ))}
 </select>
 <button onClick={() => fetchData()} className="bg-[#1A1D21] border border-gray-700 text-gray-400 hover:text-white p-2 rounded-lg transition-all shrink-0">
 <RefreshCw size={14} />
 </button>
 <button onClick={genReport} disabled={generating} className="bg-emerald-500 hover:bg-emerald-400 text-white font-bold py-2 px-4 rounded-lg flex items-center gap-2 text-sm disabled:opacity-50 shrink-0 whitespace-nowrap">
 {generating ? <Loader2 size={14} className="animate-spin" /> : <FileText size={14} />}AI Report
 </button>
 </div>
 </div>

 {/* ═══ ROW 1: Traffic & Engagement ══════════════════════════════ */}
 <p className="text-gray-600 text-[9px] uppercase tracking-widest mb-2 font-semibold">Traffic & Engagement</p>
 <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-3">
 <StatCard label="Sessions" value={sessions == null ? "Chưa đo" : fmtNum(sessions)} icon={<Eye size={14} />} color="blue"
 sub={traffic?.sessions_mom_pct ? `${traffic.sessions_mom_pct > 0 ? "+" : ""}${traffic.sessions_mom_pct}% MoM` : "—"}
 sparkData={dailySessions} tooltip="Tổng số phiên truy cập trong kỳ" />
 <StatCard label="Users" value={users == null ? "Chưa đo" : fmtNum(users)} icon={<Users size={14} />} color="cyan"
 sub={traffic?.users_mom_pct ? `${traffic.users_mom_pct > 0 ? "+" : ""}${traffic.users_mom_pct}% MoM` : "—"}
 sparkData={dailyUsers} tooltip="Số người dùng duy nhất" />
 <StatCard label="Avg Time on Site" value={fmtTime(avgTime)} icon={<Clock size={14} />} color="violet"
 sub={"—"} sparkData={dailyAvgTime} tooltip="Thời gian trung bình mỗi phiên (phút:giây)" />
 <StatCard label="Pages / Session" value={pagesPerSession == null ? "Chưa đo" : pagesPerSession.toFixed(1)} icon={<FileStack size={14} />} color="indigo"
 sub={"—"} sparkData={dailyPagesPerSession} tooltip="Số trang xem trung bình mỗi phiên" />
 </div>

 {/* ═══ ROW 2: Conversion & Revenue ══════════════════════════════ */}
 <p className="text-gray-600 text-[9px] uppercase tracking-widest mb-2 font-semibold">Conversion & Revenue</p>
 <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
 <StatCard label="Conversions" value={fmtNum(conversions)} icon={<Target size={14} />} color="emerald"
 sub={`${convRate}% rate`} sparkData={dailyConversions} tooltip="Tổng conversion events (mục tiêu)" />
 <StatCard label="Conv. Rate" value={`${convRate}%`} icon={<TrendingUp size={14} />}
 color={convQuality.color as any}
 sub={convQuality.label}
 sparkData={dailyConvRate}
 tooltip={`${conversions} real events / ${sessions} sessions. Chỉ tính: form_submit, purchase, sign_up. Bỏ: page_view, scroll.`} />
 <StatCard label="Revenue (est.)" value={fmtVND(revenue)} icon={<DollarSign size={14} />}
 color={revenue > 0 ? "amber" : "red"}
 warning={!convConfig.config_set}
 onClick={() => setShowConfigModal(true)}
 sub={traffic?.revenue_note ? traffic.revenue_note : !convConfig.config_set ? "⚠️ Chưa cài conversion — click để cài" : traffic?.revenue_mom_pct ? `${traffic.revenue_mom_pct > 0 ? "+" : ""}${traffic.revenue_mom_pct}% MoM` : "—"}
 sparkData={dailyRevenue} tooltip="Click để cài giá trị conversion" />
 <StatCard label="Bounce Rate" value={`${bounceRate}%`} icon={<ArrowDown size={14} />}
 color={bounceRate > 60 ? "red" : bounceRate > 40 ? "amber" : "emerald"}
 sub={bounceRate > 60 ? "Cao — cần cải thiện" : bounceRate > 40 ? "Trung bình" : "Tốt"}
 sparkData={dailyBounceRate} tooltip="Tỷ lệ thoát — thấp hơn = tốt hơn" />
 </div>

 {/* Tabs */}
 <div className="flex gap-2 mb-4 overflow-x-auto pb-2">
 {[
 { key: "overview", label: "Conversion Funnel", icon: <Layers size={12} /> },
 { key: "content", label: `Content ROI (${contentTotal || topContent.length})`, icon: <Award size={12} /> },
 { key: "cluster", label: `Cluster ROI (${clusters.length})`, icon: <BarChart3 size={12} /> },
 ].map(t => (
 <button key={t.key} onClick={() => setActiveTab(t.key as any)}
 className={`px-4 py-2 rounded-lg text-xs font-medium flex items-center gap-1.5 transition-all ${activeTab === t.key ? "bg-emerald-500/20 text-emerald-400 border border-emerald-500/30" : "bg-[#1A1D21] text-gray-500 border border-gray-800"}`}>
 {t.icon}{t.label}
 </button>
 ))}
 </div>

 {/* Content */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 {activeTab === "overview" && (
 <div className="p-6">
 <h3 className="text-white font-bold text-sm mb-4 flex items-center gap-2"><Layers size={14} className="text-emerald-400" />Organic SEO Funnel</h3>
 <div className="-mx-6 mb-3 border-t border-gray-800">
 <MetricLegend
 keys={["organic_sessions", "engaged_sessions", "conversions", "revenue_est"]}
 label="Bốn bậc của phễu nghĩa là gì?"
 />
 </div>
 {funnel?.organic_sessions != null ? (
 <div className="space-y-3">
 {[
 { label: "Organic Sessions", value: fmtNum(funnel.organic_sessions), pct: "100%", color: "blue", width: "100%" },
 { label: "Engaged Sessions", value: fmtNum(funnel.engaged_sessions), pct: `${funnel.engaged_rate}%`, color: "cyan", width: `${funnel.engaged_rate}%` },
 { label: "Conversion Events", value: fmtNum(funnel.conversion_events), pct: `${funnel.conversion_rate}%`, color: "emerald", width: `${Math.max(funnel.conversion_rate * 5, 5)}%` },
 { label: "Revenue (est.)", value: funnel.estimated_revenue == null ? "Chưa đo" : fmtVND(funnel.estimated_revenue), pct: "—", color: "amber", width: "100%" },
 ].map((step, i) => (
 <div key={i} className="flex items-center gap-4">
 <div className="w-40 text-right"><span className="text-gray-400 text-xs">{step.label}</span></div>
 <div className="flex-1">
 <div className="h-9 bg-gray-800 rounded-lg overflow-hidden relative">
 <div className={`h-full bg-${step.color}-500/20 rounded-lg flex items-center px-3 transition-all duration-700`} style={{ width: step.width }}>
 <span className={`text-${step.color}-400 font-bold text-sm`}>{step.value}</span>
 <span className="text-gray-500 text-[10px] ml-2">{step.pct}</span>
 </div>
 </div>
 </div>
 </div>
 ))}
 </div>
 ) : (
 <div className="text-center text-gray-600 py-8">
 <Layers size={32} className="mx-auto mb-2 opacity-30" />
 <p>Chưa có dữ liệu funnel.</p>
 <p className="text-xs mt-1">Kết nối GA4 trong Workspace Settings để xem conversion data.</p>
 </div>
 )}
 </div>
 )}

 {activeTab === "content" && (() => {
 // Sort content
 const sorted = [...topContent].sort((a, b) => {
 if (contentSort === "traffic") return b.sessions - a.sessions;
 if (contentSort === "revenue") return b.revenue - a.revenue;
 if (contentSort === "newest") return (b.days_live === 0 ? 1 : 0) - (a.days_live === 0 ? 1 : 0) || a.days_live - b.days_live;
 if (contentSort === "improve") return a.roi_score - b.roi_score;
 return b.roi_score - a.roi_score;
 });

 // Summary stats
 const totalArticles = sorted.length;
 const avgConvRate = totalArticles > 0 ? (sorted.reduce((s, c) => s + (c.conv_rate || 0), 0) / totalArticles).toFixed(2) : "0";
 const totalRevenue = sorted.reduce((s, c) => s + (c.revenue || 0), 0);
 const avgRoi = totalArticles > 0 ? (sorted.reduce((s, c) => s + c.roi_score, 0) / totalArticles).toFixed(1) : "0";

 const roiBadge = (score: number) => {
 if (score >= 70) return <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-teal-500/15 text-teal-400 flex items-center gap-1"><Flame size={10} />{score}</span>;
 if (score >= 40) return <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-500/10 text-emerald-400">{score}</span>;
 if (score >= 20) return <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-amber-500/10 text-amber-400">{score}</span>;
 return <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-red-500/10 text-red-400 flex items-center gap-1"><AlertTriangle size={10} />{score}</span>;
 };

 const handleAction = (e: React.MouseEvent, article: any) => {
 e.stopPropagation();
 const mode = article.action_mode || "onpage";
 if (mode === "rewrite" || article.roi_score < 20) {
 // Low ROI → Content Engine for rewrite
 sessionStorage.setItem("content_engine_prefill", JSON.stringify({
 keyword: article.primary_keyword,
 title: article.title,
 source: "roi_rewrite",
 }));
 window.location.href = "/content-engine?source=roi_rewrite";
 } else {
 // Others → Article Manager optimize mode
 sessionStorage.setItem("optimization_context", JSON.stringify({
 keyword: article.primary_keyword,
 article_id: article.article_id,
 roi_score: article.roi_score,
 }));
 window.location.href = `/article-manager?source=roi&mode=${mode}&article_id=${article.article_id}`;
 }
 };

 return (
 <div className="p-5">
 {/* Summary Row */}
 <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-4">
 {[
 { label: "Bài đã publish", value: String(totalArticles), icon: <FileText size={12} />, color: "blue" },
 { label: "Avg Conv Rate", value: `${avgConvRate}%`, icon: <Target size={12} />, color: "emerald" },
 { label: "Total Revenue", value: fmtVND(totalRevenue), icon: <DollarSign size={12} />, color: "amber" },
 { label: "Avg ROI Score", value: avgRoi, icon: <Award size={12} />, color: "violet" },
 ].map((s, i) => (
 <div key={i} className="bg-[#111315] border border-gray-800 rounded-lg p-3 flex items-center gap-3">
 <div className={`w-8 h-8 rounded-lg bg-${s.color}-500/10 flex items-center justify-center text-${s.color}-400`}>{s.icon}</div>
 <div>
 <p className={`text-lg font-bold text-${s.color}-400`}>{s.value}</p>
 <p className="text-gray-600 text-[9px] uppercase tracking-wider">{s.label}</p>
 </div>
 </div>
 ))}
 </div>

 <div className="rounded-lg border border-gray-800 bg-[#111315] mb-4 overflow-hidden">
 <MetricLegend
 keys={["roi_score", "roi_label", "revenue_est", "conversions"]}
 label="Bốn con số trên được tính thế nào? (Revenue là ƯỚC TÍNH)"
 />
 </div>

 {/* Filter Bar */}
 <div className="flex gap-2 mb-4 overflow-x-auto pb-2">
 {[
 { key: "roi", label: "🏆 ROI cao nhất" },
 { key: "traffic", label: "📈 Traffic cao nhất" },
 { key: "revenue", label: "💰 Revenue" },
 { key: "newest", label: "🆕 Mới nhất" },
 { key: "improve", label: "⚠️ Cần cải thiện" },
 ].map(f => (
 <button key={f.key} onClick={() => setContentSort(f.key as any)}
 className={`px-3 py-1.5 rounded-lg text-[11px] font-medium transition-all ${contentSort === f.key ? "bg-emerald-500/20 text-emerald-400 border border-emerald-500/30" : "bg-[#111315] text-gray-500 border border-gray-800 hover:border-gray-700"}`}>
 {f.label}
 </button>
 ))}
 </div>

 {/* Table */}
 {sorted.length === 0 ? (
 <div className="text-center text-gray-600 py-10">
 <Award size={32} className="mx-auto mb-2 opacity-30" />
 <p>Chưa có bài viết nào đã publish.</p>
 <p className="text-xs mt-1">Publish bài qua Content Engine để xem ROI tại đây.</p>
 </div>
 ) : (
 <div className="overflow-x-auto">
 <table className="w-full text-xs">
 <thead>
 <tr className="text-gray-500 border-b border-gray-800">
 <th className="p-2.5 text-left w-8">#</th>
 <th className="p-2.5 text-left">Bài viết</th>
 <th className="p-2.5 text-center cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("gsc_clicks")}>Clicks</th>
 <th className="p-2.5 text-center cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("organic_sessions")}>Sessions</th>
 <th className="p-2.5 text-center cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("conversions")}>Conv.</th>
 <th className="p-2.5 text-center cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("revenue_est")}>Revenue</th>
 <th className="p-2.5 text-center cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("roi_score")}>ROI</th>
 <th className="p-2.5 text-left">Action</th>
 </tr>
 </thead>
 <tbody>
 {sorted.map((c: any, i: number) => (
 <tr key={c.article_id || i}
 onClick={() => setSelectedArticle(c)}
 className={`border-b border-gray-800/50 hover:bg-gray-800/30 cursor-pointer transition-all ${c.roi_score < 20 ? "opacity-60" : ""}`}>
 <td className="p-2.5 text-gray-600">{i + 1}</td>
 <td className="p-2.5">
 <div className="flex items-start gap-2">
 {c.roi_score >= 70 && <Flame size={12} className="text-teal-400 mt-0.5 flex-shrink-0" />}
 {c.roi_score < 20 && <AlertTriangle size={12} className="text-red-400 mt-0.5 flex-shrink-0" />}
 <div>
 <p className="text-white text-xs font-medium line-clamp-1">{c.title || "Untitled"}</p>
 <p className="text-gray-600 text-[10px] line-clamp-1">{c.url_path || c.url || c.primary_keyword}</p>
 </div>
 </div>
 </td>
 <td className="p-2.5 text-center text-violet-400 font-medium">{fmtNum(c.clicks || 0)}</td>
 <td className="p-2.5 text-center text-blue-400 font-medium">{fmtNum(c.sessions)}</td>
 <td className="p-2.5 text-center text-emerald-400">{c.conversions}</td>
 <td className="p-2.5 text-center text-amber-400">{fmtVND(c.revenue)}</td>
 <td className="p-2.5 text-center">{roiBadge(c.roi_score)}</td>
 <td className="p-2.5">
 <button onClick={(e) => handleAction(e, c)}
 className={`text-[10px] px-2 py-1 rounded-lg border transition-all whitespace-nowrap ${
 c.roi_score < 20 ? "bg-red-500/10 border-red-500/30 text-red-400 hover:bg-red-500/20"
 : c.roi_score < 40 ? "bg-amber-500/10 border-amber-500/30 text-amber-400 hover:bg-amber-500/20"
 : "bg-emerald-500/10 border-emerald-500/30 text-emerald-400 hover:bg-emerald-500/20"
 }`}>
 {c.action || "—"}
 </button>
 </td>
 </tr>
 ))}
 </tbody>
 </table>
 </div>
 )}
 </div>
 );
 })()}

 {/* ═══ DETAIL SIDE PANEL ═══════════════════════════════════════ */}
 {selectedArticle && (
 <div className="fixed inset-0 z-50 flex">
 <div className="flex-1 bg-black/50" onClick={() => setSelectedArticle(null)} />
 <div className="w-[480px] bg-[#1A1D21] border-l border-gray-800 overflow-y-auto p-6 animate-in slide-in-from-right">
 <div className="flex items-start justify-between mb-4">
 <div className="flex-1">
 <h3 className="text-white font-bold text-sm line-clamp-2">{selectedArticle.title}</h3>
 <p className="text-gray-500 text-[10px] mt-1">{selectedArticle.url_path}</p>
 </div>
 <button onClick={() => setSelectedArticle(null)} className="text-gray-500 hover:text-white p-1"><X size={16} /></button>
 </div>

 {/* Meta */}
 <div className="flex gap-3 mb-4 text-[10px]">
 <span className="text-gray-500">📅 {selectedArticle.published_at ? new Date(selectedArticle.published_at).toLocaleDateString("vi-VN") : "—"}</span>
 <span className="text-gray-500">⏱ {selectedArticle.days_live} ngày</span>
 <span className="text-gray-500">📝 {selectedArticle.word_count} từ</span>
 <span className="text-gray-500">🔑 {selectedArticle.primary_keyword || "—"}</span>
 </div>

 {/* ROI Score Big */}
 <div className={`rounded-xl p-4 mb-4 text-center ${
 selectedArticle.roi_score >= 90 ? "bg-amber-500/10 border border-amber-500/20" :
 selectedArticle.roi_score >= 70 ? "bg-emerald-500/10 border border-emerald-500/20" :
 selectedArticle.roi_score >= 50 ? "bg-amber-500/10 border border-amber-500/20" :
 "bg-red-500/10 border border-red-500/20"
 }`}>
 <p className={`text-3xl font-bold ${
 selectedArticle.roi_score >= 90 ? "text-amber-400" :
 selectedArticle.roi_score >= 70 ? "text-emerald-400" :
 selectedArticle.roi_score >= 50 ? "text-amber-400" : "text-red-400"
 }`}>{selectedArticle.roi_score}<span className="text-lg text-gray-500">/100</span></p>
 <p className="text-gray-500 text-xs mt-1">ROI Score</p>
 </div>

 {/* GA4 Performance */}
 <div className="mb-4">
 <h4 className="text-white text-xs font-bold mb-2 flex items-center gap-1.5"><BarChart3 size={12} className="text-blue-400" />GA4 Performance (30 ngày)</h4>
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
 {[
 { label: "Sessions", value: fmtNum(selectedArticle.sessions), color: "text-blue-400" },
 { label: "Bounce Rate", value: `${selectedArticle.bounce_rate}%`, color: selectedArticle.bounce_rate > 60 ? "text-red-400" : "text-emerald-400" },
 { label: "Avg Duration", value: fmtTime(selectedArticle.avg_duration), color: "text-violet-400" },
 { label: "Conversions", value: `${selectedArticle.conversions} (${selectedArticle.conv_rate}%)`, color: "text-emerald-400" },
 ].map((m, i) => (
 <div key={i} className="bg-[#111315] rounded-lg p-2.5">
 <p className={`text-sm font-bold ${m.color}`}>{m.value}</p>
 <p className="text-gray-600 text-[9px] uppercase">{m.label}</p>
 </div>
 ))}
 </div>
 </div>

 {/* SEO Scores */}
 <div className="mb-4">
 <h4 className="text-white text-xs font-bold mb-2 flex items-center gap-1.5"><Award size={12} className="text-emerald-400" />SEO Quality</h4>
 <div className="border border-gray-800 rounded-lg mb-2 overflow-hidden">
 <MetricLegend
 keys={["eeat_score", "readability", "overall_seo", "bounce_rate"]}
 label="Ba điểm này do ai chấm?"
 />
 </div>
 <div className="space-y-2">
 {[
 { label: "E-E-A-T Score", value: selectedArticle.eeat_score, max: 100 },
 { label: "Readability", value: selectedArticle.readability_score, max: 100 },
 { label: "Overall SEO", value: selectedArticle.seo_score, max: 100 },
 ].map((s, i) => (
 <div key={i} className="flex items-center gap-3">
 <span className="text-gray-500 text-[10px] w-24">{s.label}</span>
 <div className="flex-1 h-2 bg-gray-800 rounded-full overflow-hidden">
 <div className={`h-full rounded-full transition-all ${
 s.value >= 80 ? "bg-emerald-500" : s.value >= 60 ? "bg-amber-500" : "bg-red-500"
 }`} style={{ width: `${s.value}%` }} />
 </div>
 <span className="text-gray-400 text-[10px] w-8 text-right">{s.value}</span>
 </div>
 ))}
 </div>
 </div>

 {/* AI Recommendation */}
 <div className="mb-4 bg-indigo-500/5 border border-indigo-500/15 rounded-xl p-3">
 <h4 className="text-indigo-400 text-xs font-bold mb-1.5 flex items-center gap-1.5"><Zap size={12} />AI Recommendation</h4>
 <p className="text-gray-400 text-xs leading-relaxed">
 {selectedArticle.roi_score >= 70
 ? `Bài đang perform tốt (ROI ${selectedArticle.roi_score}/100). Tăng internal links để đẩy top hơn. ${selectedArticle.conv_rate > 0 ? "CTR tốt" : "Thêm CTA rõ hơn để tăng conversions."}`
 : `Bài cần cải thiện (ROI ${selectedArticle.roi_score}/100). ${selectedArticle.sessions < 50 ? "Cần thêm backlinks và internal links." : ""} ${selectedArticle.bounce_rate > 60 ? "Bounce rate cao — cải thiện content quality." : ""} ${selectedArticle.conv_rate === 0 ? "Chưa có conversion — thêm CTA." : ""}`
 }
 </p>
 </div>

 {/* Actions */}
 <div className="flex gap-2">
 {selectedArticle.url && (
 <a href={selectedArticle.url} target="_blank" rel="noreferrer"
 className="flex-1 bg-[#111315] border border-gray-700 text-white text-xs font-medium py-2 rounded-lg flex items-center justify-center gap-1.5 hover:border-gray-600 transition-all">
 <ExternalLink size={12} />Xem bài
 </a>
 )}
 <button className="flex-1 bg-indigo-500/10 border border-indigo-500/30 text-indigo-400 text-xs font-medium py-2 rounded-lg flex items-center justify-center gap-1.5 hover:bg-indigo-500/20 transition-all">
 <Edit3 size={12} />Update bài
 </button>
 <button className="flex-1 bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-xs font-medium py-2 rounded-lg flex items-center justify-center gap-1.5 hover:bg-emerald-500/20 transition-all">
 <Send size={12} />Re-index
 </button>
 </div>
 </div>
 </div>
 )}

 {activeTab === "cluster" && (
 clusters.length === 0 ? (
 <div className="p-10 text-center text-gray-600"><BarChart3 size={32} className="mx-auto mb-2 opacity-30" /><p>Chưa có cluster ROI data.</p></div>
 ) : (
 <div className="overflow-x-auto">
 <table className="w-full text-xs">
 <thead><tr className="text-gray-500 border-b border-gray-800">
 <th className="p-3 text-left whitespace-nowrap">Cluster</th><th className="p-3 whitespace-nowrap">Articles</th><th className="p-3 whitespace-nowrap">Sessions</th><th className="p-3 whitespace-nowrap">Conv. Rate</th><th className="p-3 whitespace-nowrap">Revenue</th><th className="p-3 whitespace-nowrap">Avg SEO</th>
 </tr></thead>
 <tbody>{clusters.map((cl: any, i: number) => (
 <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/20">
 <td className="p-3 text-white font-medium">{cl.cluster_name}</td>
 <td className="p-3 text-center">{cl.article_count}</td>
 <td className="p-3 text-center text-blue-400">{fmtNum(cl.total_sessions)}</td>
 <td className="p-3 text-center"><span className={`${cl.conversion_rate > 3 ? "text-emerald-400" : cl.conversion_rate > 1 ? "text-amber-400" : "text-gray-500"}`}>{cl.conversion_rate}%</span></td>
 <td className="p-3 text-center text-amber-400">{fmtVND(cl.total_revenue)}</td>
 <td className="p-3 text-center">{cl.avg_seo_score || "—"}</td>
 </tr>
 ))}</tbody>
 </table>
 </div>
 )
 )}
 </div>

 {/* GA4 Note */}
 {traffic?.note && (
 <div className="mt-4 bg-amber-500/5 border border-amber-500/20 rounded-xl p-4 text-xs text-amber-400">
 <Zap size={12} className="inline mr-1" />{traffic.note}
 </div>
 )}

 {/* ═══ Conversion Config Modal ═══ */}
 {showConfigModal && (
 <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-[1000] flex items-center justify-center" onClick={() => setShowConfigModal(false)}>
 <div className="bg-[#1A1D21] border border-gray-700 rounded-2xl w-[500px] shadow-2xl" onClick={e => e.stopPropagation()}>
 {/* Header */}
 <div className="p-5 border-b border-gray-800 flex items-center justify-between">
 <div className="flex items-center gap-2">
 <div className="w-8 h-8 rounded-lg bg-amber-500/10 flex items-center justify-center"><DollarSign size={16} className="text-amber-400" /></div>
 <div>
 <h3 className="text-white font-bold text-sm">💰 Cài Giá Trị Conversion</h3>
 <p className="text-gray-500 text-[10px]">Để tính Revenue ước tính chính xác hơn</p>
 </div>
 </div>
 <button onClick={() => setShowConfigModal(false)} className="text-gray-500 hover:text-white p-1 rounded-lg hover:bg-gray-800"><X size={16} /></button>
 </div>

 {/* Form */}
 <div className="p-5 space-y-4">
 {[
 { label: "Giá trị mỗi Lead", key: "value_per_lead" as const, suffix: "đ", hint: "VD: 500,000 = 500Kđ/lead" },
 { label: "Giá trị mỗi Sale", key: "value_per_sale" as const, suffix: "đ", hint: "VD: 2,000,000 = 2Mđ/sale" },
 { label: "Giá trị mỗi Signup", key: "value_per_signup" as const, suffix: "đ", hint: "VD: 200,000 = 200Kđ/signup" },
 ].map(field => (
 <div key={field.key}>
 <label className="block text-xs text-gray-400 mb-1.5">{field.label}</label>
 <div className="flex items-center gap-2">
 <input type="number" value={convConfig[field.key]}
 onChange={e => setConvConfig(prev => ({ ...prev, [field.key]: Number(e.target.value) }))}
 className="flex-1 bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-amber-500/50 focus:outline-none" />
 <span className="text-gray-500 text-sm w-6">{field.suffix}</span>
 </div>
 <p className="text-gray-600 text-[10px] mt-1">{field.hint}</p>
 </div>
 ))}

 {/* Close Rate */}
 <div>
 <label className="block text-xs text-gray-400 mb-1.5">Tỷ lệ chốt (Lead → Khách hàng)</label>
 <div className="flex items-center gap-2">
 <input type="number" value={Math.round(convConfig.close_rate * 100)}
 onChange={e => setConvConfig(prev => ({ ...prev, close_rate: Number(e.target.value) / 100 }))}
 min={0} max={100} step={5}
 className="w-24 bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-amber-500/50 focus:outline-none" />
 <span className="text-gray-500 text-sm">%</span>
 <div className="flex-1 h-2 bg-gray-800 rounded-full overflow-hidden">
 <div className="h-full bg-amber-500/40 rounded-full transition-all" style={{ width: `${convConfig.close_rate * 100}%` }} />
 </div>
 </div>
 </div>

 {/* Preview */}
 <div className="bg-emerald-500/5 border border-emerald-500/20 rounded-xl p-4">
 <p className="text-emerald-400 text-xs font-bold mb-2">📊 Preview</p>
 <div className="space-y-1 text-xs">
 <p className="text-gray-400">
 {conversions} leads × {fmtVND(convConfig.value_per_lead)} × {Math.round(convConfig.close_rate * 100)}% = <span className="text-emerald-400 font-bold">{fmtVND(conversions * convConfig.value_per_lead * convConfig.close_rate)}</span>
 </p>
 <div className="border-t border-gray-800 my-2" />
 <p className="text-white font-bold text-sm">
 📈 Revenue ước tính: <span className="text-emerald-400">{fmtVND(conversions * convConfig.value_per_lead * convConfig.close_rate)}</span>
 </p>
 {revenue === 0 && conversions === 0 && (
 <p className="text-amber-400 text-[10px] mt-1">⚠️ Chưa có conversion data — kết nối GA4 để có dữ liệu thực</p>
 )}
 </div>
 </div>
 {/* GA4 Setup Help */}
 <div className="bg-blue-500/5 border border-blue-500/20 rounded-xl p-4 mt-2">
 <h4 className="text-blue-400 text-xs font-bold mb-1.5 flex items-center gap-1.5">
 <ExternalLink size={12} />Hướng dẫn config GA4 chuẩn (Tránh Conv Rate ảo &gt;40%)
 </h4>
 <div className="text-gray-400 text-[11px] space-y-1.5 leading-relaxed">
 <p>Trong <b>GA4</b> → <b>Admin</b> → <b>Data display</b> → <b>Events</b>:</p>
 <ul className="list-none space-y-1 ml-1">
 <li className="flex items-center gap-1.5"><span className="text-emerald-400">✅</span> Bật "Mark as conversion" cho: <code className="text-white bg-gray-800 px-1 rounded">generate_lead</code>, <code className="text-white bg-gray-800 px-1 rounded">purchase</code>, <code className="text-white bg-gray-800 px-1 rounded">contact_submit</code></li>
 <li className="flex items-center gap-1.5"><span className="text-red-400">❌</span> <b>Tắt</b> "Mark as conversion" cho: <code className="text-white bg-gray-800 px-1 rounded">page_view</code>, <code className="text-white bg-gray-800 px-1 rounded">scroll</code>, <code className="text-white bg-gray-800 px-1 rounded">session_start</code></li>
 </ul>
 <p className="text-gray-500 mt-1 italic">Conv Rate chuẩn thường rơi vào khoảng 2-8%.</p>
 </div>
 </div>
 </div>

 {/* Footer */}
 <div className="p-5 border-t border-gray-800 flex items-center gap-3">
 <button onClick={() => setShowConfigModal(false)}
 className="flex-1 px-4 py-2.5 rounded-xl text-sm font-medium bg-gray-800 text-gray-300 hover:bg-gray-700 transition-all">Hủy</button>
 <button onClick={saveConfig} disabled={savingConfig}
 className="flex-[2] px-4 py-2.5 rounded-xl text-sm font-bold bg-gradient-to-r from-amber-500 to-orange-500 hover:from-amber-400 hover:to-orange-400 text-white transition-all disabled:from-gray-700 disabled:to-gray-700 disabled:text-gray-500 flex items-center justify-center gap-2">
 {savingConfig ? <><Loader2 size={14} className="animate-spin" />Đang lưu...</> : <><Save size={14} />💾 Lưu & Cập nhật Dashboard</>}
 </button>
 </div>
 </div>
 </div>
 )}
 </div>
 );
}

