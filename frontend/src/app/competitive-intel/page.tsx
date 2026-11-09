"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
 Radar, AlertTriangle, TrendingUp, Target,
 Globe, Eye, Zap, ArrowUp, ArrowDown,
 BarChart3, PieChart, Calendar, Clock, Search,
 Sparkles, Plus, RefreshCw, Loader2, Send, Trash2,
 ExternalLink, Info, CheckCircle2,
} from "lucide-react";
import { WorkspaceSwitcher } from "@/components/WorkspaceSwitcher";
import { MetricLegend } from "@/components/MetricLegend";
import { glossaryTitle } from "@/lib/metric-glossary";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

// Tên nguồn tra SERP, hiện trong thông báo sau mỗi lượt quét.
const SERP_PROVIDER_LABEL: Record<string, string> = {
 matbao_search: "Matbao Search (nội bộ, miễn phí)",
 dataforseo: "DataForSEO (~$0,0035/từ khoá)",
 serpapi: "SerpApi (gói Free 250 lượt/tháng)",
};

type Tab = "radar" | "sov" | "trends" | "gaps";

const tab_cfg: Record<Tab, { label: string; icon: React.ReactNode; color: string }> = {
 radar: { label: "Content Radar", icon: <Radar size={14} />, color: "rose" },
 sov: { label: "Share of Voice", icon: <PieChart size={14} />, color: "violet" },
 trends: { label: "Keyword Trends", icon: <TrendingUp size={14} />, color: "cyan" },
 gaps: { label: "Content Gap", icon: <Target size={14} />, color: "amber" },
};

/* ── Time helper ── */
function timeAgo(dateStr: string | null | undefined): string {
 if (!dateStr) return "";
 const d = new Date(dateStr);
 if (isNaN(d.getTime())) return "";
 const diff = Date.now() - d.getTime();
 const mins = Math.floor(diff / 60000);
 if (mins < 1) return "vừa xong";
 if (mins < 60) return `${mins} phút trước`;
 const hrs = Math.floor(mins / 60);
 if (hrs < 24) return `${hrs} giờ trước`;
 const days = Math.floor(hrs / 24);
 if (days < 30) return `${days} ngày trước`;
 return d.toLocaleDateString("vi-VN");
}

export default function CompetitiveIntelPage() {
 const [activeTab, setActiveTab] = useState<Tab>("radar");
 const [workspaceIdState, setWorkspaceIdState] = useState(1);
 const [workspaces, setWorkspaces] = useState<any[]>([]);

 useEffect(() => {
 fetch(`${API}/api/v1/workspaces/`)
 .then(r => r.json())
 .then(d => {
 const ws = d.workspaces || [];
 setWorkspaces(ws);
 if (ws.length > 0) setWorkspaceIdState(ws[0].id);
 })
 .catch(() => {});
 }, []);

 return (
 <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-3 md:p-6">
 <div className="mb-5 flex flex-col md:flex-row md:justify-between md:items-start gap-3">
 <div className="min-w-0">
 <h1 className="text-xl md:text-2xl font-bold text-white flex items-center gap-3">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-rose-500 to-orange-500 flex items-center justify-center shrink-0"><Radar size={20} className="text-white" /></div>
 Competitive Intelligence
 <span className="text-xs bg-rose-500/10 text-rose-400 border border-rose-500/30 px-2 py-0.5 rounded-full whitespace-nowrap">Module 14</span>
 </h1>
 <p className="text-gray-500 mt-1 text-sm leading-relaxed">Content Radar • Share of Voice • Predictive Trends • Content Gap Auto-Queue</p>
 </div>

 <div className="shrink-0 w-fit"><WorkspaceSwitcher value={workspaceIdState} onChange={setWorkspaceIdState} /></div>
 </div>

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

 {activeTab === "radar" && <RadarTab workspaceId={workspaceIdState} />}
 {activeTab === "sov" && <SOVTab workspaceId={workspaceIdState} />}
 {activeTab === "trends" && <TrendsTab workspaceId={workspaceIdState} />}
 {activeTab === "gaps" && <GapsTab workspaceId={workspaceIdState} />}
 </div>
 );
}


/* ════════════════════════════════════════════════════════════
 14A — Competitor Content Radar (LIVE)
 ════════════════════════════════════════════════════════════ */

function RadarTab({ workspaceId }: { workspaceId: number }) {
 const [detections, setDetections] = useState<any[]>([]);
 const [loading, setLoading] = useState(false);
 const [scanning, setScanning] = useState(false);
 const [newDomain, setNewDomain] = useState("");
 const [addingDomain, setAddingDomain] = useState(false);
 const [showAddForm, setShowAddForm] = useState(false);
 const [msg, setMsg] = useState<{type: string, text: string} | null>(null);
 // Danh sách đối thủ ĐANG theo dõi. Trước đây không hiện ở đâu cả — thêm xong
 // màn hình vẫn trống nên người dùng tưởng là không lưu được.
 const [competitors, setCompetitors] = useState<{id:number; competitor_domain:string; competitor_name:string; malformed:boolean}[]>([]);

 const loadDetections = useCallback(async () => {
 setLoading(true);
 try {
 const res = await fetch(`${API}/api/v1/competitive-intel/radar/detections?workspace_id=${workspaceId}`);
 if (res.ok) {
 const data = await res.json();
 setDetections(data);
 }
 } catch { /* ignore */ }
 setLoading(false);
 }, [workspaceId]);

 const loadCompetitors = useCallback(async () => {
 try {
 const res = await fetch(`${API}/api/v1/competitive-intel/radar/competitors?workspace_id=${workspaceId}`);
 if (res.ok) setCompetitors(await res.json());
 } catch { /* ignore */ }
 }, [workspaceId]);

 useEffect(() => { loadDetections(); loadCompetitors(); }, [loadDetections, loadCompetitors]);

 const handleScan = async () => {
 setScanning(true);
 setMsg(null);
 try {
 const res = await fetch(`${API}/api/v1/competitive-intel/radar/scan`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ workspace_id: workspaceId }),
 });
 const data = await res.json();
 if (data.error) {
 setMsg({type: "error", text: `❌ ${data.error}`});
 } else if (data.warning) {
 setMsg({type: "error", text: `⚠️ Phát hiện ${data.detected || 0} bài. ${data.warning}`});
 } else {
 setMsg({type: "success", text:
 `✅ Phát hiện ${data.detected || 0} bài viết mới từ ${data.competitors_with_content ?? "?"}/${data.competitors_total ?? "?"} đối thủ.`});
 }
 await loadDetections();
 await loadCompetitors();
 } catch (e: any) {
 setMsg({type: "error", text: `❌ Lỗi scan: ${e.message}`});
 }
 setScanning(false);
 };

 const handleAddCompetitor = async () => {
 if (!newDomain.trim()) return;
 setAddingDomain(true);
 try {
 const res = await fetch(`${API}/api/v1/competitive-intel/radar/add-competitor`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ workspace_id: workspaceId, competitor_domain: newDomain.trim() }),
 });
 const data = await res.json();
 if (data.error) throw new Error(data.error);
 if (data.detail) throw new Error(typeof data.detail === "string" ? data.detail : "Dữ liệu gửi lên không hợp lệ");
 setMsg({type: data.status === "already_monitoring" ? "error" : "success", text:
 data.status === "already_monitoring"
 ? `⚠️ ${data.note}`
 : `✅ Đã thêm ${data.domain} vào danh sách theo dõi.` +
 (data.normalized_from ? ` (đã rút gọn từ "${data.normalized_from}")` : "")});
 setNewDomain("");
 setShowAddForm(false);
 await loadCompetitors();
 } catch (e: any) {
 setMsg({type: "error", text: `❌ ${e.message}`});
 }
 setAddingDomain(false);
 };

 const handleCounterNow = async (alert: any) => {
 try {
 const res = await fetch(`${API}/api/v1/content-planner/items?workspace_id=${workspaceId}`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 title: `[Counter] ${alert.matched_cluster || alert.competitor_name}`,
 primary_keyword: alert.matched_keyword || alert.matched_cluster || alert.competitor_domain || "",
 content_type: "blog_post",
 status: "idea",
 priority: "urgent",
 notes: `Auto-created from Content Radar alert.\nNeed to counter competitor: ${alert.competitor_name}\nTheir post: ${alert.content_title}\nURL: ${alert.content_url || "N/A"}`
 }),
 });
 if (res.ok) {
 setMsg({type: "success", text: `✅ Đã thêm plan vào Content Planner để counter "${alert.matched_cluster || alert.competitor_name}"!`});
 } else {
 setMsg({type: "error", text: `⚠️ Không thể tạo content plan: ${res.statusText}`});
 }
 } catch (e: any) {
 setMsg({type: "error", text: `❌ Lỗi: ${e.message}`});
 }
 };

 const priorityColor: Record<string, string> = {
 critical: "bg-red-500/10 text-red-400 border-red-500/30",
 high: "bg-orange-500/10 text-orange-400 border-orange-500/30",
 medium: "bg-amber-500/10 text-amber-400 border-amber-500/30",
 low: "bg-gray-500/10 text-gray-400 border-gray-500/30",
 };

 const topAlert = detections.find(d => d.alert_priority === "critical" || d.alert_priority === "high");

 return (
 <div className="space-y-4">
 {/* Controls */}
 <div className="flex flex-wrap items-center gap-3 mb-2">
 <button onClick={handleScan} disabled={scanning}
 className="text-xs bg-rose-500/10 text-rose-400 border border-rose-500/30 px-3 py-2 rounded-lg flex items-center gap-1.5 hover:bg-rose-500/20 transition-colors disabled:opacity-50">
 {scanning ? <Loader2 size={12} className="animate-spin" /> : <RefreshCw size={12} />}
 {scanning ? "Scanning..." : "Scan Competitors"}
 </button>
 <button onClick={() => setShowAddForm(!showAddForm)}
 className="text-xs bg-violet-500/10 text-violet-400 border border-violet-500/30 px-3 py-2 rounded-lg flex items-center gap-1.5 hover:bg-violet-500/20 transition-colors">
 <Plus size={12} />Add Competitor
 </button>
 </div>

 {showAddForm && (
 <div className="bg-[#1A1D21] border border-violet-500/30 rounded-xl p-4 flex gap-3 items-end">
 <div className="flex-1">
 <label className="text-[10px] text-gray-500 block mb-1">
 Domain đối thủ <span className="text-gray-600">— chỉ tên miền, không cần https:// hay đường dẫn</span>
 </label>
 <input value={newDomain} onChange={e => setNewDomain(e.target.value)}
 onKeyDown={e => e.key === 'Enter' && handleAddCompetitor()}
 placeholder="nhanhoa.com" className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2 text-white text-xs focus:border-violet-500 focus:outline-none" />
 </div>
 <button onClick={handleAddCompetitor} disabled={addingDomain || !newDomain.trim()}
 className="bg-violet-500 hover:bg-violet-400 disabled:opacity-50 text-white font-bold px-4 py-2 rounded-lg text-xs flex items-center gap-1.5 transition-colors">
 {addingDomain ? <Loader2 size={12} className="animate-spin" /> : <Send size={12} />}
 Thêm
 </button>
 </div>
 )}

 {/* Đối thủ đang theo dõi — trước đây không hiện ở đâu, thêm xong màn hình
 vẫn trống nên người dùng tưởng là không lưu được. */}
 {competitors.length > 0 && (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3">
 <p className="text-[10px] text-gray-500 mb-2">
 Đang theo dõi <strong className="text-gray-300">{competitors.length}</strong> đối thủ
 </p>
 <div className="flex flex-wrap gap-2">
 {competitors.map(c => (
 <span key={c.id}
 className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] border ${
 c.malformed
 ? "bg-amber-500/10 text-amber-400 border-amber-500/30"
 : "bg-[#111315] text-gray-300 border-gray-800"
 }`}
 title={c.malformed ? "Lưu sai định dạng — lượt quét tới sẽ tự sửa" : c.competitor_domain}>
 {c.malformed && <AlertTriangle size={10} />}
 {c.competitor_domain}
 <button
 onClick={async () => {
 if (!confirm(`Bỏ theo dõi ${c.competitor_domain}?`)) return;
 await fetch(`${API}/api/v1/competitive-intel/radar/competitors/${c.id}?workspace_id=${workspaceId}`, { method: "DELETE" });
 await loadCompetitors();
 }}
 className="text-gray-600 hover:text-red-400 transition-colors ml-0.5"
 title="Bỏ theo dõi">×</button>
 </span>
 ))}
 </div>
 </div>
 )}

 {msg && (
 <div className={`p-2.5 rounded-lg text-xs ${msg.type === 'success' ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/30' : 'bg-red-500/10 text-red-400 border border-red-500/30'}`}>
 {msg.text}
 </div>
 )}

 {/* Info: Scan method */}
 {detections.length > 0 && (
 <div className="flex items-center gap-2 text-[10px] text-gray-500 bg-[#1A1D21] border border-gray-800 rounded-lg px-3 py-2">
 <Info size={10} className="text-gray-600 shrink-0" />
 <span>Quét qua RSS/Sitemap, lấy tối đa 10 bài mới nhất từ mỗi đối thủ, phân tích top 3 bài bằng AI.</span>
 </div>
 )}

 {/* Alert Banner */}
 {topAlert && (
 <div className="rounded-xl p-4 bg-red-500/5 border border-red-500/20">
 <div className="flex items-center gap-3">
 <AlertTriangle size={18} className="text-red-400" />
 <div>
 <p className="text-white font-bold text-sm">⚠️ {topAlert.competitor_name} vừa publish bài về &quot;{topAlert.matched_cluster}&quot;</p>
 <p className="text-[10px] text-gray-500">→ {topAlert.word_count?.toLocaleString()} từ • {topAlert.alert_priority} priority</p>
 </div>
 <button onClick={() => handleCounterNow(topAlert)} className="ml-auto text-[10px] bg-red-500/10 text-red-400 border border-red-500/30 px-3 py-1.5 rounded-lg hover:bg-red-500/20 transition-colors">Counter Now</button>
 </div>
 </div>
 )}

 {loading ? (
 <div className="flex items-center justify-center py-12 text-gray-500 text-sm gap-2"><Loader2 size={16} className="animate-spin" />Đang tải dữ liệu...</div>
 ) : detections.length === 0 ? (
 <div className="text-center py-12 text-gray-600 text-sm">
 <Radar size={32} className="mx-auto mb-3 opacity-30" />
 <p>Chưa có dữ liệu. Thêm domain đối thủ và bấm <strong>Scan Competitors</strong></p>
 </div>
 ) : (
 detections.map((d: any, i: number) => (
 <div key={i} className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <div className="flex items-start justify-between mb-3">
 <div>
 <div className="flex items-center gap-2 mb-1">
 <Globe size={12} className="text-gray-600" />
 <span className="text-white font-bold text-sm">{d.competitor_name || d.competitor_domain}</span>
 <span className="text-[9px] text-gray-600">{d.competitor_domain}</span>
 <span className={`text-[9px] px-1.5 py-0.5 rounded border ${priorityColor[d.alert_priority] || priorityColor.medium}`}>{d.alert_priority}</span>
 </div>
 {/* Title + Link */}
 <div className="flex items-center gap-2 mb-1">
 {d.content_url ? (
 <a href={d.content_url} target="_blank" rel="noopener noreferrer"
 className="text-gray-300 text-xs hover:text-rose-400 transition-colors flex items-center gap-1 group">
 {d.content_title}
 <ExternalLink size={10} className="text-gray-600 group-hover:text-rose-400 shrink-0" />
 </a>
 ) : (
 <p className="text-gray-300 text-xs">{d.content_title}</p>
 )}
 </div>
 <div className="flex gap-2 mt-1 text-[9px] text-gray-500 flex-wrap">
 {d.matched_cluster && <span className="bg-rose-500/10 text-rose-400 px-1.5 py-0.5 rounded">{d.matched_cluster}</span>}
 {d.word_count > 0 && <span>{d.word_count.toLocaleString()} từ</span>}
 {d.matched_keyword && <span>KW: {d.matched_keyword}</span>}
 {/* Published time */}
 {d.published_at && (
 <span className="flex items-center gap-0.5 text-gray-500">
 <Clock size={8} />
 <span title={new Date(d.published_at).toLocaleString("vi-VN")}>Published: {timeAgo(d.published_at)}</span>
 </span>
 )}
 {d.detected_at && (
 <span className="flex items-center gap-0.5 text-gray-500">
 <Eye size={8} />
 <span title={new Date(d.detected_at).toLocaleString("vi-VN")}>Detected: {timeAgo(d.detected_at)}</span>
 </span>
 )}
 </div>
 </div>
 </div>
 <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 mt-3">
 <div className="bg-emerald-500/5 border border-emerald-500/10 rounded-lg p-2.5">
 <p className="text-[10px] text-emerald-400 font-bold mb-1">✅ Điểm mạnh</p>
 {(d.strengths || []).map((s: string, j: number) => <p key={j} className="text-[9px] text-gray-400">• {s}</p>)}
 </div>
 <div className="bg-red-500/5 border border-red-500/10 rounded-lg p-2.5">
 <p className="text-[10px] text-red-400 font-bold mb-1">❌ Điểm yếu</p>
 {(d.weaknesses || []).map((w: string, j: number) => <p key={j} className="text-[9px] text-gray-400">• {w}</p>)}
 </div>
 <div className="bg-cyan-500/5 border border-cyan-500/10 rounded-lg p-2.5">
 <p className="text-[10px] text-cyan-400 font-bold mb-1">💡 Gap Opportunity</p>
 {(d.gap_opportunities || []).map((g: string, j: number) => <p key={j} className="text-[9px] text-gray-400">• {g}</p>)}
 </div>
 </div>
 </div>
 ))
 )}
 </div>
 );
}


/* ════════════════════════════════════════════════════════════
 14B — SERP Share of Voice Tracker (LIVE)
 ════════════════════════════════════════════════════════════ */

function SOVTab({ workspaceId }: { workspaceId: number }) {
 const [data, setData] = useState<any>(null);
 const [loading, setLoading] = useState(false);
 const [msg, setMsg] = useState<string | null>(null);
 const [showKeywords, setShowKeywords] = useState(false);

 const loadLatest = useCallback(async () => {
 setLoading(true);
 try {
 const res = await fetch(`${API}/api/v1/competitive-intel/sov/history?workspace_id=${workspaceId}`);
 if (res.ok) {
 const list = await res.json();
 if (list.length > 0) setData(list[0]);
 }
 } catch { /* ignore */ }
 setLoading(false);
 }, [workspaceId]);

 useEffect(() => { loadLatest(); }, [loadLatest]);

 const calculate = async () => {
 setLoading(true);
 setMsg(null);
 try {
 const res = await fetch(`${API}/api/v1/competitive-intel/sov/calculate`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ workspace_id: workspaceId, period: "" }),
 });
 const result = await res.json();
 setData(result);
 } catch (e: any) {
 setMsg(`❌ ${e.message}`);
 }
 setLoading(false);
 };

 if (loading) return <div className="flex items-center justify-center py-16 text-gray-500 text-sm gap-2"><Loader2 size={16} className="animate-spin" />Đang tính Share of Voice...</div>;
 if (!data) return (
 <div className="text-center py-16 text-gray-600 text-sm">
 {msg || "Chưa có dữ liệu SOV."}
 <div className="mt-3">
 <button onClick={calculate} className="text-xs bg-violet-500/10 text-violet-400 border border-violet-500/30 px-3 py-1.5 rounded-lg flex items-center gap-1.5 hover:bg-violet-500/20 mx-auto">
 <RefreshCw size={10} />Tính SOV ngay
 </button>
 </div>
 </div>
 );

 const sovData = [
 { name: "You", percent: data.your_sov_percent || 0, color: "#6366f1", keywords: data.your_rankings || 0 },
 ...(data.competitors || []).map((c: any) => ({
 name: c.name, percent: c.sov_percent, color: c.name === "Ahrefs" ? "#f43f5e" : c.name === "SEMrush" ? "#06b6d4" : c.name === "Moz" ? "#22c55e" : "#374151", keywords: c.rankings
 })),
 { name: "Others", percent: Math.max(0, 100 - (data.your_sov_percent || 0) - ((data.competitors || []).reduce((a: number, b: any) => a + (b.sov_percent || 0), 0))), color: "#374151", keywords: 0 },
 ];
 const total = sovData.reduce((a, b) => a + b.percent, 0) || 1;

 return (
 <div className="space-y-5">
 <div className="flex flex-wrap gap-y-2 justify-between items-center">
 {/* Keyword source info */}
 <div className="flex items-center gap-2 text-[10px] text-gray-500 min-w-0">
 <Info size={10} className="text-gray-600 shrink-0" />
 <span>
 Domain: <span className="text-gray-300">{data.our_domain || "matbao.in"}</span>
 {" • "}Nguồn keywords: <span className={data.keyword_source === "rank_tracker" ? "text-emerald-400" : "text-amber-400"}>
 {data.keyword_source === "rank_tracker" ? "Rank Tracker" : "Default (20 KWs)"}
 </span>
 {" • "}Đối thủ: <span className={data.competitor_source === "configured" ? "text-emerald-400" : "text-amber-400"}>
 {data.competitor_source === "configured"
 ? `Competitor Radar (${(data.competitors_used || []).length})`
 : "Mặc định — chưa cấu hình Competitor Radar"}
 </span>
 </span>
 </div>
 <button onClick={calculate} className="text-xs bg-violet-500/10 text-violet-400 border border-violet-500/30 px-3 py-1.5 rounded-lg flex items-center gap-1.5 hover:bg-violet-500/20 shrink-0 whitespace-nowrap">
 <RefreshCw size={10} />Recalculate
 </button>
 </div>

 <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
 {/* Pie Chart Visual */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <h3 className="text-white font-bold text-sm mb-4 flex items-center gap-2"><PieChart size={14} className="text-violet-400" />Thị Phần SERP — {data.total_keywords || 0} Keywords</h3>
 <div className="flex rounded-full overflow-hidden h-6 mb-4">
 {sovData.map((s, i) => (
 <div key={i} className="h-full transition-all" style={{width: `${(s.percent / total) * 100}%`, backgroundColor: s.color}} title={`${s.name}: ${s.percent}%`} />
 ))}
 </div>
 <div className="space-y-2">
 {sovData.map((s, i) => (
 <div key={i} className="flex items-center justify-between">
 <div className="flex items-center gap-2">
 <div className="w-3 h-3 rounded" style={{backgroundColor: s.color}} />
 <span className="text-xs text-gray-300">{s.name}</span>
 </div>
 <div className="flex items-center gap-3">
 <span className="text-xs text-gray-500">{s.keywords} KWs</span>
 <span className="text-xs font-bold text-white">{s.percent}%</span>
 </div>
 </div>
 ))}
 </div>
 <div className="mt-4 p-3 bg-emerald-500/5 border border-emerald-500/10 rounded-lg">
 <p className="text-[10px] text-emerald-400 font-bold">📈 SOV Trend: {data.sov_change > 0 ? '+' : ''}{data.sov_change || 0}% vs tháng trước</p>
 <p className="text-[9px] text-gray-500">{data.trend === "rising" || data.trend_direction === "rising" ? "Bạn đang TĂNG thị phần — tiếp tục!" : data.trend === "declining" || data.trend_direction === "declining" ? "⚠️ Thị phần đang GIẢM" : "Thị phần ổn định"}</p>
 </div>
 </div>

 {/* Keyword Battle */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <div className="flex items-center justify-between mb-4">
 <h3 className="text-white font-bold text-sm flex items-center gap-2"><BarChart3 size={14} className="text-cyan-400" />Keyword Battle Map</h3>
 <button onClick={() => setShowKeywords(!showKeywords)}
 className="text-[9px] text-gray-500 hover:text-gray-300 flex items-center gap-1">
 <Info size={9} />{showKeywords ? "Ẩn danh sách KWs" : "Xem danh sách KWs so sánh"}
 </button>
 </div>

 {/* Show keywords list toggle */}
 {showKeywords && (data.keyword_breakdown || data.keywords_used) && (
 <div className="mb-3 p-2.5 bg-violet-500/5 border border-violet-500/10 rounded-lg">
 <p className="text-[9px] text-violet-400 font-bold mb-1">📋 Keywords đang so sánh ({(data.keyword_breakdown || data.keywords_used || []).length}):</p>
 <div className="flex flex-wrap gap-1">
 {(data.keywords_used || (data.keyword_breakdown || []).map((k: any) => k.keyword)).map((kw: string, i: number) => (
 <span key={i} className="text-[8px] bg-gray-800 text-gray-400 px-1.5 py-0.5 rounded">{kw}</span>
 ))}
 </div>
 </div>
 )}

 <table className="w-full text-xs">
 <thead><tr className="text-gray-500 border-b border-gray-800">
 <th className="p-2 text-left">Keyword</th>
 <th className="p-2 text-center" style={{color: "#6366f1"}}>You</th>
 {(data.competitors || []).map((c: any, i: number) => (
 <th key={i} className="p-2 text-center" style={{color: i === 0 ? "#f43f5e" : i === 1 ? "#06b6d4" : "#22c55e"}}>{c.name}</th>
 ))}
 </tr></thead>
 <tbody>{(data.keyword_breakdown || []).map((k: any, i: number) => (
 <tr key={i} className="border-b border-gray-800/50">
 <td className="p-2 text-gray-300">{k.keyword}</td>
 <td className="p-2 text-center"><span className={`font-bold ${k.your_rank <= 3 ? "text-emerald-400" : k.your_rank <= 5 ? "text-amber-400" : "text-gray-500"}`}>#{k.your_rank}</span></td>
 {(data.competitors || []).map((c: any, ci: number) => {
 const cName = c.name?.toLowerCase()?.replace(/ /g, "_");
 const rank = k[cName] || 0;
 return <td key={ci} className="p-2 text-center"><span className={`${rank <= 3 ? "text-emerald-400" : "text-gray-500"}`}>#{rank}</span></td>;
 })}
 </tr>
 ))}</tbody>
 </table>
 </div>
 </div>
 </div>
 );
}


/* ════════════════════════════════════════════════════════════
 14C — Predictive Keyword Trends (LIVE)
 ════════════════════════════════════════════════════════════ */

function TrendsTab({ workspaceId }: { workspaceId: number }) {
 const [trends, setTrends] = useState<any[]>([]);
 const [loading, setLoading] = useState(false);
 const [scanning, setScanning] = useState(false);
 const [msg, setMsg] = useState<string | null>(null);
 const [trendsMeta, setTrendsMeta] = useState<any>(null);

 const loadTrends = useCallback(async () => {
 setLoading(true);
 try {
 const res = await fetch(`${API}/api/v1/competitive-intel/trends/list?workspace_id=${workspaceId}`);
 if (res.ok) setTrends(await res.json());
 } catch { /* ignore */ }
 setLoading(false);
 }, [workspaceId]);

 useEffect(() => { loadTrends(); }, [loadTrends]);

 const handleScan = async () => {
 setScanning(true);
 setMsg(null);
 try {
 const res = await fetch(`${API}/api/v1/competitive-intel/trends/scan`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ workspace_id: workspaceId, keywords: [] }),
 });
 const data = await res.json();
 setTrendsMeta(data);
 setMsg(`✅ Phát hiện ${data.trending_count || 0} keywords đang trending!`);
 await loadTrends();
 } catch (e: any) {
 setMsg(`❌ ${e.message}`);
 }
 setScanning(false);
 };

 const handleCreateContent = async (keyword: string) => {
 try {
 const res = await fetch(`${API}/api/v1/content-planner/items?workspace_id=${workspaceId}`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 title: `[Trending] ${keyword}`,
 primary_keyword: keyword,
 content_type: "blog_post",
 status: "idea",
 priority: "high",
 notes: "Auto-created from Keyword Trends — trending keyword detected",
 }),
 });
 if (res.ok) {
 setMsg(`✅ Đã tạo content plan cho "${keyword}"!`);
 } else {
 setMsg(`⚠️ Không thể tạo content plan: ${res.statusText}`);
 }
 } catch (e: any) {
 setMsg(`❌ ${e.message}`);
 }
 };

 const topBreakout = trends.find(t => t.trend_direction === "breakout");

 return (
 <div className="space-y-5">
 {/* Breakout Alert */}
 {topBreakout && (
 <div className="rounded-xl p-4 bg-cyan-500/5 border border-cyan-500/20">
 <div className="flex items-center gap-3">
 <Zap size={18} className="text-cyan-400" />
 <div>
 <p className="text-white font-bold text-sm">🚀 BREAKOUT: &quot;{topBreakout.keyword}&quot; — +{topBreakout.volume_change_pct}% volume</p>
 <p className="text-[10px] text-gray-500">Google Trends: {topBreakout.google_trends_score}/100 • KD: {topBreakout.current_kd} → {topBreakout.predicted_kd_30d} • Window: {topBreakout.opportunity_window}</p>
 </div>
 <button onClick={() => handleCreateContent(topBreakout.keyword)}
 className="ml-auto text-[10px] bg-cyan-500/10 text-cyan-400 border border-cyan-500/30 px-3 py-1.5 rounded-lg hover:bg-cyan-500/20 transition-colors">Create Content</button>
 </div>
 </div>
 )}

 {msg && <div className="p-2.5 rounded-lg text-xs bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">{msg}</div>}

 {/* Data source info */}
 <div className="flex items-center gap-2 text-[10px] text-gray-500 bg-[#1A1D21] border border-gray-800 rounded-lg px-3 py-2">
 <Info size={10} className="text-gray-600 shrink-0" />
 <span>
 Nguồn: <span className={trendsMeta?.keyword_source === "rank_tracker" ? "text-emerald-400" : "text-amber-400"}>
 {trendsMeta?.keyword_source === "rank_tracker" ? "Rank Tracker" : trendsMeta?.keyword_source === "custom" ? "Custom" : "Default keywords"}
 </span>
 {" • "}Google Trends API (3 tháng gần nhất)
 {trendsMeta?.keywords_scanned && <> • {trendsMeta.keywords_scanned.length} keywords quét</>}
 </span>
 </div>

 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 <div className="p-4 border-b border-gray-800 flex flex-wrap gap-y-2 items-center justify-between">
 <h3 className="text-white font-bold text-sm flex items-center gap-2 min-w-0"><TrendingUp size={14} className="text-cyan-400 shrink-0" />Trending Keywords — Rising Before Competition</h3>
 <button onClick={handleScan} disabled={scanning}
 className="text-[10px] bg-cyan-500/10 text-cyan-400 px-2 py-1 rounded-lg flex items-center gap-1 hover:bg-cyan-500/20 disabled:opacity-50 shrink-0 whitespace-nowrap">
 {scanning ? <Loader2 size={9} className="animate-spin" /> : <RefreshCw size={9} />}Scan Trends
 </button>
 </div>
 {loading ? (
 <div className="flex items-center justify-center py-12 text-gray-500 text-sm gap-2"><Loader2 size={16} className="animate-spin" />Loading...</div>
 ) : trends.length === 0 ? (
 <div className="text-center py-12 text-gray-600 text-sm">Chưa có dữ liệu. Bấm <strong>Scan Trends</strong></div>
 ) : (
 <>
 <MetricLegend
 keys={["ci_volume_est", "ci_gtrends", "kw_kd", "ci_window"]}
 label="Volume ở bảng này là ƯỚC TÍNH từ Google Trends — bấm xem rõ"
 />
 <table className="w-full text-xs">
 <thead><tr className="text-gray-500 border-b border-gray-800">
 <th className="p-3 text-left">Keyword</th>
 <th className="p-3">Cluster</th>
 <th className="p-3 cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("ci_volume_est")}>Volume</th>
 <th className="p-3">Change</th>
 <th className="p-3 cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("ci_gtrends")}>G.Trends</th>
 <th className="p-3 cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("kw_kd")}>KD Now → 30d</th>
 <th className="p-3 cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("ci_window")}>Window</th>
 <th className="p-3">Action</th>
 </tr></thead>
 <tbody>{trends.map((t: any, i: number) => (
 <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/20">
 <td className="p-3">
 <span className="text-white font-medium">{t.keyword}</span>
 {t.trend_direction === "breakout" && <span className="text-[8px] bg-red-500/10 text-red-400 px-1 py-0.5 rounded ml-1">🔥 BREAKOUT</span>}
 </td>
 <td className="p-3 text-center"><span className="text-[9px] bg-violet-500/10 text-violet-400 px-1.5 py-0.5 rounded">{t.cluster || "—"}</span></td>
 <td className="p-3 text-center"><span className="text-gray-400">{(t.current_volume || 0).toLocaleString()}</span><br /><span className="text-[9px] text-gray-600">từ {(t.previous_volume || 0).toLocaleString()}</span></td>
 <td className="p-3 text-center">
 <span className={`font-bold flex items-center justify-center gap-0.5 ${t.volume_change_pct >= 0 ? "text-emerald-400" : "text-red-400"}`}>
 {t.volume_change_pct >= 0 ? <ArrowUp size={10} /> : <ArrowDown size={10} />}
 {t.volume_change_pct >= 0 ? "+" : ""}{t.volume_change_pct}%
 </span>
 </td>
 <td className="p-3 text-center">
 <div className="w-full bg-gray-800 rounded-full h-1.5 inline-block" style={{width: "40px"}}>
 <div className="h-1.5 rounded-full bg-cyan-500" style={{width: `${t.google_trends_score || 0}%`}} />
 </div>
 <span className="text-[9px] text-gray-500 ml-1">{t.google_trends_score}</span>
 </td>
 <td className="p-3 text-center"><span className="text-emerald-400">{t.current_kd}</span><span className="text-gray-600 mx-1">→</span><span className="text-red-400">{t.predicted_kd_30d}</span></td>
 <td className="p-3 text-center"><span className="text-[9px] bg-amber-500/10 text-amber-400 px-1.5 py-0.5 rounded"><Clock size={8} className="inline mr-0.5" />{t.opportunity_window}</span></td>
 <td className="p-3 text-center">
 <button onClick={() => handleCreateContent(t.keyword)}
 className="text-[10px] text-cyan-400 hover:text-cyan-300 flex items-center gap-0.5 mx-auto" title="Tạo Content Plan">
 <Calendar size={10} />
 <span className="hidden sm:inline">Plan</span>
 </button>
 </td>
 </tr>
 ))}</tbody>
 </table>
 </>
 )}
 </div>
 </div>
 );
}


/* ════════════════════════════════════════════════════════════
 14D — Content Gap Auto-Queue (LIVE)
 ════════════════════════════════════════════════════════════ */

function GapsTab({ workspaceId }: { workspaceId: number }) {
 const [gaps, setGaps] = useState<any[]>([]);
 const [loading, setLoading] = useState(false);
 const [scanning, setScanning] = useState(false);
 const [queuingAll, setQueuingAll] = useState(false);
 const [msg, setMsg] = useState<string | null>(null);

 const loadGaps = useCallback(async () => {
 setLoading(true);
 try {
 const res = await fetch(`${API}/api/v1/competitive-intel/gaps/list?workspace_id=${workspaceId}`);
 if (res.ok) setGaps(await res.json());
 } catch { /* ignore */ }
 setLoading(false);
 }, [workspaceId]);

 useEffect(() => { loadGaps(); }, [loadGaps]);

 const handleScan = async () => {
 setScanning(true);
 setMsg(null);
 try {
 const res = await fetch(`${API}/api/v1/competitive-intel/gaps/find`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ workspace_id: workspaceId, competitor_domain: "" }),
 });
 const data = await res.json();
 // "Quét xong, không có cơ hội nào" và "không quét được gì" cùng ra 0 gaps —
 // phải nói rõ cái nào, nếu không người dùng tưởng website mình đã kín cơ hội.
 if (data.error) {
 setMsg(`❌ ${data.error}`);
 } else if (data.keywords_failed > 0) {
 setMsg(
 `⚠️ Phát hiện ${data.gaps_found || 0} content gaps — nhưng ${data.keywords_failed}/` +
 `${data.keywords_total} từ khoá không tra được SERP, nên kết quả chưa đầy đủ.`,
 );
 } else {
 // Tên nguồn đã tra SERP — để biết app đang chạy bằng gì, nhất là khi
 // nguồn nội bộ chết và phải rơi sang nguồn trả tiền.
 const srcs = Object.entries(data.serp_providers || {})
 .map(([k, v]) => `${SERP_PROVIDER_LABEL[k] || k}: ${v}`)
 .join(" · ");
 setMsg(
 `✅ Phát hiện ${data.gaps_found || 0} content gaps trên ${data.keywords_total ?? "?"} từ khoá.` +
 (srcs ? ` Nguồn tra SERP — ${srcs}.` : "") +
 (data.volume_source === "unavailable"
 ? " Lượt tìm & độ khó chưa lấy được từ DataForSEO — các cột đó sẽ trống."
 : ""),
 );
 }
 await loadGaps();
 } catch (e: any) {
 setMsg(`❌ ${e.message}`);
 }
 setScanning(false);
 };

 const handleQueue = async (gapId: number) => {
 try {
 const res = await fetch(`${API}/api/v1/competitive-intel/gaps/queue`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ gap_id: gapId }),
 });
 if (res.ok) {
 setMsg(`✅ Đã queue gap vào Calendar!`);
 }
 await loadGaps();
 } catch { /* ignore */ }
 };

 const handleQueueAll = async () => {
 const discoveredGaps = gaps.filter(g => g.status === "discovered");
 if (discoveredGaps.length === 0) {
 setMsg("⚠️ Không có gap nào ở trạng thái Discovered để queue.");
 return;
 }
 setQueuingAll(true);
 setMsg(null);
 let queued = 0;
 for (const gap of discoveredGaps) {
 try {
 await fetch(`${API}/api/v1/competitive-intel/gaps/queue`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ gap_id: gap.id }),
 });
 queued++;
 } catch { /* continue */ }
 }
 setMsg(`✅ Đã queue ${queued}/${discoveredGaps.length} gaps vào Calendar!`);
 await loadGaps();
 setQueuingAll(false);
 };

 const statusCfg: Record<string, {label: string; color: string}> = {
 discovered: { label: "Discovered", color: "amber" },
 queued: { label: "Queued", color: "blue" },
 in_progress: { label: "Writing", color: "violet" },
 published: { label: "Published", color: "emerald" },
 ignored: { label: "Ignored", color: "gray" },
 };

 // Hàng chưa lấy được lượt tìm thật có traffic_potential = null. Cộng thẳng
 // thì `null || 0` biến thành 0 và tổng bị thiếu mà vẫn trông như số đủ —
 // nên đếm riêng rồi nói rõ trên thẻ.
 const missingVolume = gaps.filter(g => g.traffic_potential == null).length;
 const stats = {
 total: gaps.length,
 queued: gaps.filter(g => g.status === "queued").length,
 inProgress: gaps.filter(g => g.status === "in_progress").length,
 trafficPotential: gaps.reduce((a, g) => a + (g.traffic_potential ?? 0), 0),
 };

 return (
 <div className="space-y-5">
 {/* Stats */}
 <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
 {[
 { label: "Gaps Found", value: String(stats.total), color: "amber" },
 { label: "Queued to Calendar", value: String(stats.queued), color: "blue" },
 { label: "In Progress", value: String(stats.inProgress), color: "violet" },
 {
 label: "Total Traffic Potential",
 // Có hàng thiếu dữ liệu thì tổng này CHƯA ĐỦ — thêm dấu ≥ và nói rõ
 // bên dưới, thay vì in một con số trông như đã cộng hết.
 value: (missingVolume > 0 ? "≥ " : "") + (stats.trafficPotential >= 1000 ? `${(stats.trafficPotential / 1000).toFixed(1)}K` : String(stats.trafficPotential)),
 color: "emerald",
 note: missingVolume > 0 ? `${missingVolume} từ khoá chưa có lượt tìm` : "",
 },
 ].map((s: { label: string; value: string; color: string; note?: string }, i: number) => (
 <div key={i} className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3 text-center">
 <p className={`text-xl font-bold text-${s.color}-400`}>{s.value}</p>
 <p className="text-[10px] text-gray-500">{s.label}</p>
 {s.note && <p className="text-[9px] text-amber-500/80 mt-0.5">{s.note}</p>}
 </div>
 ))}
 </div>

 {msg && <div className="p-2.5 rounded-lg text-xs bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">{msg}</div>}

 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 <div className="p-4 border-b border-gray-800 flex flex-wrap gap-y-2 items-center justify-between">
 <h3 className="text-white font-bold text-sm flex items-center gap-2 min-w-0"><Target size={14} className="text-amber-400 shrink-0" />Content Gaps — Competitor có, bạn chưa có</h3>
 <div className="flex gap-2 flex-wrap shrink-0">
 <button onClick={handleQueueAll} disabled={queuingAll || gaps.filter(g => g.status === "discovered").length === 0}
 className="text-[10px] bg-blue-500/10 text-blue-400 px-2 py-1 rounded-lg flex items-center gap-1 hover:bg-blue-500/20 disabled:opacity-50 transition-colors whitespace-nowrap">
 {queuingAll ? <Loader2 size={9} className="animate-spin" /> : <Calendar size={9} />}
 Queue All ({gaps.filter(g => g.status === "discovered").length})
 </button>
 <button onClick={handleScan} disabled={scanning}
 className="text-[10px] bg-amber-500/10 text-amber-400 px-2 py-1 rounded-lg flex items-center gap-1 hover:bg-amber-500/20 disabled:opacity-50 whitespace-nowrap">
 {scanning ? <Loader2 size={9} className="animate-spin" /> : <Search size={9} />}Scan Gaps
 </button>
 </div>
 </div>
 {loading ? (
 <div className="flex items-center justify-center py-12 text-gray-500 text-sm gap-2"><Loader2 size={16} className="animate-spin" />Loading...</div>
 ) : gaps.length === 0 ? (
 <div className="text-center py-12 text-gray-600 text-sm">Chưa có dữ liệu. Bấm <strong>Scan Gaps</strong></div>
 ) : (
 <>
 <MetricLegend
 keys={["ci_kd", "ci_ranks", "ci_traffic_potential", "ci_priority", "ci_data_source"]}
 label="Các cột này nghĩa là gì? (dấu — nghĩa là chưa lấy được số thật)"
 />
 <table className="w-full text-xs">
 <thead><tr className="text-gray-500 border-b border-gray-800">
 <th className="p-3 text-left">Keyword</th>
 <th className="p-3">Volume</th>
 <th className="p-3 cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("ci_kd")}>KD</th>
 <th className="p-3">Competitor</th>
 <th className="p-3 cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("ci_ranks")}>Their Rank</th>
 <th className="p-3 cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("ci_ranks")}>Your Rank</th>
 <th className="p-3 cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("ci_traffic_potential")}>Traffic Potential</th>
 <th className="p-3 cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("ci_priority")}>Priority</th>
 <th className="p-3">Status</th>
 <th className="p-3">Action</th>
 </tr></thead>
 <tbody>{gaps.map((g: any, i: number) => {
 const sc = statusCfg[g.status] || statusCfg.discovered;
 return (
 <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/20">
 <td className="p-3"><span className="text-white font-medium">{g.keyword}</span></td>
 <td className="p-3 text-center text-gray-400">
 {g.search_volume == null
 ? <span className="text-gray-600" title="Chưa lấy được lượt tìm thật từ DataForSEO">—</span>
 : g.search_volume.toLocaleString("vi-VN")}
 </td>
 <td className="p-3 text-center">
 {g.keyword_difficulty == null
 ? <span className="text-gray-600" title="Chưa lấy được độ khó thật từ DataForSEO">—</span>
 : <span className={`font-bold ${g.keyword_difficulty <= 30 ? "text-emerald-400" : g.keyword_difficulty <= 50 ? "text-amber-400" : "text-red-400"}`}>{g.keyword_difficulty}</span>}
 </td>
 <td className="p-3 text-center">
 {g.competitor_url ? (
 <a href={g.competitor_url} target="_blank" rel="noopener noreferrer"
 className="text-[10px] text-gray-400 hover:text-cyan-400 flex items-center gap-1 justify-center group">
 {g.competitor_domain}
 <ExternalLink size={8} className="text-gray-600 group-hover:text-cyan-400" />
 </a>
 ) : (
 <span className="text-[10px] text-gray-400">{g.competitor_domain}</span>
 )}
 </td>
 <td className="p-3 text-center text-emerald-400 font-bold">#{g.competitor_rank}</td>
 <td className="p-3 text-center">{(g.your_rank || 0) === 0 ? <span className="text-red-400">—</span> : <span className="text-amber-400">#{g.your_rank}</span>}</td>
 <td className="p-3 text-center text-cyan-400">
 {g.traffic_potential == null
 ? <span className="text-gray-600" title="Không có lượt tìm thật nên app không ước tính">—</span>
 : g.traffic_potential.toLocaleString("vi-VN")}
 </td>
 <td className="p-3 text-center">
 <div className="w-full bg-gray-800 rounded-full h-1.5 inline-block" style={{width: "40px"}}>
 <div className={`h-1.5 rounded-full ${(g.priority_score || 0) >= 85 ? "bg-emerald-500" : (g.priority_score || 0) >= 70 ? "bg-amber-500" : "bg-gray-500"}`} style={{width: `${g.priority_score || 0}%`}} />
 </div>
 <span className="text-[9px] text-gray-500 ml-1">{g.priority_score}</span>
 </td>
 <td className="p-3 text-center"><span className={`text-[9px] px-1.5 py-0.5 rounded bg-${sc.color}-500/10 text-${sc.color}-400`}>{sc.label}</span></td>
 <td className="p-3 text-center">
 {g.status === "discovered" && (
 <button onClick={() => handleQueue(g.id)} className="text-[10px] text-blue-400 hover:text-blue-300 flex items-center gap-0.5 mx-auto" title="Queue to Calendar">
 <Plus size={10} />
 <span className="hidden sm:inline">Queue</span>
 </button>
 )}
 {g.status === "queued" && <span className="text-[9px] text-blue-400 flex items-center gap-0.5 justify-center"><CheckCircle2 size={10} /> Queued</span>}
 {g.status === "in_progress" && <span className="text-[9px] text-violet-400"><Sparkles size={10} /></span>}
 </td>
 </tr>
 );
 })}</tbody>
 </table>
 </>
 )}
 </div>
 </div>
 );
}
