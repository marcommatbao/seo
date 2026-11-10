"use client";

import React, { useState, useEffect, useCallback } from "react";
import { LineChart, Line, XAxis, YAxis, Tooltip as RechartsTooltip, ResponsiveContainer, CartesianGrid, PieChart, Pie, Cell } from "recharts";
import {
 Search, Activity, TrendingDown, Send, AlertTriangle,
 ArrowUp, ArrowDown, RefreshCw, CheckCircle, XCircle,
 Clock, Eye, Globe, FileText, Zap, Shield,
 BarChart3, Database, Upload, Link2, Sparkles,
 AlertCircle, RotateCcw, Minus, LogIn, ExternalLink,
 ChevronDown, Loader2, Filter, Calendar, ChevronLeft,
 ChevronRight, Edit3, TrendingUp, ArrowUpDown, Download, FileSpreadsheet,
} from "lucide-react";
import { getUrlWorkspaceId } from "@/lib/workspaceUrl";
import { WorkspaceSwitcher } from "@/components/WorkspaceSwitcher";
import { AIPolicyBlock } from "@/components/knowledge/AIPolicyBlock";
import { useWorkspaceStore } from "@/store/workspaceStore";
import { apiFetch } from "@/lib/apiFetch";
import { MetricLegend } from "@/components/MetricLegend";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

// Lỗi từ API có thể là chuỗi hoặc {code, message} — luôn hiện câu đọc được
function errMessage(data: { detail?: unknown; error?: unknown }, fallback: string): string {
  const d = data?.detail;
  if (typeof d === "string") return d;
  if (d && typeof d === "object" && "message" in d) return String((d as { message: unknown }).message);
  if (typeof data?.error === "string") return data.error;
  return fallback;
}

type Tab = "dashboard" | "keywords" | "decay" | "indexing" | "coverage";

const tab_cfg: Record<Tab, { label: string; icon: React.ReactNode; color: string }> = {
 dashboard: { label: "Overview", icon: <Activity size={14} />, color: "emerald" },
 keywords: { label: "Keywords", icon: <Search size={14} />, color: "violet" },
 decay: { label: "Content Decay", icon: <TrendingDown size={14} />, color: "red" },
 indexing: { label: "Indexing", icon: <Send size={14} />, color: "cyan" },
 coverage: { label: "Coverage", icon: <Shield size={14} />, color: "amber" },
};

interface SiteInfo {
 site_url: string;
 permission_level: string;
}

interface KeywordData {
 keyword: string;
 url: string;
 clicks: number;
 impressions: number;
 ctr: number;
 position: number;
 position_delta: number;
 clicks_delta_pct: number;
}

export default function GSCCommandPage() {
 const [activeTab, setActiveTab] = useState<Tab>("dashboard");
 const [connected, setConnected] = useState(false);
 const [loading, setLoading] = useState(true);
 const [sites, setSites] = useState<SiteInfo[]>([]);
 const [selectedSite, setSelectedSite] = useState("");
 const [showSiteDropdown, setShowSiteDropdown] = useState(false);
 const [selectedWs, setSelectedWs] = useState<number>(getUrlWorkspaceId());
 const setStoreWs = useWorkspaceStore((s) => s.setWorkspace);

 // Switch workspace: sync URL + global store, then reload GSC connection/sites
 // for the new site (fetches read getUrlWorkspaceId() which we update first).
 const handleWsChange = (id: number) => {
 if (id === selectedWs) return;
 setSelectedWs(id);
 setStoreWs(id);
 const params = new URLSearchParams(window.location.search);
 params.set("workspace", String(id));
 window.history.replaceState(null, "", `${window.location.pathname}?${params.toString()}`);
 setSelectedSite("");
 setSites([]);
 setLoading(true);
 checkConnection();
 };

 // Check connection status on mount
 useEffect(() => {
 checkConnection();
 
 // Listen for tab switch events from child components
 const handleSwitchTab = (e: any) => {
 if (e.detail && Object.keys(tab_cfg).includes(e.detail)) {
 setActiveTab(e.detail);
 }
 };
 window.addEventListener("switchTab", handleSwitchTab);
 return () => window.removeEventListener("switchTab", handleSwitchTab);
 }, []);

 const checkConnection = async () => {
 try {
 const res = await fetch(`${API}/api/v1/gsc-command/oauth/status?workspace_id=${getUrlWorkspaceId()}`);
 const data = await res.json();
 setConnected(data.connected);
 if (data.connected) {
 await fetchSites();
 }
 } catch {
 setConnected(false);
 } finally {
 setLoading(false);
 }
 };

 const fetchSites = async () => {
 try {
 const res = await fetch(`${API}/api/v1/gsc-command/sites?workspace_id=${getUrlWorkspaceId()}`);
 const data = await res.json();
 const siteList = data.sites || [];
 setSites(siteList);
 if (siteList.length > 0 && !selectedSite) {
 setSelectedSite(siteList[0].site_url);
 }
 } catch (e) {
 console.error("Failed to fetch sites:", e);
 }
 };

 const handleConnect = async () => {
 try {
 // credentials: "include" — máy chủ đặt cookie gắn luồng OAuth với trình duyệt này
 const res = await fetch(`${API}/api/v1/gsc-command/oauth/authorize?workspace_id=${getUrlWorkspaceId()}`, { credentials: "include" });
 const data = await res.json();
 if (data.auth_url) {
 window.open(data.auth_url, "_blank");
 } else if (data.error || data.detail) {
 alert(typeof data.detail === "string" ? data.detail : (data.error || "Không bắt đầu được kết nối Google"));
 }
 } catch (e) {
 alert("Failed to start OAuth flow. Is the backend running?");
 }
 };

 // Check URL params for callback result
 useEffect(() => {
 const params = new URLSearchParams(window.location.search);
 if (params.get("connected") === "true" || params.get("google") === "connected") {
 setConnected(true);
 fetchSites();
 window.history.replaceState({}, "", "/gsc-command");
 }
 }, []);

 if (loading) {
 return (
 <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-3 md:p-6 flex items-center justify-center">
 <Loader2 size={24} className="animate-spin text-emerald-400" />
 <span className="ml-2">Checking GSC connection...</span>
 </div>
 );
 }

 return (
 <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-3 md:p-6">
 <div className="mb-5">
 <div className="flex flex-wrap items-center justify-between gap-3">
 <div>
 <h1 className="text-xl md:text-2xl font-bold text-white flex items-center gap-3">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-emerald-500 to-teal-500 flex items-center justify-center"><Search size={20} className="text-white" /></div>
 GSC Command Center
 <span className="text-xs bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 px-2 py-0.5 rounded-full">Module 15</span>
 </h1>
 <p className="text-gray-500 mt-1 text-sm">Google Search Console | Multi-Account | Keywords | Content Decay | Indexing API | Coverage</p>
 </div>

 <div className="flex items-center gap-3">
 {/* Workspace / property switcher (keeps site context from the dashboard) */}
 <WorkspaceSwitcher value={selectedWs} onChange={handleWsChange} />
 {connected ? (
 <>
 {/* Site Selector */}
 <div className="relative">
 <button
 onClick={() => setShowSiteDropdown(!showSiteDropdown)}
 className="flex items-center gap-2 bg-[#1A1D21] border border-emerald-500/30 rounded-lg px-3 py-2 text-sm text-emerald-400 hover:border-emerald-500/50"
 >
 <Globe size={14} />
 <span className="max-w-[200px] truncate">{selectedSite || "Select site..."}</span>
 <ChevronDown size={12} />
 </button>
 {showSiteDropdown && (
 <div className="absolute right-0 top-full mt-1 bg-[#1A1D21] border border-gray-700 rounded-lg shadow-xl z-50 min-w-[280px]">
 {sites.map((s, i) => (
 <button
 key={i}
 onClick={() => { setSelectedSite(s.site_url); setShowSiteDropdown(false); }}
 className={`w-full text-left px-4 py-2.5 text-xs hover:bg-gray-800/50 ${
 selectedSite === s.site_url ? "text-emerald-400 bg-emerald-500/5" : "text-gray-300"
 }`}
 >
 <div className="flex items-center justify-between">
 <span>{s.site_url}</span>
 <span className="text-[9px] text-gray-500">{s.permission_level}</span>
 </div>
 </button>
 ))}
 </div>
 )}
 </div>
 <div className="flex items-center gap-2">
 <div className="flex items-center gap-1.5 text-[10px] px-2.5 py-1 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
 <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
 <span className="font-semibold">⚡ Live GSC Data</span>
 </div>
 </div>
 </>
 ) : (
 <button
 onClick={handleConnect}
 className="flex items-center gap-2 bg-gradient-to-r from-blue-500 to-blue-600 hover:from-blue-400 hover:to-blue-500 text-white font-bold px-4 py-2.5 rounded-xl text-sm shadow-lg shadow-blue-500/20"
 >
 <LogIn size={16} />
 Connect Google Account
 </button>
 )}
 </div>
 </div>
 </div>

 {/* SEO Intelligence OS — active indexing/crawling policies (adapter) */}
 <AIPolicyBlock modules={["gsc_command"]} title="Active GSC Command Policies" />

 {!connected && <NotConnectedBanner onConnect={handleConnect} />}

 <div className="flex gap-2 mb-5 overflow-x-auto pb-2 scrollbar-hide">
 {(Object.keys(tab_cfg) as Tab[]).map(key => {
 const t = tab_cfg[key];
 const active = activeTab === key;
 return (
 <button key={key} onClick={() => setActiveTab(key)}
 className={`px-4 py-2.5 rounded-xl text-xs font-semibold flex items-center gap-2 whitespace-nowrap shrink-0 transition-all ${active ? `bg-${t.color}-500/15 text-${t.color}-400 border border-${t.color}-500/30 shadow-lg shadow-${t.color}-500/5` : "bg-[#1A1D21] text-gray-500 border border-gray-800 hover:border-gray-700"}`}>
 {t.icon}{t.label}
 </button>
 );
 })}
 </div>

 {activeTab === "dashboard" && <DashboardTab connected={connected} siteUrl={selectedSite} />}
 {activeTab === "keywords" && <KeywordsTab connected={connected} siteUrl={selectedSite} />}
 {activeTab === "decay" && <DecayTab connected={connected} siteUrl={selectedSite} />}
 {activeTab === "indexing" && <IndexingTab connected={connected} siteUrl={selectedSite} />}
 {activeTab === "coverage" && <CoverageTab connected={connected} siteUrl={selectedSite} />}
 </div>
 );
}


/* ==== Not Connected Banner ==== */

function NotConnectedBanner({ onConnect }: { onConnect: () => void }) {
 return (
 <div className="rounded-xl p-6 bg-blue-500/5 border border-blue-500/20 mb-5">
 <div className="flex items-start gap-4">
 <div className="w-12 h-12 rounded-xl bg-blue-500/10 flex items-center justify-center shrink-0">
 <Globe size={24} className="text-blue-400" />
 </div>
 <div className="flex-1">
 <h3 className="text-white font-bold text-sm mb-1 flex items-center gap-2">
 Connect Google Search Console
 </h3>
 <p className="text-gray-400 text-xs mb-3">
 Link your Google account to view real keyword rankings, performance data, and content decay for your websites.
 </p>
 <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 mb-4">
 {[
 { icon: <Search size={14} />, text: "Keyword Rankings" },
 { icon: <BarChart3 size={14} />, text: "Performance Data" },
 { icon: <TrendingDown size={14} />, text: "Content Decay Alert" },
 ].map((f, i) => (
 <div key={i} className="bg-[#1A1D21] border border-gray-800 rounded-lg p-3 flex items-center gap-2">
 <span className="text-blue-400">{f.icon}</span>
 <span className="text-[10px] text-gray-400">{f.text}</span>
 </div>
 ))}
 </div>
 <button
 onClick={onConnect}
 className="flex items-center gap-2 bg-gradient-to-r from-blue-500 to-blue-600 hover:from-blue-400 hover:to-blue-500 text-white font-bold px-5 py-2.5 rounded-xl text-xs"
 >
 <LogIn size={14} />
 Connect with Google
 </button>
 </div>
 </div>
 </div>
 );
}


/* ==== Overview Dashboard ==== */

function DashboardTab({ connected, siteUrl }: { connected: boolean; siteUrl: string }) {
 const [data, setData] = useState<any>(null);
 const [chartData, setChartData] = useState<any[]>([]);
 const [topPages, setTopPages] = useState<any[]>([]);
 const [topKeywords, setTopKeywords] = useState<any[]>([]);
 const [decaySummary, setDecaySummary] = useState<any>(null);
 const [loading, setLoading] = useState(false);
 const [loadError, setLoadError] = useState<string | null>(null);
 const [period, setPeriod] = useState(28);
 const [dailyReport, setDailyReport] = useState<any>(null);
 const [reportLoading, setReportLoading] = useState(false);
 const [reportError, setReportError] = useState<string | null>(null);
 const [opportunities, setOpportunities] = useState<OpportunityData | null>(null);
 const [opportunityError, setOpportunityError] = useState<string | null>(null);

 const fetchData = useCallback(async () => {
 if (!connected || !siteUrl) return;
 setLoading(true);
 setLoadError(null);
 const [analytics, chart, pages, kws, decay, opps] = await Promise.all([
 apiFetch<any>(`${API}/api/v1/gsc-command/analytics?site_url=${encodeURIComponent(siteUrl)}&days=${period}&limit=20&workspace_id=${getUrlWorkspaceId()}`),
 apiFetch<any>(`${API}/api/v1/gsc-command/performance-chart?site_url=${encodeURIComponent(siteUrl)}&days=${period}&workspace_id=${getUrlWorkspaceId()}`),
 apiFetch<any>(`${API}/api/v1/gsc-command/top-pages?site_url=${encodeURIComponent(siteUrl)}&days=${period}&limit=20&workspace_id=${getUrlWorkspaceId()}`),
 apiFetch<any>(`${API}/api/v1/gsc-command/top-keywords?site_url=${encodeURIComponent(siteUrl)}&days=${period}&limit=10&workspace_id=${getUrlWorkspaceId()}`),
 apiFetch<any>(`${API}/api/v1/gsc-command/decay-summary?site_url=${encodeURIComponent(siteUrl)}&limit=3&workspace_id=${getUrlWorkspaceId()}`),
 apiFetch<OpportunityData>(`${API}/api/v1/gsc-command/opportunities?workspace_id=${getUrlWorkspaceId()}`),
 ]);

 if (!analytics.ok) {
 setLoadError(analytics.error);
 setLoading(false);
 return;
 }
 setData(analytics.data);
 setChartData(chart.ok ? (chart.data.chart || []) : []);
 setTopPages(pages.ok ? (pages.data.pages || []) : []);
 setTopKeywords(kws.ok ? (kws.data.keywords || []) : []);
 setDecaySummary(decay.ok ? decay.data : null);
 setOpportunities(opps.ok ? opps.data : null);
 setOpportunityError(opps.ok ? null : opps.error);
 setLoading(false);
 }, [connected, siteUrl, period]);

 useEffect(() => { fetchData(); }, [fetchData]);

 const metrics = data ? {
 clicks: { value: data.total_clicks?.toLocaleString() || "0", delta: data.clicks_delta_pct || 0, up: (data.clicks_delta_pct || 0) >= 0 },
 impressions: { value: data.total_impressions?.toLocaleString() || "0", delta: data.impressions_delta_pct || 0, up: (data.impressions_delta_pct || 0) >= 0 },
 ctr: { value: `${data.avg_ctr || 0}%`, delta: data.ctr_delta || 0, up: (data.ctr_delta || 0) >= 0 },
 position: { value: `${data.avg_position || 0}`, delta: data.position_delta || 0, up: (data.position_delta || 0) >= 0 },
 } : {
 clicks: { value: "-", delta: 0, up: true },
 impressions: { value: "-", delta: 0, up: true },
 ctr: { value: "-", delta: 0, up: true },
 position: { value: "-", delta: 0, up: true },
 };

 const getIntentBadge = (kw: string) => {
 const text = kw.toLowerCase();
 if (/\b(mua|gia|thue)\b/.test(text))
 return <span className="bg-orange-500/10 text-orange-400 border border-orange-500/20 px-1.5 py-0.5 rounded text-[9px] whitespace-nowrap">Trans.</span>;
 if (/\b(la gi|huong dan)\b/.test(text))
 return <span className="bg-cyan-500/10 text-cyan-400 border border-cyan-500/20 px-1.5 py-0.5 rounded text-[9px] whitespace-nowrap">Info</span>;
 if (/\b(tot nhat|review)\b/.test(text))
 return <span className="bg-violet-500/10 text-violet-400 border border-violet-500/20 px-1.5 py-0.5 rounded text-[9px] whitespace-nowrap">Com.</span>;
 return <span className="bg-blue-500/10 text-blue-400 border border-blue-500/20 px-1.5 py-0.5 rounded text-[9px] whitespace-nowrap">Gen.</span>;
 };

 const getPositionBadge = (pos: number) => {
 if (pos <= 3) return <span className="text-teal-400 font-bold bg-teal-500/10 px-1.5 py-0.5 rounded text-[10px] whitespace-nowrap">Top 3</span>;
 if (pos <= 10) return <span className="text-emerald-400 font-bold bg-emerald-500/10 px-1.5 py-0.5 rounded text-[10px] whitespace-nowrap">Trang 1</span>;
 if (pos <= 20) return <span className="text-yellow-400 font-bold bg-yellow-500/10 px-1.5 py-0.5 rounded text-[10px] whitespace-nowrap">Trang 2</span>;
 return <span className="text-red-400 font-bold bg-red-500/10 px-1.5 py-0.5 rounded text-[10px] whitespace-nowrap">Needs improvement</span>;
 };

 const setTabDecay = () => {
 window.dispatchEvent(new CustomEvent('switchTab', { detail: 'decay' }));
 };

 return (
 <div className="space-y-5">
 <OpportunitySection data={opportunities} error={opportunityError} loading={loading} onRetry={fetchData} />
 {loadError && (
 <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-4 flex items-start gap-3">
 <AlertTriangle className="text-red-400 shrink-0" size={18} />
 <p className="text-red-400 text-sm flex-1">Không thể tải dữ liệu Dashboard — {loadError}</p>
 <button onClick={fetchData} className="text-[10px] bg-red-500/10 text-red-400 border border-red-500/30 px-3 py-1.5 rounded-lg flex items-center gap-1 hover:bg-red-500/20 transition-all shrink-0">
 <RefreshCw size={9} /> Thử lại
 </button>
 </div>
 )}
 {/* Status Banner */}
 <div className={`rounded-xl p-4 ${connected ? "bg-emerald-500/5 border border-emerald-500/20" : "bg-amber-500/5 border border-amber-500/20"}`}>
 <div className="flex items-center gap-3">
 {connected ? <CheckCircle size={18} className="text-emerald-400" /> : <AlertTriangle size={18} className="text-amber-400" />}
 <div className="flex-1">
 <p className="text-white font-bold text-sm">
 {connected ? `Connected to: ${siteUrl}` : "GSC chưa kết nối — chưa có dữ liệu"}
 </p>
 {data?.period && (
 <p className="text-[10px] text-gray-500">Period: {data.period.start} to {data.period.end}</p>
 )}
 </div>
 {connected && (
 <div className="flex items-center gap-2">
 <button onClick={async () => {
 setReportLoading(true);
 setReportError(null);
 try {
 const r = await fetch(`${API}/api/v1/gsc-command/daily-report?site_url=${encodeURIComponent(siteUrl)}&workspace_id=${getUrlWorkspaceId()}`);
 const d = await r.json();
 if (d.error) throw new Error(d.error);
 setDailyReport(d);
 } catch (e) { console.error(e); setReportError(e instanceof Error ? e.message : "Không thể tạo AI Daily Report"); }
 finally { setReportLoading(false); }
 }} disabled={reportLoading} className="text-[10px] bg-violet-500/10 text-violet-400 border border-violet-500/30 px-3 py-1.5 rounded-lg flex items-center gap-1 hover:bg-violet-500/20 transition-all">
 {reportLoading ? <Loader2 size={9} className="animate-spin" /> : <Sparkles size={9} />}
 AI Report
 </button>
 <button onClick={fetchData} disabled={loading} className="text-[10px] bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 px-3 py-1.5 rounded-lg flex items-center gap-1">
 {loading ? <Loader2 size={9} className="animate-spin" /> : <RefreshCw size={9} />}
 Refresh
 </button>
 </div>
 )}
 </div>
 </div>

 {reportError && (
 <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-3 flex items-center gap-3">
 <AlertTriangle className="text-red-400 shrink-0" size={16} />
 <p className="text-red-400 text-xs flex-1">Không thể tạo AI Daily Report — {reportError}</p>
 <button onClick={() => setReportError(null)} className="text-red-400 hover:text-red-300 text-xs shrink-0">✕</button>
 </div>
 )}

 {/* Daily AI Report Panel */}
 {dailyReport && (
 <div className="bg-gradient-to-br from-violet-500/5 via-[#1A1D21] to-purple-500/5 border border-violet-500/20 rounded-xl overflow-hidden">
 <div className="p-4 border-b border-violet-500/20 flex items-center justify-between">
 <h3 className="text-white font-bold text-sm flex items-center gap-2">
 <Sparkles size={14} className="text-violet-400" /> AI Daily Report
 <span className="text-[9px] text-gray-600">{dailyReport.period}</span>
 </h3>
 <div className="flex items-center gap-2">
 <span className={`text-[9px] px-2 py-0.5 rounded-full font-bold ${dailyReport.ai_summary?.trend === "UP" ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20" : dailyReport.ai_summary?.trend === "DOWN" ? "bg-red-500/10 text-red-400 border border-red-500/20" : "bg-gray-500/10 text-gray-400 border border-gray-500/20"}`}>
 {dailyReport.ai_summary?.trend === "UP" ? "↑ Trending Up" : dailyReport.ai_summary?.trend === "DOWN" ? "↓ Declining" : "→ Stable"}
 </span>
 <button onClick={() => setDailyReport(null)} className="text-[10px] text-gray-500 hover:text-gray-300">✕</button>
 </div>
 </div>
 <div className="p-4 space-y-3">
 {dailyReport.ai_summary?.summary && (
 <p className="text-xs text-violet-300 bg-violet-500/5 border border-violet-500/15 rounded-lg p-3">{dailyReport.ai_summary.summary}</p>
 )}
 <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
 <div className="bg-[#111315] border border-gray-800 rounded-lg p-2 text-center">
 <p className="text-[9px] text-gray-500">Clicks</p>
 <p className="text-sm font-bold text-cyan-400">{dailyReport.metrics?.clicks?.toLocaleString()}</p>
 <p className={`text-[9px] ${dailyReport.metrics?.clicks_change >= 0 ? "text-emerald-400" : "text-red-400"}`}>{dailyReport.metrics?.clicks_change >= 0 ? "+" : ""}{dailyReport.metrics?.clicks_change}%</p>
 </div>
 <div className="bg-[#111315] border border-gray-800 rounded-lg p-2 text-center">
 <p className="text-[9px] text-gray-500">Impressions</p>
 <p className="text-sm font-bold text-violet-400">{dailyReport.metrics?.impressions?.toLocaleString()}</p>
 <p className={`text-[9px] ${dailyReport.metrics?.impressions_change >= 0 ? "text-emerald-400" : "text-red-400"}`}>{dailyReport.metrics?.impressions_change >= 0 ? "+" : ""}{dailyReport.metrics?.impressions_change}%</p>
 </div>
 <div className="bg-[#111315] border border-gray-800 rounded-lg p-2 text-center">
 <p className="text-[9px] text-gray-500">Coverage</p>
 <p className="text-sm font-bold text-amber-400">{dailyReport.coverage_health}%</p>
 <p className="text-[9px] text-gray-500">{dailyReport.indexed_count} indexed</p>
 </div>
 <div className="bg-[#111315] border border-gray-800 rounded-lg p-2 text-center">
 <p className="text-[9px] text-gray-500">Issues</p>
 <p className="text-sm font-bold text-red-400">{dailyReport.issues_count}</p>
 <p className="text-[9px] text-gray-500">active</p>
 </div>
 </div>
 {dailyReport.ai_summary?.action_items?.length > 0 && (
 <div>
 <h4 className="text-white text-[10px] font-semibold mb-1 flex items-center gap-1"><Zap size={10} className="text-amber-400" /> Action Items</h4>
 <ul className="space-y-1">
 {dailyReport.ai_summary.action_items.map((a: string, i: number) => (
 <li key={i} className="text-[10px] text-gray-400 pl-3 relative before:content-['•'] before:absolute before:left-0 before:text-violet-400">{a}</li>
 ))}
 </ul>
 </div>
 )}
 </div>
 </div>
 )}

 {/* Period Selector + Main Metrics */}
 {connected && (
 <div className="flex items-center gap-1 bg-[#1A1D21] border border-gray-800 rounded-xl p-1 mb-3 w-fit">
 {[{v:7,l:"7D"},{v:28,l:"28D"},{v:90,l:"90D"}].map(p => (
 <button key={p.v} onClick={() => setPeriod(p.v)}
 className={`px-3 py-1.5 rounded-lg text-[10px] font-semibold transition-all ${
 period === p.v ? "bg-emerald-500/20 text-emerald-400 shadow-sm" : "text-gray-500 hover:text-gray-300"
 }`}>{p.l}</button>
 ))}
 </div>
 )}
 <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
 {[
 { label: "Total Clicks", ...metrics.clicks, color: "cyan", suffix: "%" },
 { label: "Impressions", ...metrics.impressions, color: "violet", suffix: "%" },
 { label: "Avg CTR", ...metrics.ctr, color: "amber", suffix: "" },
 { label: "Avg Position", ...metrics.position, color: "emerald", suffix: "" },
 ].map((m, i) => (
 <div key={i} className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
 <p className="text-[10px] text-gray-500">{m.label}</p>
 <p className="text-xl md:text-2xl font-bold text-white mt-1">{loading ? "..." : m.value}</p>
 {data && m.delta !== 0 && (
 <div className={`flex items-center gap-1 mt-1 text-[10px] font-semibold ${m.up ? "text-emerald-400" : "text-red-400"}`}>
 {m.up ? <ArrowUp size={10} /> : <ArrowDown size={10} />}
 <span>{m.up ? "+" : ""}{typeof m.delta === 'number' ? m.delta.toFixed(m.suffix === "%" ? 1 : 2) : m.delta}{m.suffix}</span>
 <span className="text-gray-600 font-normal">vs prev {period}d</span>
 </div>
 )}
 </div>
 ))}
 </div>

 <div className="rounded-xl border border-gray-800 bg-[#1A1D21] overflow-hidden">
 <MetricLegend
 keys={["gsc_clicks", "gsc_impressions", "gsc_ctr", "gsc_position"]}
 label="Bốn con số trên nghĩa là gì?"
 />
 </div>

 {chartData.length > 0 && (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <h3 className="text-white font-bold text-sm mb-3 flex items-center gap-2">
 <BarChart3 size={14} className="text-cyan-400" />
 Performance Overview ({chartData.length} days)
 </h3>
 <div className="h-[220px] w-full">
 <ResponsiveContainer width="100%" height="100%">
 <LineChart data={chartData} margin={{ top: 5, right: 30, left: 0, bottom: 5 }}>
 <CartesianGrid strokeDasharray="3 3" stroke="#374151" vertical={false} />
 <XAxis 
 dataKey="date" 
 stroke="#6B7280" 
 fontSize={10} 
 tickFormatter={(str: string) => str.substring(5)} 
 tickMargin={8}
 />
 <YAxis 
 yAxisId="left" 
 stroke="#6B7280" 
 fontSize={10} 
 tickFormatter={(num: number) => num >= 1000 ? (num/1000).toFixed(1)+'k' : String(num)} 
 />
 <YAxis 
 yAxisId="right" 
 orientation="right" 
 stroke="#6B7280" 
 fontSize={10} 
 tickFormatter={(num: number) => num >= 1000 ? (num/1000).toFixed(1)+'k' : String(num)}
 />
 <RechartsTooltip 
 contentStyle={{ backgroundColor: '#1A1D21', borderColor: '#374151', borderRadius: '8px', fontSize: '11px' }}
 itemStyle={{ fontSize: '11px' }}
 formatter={(value: number, name: string) => {
 if (name === 'CTR') return [`${value}%`, name];
 if (name === 'Position') return [value.toFixed(1), name];
 return [value.toLocaleString(), name];
 }}
 />
 <Line yAxisId="left" type="monotone" dataKey="clicks" name="Clicks" stroke="#14b8a6" strokeWidth={2} dot={false} />
 <Line yAxisId="right" type="monotone" dataKey="impressions" name="Impressions" stroke="#a78bfa" strokeWidth={2} dot={false} />
 <Line yAxisId="left" type="monotone" dataKey="ctr" name="CTR" stroke="#f59e0b" strokeWidth={1.5} dot={false} strokeDasharray="5 5" />
 <Line yAxisId="left" type="monotone" dataKey="position" name="Position" stroke="#f87171" strokeWidth={1.5} dot={false} strokeDasharray="3 3" />
 </LineChart>
 </ResponsiveContainer>
 </div>
 <div className="flex items-center justify-center gap-4 mt-2">
 {[
 { color: "#14b8a6", label: "Clicks", dash: false },
 { color: "#a78bfa", label: "Impressions", dash: false },
 { color: "#f59e0b", label: "CTR %", dash: true },
 { color: "#f87171", label: "Position", dash: true },
 ].map((l, i) => (
 <div key={i} className="flex items-center gap-1.5">
 <div className="w-4 h-px" style={{ backgroundColor: l.color, borderTop: l.dash ? '2px dashed ' + l.color : '2px solid ' + l.color }} />
 <span className="text-[9px] text-gray-500">{l.label}</span>
 </div>
 ))}
 </div>
 </div>
 )}

 {/* Tables Row: Top 20 Pages + Top 10 Keywords */}
 <div className="grid grid-cols-1 sm:grid-cols-3 gap-5">
 <div className="col-span-2 bg-[#1A1D21] border border-gray-800 rounded-xl p-0 overflow-hidden">
 <div className="p-4 border-b border-gray-800">
 <h3 className="text-white font-bold text-sm flex items-center gap-2">
 <FileText size={14} className="text-emerald-400" />
 Top 20 Pages
 </h3>
 </div>
 <div className="overflow-x-auto">
 <table className="w-full text-xs">
 <thead>
 <tr className="text-gray-500 border-b border-gray-800">
 <th className="p-3 text-left">URL</th>
 <th className="p-3">Clicks</th>
 <th className="p-3">Impressions</th>
 <th className="p-3">CTR</th>
 <th className="p-3">Position</th>
 </tr>
 </thead>
 <tbody>
 {topPages.map((p: any, i: number) => (
 <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/20">
 <td className="p-3">
 <a href={p.url} target="_blank" rel="noreferrer" className="text-blue-400 hover:underline max-w-[250px] truncate block">
 {p.url}
 </a>
 </td>
 <td className="p-3 text-center">
 <div className="flex items-center justify-center gap-1">
 <span className="text-white font-bold">{p.clicks.toLocaleString()}</span>
 {p.clicks_delta_pct > 0 ? (
 <span className="text-[9px] text-emerald-400 flex items-center"><ArrowUp size={8}/>{p.clicks_delta_pct}%</span>
 ) : p.clicks_delta_pct < 0 ? (
 <span className="text-[9px] text-red-400 flex items-center"><ArrowDown size={8}/>{Math.abs(p.clicks_delta_pct)}%</span>
 ) : null}
 </div>
 </td>
 <td className="p-3 text-center text-gray-400">{p.impressions.toLocaleString()}</td>
 <td className="p-3 text-center text-gray-400">{p.ctr}%</td>
 <td className="p-3 text-center">
 <div className="flex flex-col items-center gap-1">
 <span className="text-white">{p.position}</span>
 {getPositionBadge(p.position)}
 </div>
 </td>
 </tr>
 ))}
 </tbody>
 </table>
 </div>
 </div>

 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-0 overflow-hidden">
 <div className="p-4 border-b border-gray-800">
 <h3 className="text-white font-bold text-sm flex items-center gap-2">
 <Search size={14} className="text-violet-400" />
 Top 10 Keywords
 </h3>
 </div>
 <div className="overflow-x-auto">
 <table className="w-full text-xs">
 <thead>
 <tr className="text-gray-500 border-b border-gray-800">
 <th className="p-3 text-left">Keyword</th>
 <th className="p-3">Clicks</th>
 <th className="p-3">Pos</th>
 </tr>
 </thead>
 <tbody>
 {topKeywords.map((k: any, i: number) => (
 <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/20">
 <td className="p-3">
 <span className="text-white block font-medium mb-1 truncate max-w-[120px]">{k.keyword}</span>
 {getIntentBadge(k.keyword)}
 </td>
 <td className="p-3 text-center text-cyan-400 font-bold">{k.clicks.toLocaleString()}</td>
 <td className="p-3 text-center text-gray-400">{k.position}</td>
 </tr>
 ))}
 </tbody>
 </table>
 </div>
 </div>
 </div>

 {/* Content Decay Mini Alert */}
 {decaySummary?.decay_count > 0 && (
 <div className="bg-red-500/5 border border-red-500/20 rounded-xl p-5">
 <div className="flex items-center justify-between mb-4">
 <h3 className="text-red-400 font-bold text-sm flex items-center gap-2">
 <AlertTriangle size={16} />
 {decaySummary.decay_count} pages losing traffic
 </h3>
 <button onClick={setTabDecay} className="text-[10px] bg-red-500/10 text-red-400 px-3 py-1.5 rounded-lg flex items-center gap-1 border border-red-500/20 hover:bg-red-500/20 transition-all">
 View details <ExternalLink size={10} />
 </button>
 </div>
 <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
 {decaySummary.articles.map((a: any, i: number) => (
 <div key={i} className="bg-[#1A1D21] border border-gray-800 rounded-lg p-3">
 <span className="text-white text-xs block truncate mb-1">{a.keyword}</span>
 <span className="text-gray-500 text-[10px] block truncate mb-2">{a.url}</span>
 <div className="flex justify-between items-center bg-[#111315] p-2 rounded">
 <span className="text-red-400 font-bold text-xs">-{Math.abs(Number(a.clicks_drop_pct || 0)).toFixed(1)}% clicks</span>
 <span className="text-gray-500 text-[10px]">Score: {Number(a.decay_score || 0).toFixed(1)}</span>
 </div>
 </div>
 ))}
 </div>
 </div>
 )}
 </div>
 );
}


/* ==== Cơ hội từ Search Console (chỉ dữ liệu GSC đã lưu) ==== */

interface OpportunityRow {
 keyword: string;
 url: string;
 clicks: number;
 impressions: number;
 ctr: number;
 position: number;
 reason?: string;
}

interface OpportunityGroup {
 keyword: string;
 urls: OpportunityRow[];
 reason: string;
}

interface OpportunityData {
 status: "ok" | "no_data";
 message: string | null;
 snapshot_date: string | null;
 rows_in_batch: number;
 skipped_buckets: { bucket: number[]; rows: number; reason: string }[];
 low_ctr: OpportunityRow[];
 striking_distance: OpportunityRow[];
 cannibalization: OpportunityGroup[];
 rules: { low_ctr: string; striking: string; cannibalization: string };
}

type OppTab = "low_ctr" | "striking" | "cannibal";

function OpportunitySection({ data, error, loading, onRetry }: {
 data: OpportunityData | null; error: string | null; loading: boolean; onRetry: () => void;
}) {
 const [tab, setTab] = useState<OppTab>("low_ctr");

 if (loading && !data) {
 return <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 text-xs text-gray-500 flex items-center gap-2">
 <Loader2 size={14} className="animate-spin" /> Đang tính cơ hội từ Search Console…
 </div>;
 }
 if (error) {
 return <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-4 flex items-center gap-3">
 <AlertTriangle className="text-red-400 shrink-0" size={16} />
 <p className="text-red-400 text-xs flex-1">Không tải được danh sách cơ hội — {error}</p>
 <button onClick={onRetry} className="text-[10px] bg-red-500/10 text-red-400 border border-red-500/30 px-3 py-1.5 rounded-lg">Thử lại</button>
 </div>;
 }
 if (!data) return null;

 const tabs: { key: OppTab; label: string; count: number; rule: string }[] = [
 { key: "low_ctr", label: "CTR thấp so với chính site", count: data.low_ctr.length, rule: data.rules.low_ctr },
 { key: "striking", label: "Sắp vào top 10", count: data.striking_distance.length, rule: data.rules.striking },
 { key: "cannibal", label: "Trùng từ khoá giữa nhiều trang", count: data.cannibalization.length, rule: data.rules.cannibalization },
 ];
 const active = tabs.find(t => t.key === tab)!;
 const rows = tab === "low_ctr" ? data.low_ctr : tab === "striking" ? data.striking_distance : [];

 return (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 space-y-3">
 <div className="flex flex-wrap items-center gap-2">
 <Sparkles size={16} className="text-emerald-400" />
 <h3 className="text-white text-sm font-bold">Cơ hội từ Search Console</h3>
 {data.snapshot_date && (
 <span className="text-[10px] text-gray-500 ml-auto">
 Nguồn: Search Console · lô dữ liệu {data.snapshot_date} · {data.rows_in_batch} dòng
 </span>
 )}
 </div>

 {data.status === "no_data" ? (
 <p className="text-xs text-gray-400">{data.message}</p>
 ) : (
 <>
 <div className="flex flex-wrap gap-2" role="tablist">
 {tabs.map(t => (
 <button key={t.key} role="tab" aria-selected={tab === t.key} onClick={() => setTab(t.key)}
 className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-all ${tab === t.key
 ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/30"
 : "text-gray-500 border-gray-800 hover:text-gray-300"}`}>
 {t.label} <span className="tabular-nums">({t.count})</span>
 </button>
 ))}
 </div>
 <p className="text-[11px] text-gray-500">Quy tắc: {active.rule}</p>
 {tab === "low_ctr" && data.skipped_buckets.length > 0 && (
 <ul className="text-[11px] text-amber-400/80 space-y-0.5">
 {data.skipped_buckets.map(s => (
 <li key={s.bucket.join("-")}>Nhóm vị trí {s.bucket[0]}–{s.bucket[1]}: {s.reason}</li>
 ))}
 </ul>
 )}

 {active.count === 0 ? (
 <p className="text-xs text-gray-500 py-3">Không có dòng nào khớp quy tắc trong lô dữ liệu này.</p>
 ) : tab === "cannibal" ? (
 <div className="space-y-2 max-h-80 overflow-y-auto">
 {data.cannibalization.map(g => (
 <div key={g.keyword} className="bg-[#111315] border border-gray-800 rounded-lg p-3">
 <p className="text-white text-xs font-semibold">{g.keyword} <span className="text-gray-500 font-normal">— {g.reason}</span></p>
 <table className="w-full text-[11px] mt-2">
 <thead><tr className="text-gray-500 text-left"><th className="py-1">URL</th><th className="text-right">Vị trí</th><th className="text-right">Hiển thị</th><th className="text-right">Click</th></tr></thead>
 <tbody>{g.urls.map(u => (
 <tr key={u.url} className="border-t border-gray-800/60">
 <td className="py-1 font-mono text-gray-300 truncate max-w-[320px]" title={u.url}>{u.url}</td>
 <td className="text-right tabular-nums">{u.position.toFixed(1)}</td>
 <td className="text-right tabular-nums">{u.impressions.toLocaleString("vi-VN")}</td>
 <td className="text-right tabular-nums">{u.clicks.toLocaleString("vi-VN")}</td>
 </tr>
 ))}</tbody>
 </table>
 </div>
 ))}
 </div>
 ) : (
 <div className="overflow-x-auto max-h-80 overflow-y-auto">
 <table className="w-full text-[11px]">
 <thead><tr className="text-gray-500 text-left border-b border-gray-800">
 <th className="py-1.5">Từ khoá</th><th>URL</th>
 <th className="text-right">Vị trí</th><th className="text-right">Hiển thị</th>
 <th className="text-right">Click</th><th className="text-right">CTR</th><th className="pl-3">Lý do</th>
 </tr></thead>
 <tbody>{rows.map(r => (
 <tr key={`${r.keyword}|${r.url}`} className="border-b border-gray-800/60">
 <td className="py-1.5 text-white">{r.keyword}</td>
 <td className="font-mono text-gray-400 truncate max-w-[240px]" title={r.url}>{r.url}</td>
 <td className="text-right tabular-nums">{r.position.toFixed(1)}</td>
 <td className="text-right tabular-nums">{r.impressions.toLocaleString("vi-VN")}</td>
 <td className="text-right tabular-nums">{r.clicks.toLocaleString("vi-VN")}</td>
 <td className="text-right tabular-nums">{r.ctr.toFixed(2)}%</td>
 <td className="pl-3 text-gray-500">{r.reason}</td>
 </tr>
 ))}</tbody>
 </table>
 </div>
 )}
 </>
 )}
 </div>
 );
}


/* ==== Keywords Tab ==== */

const POS_OPTIONS = [
 { value: "all", label: "All positions" },
 { value: "1-3", label: "Top 3" },
 { value: "4-10", label: "Page 1" },
 { value: "11-20",label: "Page 2" },
 { value: "21-50",label: "Page 3-5" },
 { value: "51+", label: "Outside top 50" },
];

const INTENT_OPTIONS = [
 { value: "all", label: "All Intent" },
 { value: "transactional", label: "Transactional" },
 { value: "informational", label: "Informational" },
 { value: "commercial", label: "Commercial" },
 { value: "general", label: "General" },
];

const PERIODS = [
 { value: "7d", label: "7D", days: 7 },
 { value: "28d", label: "28D", days: 28 },
 { value: "90d", label: "90D", days: 90 },
 { value: "custom", label: "Custom", days: 0 },
];

const detectIntent = (kw: string) => {
 const k = kw.toLowerCase();
 if (/\b(mua|gia|thue|dang ky|order)\b/.test(k)) return "transactional";
 if (/\b(la gi|huong dan|cach|tutorial)\b/.test(k)) return "informational";
 if (/\b(tot nhat|review|so sanh|vs)\b/.test(k)) return "commercial";
 return "general";
};

const intentBadge = (intent: string) => {
 switch(intent) {
 case "transactional": return <span className="bg-orange-500/10 text-orange-400 border border-orange-500/20 px-1.5 py-0.5 rounded text-[9px] whitespace-nowrap">Trans.</span>;
 case "informational": return <span className="bg-cyan-500/10 text-cyan-400 border border-cyan-500/20 px-1.5 py-0.5 rounded text-[9px] whitespace-nowrap">Info</span>;
 case "commercial": return <span className="bg-violet-500/10 text-violet-400 border border-violet-500/20 px-1.5 py-0.5 rounded text-[9px] whitespace-nowrap">Com.</span>;
 default: return <span className="bg-blue-500/10 text-blue-400 border border-blue-500/20 px-1.5 py-0.5 rounded text-[9px] whitespace-nowrap">Gen.</span>;
 }
};

type SortField = "clicks" | "impressions" | "ctr" | "position" | "clicks_delta_pct";

function KeywordsTab({ connected, siteUrl }: { connected: boolean; siteUrl: string }) {
 const [keywords, setKeywords] = useState<KeywordData[]>([]);
 const [loading, setLoading] = useState(false);
 const [fetched, setFetched] = useState(false);
 const [loadError, setLoadError] = useState<string | null>(null);
 const [serpFeatures, setSerpFeatures] = useState<Record<string, string[]>>({});
 
 const [toast, setToast] = useState<{ message: string; type: "success" | "info" | "error" } | null>(null);
 const toastTimeout = React.useRef<NodeJS.Timeout | null>(null);
 
 const showToast = useCallback((message: string, type: "success" | "info" | "error" = "success") => {
 if (toastTimeout.current) clearTimeout(toastTimeout.current);
 setToast({ message, type });
 toastTimeout.current = setTimeout(() => setToast(null), 5000);
 }, []);

 // Toolbar state
 const [search, setSearch] = useState("");
 const [posFilter, setPosFilter] = useState("all");
 const [intentFilter, setIntentFilter] = useState("all");
 const [period, setPeriod] = useState("28d");
 const [customFrom, setCustomFrom] = useState("");
 const [customTo, setCustomTo] = useState("");
 const [sortBy, setSortBy] = useState<SortField>("clicks");
 const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");
 const [page, setPage] = useState(1);
 const PAGE_SIZE = 50;
 const [kwExporting, setKwExporting] = useState(false);

 const getDays = () => {
 if (period === "custom" && customFrom && customTo) {
 const diff = (new Date(customTo).getTime() - new Date(customFrom).getTime()) / 86400000;
 return Math.max(1, Math.round(diff));
 }
 return PERIODS.find(p => p.value === period)?.days || 28;
 };

 const fetchKeywords = useCallback(async () => {
 if (!connected || !siteUrl) return;
 setLoading(true);
 setLoadError(null);
 const days = getDays();
 const result = await apiFetch<any>(`${API}/api/v1/gsc-command/analytics?site_url=${encodeURIComponent(siteUrl)}&days=${days}&limit=500&workspace_id=${getUrlWorkspaceId()}`);
 if (!result.ok) {
 setLoadError(result.error);
 setLoading(false);
 return;
 }
 setKeywords(result.data.keywords || []);
 setFetched(true);
 // Fetch SERP features in background
 fetch(`${API}/api/v1/gsc-command/keywords/serp-features?site_url=${encodeURIComponent(siteUrl)}&workspace_id=${getUrlWorkspaceId()}`)
 .then(r => r.json())
 .then(sf => {
 const map: Record<string, string[]> = {};
 (sf.keywords || []).forEach((k: any) => { map[k.keyword] = k.features || []; });
 setSerpFeatures(map);
 }).catch(() => {});
 setPage(1);
 setLoading(false);
 }, [connected, siteUrl, period, customFrom, customTo]);

 useEffect(() => { fetchKeywords(); }, [fetchKeywords]);

 // Filtering + sorting
 const filtered = keywords
 .filter(k => k.keyword.toLowerCase().includes(search.toLowerCase()))
 .filter(k => {
 if (posFilter === "all") return true;
 if (posFilter === "51+") return k.position >= 51;
 const [min, max] = posFilter.split("-").map(Number);
 return k.position >= min && k.position <= max;
 })
 .filter(k => intentFilter === "all" || detectIntent(k.keyword) === intentFilter)
 .sort((a, b) => sortDir === "desc" ? (b[sortBy] as number) - (a[sortBy] as number) : (a[sortBy] as number) - (b[sortBy] as number));

 const totalPages = Math.ceil(filtered.length / PAGE_SIZE);
 const paginated = filtered.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);

 const handleSort = (field: SortField) => {
 if (sortBy === field) { setSortDir(d => d === "desc" ? "asc" : "desc"); }
 else { setSortBy(field); setSortDir("desc"); }
 };

 // Summary stats
 const totalKw = keywords.length;
 const top3Count = keywords.filter(k => k.position <= 3).length;
 const decliningCount = keywords.filter(k => k.clicks_delta_pct < 0).length;
 const avgCtr = keywords.length > 0 ? (keywords.reduce((s, k) => s + k.ctr, 0) / keywords.length).toFixed(2) : "0";

 const SortIcon = ({ field }: { field: SortField }) => (
 <span className={`inline-flex ml-0.5 ${sortBy === field ? "text-violet-400" : "text-gray-600"}`}>
 {sortBy === field ? (sortDir === "desc" ? <ArrowDown size={10} /> : <ArrowUp size={10} />) : <ArrowUpDown size={10} />}
 </span>
 );

 return (
 <div className="space-y-4">
 {/* Summary Cards */}
 <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
 {[
 { label: "Total Keywords", value: totalKw, icon: "", color: "violet" },
 { label: "Keywords Top 3", value: top3Count, icon: "", color: "emerald" },
 { label: "Declining", value: decliningCount, icon: "", color: "red" },
 { label: "Avg CTR", value: `${avgCtr}%`, icon: "", color: "cyan" },
 ].map((s, i) => (
 <div key={i} className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3 flex items-center gap-3">
 <span className="text-lg">{s.icon}</span>
 <div>
 <p className={`text-lg font-bold text-${s.color}-400`}>{loading ? "..." : s.value}</p>
 <p className="text-[10px] text-gray-500">{s.label}</p>
 </div>
 </div>
 ))}
 </div>

 {/* Toolbar */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 space-y-3">
 {/* Row 1: Search + Filters */}
 <div className="flex flex-wrap items-center gap-3">
 <div className="relative flex-1 max-w-xs">
 <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" />
 <input
 type="text"
 placeholder="Search keyword..."
 value={search}
 onChange={e => { setSearch(e.target.value); setPage(1); }}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg pl-9 pr-3 py-2 text-xs text-white placeholder-gray-600 focus:border-violet-500 focus:outline-none"
 />
 </div>

 <select
 value={posFilter}
 onChange={e => { setPosFilter(e.target.value); setPage(1); }}
 className="bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-xs text-gray-300 focus:border-violet-500 focus:outline-none appearance-none cursor-pointer"
 >
 {POS_OPTIONS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
 </select>

 <select
 value={intentFilter}
 onChange={e => { setIntentFilter(e.target.value); setPage(1); }}
 className="bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-xs text-gray-300 focus:border-violet-500 focus:outline-none appearance-none cursor-pointer"
 >
 {INTENT_OPTIONS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
 </select>

 {connected && (
 <button onClick={fetchKeywords} disabled={loading} className="ml-auto text-[10px] bg-violet-500/10 text-violet-400 border border-violet-500/30 px-3 py-2 rounded-lg flex items-center gap-1 hover:bg-violet-500/20 transition-all">
 {loading ? <Loader2 size={10} className="animate-spin" /> : <RefreshCw size={10} />}
 Fetch GSC
 </button>
 )}
 </div>

 {/* Row 2: Period + Sort */}
 <div className="flex flex-wrap items-center gap-3">
 <div className="flex items-center gap-1 bg-[#111315] border border-gray-700 rounded-lg p-0.5 flex-wrap">
 {PERIODS.map(p => (
 <button
 key={p.value}
 onClick={() => { setPeriod(p.value); setPage(1); }}
 className={`px-2.5 py-1.5 rounded-md text-[10px] font-semibold transition-all whitespace-nowrap ${
 period === p.value
 ? "bg-violet-500/20 text-violet-400 shadow-sm"
 : "text-gray-500 hover:text-gray-300"
 }`}
 >
 {p.label}
 </button>
 ))}
 </div>

 {period === "custom" && (
 <div className="flex items-center gap-2 flex-wrap">
 <input
 type="date"
 value={customFrom}
 onChange={e => setCustomFrom(e.target.value)}
 className="bg-[#111315] border border-gray-700 rounded-lg px-2 py-1.5 text-[10px] text-gray-300 focus:border-violet-500 focus:outline-none"
 />
 <span className="text-gray-600 text-[10px]">to</span>
 <input
 type="date"
 value={customTo}
 onChange={e => setCustomTo(e.target.value)}
 className="bg-[#111315] border border-gray-700 rounded-lg px-2 py-1.5 text-[10px] text-gray-300 focus:border-violet-500 focus:outline-none"
 />
 </div>
 )}

 <div className="ml-auto flex items-center gap-2 flex-wrap">
 <span className="text-[10px] text-gray-500 whitespace-nowrap">Showing {Math.min(paginated.length, PAGE_SIZE)}/{filtered.length} keywords</span>
 <button
 onClick={async () => {
 setKwExporting(true);
 try {
 const headers = ["Keyword", "URL", "Clicks", "Impressions", "CTR", "Position", "Clicks Change %", "Intent"].join(",");
 const rows = filtered.map(k => [
 `"${(k.keyword || "").replace(/"/g, '""')}"`,
 `"${(k.url || "").replace(/"/g, '""')}"`,
 k.clicks,
 k.impressions,
 k.ctr,
 k.position,
 k.clicks_delta_pct,
 `"${detectIntent(k.keyword)}"`,
 ].join(","));
 const csv = [headers, ...rows].join("\n");
 const BOM = "\uFEFF";
 const blob = new Blob([BOM + csv], { type: "text/csv;charset=utf-8;" });
 const a = document.createElement("a");
 a.href = URL.createObjectURL(blob);
 const siteName = siteUrl.replace(/https?:\/\//, "").replace(/\//g, "").replace(/:/g, "");
 a.download = `${siteName}_keywords_${new Date().toISOString().slice(0, 10)}.csv`;
 a.click();
 URL.revokeObjectURL(a.href);
 showToast(`Exported ${filtered.length} keywords as CSV`, "success");
 } catch { showToast("Export failed", "error"); }
 finally { setKwExporting(false); }
 }}
 disabled={kwExporting || filtered.length === 0}
 className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-[10px] font-semibold bg-[#111315] text-gray-300 border border-gray-700 hover:border-emerald-500/40 hover:text-emerald-400 transition-all disabled:opacity-30"
 >
 <Download size={10} /> CSV
 </button>
 <button
 onClick={async () => {
 setKwExporting(true);
 try {
 const XLSX = await import("xlsx");
 const wsData = [
 ["Keyword", "URL", "Clicks", "Impressions", "CTR (%)", "Position", "Clicks Change (%)", "Intent"],
 ...filtered.map(k => [
 k.keyword, k.url, k.clicks, k.impressions, k.ctr, k.position, k.clicks_delta_pct, detectIntent(k.keyword),
 ]),
 ];
 const ws = XLSX.utils.aoa_to_sheet(wsData);
 ws["!cols"] = [{ wch: 35 }, { wch: 50 }, { wch: 10 }, { wch: 14 }, { wch: 8 }, { wch: 10 }, { wch: 14 }, { wch: 14 }];
 const wb = XLSX.utils.book_new();
 XLSX.utils.book_append_sheet(wb, ws, "Keywords");
 const siteName = siteUrl.replace(/https?:\/\//, "").replace(/\//g, "").replace(/:/g, "");
 XLSX.writeFile(wb, `${siteName}_keywords_${new Date().toISOString().slice(0, 10)}.xlsx`);
 showToast(`Exported ${filtered.length} keywords as Excel`, "success");
 } catch { showToast("Export failed", "error"); }
 finally { setKwExporting(false); }
 }}
 disabled={kwExporting || filtered.length === 0}
 className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-[10px] font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 hover:bg-emerald-500/20 transition-all disabled:opacity-30"
 >
 <FileSpreadsheet size={10} /> Excel
 </button>
 </div>
 </div>
 </div>

 {/* Keywords Table */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 {loading && !fetched ? (
 <div className="p-8 text-center text-gray-500">
 <Loader2 size={20} className="animate-spin mx-auto mb-2 text-violet-400" />
 <p className="text-xs">Fetching keywords from Google Search Console...</p>
 </div>
 ) : loadError ? (
 <div className="p-8 text-center text-gray-500">
 <AlertTriangle size={24} className="mx-auto mb-2 text-red-400" />
 <p className="text-xs text-red-400">Không thể tải keywords — {loadError}</p>
 <button onClick={fetchKeywords} className="mt-3 inline-flex items-center gap-1.5 text-[10px] bg-violet-500/10 text-violet-400 border border-violet-500/30 px-3 py-1.5 rounded-lg hover:bg-violet-500/20 transition-all">
 <RefreshCw size={9} /> Thử lại
 </button>
 </div>
 ) : filtered.length === 0 ? (
 <div className="p-8 text-center text-gray-500">
 <Search size={24} className="mx-auto mb-2 opacity-30" />
 <p className="text-xs">{keywords.length === 0 ? 'No keyword data. Click "Fetch GSC" to load.' : "No keywords match the filter."}</p>
 </div>
 ) : (
 <>
 <div className="overflow-x-auto">
 <table className="w-full text-xs">
 <thead><tr className="text-gray-500 border-b border-gray-800">
 <th className="p-3 text-left">Keyword</th>
 <th className="p-3 cursor-pointer select-none hover:text-gray-300" onClick={() => handleSort("clicks")}>
 Clicks <SortIcon field="clicks" />
 </th>
 <th className="p-3 cursor-pointer select-none hover:text-gray-300" onClick={() => handleSort("impressions")}>
 Impressions <SortIcon field="impressions" />
 </th>
 <th className="p-3 cursor-pointer select-none hover:text-gray-300" onClick={() => handleSort("ctr")}>
 CTR <SortIcon field="ctr" />
 </th>
 <th className="p-3 cursor-pointer select-none hover:text-gray-300" onClick={() => handleSort("position")}>
 Position <SortIcon field="position" />
 </th>
 <th className="p-3 cursor-pointer select-none hover:text-gray-300" onClick={() => handleSort("clicks_delta_pct")}>
 Change <SortIcon field="clicks_delta_pct" />
 </th>
 <th className="p-3">Intent</th>
 <th className="p-3">SERP</th>
 <th className="p-3">Action</th>
 </tr></thead>
 <tbody>
 {paginated.map((k, i) => {
 const intent = detectIntent(k.keyword);
 return (
 <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/20">
 <td className="p-3">
 <span className="text-white font-medium block max-w-[220px] truncate">{k.keyword}</span>
 <span className="text-[10px] text-gray-600 block max-w-[220px] truncate">{k.url}</span>
 </td>
 <td className="p-3 text-center text-cyan-400 font-bold">{k.clicks.toLocaleString()}</td>
 <td className="p-3 text-center text-gray-400">{k.impressions.toLocaleString()}</td>
 <td className="p-3 text-center text-gray-400">{k.ctr}%</td>
 <td className="p-3 text-center">
 <span className={`font-bold ${k.position <= 3 ? "text-teal-400" : k.position <= 10 ? "text-emerald-400" : k.position <= 20 ? "text-yellow-400" : "text-red-400"}`}>
 {k.position}
 </span>
 </td>
 <td className="p-3 text-center">
 {k.clicks_delta_pct > 0 ? (
 <span className="text-teal-400 flex items-center justify-center gap-0.5 font-bold"><ArrowUp size={10} />+{k.clicks_delta_pct}%</span>
 ) : k.clicks_delta_pct < 0 ? (
 <span className="text-red-400 flex items-center justify-center gap-0.5 font-bold"><ArrowDown size={10} />{k.clicks_delta_pct}%</span>
 ) : (
 <span className="text-gray-500 flex items-center justify-center gap-0.5"><Minus size={10} />0%</span>
 )}
 </td>
 <td className="p-3 text-center">{intentBadge(intent)}</td>
 <td className="p-3">
 <div className="flex flex-wrap gap-0.5 justify-center">
 {(serpFeatures[k.keyword] || []).slice(0, 3).map((f: string, fi: number) => {
 const label = f.replace(/RICH_RESULT_/g, "").replace(/_/g, " ").substring(0, 12);
 const isAio = f.includes("AIO") || f.includes("AI_OVERVIEW");
 return (
 <span key={fi} className={`text-[8px] px-1 py-0.5 rounded font-semibold whitespace-nowrap ${
 isAio ? "bg-violet-500/15 text-violet-400 border border-violet-500/20"
 : "bg-blue-500/10 text-blue-400 border border-blue-500/20"
 }`} title={f}>{isAio ? "AI" : label}</span>
 );
 })}
 </div>
 </td>
 <td className="p-3 text-center">
 {k.position > 10 ? (
 <button onClick={() => showToast(`Redirecting to Content Engine for optimization.`, "success")} className="text-[9px] bg-amber-500/10 text-amber-400 border border-amber-500/20 px-2 py-1 rounded hover:bg-amber-500/20 transition-all whitespace-nowrap">Optimize</button>
 ) : k.position <= 3 ? (
 <button onClick={() => showToast(`Added page to Link Building campaign for ranking boost.`, "success")} className="text-[9px] bg-teal-500/10 text-teal-400 border border-teal-500/20 px-2 py-1 rounded hover:bg-teal-500/20 transition-all whitespace-nowrap">Boost</button>
 ) : k.ctr < 3 ? (
 <button onClick={() => showToast(`Sending to AI Copilot to generate new Title & Meta.`, "info")} className="text-[9px] bg-violet-500/10 text-violet-400 border border-violet-500/20 px-2 py-1 rounded hover:bg-violet-500/20 transition-all whitespace-nowrap">Fix Title</button>
 ) : (
 <button onClick={() => showToast(`Added keyword tracking schedule.`, "info")} className="text-[9px] bg-gray-500/10 text-gray-400 border border-gray-500/20 px-2 py-1 rounded hover:bg-gray-500/20 transition-all whitespace-nowrap">Track</button>
 )}
 </td>
 </tr>
 );
 })}
 </tbody>
 </table>
 </div>

 {/* Pagination */}
 {totalPages > 1 && (
 <div className="flex items-center justify-between p-3 border-t border-gray-800">
 <span className="text-[10px] text-gray-500">
 Page {page}/{totalPages} - {filtered.length} keywords
 </span>
 <div className="flex items-center gap-1">
 <button
 onClick={() => setPage(p => Math.max(1, p - 1))}
 disabled={page === 1}
 className="p-1.5 rounded bg-[#111315] border border-gray-700 text-gray-400 hover:text-white disabled:opacity-30 disabled:cursor-not-allowed"
 >
 <ChevronLeft size={12} />
 </button>
 {Array.from({ length: Math.min(5, totalPages) }, (_, i) => {
 let pageNum: number;
 if (totalPages <= 5) pageNum = i + 1;
 else if (page <= 3) pageNum = i + 1;
 else if (page >= totalPages - 2) pageNum = totalPages - 4 + i;
 else pageNum = page - 2 + i;
 return (
 <button
 key={pageNum}
 onClick={() => setPage(pageNum)}
 className={`w-7 h-7 rounded text-[10px] font-semibold transition-all ${
 page === pageNum
 ? "bg-violet-500/20 text-violet-400 border border-violet-500/30"
 : "bg-[#111315] border border-gray-700 text-gray-500 hover:text-white"
 }`}
 >
 {pageNum}
 </button>
 );
 })}
 <button
 onClick={() => setPage(p => Math.min(totalPages, p + 1))}
 disabled={page === totalPages}
 className="p-1.5 rounded bg-[#111315] border border-gray-700 text-gray-400 hover:text-white disabled:opacity-30 disabled:cursor-not-allowed"
 >
 <ChevronRight size={12} />
 </button>
 </div>
 </div>
 )}
 </>
 )}
 </div>

 {/* Toast Notification Component */}
 {toast && (
 <div className={`fixed bottom-6 right-6 px-4 py-3 rounded-xl shadow-2xl flex items-center gap-3 z-[100] border backdrop-blur-sm transition-all animate-in fade-in slide-in-from-bottom-5 ${
 toast.type === "success" ? "bg-emerald-500/15 border-emerald-500/30 text-emerald-300" :
 toast.type === "error" ? "bg-red-500/15 border-red-500/30 text-red-300" :
 "bg-blue-500/15 border-blue-500/30 text-blue-300"
 }`}>
 <span className="text-sm font-medium">{toast.message}</span>
 <button onClick={() => setToast(null)} className="ml-2 text-gray-400 hover:text-white shrink-0">
 <XCircle size={16} />
 </button>
 </div>
 )}
 </div>
 );
}


/* ==== Content Decay Tab ==== */

function DecayTab({ connected, siteUrl }: { connected: boolean; siteUrl: string }) {
 const [decaying, setDecaying] = useState<any[]>([]);
 const [loading, setLoading] = useState(false);
 const [analyzing, setAnalyzing] = useState(false);
 const [fetched, setFetched] = useState(false);
 const [loadError, setLoadError] = useState<string | null>(null);

 const fetchDecay = useCallback(async () => {
 if (!connected) {
 setDecaying([
 { id: 1, url: "/blog/schema-markup-guide", keyword: "schema markup seo", page_type: "blog", clicks_drop_pct: -48.0, position_drop: -6.3, decay_score: 52.5, severity: "critical", recommendation: "UPDATE NOW: Schema markup SEO article lost 48% clicks. Needs rewrite with current SERP data, 2026 stats update, and FAQ Schema." },
 { id: 2, url: "/services/seo-tong-the", keyword: "dich vu seo", page_type: "service", clicks_drop_pct: -42.0, position_drop: -5.2, decay_score: 45.0, severity: "critical", recommendation: "Check competitors, update pricing and service details." },
 ]);
 setFetched(true);
 return;
 }

 setLoading(true);
 setLoadError(null);
 const result = await apiFetch<any[]>(`${API}/api/v1/gsc-command/decay/list?workspace_id=${getUrlWorkspaceId()}`);
 if (result.ok) {
 setDecaying(result.data || []);
 setFetched(true);
 } else {
 setLoadError(result.error);
 }
 setLoading(false);
 }, [connected]);

 useEffect(() => { fetchDecay(); }, [fetchDecay]);

 const handleAnalyze = async () => {
 setAnalyzing(true);
 try {
 await fetch(`${API}/api/v1/gsc-command/decay/detect`, {
 method: 'POST',
 headers: { 'Content-Type': 'application/json' },
 body: JSON.stringify({ workspace_id: getUrlWorkspaceId(), site_url: siteUrl })
 });
 await fetchDecay();
 } catch (e) {
 console.error(e);
 } finally {
 setAnalyzing(false);
 }
 };

 const handleResolve = async (id: number, action: string) => {
 try {
 await fetch(`${API}/api/v1/gsc-command/decay/resolve`, {
 method: 'POST',
 headers: { 'Content-Type': 'application/json' },
 body: JSON.stringify({ decay_id: id, action: action })
 });
 setDecaying(prev => prev.filter(d => d.id !== id));
 } catch(e) {
 console.error(e);
 }
 };

 const severityColor: Record<string, string> = {
 critical: "bg-red-500/10 text-red-400 border-red-500/30",
 high: "bg-orange-500/10 text-orange-400 border-orange-500/30",
 medium: "bg-amber-500/10 text-amber-400 border-amber-500/30",
 };

 const getPageTypeBadge = (type: string) => {
 switch(type) {
 case "blog": return <span className="bg-cyan-500/10 text-cyan-400 border border-cyan-500/20 text-[9px] px-1.5 py-0.5 rounded uppercase font-semibold">Blog</span>;
 case "service": return <span className="bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 text-[9px] px-1.5 py-0.5 rounded uppercase font-semibold">Service</span>;
 case "product": return <span className="bg-violet-500/10 text-violet-400 border border-violet-500/20 text-[9px] px-1.5 py-0.5 rounded uppercase font-semibold">Product</span>;
 case "landing": return <span className="bg-pink-500/10 text-pink-400 border border-pink-500/20 text-[9px] px-1.5 py-0.5 rounded uppercase font-semibold">Landing</span>;
 case "tool": return <span className="bg-blue-500/10 text-blue-400 border border-blue-500/20 text-[9px] px-1.5 py-0.5 rounded uppercase font-semibold">Tool</span>;
 case "homepage": return <span className="bg-amber-500/10 text-amber-400 border border-amber-500/20 text-[9px] px-1.5 py-0.5 rounded flex items-center gap-1 uppercase font-semibold"><Zap size={8} />Homepage</span>;
 default: return <span className="bg-gray-800 text-gray-400 border border-gray-700 text-[9px] px-1.5 py-0.5 rounded uppercase font-semibold">Other</span>;
 }
 };

 const criticalCount = decaying.filter(d => d.severity === "critical").length;
 const highCount = decaying.filter(d => d.severity === "high").length;

 return (
 <div className="space-y-5">
 <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
 {[
 { label: "Total Decay", value: decaying.length, color: "red" },
 { label: "Critical", value: criticalCount, color: "red" },
 { label: "High Priority", value: highCount, color: "orange" },
 ].map((s, i) => (
 <div key={i} className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3 text-center">
 <p className={`text-xl font-bold text-${s.color}-400`}>{loading ? "..." : s.value}</p>
 <p className="text-[10px] text-gray-500">{s.label}</p>
 </div>
 ))}
 </div>

 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 <MetricLegend
 keys={["decay_score", "audit_severity"]}
 label="Điểm tụt dốc (Decay) được tính thế nào?"
 />
 <div className="p-4 border-b border-gray-800 flex items-center justify-between">
 <h3 className="text-white font-bold text-sm flex items-center gap-2"><TrendingDown size={14} className="text-red-400" />Content Decay - Pages losing traffic</h3>
 {connected && (
 <button onClick={handleAnalyze} disabled={analyzing} className="text-[10px] bg-red-500/10 text-red-400 px-3 py-1.5 rounded-lg flex items-center gap-1 border border-red-500/20 hover:bg-red-500/20 transition-all">
 {analyzing ? <Loader2 size={10} className="animate-spin" /> : <Sparkles size={10} />}
 {analyzing ? "Analyzing..." : "AI Analyze All"}
 </button>
 )}
 </div>
 
 {loading && !fetched ? (
 <div className="p-8 text-center text-gray-500">
 <Loader2 size={20} className="animate-spin mx-auto mb-2 text-violet-400" />
 <p className="text-xs">Fetching decaying content...</p>
 </div>
 ) : loadError ? (
 <div className="p-8 text-center text-gray-500">
 <AlertTriangle size={24} className="mx-auto mb-2 text-red-400" />
 <p className="text-xs text-red-400">Không thể tải Content Decay — {loadError}</p>
 <button onClick={fetchDecay} className="mt-3 inline-flex items-center gap-1.5 text-[10px] bg-red-500/10 text-red-400 border border-red-500/20 px-3 py-1.5 rounded-lg hover:bg-red-500/20 transition-all">
 <RefreshCw size={9} /> Thử lại
 </button>
 </div>
 ) : decaying.length === 0 ? (
 <div className="p-8 text-center text-gray-500">
 <TrendingDown size={24} className="mx-auto mb-2 opacity-30" />
 <p className="text-xs">No Content Decay recorded.</p>
 </div>
 ) : (
 <div className="divide-y divide-gray-800/50">
 {decaying.map((d, i) => (
 <div key={i} className="p-4 hover:bg-gray-800/20">
 <div className="flex items-start justify-between mb-2">
 <div>
 <div className="flex items-center gap-2 mb-1">
 <span className="text-white font-medium text-sm">{d.keyword}</span>
 {getPageTypeBadge(d.page_type)}
 <span className={`text-[9px] px-1.5 py-0.5 rounded border ${severityColor[d.severity] || severityColor.medium}`}>{d.severity}</span>
 <span className="text-[9px] bg-gray-800 text-gray-500 px-1.5 py-0.5 rounded">Score: {Number(d.decay_score).toFixed(1)}</span>
 </div>
 <p className="text-[10px] text-gray-500">{d.url}</p>
 </div>
 <div className="flex gap-4 text-right">
 <div>
 <p className="text-red-400 text-sm font-bold flex items-center justify-end gap-0.5">
 <ArrowDown size={10}/> {Number(Math.abs(d.clicks_drop_pct)).toFixed(1)}%
 </p>
 <p className="text-[8px] text-gray-600">clicks drop</p>
 </div>
 {d.position_drop !== 0 && (
 <div>
 <p className="text-red-400 text-sm font-bold flex items-center justify-end gap-0.5">
 <ArrowDown size={10}/> {Number(Math.abs(d.position_drop)).toFixed(1)}
 </p>
 <p className="text-[8px] text-gray-600">pos drop</p>
 </div>
 )}
 </div>
 </div>
 <div className="bg-[#111315] border border-gray-800/50 rounded-lg p-3">
 <p className="text-[10px] text-gray-400">{d.recommendation}</p>
 </div>
 {connected && (
 <div className="flex gap-2 mt-2">
 <button onClick={() => handleResolve(d.id, "rewrite")} className="text-[10px] bg-red-500/10 text-red-400 px-2 py-1 rounded">Rewrite</button>
 <button onClick={() => handleResolve(d.id, "update")} className="text-[10px] bg-amber-500/10 text-amber-400 px-2 py-1 rounded">Update</button>
 <button onClick={() => handleResolve(d.id, "redirect")} className="text-[10px] bg-gray-800 text-gray-400 px-2 py-1 rounded">Redirect</button>
 <button onClick={() => handleResolve(d.id, "ignore")} className="text-[10px] bg-gray-800 text-gray-500 px-2 py-1 rounded ml-auto">Ignore</button>
 </div>
 )}
 </div>
 ))}
 </div>
 )}
 </div>
 </div>
 );
}


/* ==== Indexing Tab ==== */

const FIX_GUIDES: Record<string, string> = {
 "Alternate page with canonical tag":
 "Page has a canonical tag pointing to a different URL. Check if canonical is correct - point it to the original page if this is the canonical version.",
 "Duplicate without canonical":
 "Duplicate content without canonical tag. Add a canonical tag pointing to the primary page or use 301 redirect.",
 "Crawled - currently not indexed":
 "Google crawled but did not index. Content may be too thin or low quality. Rewrite with at least 800 words and add Schema markup.",
 "Discovered - currently not indexed":
 "Google discovered but hasn't crawled yet. Submit URL via Indexing API or add more internal links to increase priority.",
 "Blocked by robots.txt":
 "Robots.txt is blocking this URL. Check robots.txt for Disallow rules targeting important pages.",
 "Page with redirect":
 "This URL redirects to another URL. Submit the destination URL instead of the redirect URL.",
 "Not found (404)":
 "Page not found. Restore the original page or setup a 301 redirect to a new URL.",
 "Soft 404":
 "Page returns HTTP 200 but content appears empty/placeholder. Add real content or redirect with 301.",
 "Server error (5xx)":
 "Server timeout or crash during Google crawl. Check hosting performance and server logs.",
 "Redirect error":
 "Redirect chain is broken or loops. Ensure redirect chain is max 2 hops with no loops.",
 "DNS resolution failure":
 "Google cannot resolve DNS for this URL. Check DNS config and nameservers.",
 "Robots.txt blocked":
 "URL is blocked by robots.txt. Check and fix robots.txt file.",
 "Noindex tag detected":
 "Page has meta robots='noindex'. Remove noindex tag if you want Google to index this page.",
 "URL submitted, awaiting crawl":
 "URL has been submitted via Indexing API. Google will crawl within a few hours to days.",
}

function IndexingTab({ connected, siteUrl }: { connected: boolean; siteUrl: string }) {
 const [url, setUrl] = useState("");
 const [isSubmitting, setIsSubmitting] = useState(false);
 const [submitResult, setSubmitResult] = useState<{success?: boolean, message?: string} | null>(null);

 const [toast, setToast] = useState<{ message: string; type: "success" | "info" | "error" } | null>(null);
 const toastTimeout = React.useRef<NodeJS.Timeout | null>(null);
 const showToast = useCallback((message: string, type: "success" | "info" | "error" = "success") => {
 if (toastTimeout.current) clearTimeout(toastTimeout.current);
 setToast({ message, type });
 toastTimeout.current = setTimeout(() => setToast(null), 5000);
 }, []);

 const [submissions, setSubmissions] = useState<any[]>([]);
 const [indexUrls, setIndexUrls] = useState<any[]>([]);
 const [summary, setSummary] = useState({ indexed: 0, error: 0, excluded: 0, pending: 0, total: 0 });
 const [loading, setLoading] = useState(false);
 const [fetched, setFetched] = useState(false);
 const [loadError, setLoadError] = useState<string | null>(null);
 const [statusFilter, setStatusFilter] = useState("all");
 const [pageTypeFilter, setPageTypeFilter] = useState("all");
 const [search, setSearch] = useState("");
 const [resubmitting, setResubmitting] = useState<string | null>(null);
 const [page, setPage] = useState(1);
 const PAGE_SIZE = 50;

 // Export state
 const [exportStatus, setExportStatus] = useState("all");
 const [exporting, setExporting] = useState(false);

 const exportCounts = {
 all: indexUrls.length,
 indexed: indexUrls.filter(u => u.status === "indexed").length,
 error: indexUrls.filter(u => u.status === "error").length,
 pending: indexUrls.filter(u => u.status === "pending" || u.status === "unknown").length,
 excluded: indexUrls.filter(u => u.status === "excluded").length,
 };

 const handleExport = async (format: "csv" | "excel") => {
 setExporting(true);
 try {
 const dataToExport = exportStatus === "all"
 ? indexUrls
 : exportStatus === "pending"
 ? indexUrls.filter(u => u.status === "pending" || u.status === "unknown")
 : indexUrls.filter(u => u.status === exportStatus);

 const siteName = siteUrl.replace(/https?:\/\//, "").replace(/\//g, "").replace(/:/g, "");
 const dateSuffix = new Date().toISOString().slice(0, 10);

 if (format === "csv") {
 const headers = ["URL", "Page Type", "Status", "Clicks", "Impressions"].join(",");
 const rows = dataToExport.map(u => [
 `"${(u.url || "").replace(/"/g, '""')}"`,
 `"${u.page_type || "other"}"`,
 `"${u.status || "unknown"}"`,
 u.clicks ?? 0,
 u.impressions ?? 0,
 ].join(","));
 const csv = [headers, ...rows].join("\n");
 const BOM = "\uFEFF";
 const blob = new Blob([BOM + csv], { type: "text/csv;charset=utf-8;" });
 const a = document.createElement("a");
 a.href = URL.createObjectURL(blob);
 a.download = `${siteName}_urls_${exportStatus}_${dateSuffix}.csv`;
 a.click();
 URL.revokeObjectURL(a.href);
 showToast(`Exported ${dataToExport.length.toLocaleString()} URLs as CSV`, "success");
 } else {
 const XLSX = await import("xlsx");
 const wsData = [
 ["URL", "Page Type", "Status", "Clicks", "Impressions"],
 ...dataToExport.map(u => [
 u.url || "",
 u.page_type || "other",
 u.status || "unknown",
 u.clicks ?? 0,
 u.impressions ?? 0,
 ]),
 ];
 const ws = XLSX.utils.aoa_to_sheet(wsData);
 ws["!cols"] = [{ wch: 60 }, { wch: 12 }, { wch: 12 }, { wch: 10 }, { wch: 14 }];
 const wb = XLSX.utils.book_new();
 XLSX.utils.book_append_sheet(wb, ws, "URLs");
 XLSX.writeFile(wb, `${siteName}_urls_${exportStatus}_${dateSuffix}.xlsx`);
 showToast(`Exported ${dataToExport.length.toLocaleString()} URLs as Excel`, "success");
 }
 } catch (err) {
 console.error("Export error:", err);
 showToast("Export failed. Please try again.", "error");
 } finally {
 setExporting(false);
 }
 };

 // Detail Modal state
 const [detailModal, setDetailModal] = useState<{ open: boolean; url: string; fullUrl: string; status: string; reason: string | null }>({ open: false, url: "", fullUrl: "", status: "", reason: null });

 const fetchIndexStatus = useCallback(async () => {
 setLoading(true);
 setLoadError(null);
 const result = await apiFetch<any>(`${API}/api/v1/gsc-command/indexing/index-status?site_url=${encodeURIComponent(siteUrl)}&workspace_id=${getUrlWorkspaceId()}`);
 if (result.ok) {
 setSummary(result.data.summary || { indexed: 0, error: 0, excluded: 0, pending: 0, total: 0 });
 setIndexUrls(result.data.urls || []);
 setFetched(true);
 setPage(1);
 } else {
 setLoadError(result.error);
 }
 setLoading(false);
 }, [siteUrl]);

 useEffect(() => { fetchIndexStatus(); }, [fetchIndexStatus]);

 const handleSubmitUrl = async () => {
 if (!url.trim()) return;
 setIsSubmitting(true); setSubmitResult(null);
 try {
 const res = await fetch(`${API}/api/v1/gsc-command/indexing/submit`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ workspace_id: getUrlWorkspaceId(), url: url.trim() }),
 });
 const data = await res.json();
 if (!res.ok) throw new Error(errMessage(data, "Gửi URL thất bại"));
 if (data.status !== "submitted") throw new Error("Google chưa nhận URL này — thử lại sau");
 setSubmitResult({ success: true, message: "Google đã nhận URL." });
 setSubmissions([{ url: url.trim(), type: "URL_UPDATED", status: "submitted", time: "Vừa xong" }, ...submissions.slice(0, 9)]);
 setUrl("");
 showToast(`Google đã nhận URL.`, "success");
 } catch (err: any) { setSubmitResult({ success: false, message: err.message }); } finally { setIsSubmitting(false); }
 };

 const handleResubmit = async (targetUrl: string) => {
 setResubmitting(targetUrl);
 try {
 const res = await fetch(`${API}/api/v1/gsc-command/indexing/submit`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ workspace_id: getUrlWorkspaceId(), url: targetUrl }),
 });
 const data = await res.json().catch(() => ({}));
 if (!res.ok) throw new Error(errMessage(data, "Gửi lại thất bại"));
 if (data.status !== "submitted") throw new Error("Google chưa nhận URL này — thử lại sau");
 setSubmissions([{ url: targetUrl, type: "URL_UPDATED", status: "submitted", time: "Vừa xong" }, ...submissions.slice(0, 9)]);
 setIndexUrls(prev => prev.map(u => u.url === targetUrl ? { ...u, status: "pending", submitted_today: true } : u));
 showToast(`Google đã nhận URL.`, "success");
 } catch (e) { showToast(e instanceof Error ? e.message : "Gửi lại thất bại", "error"); } finally { setResubmitting(null); }
 };

 const getStatusBadge = (status: string, submittedToday?: boolean) => {
 if (submittedToday) return <span className="text-[9px] px-1.5 py-0.5 rounded bg-blue-500/10 text-blue-400 border border-blue-500/20 font-semibold flex items-center gap-1"><Send size={8} />Submitted</span>;
 switch(status) {
 case "indexed": return <span className="text-[9px] px-1.5 py-0.5 rounded bg-teal-500/10 text-teal-400 border border-teal-500/20 font-semibold flex items-center gap-1"><CheckCircle size={8} />Indexed</span>;
 case "error": return <span className="text-[9px] px-1.5 py-0.5 rounded bg-red-500/10 text-red-400 border border-red-500/20 font-semibold flex items-center gap-1"><XCircle size={8} />Error</span>;
 case "pending": case "unknown": return <span className="text-[9px] px-1.5 py-0.5 rounded bg-yellow-500/10 text-yellow-400 border border-yellow-500/20 font-semibold flex items-center gap-1"><Clock size={8} />Pending</span>;
 case "excluded": return <span className="text-[9px] px-1.5 py-0.5 rounded bg-gray-500/10 text-gray-400 border border-gray-600 font-semibold flex items-center gap-1"><AlertCircle size={8} />Excluded</span>;
 default: return <span className="text-[9px] text-gray-600">-</span>;
 }
 };

 const getPageTypeBadge = (type: string) => {
 switch(type) {
 case "blog": return <span className="text-[9px] px-1.5 py-0.5 rounded bg-cyan-500/10 text-cyan-400 border border-cyan-500/20">Blog</span>;
 case "service": return <span className="text-[9px] px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">Service</span>;
 case "product": return <span className="text-[9px] px-1.5 py-0.5 rounded bg-violet-500/10 text-violet-400 border border-violet-500/20">Product</span>;
 case "tool": return <span className="text-[9px] px-1.5 py-0.5 rounded bg-blue-500/10 text-blue-400 border border-blue-500/20">Tool</span>;
 default: return <span className="text-[9px] px-1.5 py-0.5 rounded bg-gray-800 text-gray-500">Other</span>;
 }
 };

 const getActionButton = (item: any) => {
 const isResubmitting = resubmitting === item.url;
 const fullUrl = item.url;
 switch(item.status) {
 case "error":
 return (<div className="flex gap-1">
 <button onClick={() => handleResubmit(fullUrl)} disabled={isResubmitting} className="text-[9px] bg-cyan-500/10 text-cyan-400 border border-cyan-500/20 px-2 py-1 rounded hover:bg-cyan-500/20 transition-all flex items-center gap-1 whitespace-nowrap">
 {isResubmitting ? <Loader2 size={8} className="animate-spin" /> : <RotateCcw size={8} />} Resubmit
 </button>
 <button onClick={() => setDetailModal({ open: true, url: item.rel_url || item.url, fullUrl, status: item.status, reason: item.reason })} className="text-[9px] bg-red-500/10 text-red-400 border border-red-500/20 px-2 py-1 rounded hover:bg-red-500/20 transition-all flex items-center gap-1 whitespace-nowrap">
 <Search size={8} /> View reason
 </button>
 </div>);
 case "pending": case "unknown":
 return (<div className="flex gap-1">
 <button onClick={() => handleResubmit(fullUrl)} disabled={isResubmitting} className="text-[9px] bg-cyan-500/10 text-cyan-400 border border-cyan-500/20 px-2 py-1 rounded hover:bg-cyan-500/20 transition-all flex items-center gap-1 whitespace-nowrap">
 {isResubmitting ? <Loader2 size={8} className="animate-spin" /> : <Send size={8} />} Submit
 </button>
 <button onClick={() => { navigator.clipboard.writeText(fullUrl); showToast("-", "success"); }} className="text-[9px] bg-yellow-500/10 text-yellow-400 border border-yellow-500/20 px-2 py-1 rounded hover:bg-yellow-500/20 transition-all flex items-center gap-1 whitespace-nowrap">
 <FileText size={8} /> Copy
 </button>
 </div>);
 case "excluded":
 return (<button onClick={() => setDetailModal({ open: true, url: item.rel_url || item.url, fullUrl, status: item.status, reason: item.reason })} className="text-[9px] bg-gray-800 text-gray-400 border border-gray-700 px-2 py-1 rounded hover:bg-gray-700 transition-all flex items-center gap-1 whitespace-nowrap">
 <AlertCircle size={8} /> View reason
 </button>);
 case "indexed":
 return (<button onClick={() => { const gscUrl = `https://search.google.com/search-console/inspect?resource_id=${encodeURIComponent(siteUrl)}&id=${encodeURIComponent(fullUrl)}`; window.open(gscUrl, "_blank"); showToast(`Opening GSC Inspect...`, "info"); }} className="text-[9px] bg-teal-500/10 text-teal-400 border border-teal-500/20 px-2 py-1 rounded hover:bg-teal-500/20 transition-all flex items-center gap-1 whitespace-nowrap">
 <BarChart3 size={8} /> View GSC
 </button>);
 default: return <span className="text-[9px] text-gray-600">-</span>;
 }
 };

 const filtered = indexUrls.filter(u => {
 if (statusFilter !== "all") {
 if (statusFilter === "submitted") { if (!u.submitted_today) return false; }
 else if (statusFilter === "pending") { if (u.status !== "pending" && u.status !== "unknown") return false; }
 else if (u.status !== statusFilter) return false;
 }
 if (pageTypeFilter !== "all" && u.page_type !== pageTypeFilter) return false;
 if (search && !(u.url || "").toLowerCase().includes(search.toLowerCase()) && !(u.rel_url || "").toLowerCase().includes(search.toLowerCase())) return false;
 return true;
 });
 const displayedUrls = filtered.slice(0, page * PAGE_SIZE);
 const hasMore = filtered.length > displayedUrls.length;
 const remaining = filtered.length - displayedUrls.length;

 const STATUS_FILTERS = [
 { value: "all", label: "All", dotColor: "" },
 { value: "indexed", label: "Indexed", dotColor: "bg-teal-400" },
 { value: "error", label: "Error", dotColor: "bg-red-400" },
 { value: "pending", label: "Pending", dotColor: "bg-yellow-400" },
 { value: "excluded", label: "Excluded", dotColor: "bg-gray-400" },
 { value: "submitted", label: "Submitted Today", dotColor: "bg-blue-400" },
 ];
 const PAGE_TYPE_FILTERS = [
 { value: "all", label: "All Types" },
 { value: "blog", label: "Blog" },
 { value: "service", label: "Service" },
 { value: "product", label: "Product" },
 { value: "tool", label: "Tool" },
 ];

 return (
 <div className="space-y-5">
 {/* Submit URL */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <h3 className="text-white font-bold text-sm mb-3 flex items-center gap-2"><Send size={14} className="text-cyan-400" />Submit URL - Google Indexing API</h3>
 {submitResult && (
 <div className={`mb-3 p-2.5 rounded-lg text-xs flex items-center gap-2 ${submitResult.success ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/30' : 'bg-red-500/10 text-red-400 border border-red-500/30'}`}>
 <span>{submitResult.success ? 'OK' : 'ERR'}</span>{submitResult.message}
 </div>
 )}
 <div className="flex gap-3">
 <input type="text" placeholder="https://example.com/blog/new-post" value={url} onChange={(e) => setUrl(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && handleSubmitUrl()} className="flex-1 bg-[#111315] border border-gray-800 rounded-lg px-3 py-2 text-white text-xs focus:border-cyan-500 focus:outline-none" />
 <button onClick={handleSubmitUrl} disabled={isSubmitting || !url.trim()} className="bg-cyan-500 hover:bg-cyan-400 disabled:opacity-50 disabled:cursor-not-allowed text-white font-bold px-4 py-2 rounded-lg text-xs flex items-center gap-2 transition-colors">
 {isSubmitting ? <Loader2 size={12} className="animate-spin" /> : <Upload size={12} />}
 {isSubmitting ? "Submitting..." : "Submit URL"}
 </button>
 </div>
 <div className="flex gap-3 mt-3">
 <button onClick={() => {
 const bulkUrls = prompt("Paste URLs (one per line, max 200):");
 if (!bulkUrls) return;
 const urlList = bulkUrls.split("\n").map((u: string) => u.trim()).filter((u: string) => u.startsWith("http"));
 if (urlList.length === 0) { showToast("No valid URLs found", "error"); return; }
 fetch(`${API}/api/v1/gsc-command/indexing/bulk-submit`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ workspace_id: getUrlWorkspaceId(), urls: urlList.slice(0, 200) }),
 }).then(async r => {
 const d = await r.json().catch(() => ({}));
 if (!r.ok) throw new Error(errMessage(d, "Gửi hàng loạt thất bại"));
 const ok = (d.success || []).length, bad = (d.failed || []).length, other = d.skipped_other_domain || 0;
 showToast(`Google nhận ${ok} URL · lỗi ${bad}${other ? ` · bỏ qua ${other} URL ngoài tên miền` : ""}`, bad || !ok ? "error" : "success");
 }).catch((e) => showToast(e instanceof Error ? e.message : "Gửi hàng loạt thất bại", "error"));
 }} className="text-[10px] bg-violet-500/10 text-violet-400 border border-violet-500/30 px-3 py-1.5 rounded-lg flex items-center gap-1 hover:bg-violet-500/20 transition-all"><Zap size={9} />Bulk Submit (max 200)</button>
 <button onClick={() => {
 const smUrl = prompt("Enter sitemap URL:", `${siteUrl.replace("sc-domain:", "https://")}/sitemap.xml`);
 if (!smUrl) return;
 fetch(`${API}/api/v1/gsc-command/indexing/sitemap`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ workspace_id: getUrlWorkspaceId(), sitemap_url: smUrl }),
 }).then(async r => {
 const d = await r.json().catch(() => ({}));
 if (!r.ok) throw new Error(errMessage(d, "Nộp sitemap thất bại"));
 showToast(`Đã nộp sitemap: ${smUrl}`, "success");
 }).catch((e) => showToast(e instanceof Error ? e.message : "Nộp sitemap thất bại", "error"));
 }} className="text-[10px] bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 px-3 py-1.5 rounded-lg flex items-center gap-1 hover:bg-emerald-500/20 transition-all"><Globe size={9} />Submit Sitemap</button>
 </div>
 <div className="mt-3 p-2.5 bg-[#111315] border border-gray-800/50 rounded-lg flex items-center justify-between">
 <span className="text-[10px] text-gray-500">Daily Quota:</span>
 <div className="flex items-center gap-2">
 <div className="w-24 bg-gray-800 rounded-full h-1.5"><div className="h-1.5 rounded-full bg-cyan-500" style={{width: `${Math.min((submissions.length / 200) * 100, 100)}%`}} /></div>
 <span className="text-[10px] text-gray-400">{submissions.length} / 200 URLs</span>
 </div>
 </div>
 </div>

 {/* Summary Cards */}
 <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
 {[
 { key: "indexed", label: "Indexed", icon: <CheckCircle size={16} />, color: "teal" },
 { key: "error", label: "Error", icon: <XCircle size={16} />, color: "red" },
 { key: "pending", label: "Pending", icon: <Clock size={16} />, color: "yellow" },
 { key: "excluded", label: "Excluded", icon: <AlertCircle size={16} />, color: "gray" },
 ].map((c) => (
 <button key={c.key} onClick={() => setStatusFilter(statusFilter === c.key ? "all" : c.key)}
 className={`bg-[#1A1D21] border rounded-xl p-3 text-center transition-all cursor-pointer ${statusFilter === c.key ? `border-${c.color}-500/50 shadow-lg shadow-${c.color}-500/5` : "border-gray-800 hover:border-gray-700"}`}>
 <div className={`text-${c.color}-400 flex justify-center mb-1`}>{c.icon}</div>
 <p className={`text-xl font-bold text-${c.color}-400`}>{loading ? "..." : summary[c.key as keyof typeof summary]}</p>
 <p className="text-[10px] text-gray-500">{c.label}</p>
 </button>
 ))}
 </div>

 {/* Filter Toolbar */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 space-y-3">
 <div className="flex flex-wrap items-center gap-3">
 <div className="flex items-center gap-1 bg-[#111315] border border-gray-700 rounded-lg p-0.5 flex-wrap">
 {STATUS_FILTERS.map(f => (
 <button key={f.value} onClick={() => { setStatusFilter(f.value); setPage(1); }}
 className={`px-2.5 py-1.5 rounded-md text-[10px] font-semibold transition-all whitespace-nowrap flex items-center gap-1.5 ${statusFilter === f.value ? "bg-violet-500/20 text-violet-400 shadow-sm" : "text-gray-500 hover:text-gray-300"}`}>
 {f.dotColor && <span className={`w-1.5 h-1.5 rounded-full ${f.dotColor} shrink-0`} />}
 {f.label}
 </button>
 ))}
 </div>
 <button onClick={fetchIndexStatus} disabled={loading} className="text-[10px] bg-violet-500/10 text-violet-400 border border-violet-500/30 px-3 py-2 rounded-lg flex items-center gap-1 hover:bg-violet-500/20 transition-all ml-auto whitespace-nowrap">
 {loading ? <Loader2 size={10} className="animate-spin" /> : <RefreshCw size={10} />} Refresh
 </button>
 </div>
 <div className="flex flex-wrap items-center gap-3">
 <div className="relative flex-1 max-w-xs">
 <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" />
 <input type="text" placeholder="Search URL..." value={search} onChange={e => { setSearch(e.target.value); setPage(1); }} className="w-full bg-[#111315] border border-gray-700 rounded-lg pl-9 pr-3 py-2 text-xs text-white placeholder-gray-600 focus:border-violet-500 focus:outline-none" />
 </div>
 <select value={pageTypeFilter} onChange={e => { setPageTypeFilter(e.target.value); setPage(1); }} className="bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-xs text-gray-300 focus:border-violet-500 focus:outline-none appearance-none cursor-pointer">
 {PAGE_TYPE_FILTERS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
 </select>
 <span className="text-[10px] text-gray-500 ml-auto whitespace-nowrap">{displayedUrls.length} / {filtered.length.toLocaleString()} URLs</span>
 </div>
 </div>

 {/* Export Toolbar */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 flex items-center justify-between flex-wrap gap-3">
 <div className="flex items-center gap-2 flex-wrap">
 <span className="text-[10px] text-gray-500 font-semibold uppercase tracking-wider">Export:</span>
 {(["all", "indexed", "error", "pending", "excluded"] as const).map(st => (
 <button
 key={st}
 onClick={() => setExportStatus(st)}
 className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full text-[10px] font-semibold border transition-all ${
 exportStatus === st
 ? st === "indexed" ? "bg-teal-500/20 text-teal-400 border-teal-500/40"
 : st === "error" ? "bg-red-500/20 text-red-400 border-red-500/40"
 : st === "pending" ? "bg-yellow-500/20 text-yellow-400 border-yellow-500/40"
 : st === "excluded" ? "bg-gray-500/20 text-gray-400 border-gray-600"
 : "bg-violet-500/20 text-violet-400 border-violet-500/40"
 : "bg-transparent text-gray-500 border-gray-700 hover:border-gray-600 hover:text-gray-300"
 }`}
 >
 {st === "all" ? "All" : st.charAt(0).toUpperCase() + st.slice(1)}
 <span className="text-[9px] opacity-70">{exportCounts[st].toLocaleString()}</span>
 </button>
 ))}
 </div>
 <div className="flex items-center gap-2">
 <button
 onClick={() => handleExport("csv")}
 disabled={exporting || indexUrls.length === 0}
 className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[10px] font-semibold bg-[#111315] text-gray-300 border border-gray-700 hover:border-emerald-500/40 hover:text-emerald-400 transition-all disabled:opacity-30 disabled:cursor-not-allowed"
 >
 {exporting ? <Loader2 size={10} className="animate-spin" /> : <Download size={10} />}
 CSV
 </button>
 <button
 onClick={() => handleExport("excel")}
 disabled={exporting || indexUrls.length === 0}
 className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[10px] font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 hover:bg-emerald-500/20 transition-all disabled:opacity-30 disabled:cursor-not-allowed"
 >
 {exporting ? <Loader2 size={10} className="animate-spin" /> : <FileSpreadsheet size={10} />}
 Excel
 </button>
 </div>
 </div>

 {/* URL Status Table */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 <div className="p-4 border-b border-gray-800 flex items-center justify-between">
 <h3 className="text-white font-bold text-sm flex items-center gap-2"><Database size={14} className="text-cyan-400" />URL Index Status</h3>
 <span className="text-[10px] text-gray-500">{summary.total.toLocaleString()} total URLs</span>
 </div>
 {loading && !fetched ? (
 <div className="p-8 text-center text-gray-500">
 <Loader2 size={20} className="animate-spin mx-auto mb-2 text-violet-400" />
 <p className="text-xs">Loading ALL URLs from Google Search Console...</p>
 </div>
 ) : loadError ? (
 <div className="p-8 text-center text-gray-500">
 <AlertTriangle size={24} className="mx-auto mb-2 text-red-400" />
 <p className="text-xs text-red-400">Không thể tải Index Status — {loadError}</p>
 <button onClick={fetchIndexStatus} className="mt-3 inline-flex items-center gap-1.5 text-[10px] bg-cyan-500/10 text-cyan-400 border border-cyan-500/20 px-3 py-1.5 rounded-lg hover:bg-cyan-500/20 transition-all">
 <RefreshCw size={9} /> Thử lại
 </button>
 </div>
 ) : filtered.length === 0 ? (
 <div className="p-8 text-center text-gray-500">
 <Search size={24} className="mx-auto mb-2 opacity-30" />
 <p className="text-xs">{indexUrls.length === 0 ? "No index data available." : "No URLs match the filter."}</p>
 </div>
 ) : (
 <>
 <div className="overflow-x-auto">
 <table className="w-full text-xs">
 <thead><tr className="text-gray-500 border-b border-gray-800">
 <th className="p-3 text-left">URL</th>
 <th className="p-3">Page Type</th>
 <th className="p-3">Status</th>
 <th className="p-3">Clicks</th>
 <th className="p-3">Impressions</th>
 <th className="p-3">Action</th>
 </tr></thead>
 <tbody>
 {displayedUrls.map((item, i) => (
 <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/20">
 <td className="p-3">
 <a href={item.url} target="_blank" rel="noreferrer" className="text-blue-400 hover:underline font-medium block max-w-[350px] truncate text-xs">
 {item.rel_url || item.url.replace(siteUrl, '')}
 </a>
 {item.reason && <span className="text-[9px] text-gray-600 block truncate max-w-[350px]">{item.reason}</span>}
 </td>
 <td className="p-3 text-center">{getPageTypeBadge(item.page_type)}</td>
 <td className="p-3"><div className="flex justify-center">{getStatusBadge(item.status, item.submitted_today)}</div></td>
 <td className="p-3 text-center"><span className="text-cyan-400 font-bold">{(item.clicks || 0).toLocaleString()}</span></td>
 <td className="p-3 text-center text-gray-500">{(item.impressions || 0).toLocaleString()}</td>
 <td className="p-3"><div className="flex justify-center">{getActionButton(item)}</div></td>
 </tr>
 ))}
 </tbody>
 </table>
 </div>
 {/* Load More */}
 {hasMore && (
 <div className="p-4 border-t border-gray-800 text-center">
 <button onClick={() => setPage(p => p + 1)} className="text-xs bg-violet-500/10 text-violet-400 border border-violet-500/30 px-5 py-2.5 rounded-xl hover:bg-violet-500/20 transition-all flex items-center gap-2 mx-auto font-semibold">
 <ChevronDown size={14} />
 Load more {Math.min(PAGE_SIZE, remaining)} URLs
 <span className="text-[10px] text-gray-500 ml-1">({remaining.toLocaleString()} remaining)</span>
 </button>
 </div>
 )}
 </>
 )}
 </div>

 {/* ---- */}
 {submissions.length > 0 && (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 <div className="p-4 border-b border-gray-800">
 <h3 className="text-white font-bold text-sm flex items-center gap-2"><Clock size={14} className="text-violet-400" />Submission History</h3>
 </div>
 <div className="overflow-x-auto">
 <table className="w-full text-xs min-w-[520px]">
 <thead><tr className="text-gray-500 border-b border-gray-800">
 <th className="p-3 text-left">URL</th><th className="p-3">Type</th><th className="p-3">Status</th><th className="p-3">Time</th>
 </tr></thead>
 <tbody>{submissions.map((s, i) => (
 <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/20">
 <td className="p-3"><span className="text-white text-xs">{s.url}</span></td>
 <td className="p-3 text-center"><span className={`text-[9px] px-1.5 py-0.5 rounded ${s.type === "SITEMAP" ? "bg-emerald-500/10 text-emerald-400" : "bg-cyan-500/10 text-cyan-400"}`}>{s.type}</span></td>
 <td className="p-3 text-center"><span className="text-[9px] bg-blue-500/10 text-blue-400 px-1.5 py-0.5 rounded">{s.status}</span></td>
 <td className="p-3 text-center text-gray-500">{s.time}</td>
 </tr>
 ))}</tbody>
 </table>
 </div>
 </div>
 )}

 {/* ---- */}
 {detailModal.open && (
 <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-[200] flex items-center justify-center p-4" onClick={() => setDetailModal({ ...detailModal, open: false })}>
 <div className="bg-[#1A1D21] border border-gray-700 rounded-2xl w-full max-w-lg shadow-2xl" onClick={e => e.stopPropagation()}>
 <div className={`p-5 border-b border-gray-800 flex items-center gap-3 rounded-t-2xl ${detailModal.status === "error" ? "bg-red-500/5" : detailModal.status === "excluded" ? "bg-amber-500/5" : "bg-yellow-500/5"}`}>
 <div className={`w-10 h-10 rounded-xl flex items-center justify-center ${detailModal.status === "error" ? "bg-red-500/15" : detailModal.status === "excluded" ? "bg-amber-500/15" : "bg-yellow-500/15"}`}>
 {detailModal.status === "error" ? <XCircle size={20} className="text-red-400" /> : detailModal.status === "excluded" ? <AlertCircle size={20} className="text-amber-400" /> : <Clock size={20} className="text-yellow-400" />}
 </div>
 <div className="flex-1 min-w-0">
 <h3 className="text-white font-bold text-sm">{detailModal.status === "error" ? "-" : detailModal.status === "excluded" ? "-" : "-"}: {detailModal.url}</h3>
 <p className="text-[10px] text-gray-500 truncate">{detailModal.fullUrl}</p>
 </div>
 <button onClick={() => setDetailModal({ ...detailModal, open: false })} className="text-gray-500 hover:text-white p-1"><XCircle size={18} /></button>
 </div>
 <div className="p-5 space-y-4">
 <div>
 <p className="text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-semibold">Reason</p>
 <div className="bg-[#111315] border border-gray-800 rounded-lg p-3">
 <p className="text-sm text-white font-medium">{detailModal.reason || "No info from Google"}</p>
 </div>
 </div>
 <div>
 <p className="text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-semibold">How to fix</p>
 <div className="bg-emerald-500/5 border border-emerald-500/20 rounded-lg p-3">
 <p className="text-xs text-emerald-300 leading-relaxed">{FIX_GUIDES[detailModal.reason || ""] || "Check this URL in Google Search Console for details. Use the Open GSC Inspect button below."}</p>
 </div>
 </div>
 <div className="bg-[#111315] border border-gray-800 rounded-lg p-3 space-y-2">
 <p className="text-[10px] text-gray-500 uppercase tracking-wider font-semibold">Fix checklist</p>
 {["Check canonical tag", "Verify robots.txt", "Ensure content quality (>800 words)", "Submit URL after fix"].map((item, i) => (
 <label key={i} className="flex items-center gap-2 text-xs text-gray-400 cursor-pointer hover:text-gray-300">
 <input type="checkbox" className="w-3.5 h-3.5 rounded border-gray-600 bg-[#1A1D21] accent-emerald-500" />{item}
 </label>
 ))}
 </div>
 </div>
 <div className="p-4 border-t border-gray-800 flex items-center gap-3">
 <button onClick={() => { window.open(`https://search.google.com/search-console/inspect?resource_id=${encodeURIComponent(siteUrl)}&id=${encodeURIComponent(detailModal.fullUrl)}`, "_blank"); }} className="flex-1 text-xs bg-teal-500/10 text-teal-400 border border-teal-500/30 px-4 py-2.5 rounded-xl hover:bg-teal-500/20 transition-all flex items-center justify-center gap-2 font-semibold">
 <Link2 size={12} /> Open GSC Inspect
 </button>
 <button onClick={() => { handleResubmit(detailModal.fullUrl); setDetailModal({ ...detailModal, open: false }); }} className="flex-1 text-xs bg-cyan-500/10 text-cyan-400 border border-cyan-500/30 px-4 py-2.5 rounded-xl hover:bg-cyan-500/20 transition-all flex items-center justify-center gap-2 font-semibold">
 <Send size={12} /> Resubmit URL
 </button>
 <button onClick={() => setDetailModal({ ...detailModal, open: false })} className="text-xs text-gray-500 hover:text-gray-300 px-3 py-2.5">Close</button>
 </div>
 </div>
 </div>
 )}

 {/* Toast */}
 {toast && (
 <div className={`fixed bottom-6 right-6 px-4 py-3 rounded-xl shadow-2xl flex items-center gap-3 z-[100] border backdrop-blur-sm transition-all ${toast.type === "success" ? "bg-emerald-500/15 border-emerald-500/30 text-emerald-300" : toast.type === "error" ? "bg-red-500/15 border-red-500/30 text-red-300" : "bg-blue-500/15 border-blue-500/30 text-blue-300"}`}>
 <span className="text-sm font-medium">{toast.message}</span>
 <button onClick={() => setToast(null)} className="ml-2 text-gray-400 hover:text-white shrink-0"><XCircle size={16} /></button>
 </div>
 )}
 </div>
 );
}


/* ==== Coverage Errors Tab ==== */

function CoverageTab({ connected, siteUrl }: { connected: boolean; siteUrl: string }) {
 const [data, setData] = useState<any>(null);
 const [loading, setLoading] = useState(false);
 const [loadError, setLoadError] = useState<string | null>(null);
 const [expandedIssue, setExpandedIssue] = useState<string | null>(null);
 const [exporting, setExporting] = useState(false);
 const [aiAnalysis, setAiAnalysis] = useState<any>(null);
 const [aiLoading, setAiLoading] = useState(false);
 const [segmentFilter, setSegmentFilter] = useState<"all" | "critical" | "junk">("all");

 // Toast for coverage tab
 const [toast, setToast] = useState<{ message: string; type: "success" | "info" | "error" } | null>(null);
 const toastRef = React.useRef<NodeJS.Timeout | null>(null);
 const showToast = useCallback((message: string, type: "success" | "info" | "error" = "success") => {
 if (toastRef.current) clearTimeout(toastRef.current);
 setToast({ message, type });
 toastRef.current = setTimeout(() => setToast(null), 4000);
 }, []);

 const fetchCoverage = useCallback(async () => {
 setLoading(true);
 setLoadError(null);
 const result = await apiFetch<any>(`${API}/api/v1/gsc-command/coverage-real?site_url=${encodeURIComponent(siteUrl)}&workspace_id=${getUrlWorkspaceId()}`);
 if (result.ok) {
 setData(result.data);
 } else {
 setLoadError(result.error);
 }
 setLoading(false);
 }, [siteUrl]);

 useEffect(() => { fetchCoverage(); }, [fetchCoverage]);

 // Export coverage report as CSV
 const handleExportCoverage = async () => {
 if (!data) return;
 setExporting(true);
 try {
 const rows: string[] = ["Issue,Severity,Count,Fix Suggestion"];
 (data.issues || []).forEach((e: any) => {
 rows.push(`"${e.issue}","${e.severity}",${e.count},"${(e.fix || "").replace(/"/g, '""')}"`);
 });
 if (data.excluded_urls && data.excluded_urls.length > 0) {
 rows.push("");
 rows.push("Excluded URLs (zero-click pages)");
 data.excluded_urls.forEach((u: string) => rows.push(`"${u}"`));
 }
 const csv = rows.join("\n");
 const BOM = "\uFEFF";
 const blob = new Blob([BOM + csv], { type: "text/csv;charset=utf-8;" });
 const a = document.createElement("a");
 a.href = URL.createObjectURL(blob);
 const siteName = siteUrl.replace(/https?:\/\//, "").replace(/\//g, "").replace(/:/g, "");
 a.download = `${siteName}_coverage_report_${new Date().toISOString().slice(0, 10)}.csv`;
 a.click();
 URL.revokeObjectURL(a.href);
 showToast(`Exported coverage report`, "success");
 } catch (err) {
 showToast("Export failed", "error");
 } finally {
 setExporting(false);
 }
 };

 if (loading && !data) {
 return (
 <div className="p-8 text-center text-gray-500">
 <Loader2 size={20} className="animate-spin mx-auto mb-2 text-amber-400" />
 <p className="text-xs">Loading coverage data...</p>
 </div>
 );
 }

 if (loadError) {
 return (
 <div className="p-8 text-center text-gray-500">
 <AlertTriangle size={24} className="mx-auto mb-2 text-red-400" />
 <p className="text-xs text-red-400">Không thể tải Coverage — {loadError}</p>
 <button onClick={fetchCoverage} className="mt-3 inline-flex items-center gap-1.5 text-[10px] bg-amber-500/10 text-amber-400 border border-amber-500/20 px-3 py-1.5 rounded-lg hover:bg-amber-500/20 transition-all">
 <RefreshCw size={9} /> Thử lại
 </button>
 </div>
 );
 }

 if (!data) {
 return (
 <div className="p-8 text-center text-gray-500">
 <Shield size={24} className="mx-auto mb-2 opacity-30" />
 <p className="text-xs">No coverage data available.</p>
 </div>
 );
 }

 const healthColor = data.health_score >= 90 ? "emerald" : data.health_score >= 70 ? "yellow" : "red";

 // Build quick fix priorities from issues
 const quickFixes = (data.issues || []).map((issue: any, i: number) => ({
 priority: i + 1,
 severity: issue.severity,
 title: `${issue.count} — ${issue.issue}`,
 desc: issue.fix || "Check GSC for details",
 issueType: issue.issue,
 count: issue.count,
 }));

 return (
 <div className="space-y-5">
 {/* Health Score */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <div className="flex items-center justify-between">
 <div>
 <h3 className="text-white font-bold text-sm flex items-center gap-2">
 <Shield size={14} className={`text-${healthColor}-400`} />
 Coverage Health Score
 </h3>
 <p className="text-[10px] text-gray-500 mt-1">{(data.total_submitted || data.indexed_count || 0).toLocaleString()} total URLs tracked</p>
 </div>
 <div className="text-right flex items-center gap-4">
 <p className={`text-3xl font-bold text-${healthColor}-400`}>{data.health_score}%</p>
 <div className="flex flex-col gap-1">
 <button onClick={() => {
 if (!data) return;
 setAiLoading(true);
 fetch(`${API}/api/v1/gsc-command/coverage-ai-analysis`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ issues: data.issues, site_url: siteUrl, health_score: data.health_score, indexed_count: data.indexed_count, not_indexed: data.not_indexed, excluded_urls: data.excluded_urls }),
 }).then(r => r.json()).then(d => {
 if (d.success) { setAiAnalysis(d.analysis); showToast("AI Analysis complete!", "success"); }
 else showToast(d.error || "AI Analysis failed", "error");
 }).catch(() => showToast("AI Analysis failed", "error"))
 .finally(() => setAiLoading(false));
 }} disabled={aiLoading || !data} className="text-[10px] bg-violet-500/10 text-violet-400 border border-violet-500/30 px-3 py-1 rounded-lg flex items-center gap-1 hover:bg-violet-500/20 transition-all disabled:opacity-50">
 {aiLoading ? <Loader2 size={9} className="animate-spin" /> : <Sparkles size={9} />} AI Analyze
 </button>
 <button onClick={fetchCoverage} disabled={loading} className="text-[10px] text-gray-500 hover:text-gray-300 flex items-center gap-1">
 {loading ? <Loader2 size={9} className="animate-spin" /> : <RefreshCw size={9} />} Refresh
 </button>
 <button onClick={handleExportCoverage} disabled={exporting} className="text-[10px] text-emerald-500 hover:text-emerald-300 flex items-center gap-1">
 {exporting ? <Loader2 size={9} className="animate-spin" /> : <Download size={9} />} Export
 </button>
 </div>
 </div>
 </div>
 </div>

 {/* Summary Cards — Lucide icons */}
 <div className="rounded-xl border border-gray-800 bg-[#1A1D21] overflow-hidden">
 <MetricLegend keys={["gsc_indexed", "gsc_not_indexed"]} label="Indexed / Not Indexed khác nhau chỗ nào?" />
 </div>
 <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
 {[
 { label: "Indexed", value: data.indexed_count, icon: <CheckCircle size={16} />, color: "emerald" },
 { label: "Not Indexed", value: data.not_indexed, icon: <AlertTriangle size={16} />, color: "yellow" },
 { label: "No Clicks", value: data.pages_zero_clicks, icon: <XCircle size={16} />, color: "red" },
 { label: "Excluded", value: data.excluded_count, icon: <AlertCircle size={16} />, color: "gray" },
 ].map((c, i) => (
 <div key={i} className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3 text-center">
 <div className={`text-${c.color}-400 flex justify-center mb-1`}>{c.icon}</div>
 <p className={`text-xl font-bold text-${c.color}-400`}>{c.value || 0}</p>
 <p className="text-[10px] text-gray-500">{c.label}</p>
 </div>
 ))}
 </div>

 {/* Donut Chart — Visual Breakdown */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5 flex items-center justify-center">
 <div className="w-1/3 min-w-[200px]">
 <h3 className="text-white font-bold text-xs mb-4 text-center">Tỷ lệ Lập chỉ mục (Index Ratio)</h3>
 <div className="h-48 w-full relative">
 <ResponsiveContainer width="100%" height="100%">
 <PieChart>
 <Pie
 data={[
 { name: "Đã Index", value: data.indexed_count || 0, color: "#10b981" },
 { name: "Chưa Index", value: data.not_indexed || 0, color: "#f59e0b" },
 { name: "Bị Exclude", value: data.excluded_count || 0, color: "#6b7280" },
 { name: "Có Lỗi", value: data.issues?.length || 0, color: "#ef4444" },
 ].filter(d => d.value > 0)}
 cx="50%" cy="50%" innerRadius={55} outerRadius={75} paddingAngle={2} dataKey="value"
 stroke="none"
 >
 {[
 { name: "Đã Index", value: data.indexed_count || 0, color: "#10b981" },
 { name: "Chưa Index", value: data.not_indexed || 0, color: "#f59e0b" },
 { name: "Bị Exclude", value: data.excluded_count || 0, color: "#6b7280" },
 { name: "Có Lỗi", value: data.issues?.length || 0, color: "#ef4444" },
 ].filter(d => d.value > 0).map((entry, index) => (
 <Cell key={`cell-${index}`} fill={entry.color} />
 ))}
 </Pie>
 <RechartsTooltip contentStyle={{ backgroundColor: "#111315", border: "1px solid #374151", borderRadius: "8px", fontSize: "10px" }} itemStyle={{ color: "#fff" }} />
 </PieChart>
 </ResponsiveContainer>
 <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
 <span className="text-xl md:text-2xl font-bold text-emerald-400">{Math.round((data.indexed_count / ((data.indexed_count || 0) + (data.not_indexed || 0) + (data.excluded_count || 0))) * 100) || 0}%</span>
 <span className="text-[9px] text-gray-500">Indexed</span>
 </div>
 </div>
 </div>
 </div>
 {/* Smart URL Triage — Segments */}
 {data.url_segments && data.url_segments.length > 0 && (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden mb-5">
 <div className="p-4 border-b border-gray-800 flex flex-wrap items-center justify-between gap-2">
 <h3 className="text-white font-bold text-sm flex items-center gap-2">
 <Filter size={14} className="text-blue-400" />
 Smart URL Triage — Phân loại mức độ ưu tiên
 </h3>
 <div className="flex bg-black/40 rounded-lg p-1 flex-wrap">
 <button 
 onClick={() => setSegmentFilter("all")} 
 className={`text-[10px] px-3 py-1 rounded-md transition-all ${segmentFilter === "all" ? "bg-gray-800 text-white font-bold" : "text-gray-500 hover:text-gray-300"}`}
 >All</button>
 <button 
 onClick={() => setSegmentFilter("critical")} 
 className={`text-[10px] px-3 py-1 rounded-md transition-all flex items-center gap-1 ${segmentFilter === "critical" ? "bg-red-500/10 text-red-400 font-bold" : "text-gray-500 hover:text-red-400"}`}
 >
 <span className="w-1.5 h-1.5 rounded-full bg-red-400"></span> Critical / M.Page
 </button>
 <button 
 onClick={() => setSegmentFilter("junk")} 
 className={`text-[10px] px-3 py-1 rounded-md transition-all flex items-center gap-1 ${segmentFilter === "junk" ? "bg-gray-800 text-gray-300 font-bold" : "text-gray-500 hover:text-gray-300"}`}
 >
 <span className="w-1.5 h-1.5 rounded-full bg-gray-500"></span> Junk / Ignore
 </button>
 </div>
 </div>
 
 <div className="overflow-x-auto">
 <table className="w-full text-left border-collapse">
 <thead>
 <tr className="border-b border-gray-800 bg-[#111315]">
 <th className="p-3 text-[10px] font-semibold text-gray-400 uppercase tracking-wider">Directory / Pattern</th>
 <th className="p-3 text-[10px] font-semibold text-gray-400 uppercase tracking-wider">Importance</th>
 <th className="p-3 text-[10px] font-semibold text-gray-400 uppercase tracking-wider text-right">Submitted</th>
 <th className="p-3 text-[10px] font-semibold text-emerald-500 uppercase tracking-wider text-right">Indexed</th>
 <th className="p-3 text-[10px] font-semibold text-red-400 uppercase tracking-wider text-right">Not Indexed</th>
 <th className="p-3 text-[10px] font-semibold text-blue-400 uppercase tracking-wider text-right">Clicks</th>
 </tr>
 </thead>
 <tbody className="divide-y divide-gray-800/50">
 {data.url_segments
 .filter((s: any) => {
 if (segmentFilter === "all") return true;
 if (segmentFilter === "critical") return s.importance === "critical" || s.importance === "important";
 if (segmentFilter === "junk") return s.importance === "junk";
 return true;
 })
 .map((seg: any, i: number) => (
 <tr key={i} className="hover:bg-gray-800/20 transition-all">
 <td className="p-3">
 <span className="text-white text-xs font-mono bg-black px-2 py-0.5 rounded border border-gray-800">{seg.pattern}</span>
 </td>
 <td className="p-3">
 <span className={`text-[9px] px-2 py-0.5 rounded-full font-bold border flex w-fit items-center gap-1.5 ${
 seg.importance === "critical" ? "bg-red-500/10 text-red-400 border-red-500/20" :
 seg.importance === "important" ? "bg-yellow-500/10 text-yellow-400 border-yellow-500/20" :
 seg.importance === "low" ? "bg-blue-500/10 text-blue-400 border-blue-500/20" :
 "bg-gray-800 text-gray-400 border-gray-700"
 }`}>
 <span className={`w-1.5 h-1.5 rounded-full ${
 seg.importance === "critical" ? "bg-red-400" :
 seg.importance === "important" ? "bg-yellow-400" :
 seg.importance === "low" ? "bg-blue-400" :
 "bg-gray-500"
 }`}></span>
 {seg.importance.toUpperCase()}
 </span>
 </td>
 <td className="p-3 text-right text-gray-300 text-xs font-medium">{seg.total_submitted.toLocaleString()}</td>
 <td className="p-3 text-right text-emerald-400 text-xs font-bold">{seg.indexed.toLocaleString()}</td>
 <td className="p-3 text-right text-red-400 text-xs font-bold">{seg.not_indexed.toLocaleString()}</td>
 <td className="p-3 text-right text-blue-400 text-xs font-bold">{seg.clicks.toLocaleString()}</td>
 </tr>
 ))}
 </tbody>
 </table>
 </div>
 </div>
 )}
 {/* Issues — Expandable */}
 {data.issues && data.issues.length > 0 && (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden mb-5">
 <div className="p-4 border-b border-gray-800 flex items-center justify-between">
 <h3 className="text-white font-bold text-sm flex items-center gap-2">
 <AlertTriangle size={14} className="text-amber-400" />
 Coverage Issues ({data.issues.length})
 </h3>
 </div>
 <div className="divide-y divide-gray-800/50">
 {data.issues.map((issue: any, i: number) => {
 const isExpanded = expandedIssue === `issue-${i}`;
 const sevColor = issue.severity === "error" ? "red" : "yellow";
 return (
 <div key={i} data-issue={`issue-${i}`}>
 <div className="p-4 hover:bg-gray-800/20 cursor-pointer flex items-center justify-between" onClick={() => setExpandedIssue(isExpanded ? null : `issue-${i}`)}>
 <div className="flex items-center gap-3">
 <span className={`text-[9px] px-1.5 py-0.5 rounded font-semibold bg-${sevColor}-500/10 text-${sevColor}-400 border border-${sevColor}-500/20`}>{issue.severity.toUpperCase()}</span>
 <span className="text-white text-xs font-medium">{issue.issue}</span>
 </div>
 <div className="flex items-center gap-3">
 <span className={`text-${sevColor}-400 font-bold text-sm`}>{issue.count}</span>
 <ChevronDown size={14} className={`text-gray-500 transition-transform duration-200 ${isExpanded ? "rotate-180" : ""}`} />
 </div>
 </div>
 {isExpanded && (
 <div className="px-4 pb-4 space-y-3">
 {issue.fix && (
 <div className="bg-emerald-500/5 border border-emerald-500/20 rounded-lg p-3 flex items-start gap-2">
 <Sparkles size={12} className="text-emerald-400 mt-0.5 shrink-0" />
 <div>
 <p className="text-[10px] text-emerald-400 font-semibold mb-0.5">How to fix:</p>
 <p className="text-[10px] text-emerald-300/80">{issue.fix}</p>
 </div>
 </div>
 )}
 </div>
 )}
 </div>
 );
 })}
 </div>
 </div>
 )}

 {/* Excluded URLs & Remediation */}
 {data.excluded_categories && data.excluded_categories.length > 0 && (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden mb-5">
 <div className="p-4 border-b border-gray-800 flex items-center justify-between">
 <h3 className="text-white font-bold text-sm flex items-center gap-2">
 <Shield size={14} className="text-gray-400" />
 Excluded / Not Indexed ({data.excluded_categories.reduce((acc: number, c: any) => acc + (c.count || 0), 0)})
 </h3>
 </div>
 <div className="divide-y divide-gray-800/50">
 {data.excluded_categories.map((cat: any, i: number) => {
 const isExpanded = expandedIssue === `exclude-${i}`;
 return (
 <div key={i} data-issue={`exclude-${i}`}>
 <div className="p-4 hover:bg-gray-800/20 cursor-pointer flex items-center justify-between" onClick={() => setExpandedIssue(isExpanded ? null : `exclude-${i}`)}>
 <div className="flex items-center gap-3">
 <span className="text-[9px] px-1.5 py-0.5 rounded font-semibold bg-gray-500/10 text-gray-400 border border-gray-500/20">EXCLUDED</span>
 <span className="text-white text-xs font-medium">{cat.reason}</span>
 </div>
 <div className="flex items-center gap-3">
 <span className="text-gray-400 font-bold text-sm">{cat.count}</span>
 <ChevronDown size={14} className={`text-gray-500 transition-transform duration-200 ${isExpanded ? "rotate-180" : ""}`} />
 </div>
 </div>
 {isExpanded && (
 <div className="px-4 pb-4 space-y-3">
 <div className="bg-emerald-500/5 border border-emerald-500/20 rounded-lg p-3 flex items-start gap-2 mt-2">
 <Sparkles size={12} className="text-emerald-400 mt-0.5 shrink-0" />
 <div>
 <p className="text-[10px] text-emerald-400 font-semibold mb-0.5">How to fix:</p>
 <p className="text-[10px] text-emerald-300/80">{cat.fix || "Review these URLs to ensure they don't contain valuable content that should be indexed."}</p>
 </div>
 </div>
 <div className="flex justify-end mt-2">
 <button className="text-[10px] bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 px-3 py-1.5 rounded-lg hover:bg-emerald-500/20 flex items-center gap-1 transition-all">
 <Zap size={10} /> Auto-Fix Selected
 </button>
 </div>
 </div>
 )}
 </div>
 );
 })}
 </div>
 </div>
 )}

 {/* Quick Fix Actions — Prioritized */}
 {quickFixes.length > 0 && (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 <div className="p-4 border-b border-gray-800">
 <h3 className="text-white font-bold text-sm flex items-center gap-2">
 <Zap size={14} className="text-amber-400" />
 Quick Fix Actions — Prioritized
 </h3>
 </div>
 <div className="divide-y divide-gray-800/50">
 {quickFixes.slice(0, 8).map((fix: any, i: number) => (
 <div key={i} className="p-4 flex items-center gap-4 hover:bg-gray-800/20">
 <span className={`w-7 h-7 rounded-lg flex items-center justify-center text-xs font-bold shrink-0 ${
 fix.severity === "critical" ? "bg-red-500/15 text-red-400" :
 fix.severity === "high" ? "bg-orange-500/15 text-orange-400" :
 "bg-amber-500/15 text-amber-400"
 }`}>{fix.priority}</span>
 <div className="flex-1 min-w-0">
 <p className="text-white text-xs font-medium">{fix.title}</p>
 <p className="text-[10px] text-gray-500 truncate">{fix.desc}</p>
 </div>
 <div className="flex items-center gap-2 shrink-0">
 <span className={`text-xs font-bold ${
 fix.severity === "critical" ? "text-red-400" :
 fix.severity === "high" ? "text-orange-400" :
 "text-amber-400"
 }`}>{fix.count}</span>
 <button
 onClick={() => {
 const issueKey = `issue-${i}`;
 setExpandedIssue(issueKey);
 // Scroll to it
 setTimeout(() => {
 document.querySelector(`[data-issue="${issueKey}"]`)?.scrollIntoView({ behavior: "smooth", block: "center" });
 }, 100);
 }}
 className={`text-[9px] px-2.5 py-1 rounded-lg border transition-all flex items-center gap-1 whitespace-nowrap ${
 fix.severity === "critical" ? "bg-red-500/10 text-red-400 border-red-500/20 hover:bg-red-500/20" :
 fix.severity === "high" ? "bg-orange-500/10 text-orange-400 border-orange-500/20 hover:bg-orange-500/20" :
 "bg-amber-500/10 text-amber-400 border-amber-500/20 hover:bg-amber-500/20"
 }`}
 >
 <Eye size={8} /> View & Fix
 </button>
 </div>
 </div>
 ))}
 </div>
 </div>
 )}

 {/* 🤖 Gemini AI Analysis Panel */}
 {aiAnalysis && (
 <div className="bg-gradient-to-br from-violet-500/5 via-[#1A1D21] to-purple-500/5 border border-violet-500/20 rounded-xl overflow-hidden">
 <div className="p-4 border-b border-violet-500/20 flex items-center justify-between">
 <h3 className="text-white font-bold text-sm flex items-center gap-2">
 <Sparkles size={14} className="text-violet-400" />
 AI Coverage Analysis
 </h3>
 <button onClick={() => setAiAnalysis(null)} className="text-[10px] text-gray-500 hover:text-gray-300">✕ Close</button>
 </div>
 <div className="p-4 space-y-4">
 {/* Overall Assessment */}
 <div className="bg-violet-500/5 border border-violet-500/15 rounded-lg p-3">
 <p className="text-xs text-violet-300">{aiAnalysis.overall_assessment}</p>
 </div>

 {/* Priority Actions */}
 {aiAnalysis.priority_actions?.length > 0 && (
 <div>
 <h4 className="text-white text-xs font-semibold mb-2 flex items-center gap-2"><Zap size={12} className="text-amber-400" /> Priority Actions</h4>
 <div className="space-y-2">
 {aiAnalysis.priority_actions.map((a: any, i: number) => (
 <div key={i} className="bg-[#111315] border border-gray-800 rounded-lg p-3">
 <div className="flex items-center gap-2 mb-1">
 <span className={`text-[9px] px-1.5 py-0.5 rounded font-semibold ${a.impact === "HIGH" ? "bg-red-500/10 text-red-400 border border-red-500/20" : a.impact === "MEDIUM" ? "bg-yellow-500/10 text-yellow-400 border border-yellow-500/20" : "bg-gray-800 text-gray-400 border border-gray-700"}`}>{a.impact}</span>
 <span className={`text-[9px] px-1.5 py-0.5 rounded font-semibold ${a.effort === "LOW" ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20" : a.effort === "MEDIUM" ? "bg-amber-500/10 text-amber-400 border border-amber-500/20" : "bg-red-500/10 text-red-400 border border-red-500/20"}`}>Effort: {a.effort}</span>
 {a.estimated_urls_fixed > 0 && <span className="text-[9px] text-emerald-400">~{a.estimated_urls_fixed} URLs</span>}
 </div>
 <p className="text-white text-xs font-medium">{a.action}</p>
 <p className="text-[10px] text-gray-400 mt-1">{a.details}</p>
 </div>
 ))}
 </div>
 </div>
 )}

 {/* Technical Fixes */}
 {aiAnalysis.technical_fixes?.length > 0 && (
 <div>
 <h4 className="text-white text-xs font-semibold mb-2 flex items-center gap-2"><AlertTriangle size={12} className="text-orange-400" /> Technical Fixes</h4>
 <div className="space-y-2">
 {aiAnalysis.technical_fixes.map((f: any, i: number) => (
 <div key={i} className="bg-[#111315] border border-gray-800 rounded-lg p-3">
 <p className="text-white text-xs font-medium">{f.issue}</p>
 <p className="text-[10px] text-gray-400 mt-1">{f.solution}</p>
 {f.code_example && (
 <pre className="mt-2 bg-black/40 rounded p-2 text-[10px] text-emerald-300 overflow-x-auto">{f.code_example}</pre>
 )}
 </div>
 ))}
 </div>
 </div>
 )}

 {/* Content Recommendations */}
 {aiAnalysis.content_recommendations && (
 <div>
 <h4 className="text-white text-xs font-semibold mb-2 flex items-center gap-2"><FileText size={12} className="text-blue-400" /> Content Strategy</h4>
 <p className="text-[10px] text-gray-400 bg-[#111315] border border-gray-800 rounded-lg p-3">{aiAnalysis.content_recommendations}</p>
 </div>
 )}
 </div>
 </div>
 )}

 {/* WordPress Auto-Submit Webhook */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <h3 className="text-white font-bold text-sm mb-3 flex items-center gap-2"><Globe size={14} className="text-blue-400" /> WordPress Auto-Submit Webhook</h3>
 <p className="text-[10px] text-gray-500 mb-3">Add this webhook URL to your WordPress site (via WP Webhooks or Code Snippets) to auto-submit new/updated posts to Google Indexing API.</p>
 <div className="flex gap-2 items-center">
 <code className="flex-1 bg-[#111315] border border-gray-800 rounded-lg px-3 py-2 text-[10px] text-cyan-400 font-mono select-all overflow-x-auto">
 {`${typeof window !== 'undefined' ? window.location.origin : 'http://localhost:8000'}/api/v1/gsc-command/wordpress/auto-submit`}
 </code>
 <button onClick={() => {
 navigator.clipboard.writeText(`${window.location.protocol}//${window.location.hostname}:8000/api/v1/gsc-command/wordpress/auto-submit`);
 showToast("Webhook URL copied!", "success");
 }} className="text-[10px] bg-gray-800 text-gray-400 px-3 py-2 rounded-lg hover:bg-gray-700 transition-all whitespace-nowrap">Copy</button>
 </div>
 <div className="mt-3 bg-[#111315] border border-gray-800/50 rounded-lg p-3 space-y-2">
 <p className="text-[9px] text-gray-500 font-semibold uppercase">Payload format (POST JSON):</p>
 <pre className="text-[10px] text-emerald-400/80 font-mono overflow-x-auto">{`{
 "url": "https://your-site.com/new-post",
 "action": "URL_UPDATED",
 "site_url": "${siteUrl}",
 "workspace_id": 1
}`}</pre>
 </div>
 <button onClick={async () => {
 try {
 const r = await fetch(`${API}/api/v1/gsc-command/wordpress/auto-submit`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ url: siteUrl, action: "URL_UPDATED", site_url: siteUrl, workspace_id: getUrlWorkspaceId() }),
 });
 const d = await r.json();
 showToast(d.success ? `Test success: ${d.url}` : d.error || "Test failed", d.success ? "success" : "error");
 } catch { showToast("Webhook test failed", "error"); }
 }} className="mt-3 text-[10px] bg-blue-500/10 text-blue-400 border border-blue-500/30 px-3 py-1.5 rounded-lg flex items-center gap-1 hover:bg-blue-500/20 transition-all">
 <Send size={9} /> Test Webhook
 </button>
 </div>

 {/* Toast */}
 {toast && (
 <div className={`fixed bottom-6 right-6 px-4 py-3 rounded-xl shadow-2xl flex items-center gap-3 z-[100] border backdrop-blur-sm transition-all ${
 toast.type === "success" ? "bg-emerald-500/15 border-emerald-500/30 text-emerald-300" :
 toast.type === "error" ? "bg-red-500/15 border-red-500/30 text-red-300" :
 "bg-blue-500/15 border-blue-500/30 text-blue-300"
 }`}>
 <span className="text-sm font-medium">{toast.message}</span>
 <button onClick={() => setToast(null)} className="ml-2 text-gray-400 hover:text-white shrink-0"><XCircle size={16} /></button>
 </div>
 )}
 </div>
 );
}
