"use client";

import React, { useState, useEffect, useCallback, useRef } from "react";
import {
 Anchor, Search, Mail, BarChart3, Gauge, ShieldAlert, Users,
 Globe, Clock, FileText, Copy, Send, Sparkles, Loader2, Link2, Plus, 
 Eye, MessageSquare, Trophy, AlertTriangle, TrendingUp, XCircle, LayoutDashboard, Settings, Star
} from "lucide-react";
import { WorkspaceSwitcher } from "@/components/WorkspaceSwitcher";

import DashboardTab from "./components/DashboardTab";
import BacklinksTab from "./components/BacklinksTab";
import OutreachTabComponent from "./components/OutreachTab";
import BrokenLinksTab from "./components/BrokenLinksTab";
import CompetitorTab from "./components/CompetitorTab";
import { MetricLegend } from "@/components/MetricLegend";
import { glossaryTitle } from "@/lib/metric-glossary";

import CatalogTab from "@/components/backlink-catalog/CatalogTab";

import { useWorkspaceStore } from "@/store/workspaceStore";
import { DashboardRequest, operationalWorkspaceId } from "@/lib/linkBuildingStability";

type Tab = "catalog" | "dashboard" | "backlinks" | "prospects" | "outreach" | "broken_links" | "competitor" | "velocity";

const tab_cfg: Record<Tab, { label: string; icon: React.ReactNode; color: string }> = {
 catalog: { label: "Catalog cơ hội", icon: <FileText size={14} />, color: "emerald" },
 dashboard: { label: "Dashboard", icon: <LayoutDashboard size={14} />, color: "blue" },
 backlinks: { label: "Backlinks", icon: <Link2 size={14} />, color: "emerald" },
 prospects: { label: "Link Prospects", icon: <Search size={14} />, color: "violet" },
 outreach: { label: "Outreach Campaign", icon: <Mail size={14} />, color: "cyan" },
 broken_links: { label: "Broken Links", icon: <ShieldAlert size={14} />, color: "red" },
 competitor: { label: "Competitor Gap", icon: <Users size={14} />, color: "indigo" },
 velocity: { label: "Risk Monitor", icon: <Gauge size={14} />, color: "amber" },
};

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

export default function LinkBuildingPage() {
 const [activeTab, setActiveTab] = useState<Tab>("dashboard");
 const [dashboardState, setDashboardState] = useState<{ id: number; data: any; failed: boolean; loading: boolean } | null>(null);
 const request = useRef(new DashboardRequest());
 const activeId = useWorkspaceStore(s => s.activeWorkspaceId);
 const workspaces = useWorkspaceStore(s => s.availableWorkspaces);
 const loaded = useWorkspaceStore(s => s.loaded);
 const setWorkspaceId = useWorkspaceStore(s => s.setWorkspace);
 const workspaceId = operationalWorkspaceId(workspaces, activeId, loaded);
 const currentDashboard = dashboardState?.id === workspaceId ? dashboardState : null;
 const dashboard = currentDashboard?.data ?? null;
 const loading = currentDashboard?.loading ?? workspaceId !== null;
 const dashboardError = currentDashboard?.failed ?? false;
 
 // Schedule Modal
 const [showSchedule, setShowSchedule] = useState(false);
 const [scheduleCfg, setScheduleCfg] = useState({ weekly_enabled: true, daily_vip: true });
 const [savingSchedule, setSavingSchedule] = useState(false);

 const fetchDashboard = useCallback(async () => {
 if (workspaceId === null || useWorkspaceStore.getState().activeWorkspaceId !== workspaceId) return;
 const id = workspaceId;
 await request.current.load(`${API}/api/v1/link-building/analytics?workspace_id=${id}`, (data, failed) => {
 setDashboardState({ id, data, failed, loading: data === null && !failed });
 });
 }, [workspaceId]);

 useEffect(() => {
 const pending = request.current;
 if (workspaceId !== null) void fetchDashboard();
 return () => pending.cancel();
 }, [fetchDashboard, workspaceId]);

 return (
 <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-3 md:p-6">
 {/* ── HEADER ── */}
 <div className="flex items-center justify-between gap-3 mb-6">
 <div className="min-w-0">
 <h1 className="text-xl md:text-2xl font-bold text-white flex items-center gap-3">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-blue-500 to-cyan-500 flex items-center justify-center shrink-0">
 <Anchor size={20} className="text-white" />
 </div>
 Link Building Automation
 <span className="text-xs bg-blue-500/10 text-blue-400 border border-blue-500/30 px-2 py-0.5 rounded-full whitespace-nowrap">Module 12</span>
 </h1>
 <p className="text-gray-500 mt-1 text-sm tracking-wide">
 Theo dõi backlinks, outreach pipeline & link risk monitoring.
 </p>
 </div>
 <div className="flex gap-2 overflow-x-auto pb-1 shrink min-w-0">
 <button disabled={workspaceId === null} onClick={() => setShowSchedule(true)} className="flex items-center gap-2 bg-[#1A1D21] border border-gray-700 text-sm text-gray-300 px-3 py-2 rounded-lg hover:bg-gray-800 transition-colors shrink-0 whitespace-nowrap">
 <Settings size={16} className="text-gray-400" />
 Cấu hình quét
 </button>
 <div className="shrink-0">
 <WorkspaceSwitcher value={workspaceId ?? 0} onChange={setWorkspaceId} />
 </div>
 </div>
 </div>

 {dashboardError && <div role="alert" className="mb-4 text-red-400">Không tải được thống kê website. <button onClick={fetchDashboard}>Thử lại</button></div>}

 {/* ── KPI BAR (always visible) ── */}
 {dashboard && dashboard.overview && (
 <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
 <KpiCard
 label="Active Backlinks"
 value={dashboard.overview.total_active.toLocaleString()}
 sub={`${dashboard.overview.referring_domains} domains`}
 color="emerald" icon="✅"
 />
 <KpiCard
 label="Avg DR"
 value={dashboard.overview.avg_dr.toString()}
 sub={`${dashboard.overview.dofollow} dofollow`}
 color="blue" icon="⭐"
 />
 <KpiCard
 label="Link Mất"
 value={dashboard.overview.total_lost.toString()}
 sub="Bị remove"
 color="red" icon="📉"
 />
 <KpiCard
 label="Broken Links"
 value={dashboard.broken_links_count?.toString() || "0"}
 sub="Cần fix"
 color={dashboard.broken_links_count > 0 ? "orange" : "emerald"}
 icon={dashboard.broken_links_count > 0 ? "🔴" : "✅"}
 />
 </div>
 )}

 {/* ── TABS ── */}
 <div className="flex items-center gap-2 mb-6 border-b border-gray-800 pb-3 overflow-x-auto">
 {(Object.keys(tab_cfg) as Tab[]).map(key => {
 const t = tab_cfg[key];
 const active = activeTab === key;
 return (
 <button key={key} aria-pressed={active} onClick={() => setActiveTab(key)}
 className={`px-4 py-2.5 rounded-xl text-xs font-semibold flex items-center gap-2 whitespace-nowrap shrink-0 transition-all whitespace-nowrap ${
 active
 ? `bg-${t.color}-500/15 text-${t.color}-400 border border-${t.color}-500/30 shadow-lg shadow-${t.color}-500/5`
 : "bg-transparent text-gray-500 border border-transparent hover:bg-gray-800/50 hover:text-gray-300"
 }`}>
 {t.icon} {t.label}
 {key === "velocity" && dashboard?.broken_links_count > 0 && (
 <span className="w-4 h-4 rounded-full bg-red-500 text-white flex items-center justify-center text-[9px] ml-1">
 {dashboard.broken_links_count}
 </span>
 )}
 </button>
 );
 })}
 </div>

 {/* ── TAB CONTENT ── */}
 {activeTab !== "catalog" && loaded && workspaceId === null && <p role="status">Chọn một website đang hoạt động để sử dụng các chức năng này.</p>}
 {activeTab === "catalog" && <CatalogTab workspaceId={workspaceId ?? 0} />}
 {workspaceId !== null && <div key={workspaceId} className="animate-in fade-in slide-in-from-bottom-2 duration-300 ease-out">
 {activeTab === "dashboard" && (
 !dashboardError && <DashboardTab data={dashboard} loading={loading} onRefresh={fetchDashboard} workspaceId={workspaceId} />
 )}
 {activeTab === "backlinks" && (
 <BacklinksTab workspaceId={workspaceId} onLinkChange={fetchDashboard} />
 )}
 {activeTab === "prospects" && <ProspectsTab workspaceId={workspaceId} />}
 {activeTab === "outreach" && <OutreachTabComponent workspaceId={workspaceId} />}
 {activeTab === "broken_links" && <BrokenLinksTab workspaceId={workspaceId} onFixChange={fetchDashboard} />}
 {activeTab === "competitor" && <CompetitorTab workspaceId={workspaceId} />}
 {activeTab === "velocity" && <VelocityTab workspaceId={workspaceId}/>}
 </div>}

 {showSchedule && workspaceId !== null && (
 <ScheduleModal 
 workspaceId={workspaceId} 
 cfg={scheduleCfg} 
 setCfg={setScheduleCfg} 
 saving={savingSchedule} 
 onSave={async () => {
 setSavingSchedule(true);
 try {
 const res = await fetch(`${API}/api/v1/link-building/schedules?workspace_id=${workspaceId}`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify(scheduleCfg)
 });
 if (res.ok) setShowSchedule(false);
 } catch (e) {
 console.error(e);
 } finally {
 setSavingSchedule(false);
 }
 }} 
 onClose={() => setShowSchedule(false)} 
 />
 )}
 </div>
 );
}

function ScheduleModal({ workspaceId, cfg, setCfg, saving, onSave, onClose }: any) {
 return (
 <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center fade-in">
 <div className="bg-[#111315] border border-gray-800 rounded-2xl w-full md:w-[400px] overflow-hidden shadow-2xl scale-in-center">
 <div className="p-4 border-b border-gray-800 flex justify-between items-center bg-[#1A1D21]">
 <h2 className="text-sm font-bold text-white flex items-center gap-2"><Clock size={16} className="text-blue-400"/> Cấu hình Spider tự động</h2>
 <button onClick={onClose} className="text-gray-500 hover:text-white"><XCircle size={18} /></button>
 </div>
 <div className="p-6 space-y-5">
 <label className="flex items-start gap-3 cursor-pointer group">
 <input type="checkbox" checked={cfg.weekly_enabled} onChange={e => setCfg({...cfg, weekly_enabled: e.target.checked})} className="mt-1 w-4 h-4 accent-blue-500 cursor-pointer"/>
 <div>
 <div className="text-sm font-semibold text-gray-200 group-hover:text-white transition-colors">Quét Toàn bộ hàng tuần</div>
 <p className="text-xs text-gray-500 mt-1">Chạy quét lại tất cả các links đang có vào mỗi sáng thứ Hai.</p>
 </div>
 </label>
 <label className="flex items-start gap-3 cursor-pointer group">
 <input type="checkbox" checked={cfg.daily_vip} onChange={e => setCfg({...cfg, daily_vip: e.target.checked})} className="mt-1 w-4 h-4 accent-amber-500 cursor-pointer"/>
 <div>
 <div className="text-sm font-semibold text-gray-200 group-hover:text-white transition-colors">Theo dõi VIP hàng ngày</div>
 <p className="text-xs text-gray-500 mt-1">Quét lại các link được đánh dấu VIP (🥇) mỗi đêm để đưa cảnh báo ngay lập tức nếu bị mất.</p>
 </div>
 </label>
 </div>
 <div className="p-4 border-t border-gray-800 bg-[#1A1D21] flex justify-end gap-3">
 <button onClick={onClose} className="px-4 py-2 text-xs font-semibold text-gray-400 hover:text-white transition-colors">Hủy</button>
 <button onClick={onSave} disabled={saving} className="px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-xs font-semibold flex items-center gap-2">
 {saving ? <Loader2 size={14} className="animate-spin" /> : "Lưu thay đổi"}
 </button>
 </div>
 </div>
 </div>
 );
}

function KpiCard({ label, value, sub, color, icon }: any) {
 const colorMap: any = {
 emerald: "text-emerald-400 border-emerald-500/20 bg-emerald-500/5",
 blue: "text-blue-400 border-blue-500/20 bg-blue-500/5",
 red: "text-red-400 border-red-500/20 bg-red-500/5",
 orange: "text-orange-400 border-orange-500/20 bg-orange-500/5",
 };
 const cls = colorMap[color] || colorMap.blue;

 return (
 <div className={`border rounded-xl p-4 flex items-center gap-4 transition-colors ${cls}`}>
 <div className="text-2xl drop-shadow-md">{icon}</div>
 <div>
 <div className="text-xl font-bold tabular-nums drop-shadow-sm">{value}</div>
 <div className="text-xs font-medium opacity-80">{label}</div>
 <div className="text-[10px] opacity-60 mt-0.5">{sub}</div>
 </div>
 </div>
 );
}


/* ════════════════════════════════════════════════════════════
 12A — Link Prospect Finder
 ════════════════════════════════════════════════════════════ */
function ProspectsTab({ workspaceId }: { workspaceId: number }) {
 const [prospects, setProspects] = useState<any[]>([]);
 const [loading, setLoading] = useState(false);
 const [searching, setSearching] = useState(false);
 const [msg, setMsg] = useState<{type: string, text: string} | null>(null);

 // Form state
 const [keyword, setKeyword] = useState("hóa đơn điện tử");
 const [compDomain, setCompDomain] = useState("https://www.meinvoice.vn");
 const [drMin, setDrMin] = useState(20);
 const [drMax, setDrMax] = useState(100);
 const [minTraffic, setMinTraffic] = useState(1000);

 useEffect(() => {
 (async () => {
 setLoading(true);
 try {
 const res = await fetch(`${API}/api/v1/link-building/prospects/list?workspace_id=${workspaceId}`);
 if (res.ok) {
 const data = await res.json();
 if (data && data.length > 0) setProspects(data);
 }
 } catch { /* ignore */ }
 setLoading(false);
 })();
 }, []);

 // Automatic prospect discovery is NOT implemented on the server. The only
 // backend function for it (LinkBuildingService.find_prospects) walks a
 // hardcoded SAMPLE_PROSPECTS array — invented domains, DR, traffic and
 // contact emails — and writes them to the prospects table as if they were
 // discovered. Wiring this button to that would fill the workspace with
 // fabricated contacts, so it stays disconnected until a real data source
 // is available. Competitor Gap below is genuine analysis.
 const handleSearch = async () => {
 setMsg({
 type: "error",
 text: "Tìm prospect tự động chưa khả dụng — chưa có nguồn dữ liệu backlink thật. "
 + "Dùng tab Đối thủ → Link Gap (phân tích thật) hoặc thêm prospect thủ công vào campaign.",
 });
 };

 const typeColor: any = {
 guest_post: "bg-violet-500/10 text-violet-400", resource_page: "bg-cyan-500/10 text-cyan-400",
 broken_link: "bg-amber-500/10 text-amber-400", competitor_backlink: "bg-rose-500/10 text-rose-400",
 digital_pr: "bg-blue-500/10 text-blue-400",
 };
 const statusColor: any = {
 new: "bg-gray-500/10 text-gray-400", contacted: "bg-blue-500/10 text-blue-400",
 in_negotiation: "bg-amber-500/10 text-amber-400", won: "bg-emerald-500/10 text-emerald-400", lost: "bg-red-500/10 text-red-400",
 };

 const stats = {
 total: prospects.length,
 guestPost: prospects.filter(p => p.prospect_type === "guest_post").length,
 brokenLink: prospects.filter(p => p.prospect_type === "broken_link").length,
 avgDR: prospects.length > 0 ? Math.round(prospects.reduce((a, p) => a + (p.domain_rating || 0), 0) / prospects.length) : 0,
 };

 return (
 <div className="space-y-5">
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
 <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
 <div>
 <label className="text-[10px] text-gray-500 block mb-1">Keyword / Niche</label>
 <input type="text" value={keyword} onChange={e => setKeyword(e.target.value)}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2 text-white text-xs focus:border-violet-500 focus:outline-none" />
 </div>
 <div>
 <label className="text-[10px] text-gray-500 block mb-1">Competitor Domain</label>
 <input type="text" value={compDomain} onChange={e => setCompDomain(e.target.value)}
 placeholder="competitor.com" className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2 text-white text-xs focus:border-violet-500 focus:outline-none" />
 </div>
 <div>
 <label className="text-[10px] text-gray-500 block mb-1">DR Range</label>
 <div className="flex gap-1">
 <input type="number" value={drMin} onChange={e => setDrMin(Number(e.target.value))}
 className="w-1/2 bg-[#111315] border border-gray-800 rounded-lg px-2 py-2 text-white text-xs focus:border-violet-500 focus:outline-none" />
 <input type="number" value={drMax} onChange={e => setDrMax(Number(e.target.value))}
 className="w-1/2 bg-[#111315] border border-gray-800 rounded-lg px-2 py-2 text-white text-xs focus:border-violet-500 focus:outline-none" />
 </div>
 </div>
 <div>
 <label className="text-[10px] text-gray-500 block mb-1">Min Traffic</label>
 <input type="number" value={minTraffic} onChange={e => setMinTraffic(Number(e.target.value))}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2 text-white text-xs focus:border-violet-500 focus:outline-none" />
 </div>
 <div className="flex items-end">
 <button onClick={handleSearch} disabled={searching}
 className="w-full bg-violet-600 hover:bg-violet-500 disabled:opacity-50 text-white font-bold py-2 rounded-lg text-xs flex items-center justify-center gap-2 transition-colors">
 {searching ? <Loader2 size={12} className="animate-spin" /> : <Search size={12} />}
 {searching ? "Đang tìm..." : "Find Prospects"}
 </button>
 </div>
 </div>
 </div>

 {msg && (
 <div className={`p-3 rounded-lg text-xs font-medium border ${msg.type === 'success' ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30' : 'bg-red-500/10 text-red-400 border-red-500/30'}`}>
 {msg.text}
 </div>
 )}

 {/* Stats */}
 <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
 {[
 { label: "Total Prospects", value: String(stats.total), color: "violet" },
 { label: "Guest Post", value: String(stats.guestPost), color: "violet" },
 { label: "Broken Link", value: String(stats.brokenLink), color: "amber" },
 { label: "Avg DR", value: String(stats.avgDR), color: "cyan" },
 ].map((s, i) => (
 <div key={i} className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3 text-center">
 <p className={`text-xl font-bold text-${s.color}-400`}>{s.value}</p>
 <p className="text-[10px] text-gray-500">{s.label}</p>
 </div>
 ))}
 </div>

 {/* Prospect Table */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 {loading ? (
 <div className="flex items-center justify-center py-12 text-gray-500 text-sm gap-2"><Loader2 size={16} className="animate-spin" />Đang tải...</div>
 ) : prospects.length === 0 ? (
 <div className="text-center py-12 text-gray-600 text-sm">
 <Search size={28} className="mx-auto mb-2 opacity-30" />
 <p>Chưa có dữ liệu. Nhập keyword và bấm <strong>Find Prospects</strong></p>
 </div>
 ) : (
 <>
 <MetricLegend
 keys={["dr", "lb_traffic", "lb_relevance", "lb_status"]}
 label="DR, Traffic, Relevance nghĩa là gì?"
 />
 <table className="w-full text-xs text-left">
 <thead><tr className="bg-[#111315] text-gray-500 border-b border-gray-800">
 <th className="p-3">Domain</th>
 <th className="p-3">Type</th>
 <th className="p-3 text-center cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("dr")}>DR</th>
 <th className="p-3 text-center cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("lb_traffic")}>Traffic</th>
 <th className="p-3 text-center cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("lb_relevance")}>Relevance</th>
 <th className="p-3 text-center">Contact</th>
 <th className="p-3 text-center cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("lb_status")}>Status</th>
 <th className="p-3 text-center">Actions</th>
 </tr></thead>
 <tbody>{prospects.map((p: any, i: number) => (
 <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/30">
 <td className="p-3 font-medium text-gray-200">
 <div className="flex items-center gap-2">
 <Globe size={12} className="text-gray-500" />{p.domain}
 </div>
 </td>
 <td className="p-3"><span className={`text-[9px] px-2 py-0.5 rounded font-medium ${typeColor[p.prospect_type] || ""}`}>{(p.prospect_type || "").replace("_", " ")}</span></td>
 <td className="p-3 text-center"><span className={`font-bold ${(p.domain_rating || 0) >= 60 ? "text-amber-500" : (p.domain_rating || 0) >= 40 ? "text-emerald-500" : "text-gray-400"}`}>{p.domain_rating || 0}</span></td>
 <td className="p-3 text-center text-gray-400">{(p.organic_traffic || 0).toLocaleString()}</td>
 <td className="p-3 text-center">
 <div className="w-[50px] mx-auto bg-gray-800 rounded-full h-1.5 overflow-hidden">
 <div className={`h-full ${(p.niche_relevance || 0) >= 80 ? "bg-emerald-500" : (p.niche_relevance || 0) >= 60 ? "bg-amber-500" : "bg-red-500"}`} style={{width: `${p.niche_relevance || 0}%`}} />
 </div>
 <div className="text-[9px] text-gray-500 mt-1">{p.niche_relevance || 0}%</div>
 </td>
 <td className="p-3 text-center">
 <div className="text-[10px] text-gray-300 font-medium">{p.contact_name || "—"}</div>
 {p.contact_email && <div className="text-[9px] text-gray-500">{p.contact_email}</div>}
 </td>
 <td className="p-3 text-center"><span className={`text-[9px] px-1.5 py-0.5 rounded uppercase tracking-wider font-bold ${statusColor[p.status] || ""}`}>{p.status || "new"}</span></td>
 <td className="p-3 text-center"><button className="text-violet-400 hover:text-violet-300 bg-violet-500/10 hover:bg-violet-500/20 p-1.5 rounded-lg transition-colors"><Mail size={12} /></button></td>
 </tr>
 ))}</tbody>
 </table>
 </>
 )}
 </div>
 </div>
 );
}

/* (OutreachTab and CampaignsTab have been moved to ./components/OutreachTab.tsx) */

/* ════════════════════════════════════════════════════════════
 12D — Link Velocity Risk Monitor
 ════════════════════════════════════════════════════════════ */
function VelocityTab({ workspaceId }: any) {
 const [alerts, setAlerts] = useState<any[]>([]);
 const [loading, setLoading] = useState(true);
 const API = process.env.NEXT_PUBLIC_API_URL ?? "";

 useEffect(() => {
 if (!workspaceId) return;
 fetch(`${API}/api/v1/link-building/alerts?workspace_id=${workspaceId}`)
 .then(r => r.json())
 .then(d => { setAlerts(d || []); setLoading(false); })
 .catch(() => setLoading(false));
 }, [workspaceId]);

 const handleDisavow = () => {
 window.open(`${API}/api/v1/link-building/disavow-export?workspace_id=${workspaceId}&target_domain=matbao.in`, '_blank');
 };

 const handleRead = async (id: string) => {
 await fetch(`${API}/api/v1/link-building/alerts/${id}/read?workspace_id=${workspaceId}`, { method: 'PATCH' });
 setAlerts(alerts.map(a => a.id === id ? { ...a, is_read: true } : a));
 };

 const weeks = [
 { week: "W1", links: 8, risk: "safe" },
 { week: "W2", links: 12, risk: "safe" },
 { week: "W3", links: 6, risk: "safe" },
 { week: "W4", links: 15, risk: "warning" },
 { week: "W5", links: 9, risk: "safe" },
 { week: "W6", links: 11, risk: "safe" },
 { week: "W7", links: 18, risk: "warning" },
 { week: "W8", links: 95, risk: "danger" },
 ];
 const maxLinks = Math.max(...weeks.map(w => w.links));

 const unreadAlerts = alerts.filter(a => !a.is_read);

 return (
 <div className="space-y-5">
 {unreadAlerts.length > 0 ? unreadAlerts.map(alert => (
 <div key={alert.id} className="rounded-xl p-4 bg-red-500/10 border border-red-500/30 flex items-start justify-between gap-4">
 <div className="flex gap-4">
 <div className="bg-red-500/20 p-2 rounded-full text-red-400 shrink-0 mt-0.5"><AlertTriangle size={20} /></div>
 <div>
 <p className="text-red-400 font-bold text-base capitalize">{alert.alert_type.replace('_', ' ')} Detected</p>
 <p className="text-xs text-red-300/80 mt-1 leading-relaxed">{alert.message} {alert.backlink && `(${alert.backlink.source_domain})`}</p>
 </div>
 </div>
 <button onClick={() => handleRead(alert.id)} className="text-xs font-semibold px-3 py-1.5 bg-red-500/20 text-red-400 rounded-lg hover:bg-red-500/30 transition-colors">Mark Read</button>
 </div>
 )) : (
 <div className="rounded-xl p-4 bg-emerald-500/10 border border-emerald-500/30 flex items-center gap-4">
 <div className="bg-emerald-500/20 p-2 rounded-full text-emerald-400"><Star size={20} /></div>
 <div>
 <p className="text-emerald-400 font-bold text-base">Hệ thống An toàn</p>
 <p className="text-xs text-emerald-300/80 mt-1">Không phát hiện Negative SEO attack hay Spam links bất thường.</p>
 </div>
 </div>
 )}

 <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
 {[
 { label: "Avg Links/Week", value: "11.3", color: "cyan", desc: "7 tuần gần nhất" },
 { label: "Current Velocity", value: "13.6/day", color: "red", desc: "Tuần này" },
 { label: "Spam Detected", value: "38", color: "red", desc: "Farm links" },
 { label: "Risk Level", value: "DANGER", color: "red", desc: "Cập nhật hôm nay" },
 ].map((s, i) => (
 <div key={i} className={`bg-[#1A1D21] border border-${s.color}-500/20 rounded-xl p-4 text-center`}>
 <p className={`text-2xl font-bold text-${s.color}-400 mb-1 tabular-nums`}>{s.value}</p>
 <p className="text-xs text-gray-300 font-semibold tracking-wide uppercase">{s.label}</p>
 <p className="text-[10px] text-gray-500 mt-1">{s.desc}</p>
 </div>
 ))}
 </div>

 <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <h3 className="text-white font-bold text-sm mb-6 flex items-center gap-2"><TrendingUp size={16} className="text-cyan-400" />Link Velocity — 8 Weeks Trend</h3>
 <div className="flex items-end justify-between gap-3 h-[200px] px-2">
 {weeks.map((w, i) => {
 const h_pct = (w.links / maxLinks) * 100;
 const bg = w.risk === "danger" ? "bg-red-500" : w.risk === "warning" ? "bg-amber-500" : "bg-cyan-500";
 const glow = w.risk === "danger" ? "shadow-[0_0_15px_rgba(239,68,68,0.5)]" : "";
 return (
 <div key={i} className="flex-1 flex flex-col items-center gap-2 relative group">
 <span className="text-[10px] font-bold text-gray-400 opacity-0 group-hover:opacity-100 transition-opacity absolute -top-5">{w.links}</span>
 <div className="w-full h-[160px] flex flex-col-reverse relative">
 <div className={`w-full rounded-t-md transition-all duration-500 ${bg} ${glow}`} style={{ height: `${h_pct}%` }} />
 </div>
 <span className="text-[10px] text-gray-500 font-medium tracking-wide">{w.week}</span>
 </div>
 );
 })}
 </div>
 <div className="flex items-center justify-center gap-5 mt-6 pt-4 border-t border-gray-800/50 text-[10px] font-medium tracking-wide text-gray-400 uppercase">
 <span className="flex items-center gap-2"><span className="w-2.5 h-2.5 rounded-sm bg-cyan-500" />Safe Zone</span>
 <span className="flex items-center gap-2"><span className="w-2.5 h-2.5 rounded-sm bg-amber-500" />Warning (Spike)</span>
 <span className="flex items-center gap-2"><span className="w-2.5 h-2.5 rounded-sm bg-red-500 shadow-[0_0_8px_rgba(239,68,68,0.5)]" />Danger (Attack)</span>
 </div>
 </div>

 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5 flex flex-col">
 <div className="flex items-center justify-between mb-5">
 <h3 className="text-white font-bold text-sm flex items-center gap-2"><AlertTriangle size={16} className="text-red-400" />Disavow Action Required</h3>
 <button onClick={handleDisavow} className="text-[10px] font-bold bg-red-500 text-white px-3 py-1.5 rounded-lg hover:bg-red-400 transition-colors shadow-lg shadow-red-500/20">Generate Disavow.txt</button>
 </div>
 <div className="space-y-2 flex-1">
 {loading ? <div className="text-gray-500 text-xs">Đang tải...</div> : alerts.filter(a => a.alert_type === 'spam_detected').length > 0 ? alerts.filter(a => a.alert_type === 'spam_detected').map((a, i) => (
 <div key={i} className="flex items-center justify-between bg-[#111315] border border-red-500/20 rounded-lg p-3">
 <div className="flex items-center gap-3">
 <XCircle size={14} className="text-red-400" />
 <span className="text-gray-200 text-sm font-medium">{a.backlink?.source_domain || "Unknown Domain"}</span>
 </div>
 <div className="flex items-center gap-3">
 <span className="text-[9px] font-bold tracking-wide uppercase bg-red-500/10 text-red-400 px-2 py-0.5 rounded">Spam Detected</span>
 </div>
 </div>
 )) : (
 <div className="text-gray-500 flex items-center justify-center h-full text-xs italic">
 Chưa có link toxic nào được ghi nhận.
 </div>
 )}
 </div>
 <div className="mt-4 pt-4 border-t border-gray-800 text-xs text-gray-400 leading-relaxed">
 Hành động: Xuất file txt và upload lên công cụ <a href="https://search.google.com/search-console/disavow-links" target="_blank" rel="noopener noreferrer" className="text-blue-400 hover:underline">Google Disavow Tool</a> để từ chối các liên kết xấu.
 </div>
 </div>
 </div>
 </div>
 );
}
