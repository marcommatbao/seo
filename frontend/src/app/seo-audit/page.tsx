"use client";

import React, { useState, useEffect, useRef, useCallback } from "react";
import {
 Search, Loader2, AlertCircle, AlertTriangle, CheckCircle, ChevronDown, ChevronUp,
 ExternalLink, Play, Clock, FileText, Settings2, Gauge, Link2, Zap, History,
 TrendingUp, TrendingDown, ArrowRight, Filter, Download, RefreshCw, Check,
 Globe, Target, BarChart3, Shield, X, ChevronLeft, ChevronRight, Info, Calendar,
 Sparkles, Bot, Wrench, GitBranch,
} from "lucide-react";
import { toast } from "sonner";
import CWVPanel from "./components/CWVPanel";
import FixCenter from "./components/FixCenter";
import { getUrlWorkspaceId } from "@/lib/workspaceUrl";
import { WorkspaceSwitcher } from "@/components/WorkspaceSwitcher";
import { useWorkspaceStore } from "@/store/workspaceStore";
import { apiFetch } from "@/lib/apiFetch";
import { MetricLegend } from "@/components/MetricLegend";
import { scoreToGrade } from "@/lib/score-grade";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "";

// ═══════════════════════════════════════════════════════════════════
// HELPERS
// ═══════════════════════════════════════════════════════════════════

function scoreColor(score: number | null | undefined): string {
 if (score == null) return "#6b7280";
 if (score >= 80) return "#4ade80";
 if (score >= 60) return "#fbbf24";
 return "#f87171";
}

const SEV_COLORS: Record<string, { dot: string; bg: string; text: string }> = {
 critical: { dot: "#ef4444", bg: "bg-red-500/10", text: "text-red-400" },
 high: { dot: "#f97316", bg: "bg-orange-500/10", text: "text-orange-400" },
 medium: { dot: "#eab308", bg: "bg-yellow-500/10", text: "text-yellow-400" },
 low: { dot: "#6b7280", bg: "bg-gray-500/10", text: "text-gray-400" },
};

const CAT_LABELS: Record<string, string> = {
 onpage: "On-Page", technical: "Technical", speed: "Speed", links: "Links",
 agent_readiness: "Agent Readiness",
};

// Priority tier labels for Agent Readiness issues (don't scare with optional items)
const PRIORITY_TIER: Record<string, { label: string; color: string }> = {
 high_value: { label: "Giá trị cao", color: "text-red-400 bg-red-500/10" },
 api_dependent: { label: "Nếu có API", color: "text-blue-400 bg-blue-500/10" },
 advanced_optional: { label: "Tuỳ chọn", color: "text-gray-400 bg-gray-500/10" },
 commerce_only: { label: "E-commerce", color: "text-amber-400 bg-amber-500/10" },
};

const FIX_AVAIL_LABEL: Record<string, string> = {
 can_fix_in_tool: "fix trong tool",
 can_generate_fix: "tạo file",
 guided_fix_only: "cần dev (có hướng dẫn)",
 external_fix_required: "sửa bên ngoài",
 informational_only: "thông tin",
};

// ═══════════════════════════════════════════════════════════════════
// MAIN PAGE
// ═══════════════════════════════════════════════════════════════════

export default function SEOAuditPage() {
 const [view, setView] = useState<"home" | "running" | "results" | "history">("home");
 const [sessions, setSessions] = useState<any[]>([]);
 const [currentSession, setCurrentSession] = useState<any>(null);
 const [showModal, setShowModal] = useState(false);
 const [loading, setLoading] = useState(false);
 const [historyError, setHistoryError] = useState<string | null>(null);
 const pollRef = useRef<NodeJS.Timeout | null>(null);
 const [selectedWs, setSelectedWs] = useState<number>(getUrlWorkspaceId());
 const setStoreWs = useWorkspaceStore((s) => s.setWorkspace);

 // Switch workspace: sync URL + store, then reload audit history for the new
 // site (fetches read getUrlWorkspaceId(), which we update first).
 const handleWsChange = (id: number) => {
 if (id === selectedWs) return;
 setSelectedWs(id);
 setStoreWs(id);
 const params = new URLSearchParams(window.location.search);
 params.set("workspace", String(id));
 window.history.replaceState(null, "", `${window.location.pathname}?${params.toString()}`);
 setCurrentSession(null);
 setView("home");
 fetchHistory();
 };

 // Load history on mount
 useEffect(() => {
 fetchHistory();
 return () => { if (pollRef.current) clearInterval(pollRef.current); };
 }, []);

 const fetchHistory = async () => {
 setLoading(true);
 setHistoryError(null);
 const result = await apiFetch<any>(`${API_BASE}/api/v1/seo-audit/history?workspace_id=${getUrlWorkspaceId()}&limit=20`);
 if (!result.ok) {
 setHistoryError(result.error);
 setLoading(false);
 return;
 }
 const data = result.data;
 setSessions(data.history || []);

 // Resume if any session is running
 const running = (data.history || []).find((s: any) => s.status === "running");
 if (running) {
 setCurrentSession(running);
 setView("running");
 startPolling(running.id);
 }
 setLoading(false);
 };

 const handleStartAudit = async (config: any) => {
 setShowModal(false);
 try {
 const res = await fetch(`${API_BASE}/api/v1/seo-audit/start?workspace_id=${getUrlWorkspaceId()}`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify(config),
 });
 const data = await res.json();
 if (!res.ok) throw new Error(data?.detail || `HTTP ${res.status}`);
 setCurrentSession({ ...data, ...config });
 setView("running");
 startPolling(data.session_id);
 } catch (e) {
 toast.error(`Không thể bắt đầu audit — ${e instanceof Error ? e.message : "Lỗi không xác định"}`);
 }
 };

 const startPolling = (sessionId: number) => {
 if (pollRef.current) clearInterval(pollRef.current);
 pollRef.current = setInterval(async () => {
 try {
 const res = await fetch(`${API_BASE}/api/v1/seo-audit/status/${sessionId}?workspace_id=${getUrlWorkspaceId()}`);
 if (!res.ok) throw new Error(`HTTP ${res.status}`);
 const data = await res.json();
 setCurrentSession((prev: any) => ({ ...prev, ...data }));

 if (data.status === "completed") {
 clearInterval(pollRef.current!);
 setView("results");
 fetchHistory();
 }
 if (data.status === "failed") {
 clearInterval(pollRef.current!);
 setView("home");
 }
 } catch (e) {
 clearInterval(pollRef.current!);
 toast.error(`Mất kết nối khi theo dõi tiến trình audit — ${e instanceof Error ? e.message : "Lỗi không xác định"}`);
 }
 }, 3000);
 };

 const handleViewSession = (session: any) => {
 setCurrentSession(session);
 setView("results");
 };

 return (
 <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-3 md:p-6">
 {/* ── Header ──────────────────────────────────────────── */}
 <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-8">
 <div className="flex items-center gap-3">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-violet-500 to-fuchsia-500 flex items-center justify-center shadow-lg shadow-violet-500/20">
 <Search className="text-white" size={20} />
 </div>
 <div>
 <h1 className="text-xl font-bold text-white">SEO Audit</h1>
 <p className="text-gray-500 text-xs">On-page · Technical · Speed · Links — Full Site Analysis</p>
 </div>
 </div>

 <div className="flex items-center gap-2">
 {/* Workspace / property switcher (keeps site context from the dashboard) */}
 <WorkspaceSwitcher value={selectedWs} onChange={handleWsChange} />
 {sessions.length > 0 && (
 <button
 onClick={() => setView("history")}
 className={`px-3 py-2 rounded-lg text-sm flex items-center gap-2 transition-all ${
 view === "history" ? "bg-white/10 text-white" : "text-gray-400 hover:bg-white/5 hover:text-gray-300"
 }`}
 >
 <History size={14} />Lịch sử ({sessions.length})
 </button>
 )}
 {currentSession?.status === "completed" && view !== "results" && (
 <button
 onClick={() => setView("results")}
 className="px-3 py-2 rounded-lg text-sm flex items-center gap-2 text-gray-400 hover:bg-white/5 hover:text-gray-300 transition-all"
 >
 <BarChart3 size={14} />Kết quả mới nhất
 </button>
 )}
 <button
 onClick={() => setShowModal(true)}
 disabled={view === "running"}
 className="bg-gradient-to-r from-violet-500 to-fuchsia-500 hover:from-violet-400 hover:to-fuchsia-400 disabled:from-gray-700 disabled:to-gray-700 disabled:text-gray-500 text-white font-semibold py-2.5 px-5 rounded-lg transition-all flex items-center gap-2 shadow-lg shadow-violet-500/20 active:scale-95 disabled:shadow-none text-sm"
 >
 {view === "running" ? <><Loader2 size={16} className="animate-spin" />Đang chạy...</>
 : <><Play size={16} />Bắt đầu Audit</>}
 </button>
 </div>
 </div>

 {/* ── Content ─────────────────────────────────────────── */}
 {view === "home" && <HomeScreen sessions={sessions} historyError={historyError} onRetry={fetchHistory} onStart={() => setShowModal(true)} onView={handleViewSession} />}
 {view === "running" && <ProgressView session={currentSession} />}
 {view === "results" && currentSession && (
 <ResultsView sessionId={currentSession.id || currentSession.session_id} onBack={() => setView("home")} />
 )}
 {view === "history" && <HistoryView sessions={sessions} onView={handleViewSession} onRefresh={fetchHistory} />}

 {/* ── Modal ──────────────────────────────────────────── */}
 {showModal && <StartModal onStart={handleStartAudit} onClose={() => setShowModal(false)} />}
 </div>
 );
}

// ═══════════════════════════════════════════════════════════════════
// HOME SCREEN
// ═══════════════════════════════════════════════════════════════════

function HomeScreen({ sessions, historyError, onRetry, onStart, onView }: { sessions: any[]; historyError?: string | null; onRetry?: () => void; onStart: () => void; onView: (s: any) => void }) {
 const latest = sessions.find(s => s.status === "completed");

 return (
 <div className="animate-fade-in space-y-6">
 {historyError ? (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl p-12 text-center">
 <div className="w-16 h-16 rounded-2xl bg-red-500/10 flex items-center justify-center mx-auto mb-4">
 <AlertTriangle size={28} className="text-red-400" />
 </div>
 <h2 className="text-white font-bold text-lg mb-2">Không thể tải lịch sử audit</h2>
 <p className="text-red-400 text-sm mb-6 max-w-md mx-auto">{historyError}</p>
 <button onClick={onRetry} className="bg-[#111315] border border-gray-700 text-gray-300 hover:text-white font-semibold py-2.5 px-6 rounded-lg transition-all flex items-center gap-2 mx-auto">
 <RefreshCw size={16} />Thử lại
 </button>
 </div>
 ) : latest ? (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl p-6">
 <div className="flex items-center justify-between mb-4">
 <h2 className="text-white font-bold flex items-center gap-2"><BarChart3 size={18} className="text-violet-400" />Audit gần nhất</h2>
 <span className="text-gray-500 text-xs">{new Date(latest.created_at).toLocaleDateString("vi-VN")}</span>
 </div>
 <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
 <div className="col-span-2 md:col-span-1 flex flex-col items-center justify-center">
 <ScoreRing score={latest.overall_score} size={90} />
 <span className="text-xs text-gray-500 mt-2">{latest.pages_crawled} trang</span>
 </div>
 {[
 { label: "On-Page", score: latest.score_onpage, icon: FileText },
 { label: "Technical", score: latest.score_technical, icon: Shield },
 { label: "Speed", score: latest.score_speed, icon: Zap },
 { label: "Links", score: latest.score_links, icon: Link2 },
 ].map(c => (
 <div key={c.label} className="bg-[#111315] rounded-xl p-3 border border-gray-800/60">
 <div className="flex items-center gap-1.5 mb-2 text-gray-500 text-xs"><c.icon size={12} />{c.label}</div>
 <ScoreBar score={c.score} />
 <div className="text-right mt-1"><span className="text-sm font-bold" style={{ color: scoreColor(c.score) }}>{Math.round(c.score ?? 0)}</span></div>
 </div>
 ))}
 </div>
 <div className="rounded-xl border border-gray-800 bg-[#111315] mt-3 overflow-hidden">
 <MetricLegend
 keys={["audit_overall", "audit_onpage", "audit_technical", "audit_speed", "audit_links", "audit_severity"]}
 label="Bốn điểm trên và nhãn Critical/High nghĩa là gì?"
 />
 </div>
 <div className="flex items-center gap-3 mt-4">
 {latest.critical_count > 0 && <span className="text-xs px-2.5 py-1 rounded-full bg-red-500/10 text-red-400 border border-red-500/20 font-medium">{latest.critical_count} Critical</span>}
 {latest.high_count > 0 && <span className="text-xs px-2.5 py-1 rounded-full bg-orange-500/10 text-orange-400 border border-orange-500/20 font-medium">{latest.high_count} High</span>}
 <button onClick={() => onView(latest)} className="ml-auto text-sm text-violet-400 hover:text-violet-300 flex items-center gap-1 transition-colors">Xem chi tiết<ArrowRight size={14} /></button>
 </div>
 </div>
 ) : (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl p-12 text-center">
 <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-violet-500/20 to-fuchsia-500/20 flex items-center justify-center mx-auto mb-4">
 <Search size={28} className="text-violet-400" />
 </div>
 <h2 className="text-white font-bold text-lg mb-2">Chưa có audit nào</h2>
 <p className="text-gray-500 text-sm mb-6 max-w-md mx-auto">Bắt đầu audit để kiếm tra toàn bộ on-page SEO, technical issues, tốc độ, và broken links.</p>
 <button onClick={onStart} className="bg-gradient-to-r from-violet-500 to-fuchsia-500 text-white font-semibold py-2.5 px-6 rounded-lg transition-all hover:from-violet-400 hover:to-fuchsia-400 shadow-lg shadow-violet-500/20 active:scale-95 flex items-center gap-2 mx-auto">
 <Play size={16} />Bắt đầu Audit đầu tiên
 </button>
 </div>
 )}

 {/* Recent history preview */}
 {sessions.length > 1 && (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl p-5">
 <h3 className="text-white font-bold text-sm mb-3 flex items-center gap-2"><History size={14} className="text-gray-400" />Audit gần đây</h3>
 <div className="space-y-2">
 {sessions.slice(0, 5).map(s => (
 <button key={s.id} onClick={() => onView(s)} className="w-full flex items-center gap-3 p-3 rounded-lg hover:bg-white/[0.03] transition-all text-left">
 <span className="text-lg font-bold" style={{ color: scoreColor(s.overall_score) }}>{Math.round(s.overall_score ?? 0)}</span>
 <span className="text-gray-400 text-sm flex-1 truncate">{s.site_url}</span>
 <span className="text-gray-600 text-xs">{s.pages_crawled} trang</span>
 <span className="text-gray-600 text-xs">{new Date(s.created_at).toLocaleDateString("vi-VN")}</span>
 {s.score_change != null && (
 <span className={`text-xs font-medium ${s.score_change >= 0 ? "text-emerald-400" : "text-red-400"}`}>
 {s.score_change >= 0 ? "+" : ""}{s.score_change}
 </span>
 )}
 </button>
 ))}
 </div>
 </div>
 )}

 {/* CWV Panel */}
 <CWVPanel siteUrl={latest?.site_url} />
 </div>
 );
}

// ═══════════════════════════════════════════════════════════════════
// PROGRESS VIEW
// ═══════════════════════════════════════════════════════════════════

function ProgressView({ session }: { session: any }) {
 if (!session) return null;
 const progress = session.progress || 0;
 const stage = progress < 10 ? 0 : progress < 30 ? 1 : progress < 70 ? 2 : progress < 90 ? 3 : 4;

 const stages = [
 { label: "Thu thập URLs", icon: Globe },
 { label: "Crawl trang", icon: Search },
 { label: "On-Page check", icon: FileText },
 { label: "Links & Speed", icon: Zap },
 { label: "Tổng hợp", icon: BarChart3 },
 ];

 return (
 <div className="animate-fade-in flex justify-center py-16">
 <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl p-10 text-center max-w-lg w-full">
 {/* Animated spinner */}
 <div className="relative w-20 h-20 mx-auto mb-6">
 <div className="absolute inset-0 border-4 border-gray-800 rounded-full" />
 <div className="absolute inset-0 border-4 border-violet-500 border-t-transparent rounded-full animate-spin" />
 <div className="absolute inset-0 flex items-center justify-center">
 <span className="text-xl md:text-2xl font-bold text-white">{progress}%</span>
 </div>
 </div>

 <h2 className="text-white font-bold text-lg mb-1">Đang audit...</h2>
 <p className="text-gray-500 text-sm mb-8">{session.message || "Đang khởi động crawler..."}</p>

 {/* Progress bar */}
 <div className="h-2 bg-gray-800 rounded-full overflow-hidden mb-2">
 <div className="h-full bg-gradient-to-r from-violet-500 to-fuchsia-500 rounded-full transition-all duration-700" style={{ width: `${progress}%` }} />
 </div>
 <p className="text-gray-600 text-xs mb-8">{session.pages_crawled || 0} / {session.total_pages || "..."} trang</p>

 {/* Stage indicators */}
 <div className="flex justify-center gap-6">
 {stages.map((s, i) => {
 const done = i < stage;
 const current = i === stage;
 const Icon = s.icon;
 return (
 <div key={i} className={`flex flex-col items-center gap-1.5 ${done || current ? "opacity-100" : "opacity-30"} transition-all`}>
 <div className={`w-8 h-8 rounded-full flex items-center justify-center transition-all ${
 done ? "bg-violet-500 text-white" : current ? "border-2 border-violet-500 text-violet-400" : "bg-gray-800 text-gray-500"
 } ${current ? "animate-pulse" : ""}`}>
 {done ? <Check size={14} /> : <Icon size={14} />}
 </div>
 <span className="text-[10px] text-gray-500">{s.label}</span>
 </div>
 );
 })}
 </div>

 <p className="text-gray-600 text-xs mt-8">Đừng đóng trang này. Kết quả sẽ hiện ngay khi hoàn thành.</p>
 </div>
 </div>
 );
}

// ═══════════════════════════════════════════════════════════════════
// RESULTS VIEW
// ═══════════════════════════════════════════════════════════════════

function ResultsView({ sessionId, onBack }: { sessionId: number; onBack: () => void }) {
 const [data, setData] = useState<any>(null);
 const [issues, setIssues] = useState<any[]>([]);
 const [filter, setFilter] = useState({ category: "all", severity: "all" });
 const [page, setPage] = useState(1);
 const [pagination, setPagination] = useState<any>({});
 const [loading, setLoading] = useState(true);
 const [resultsError, setResultsError] = useState<string | null>(null);
 const [activeIssue, setActiveIssue] = useState<number | null>(null);
 const [tab, setTab] = useState<"issues" | "pages">("issues");
 const [pages, setPages] = useState<any[]>([]);
 const [pagesLoading, setPagesLoading] = useState(false);
 const [pagesError, setPagesError] = useState<string | null>(null);
 const [pageLinkHealth, setPageLinkHealth] = useState("all");
 const [pageSort, setPageSort] = useState("score");
 const [pageSortOrder, setPageSortOrder] = useState("asc");
 const [pageMinClicks, setPageMinClicks] = useState("");
 const [pagePosRange, setPagePosRange] = useState("all");
 const [linkHealthSummary, setLinkHealthSummary] = useState<any>({});
 const [exporting, setExporting] = useState<string | null>(null);
 const [showFixCenter, setShowFixCenter] = useState(false);
 const [fixCenterTab, setFixCenterTab] = useState<"quick_wins" | "generated_files" | "redirect_delivery" | "developer_tasks" | "priority_map">("quick_wins");
 const [remSummary, setRemSummary] = useState<any>(null);
 const [allRemIssues, setAllRemIssues] = useState<any[]>([]);
 const [recovery, setRecovery] = useState<any>(null);
 const [showSchedule, setShowSchedule] = useState(false);
 const [scheduleConfig, setScheduleConfig] = useState({
 is_active: true, day_of_week: "monday", hour: 8, crawl_limit: 500,
 });
 const [scheduleSaving, setScheduleSaving] = useState(false);
 const [scheduleMsg, setScheduleMsg] = useState<string | null>(null);

 // ── NEW: Bulk select, group-by-URL, compare ──
 const [selectedIds, setSelectedIds] = useState<Set<number>>(new Set());
 const [bulkLoading, setBulkLoading] = useState(false);
 const [groupByUrl, setGroupByUrl] = useState(false);
 const [expandedUrls, setExpandedUrls] = useState<Set<string>>(new Set());
 const [showCompare, setShowCompare] = useState(false);
 const [compareData, setCompareData] = useState<any>(null);
 const [compareLoading, setCompareLoading] = useState(false);

 const toggleSelect = (id: number) => setSelectedIds(prev => {
 const next = new Set(prev); next.has(id) ? next.delete(id) : next.add(id); return next;
 });
 const selectAll = () => setSelectedIds(new Set(issues.map(i => i.id)));
 const deselectAll = () => setSelectedIds(new Set());

 const handleBulkFix = async () => {
 if (selectedIds.size === 0) return;
 setBulkLoading(true);
 try {
 await Promise.all([...selectedIds].map(id =>
 fetch(`${API_BASE}/api/v1/seo-audit/issues/${id}/fix?workspace_id=${getUrlWorkspaceId()}`, { method: "PATCH" })
 ));
 setIssues(prev => prev.filter(i => !selectedIds.has(i.id)));
 setSelectedIds(new Set());
 } catch { /* */ }
 finally { setBulkLoading(false); }
 };

 const [taskCreating, setTaskCreating] = useState(false);

 const handleCreateTasks = async () => {
 if (selectedIds.size === 0) return;
 setTaskCreating(true);
 const SEV_TO_PRIORITY: Record<string, string> = { critical: "high", high: "high", medium: "medium", low: "low" };
 const selectedIssues = issues.filter(i => selectedIds.has(i.id));
 try {
 await Promise.all(selectedIssues.map(issue =>
 fetch(`${API_BASE}/api/v1/content-planner/items?workspace_id=${getUrlWorkspaceId()}`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 title: `Fix SEO: ${issue.title}`,
 priority: SEV_TO_PRIORITY[issue.severity] || "medium",
 target_url: issue.affected_url || "",
 notes: issue.description || "",
 tags: issue.category ? [issue.category] : [],
 content_type: "blog_post",
 status: "idea",
 }),
 })
 ));
 alert(`Đã tạo ${selectedIds.size} task trong Content Planner!`);
 setSelectedIds(new Set());
 } catch { alert("Có lỗi khi tạo task"); }
 finally { setTaskCreating(false); }
 };

 const fetchCompare = async () => {
 setCompareLoading(true);
 try {
 const res = await fetch(`${API_BASE}/api/v1/seo-audit/compare/${sessionId}?workspace_id=${getUrlWorkspaceId()}`);
 const json = await res.json();
 setCompareData(json);
 setShowCompare(true);
 } catch { /* */ }
 finally { setCompareLoading(false); }
 };

 // Group issues by URL for groupByUrl mode
 const groupedIssues = React.useMemo(() => {
 if (!groupByUrl) return {};
 const map: Record<string, any[]> = {};
 issues.forEach(iss => {
 const url = iss.affected_url || "Không có URL";
 (map[url] = map[url] || []).push(iss);
 });
 return map;
 }, [issues, groupByUrl]);

 // Fetch results
 useEffect(() => { fetchResults(); }, [filter, page]);
 useEffect(() => { if (tab === "pages") fetchPages(); }, [tab, pageLinkHealth, pageSort, pageSortOrder, pageMinClicks, pagePosRange]);
 useEffect(() => { fetchRemediation(); }, [sessionId]);

 const fetchRemediation = async () => {
 try {
 const ws = getUrlWorkspaceId();
 const [sumRes, issRes, recRes] = await Promise.all([
 fetch(`${API_BASE}/api/v1/seo-audit/remediation-summary/${sessionId}?workspace_id=${ws}`),
 fetch(`${API_BASE}/api/v1/seo-audit/results/${sessionId}?workspace_id=${ws}&category=agent_readiness&per_page=100`),
 fetch(`${API_BASE}/api/v1/seo-audit/recovery/${sessionId}?workspace_id=${ws}`),
 ]);
 setRemSummary(await sumRes.json());
 const issJson = await issRes.json();
 setAllRemIssues(issJson.issues || []);
 setRecovery(await recRes.json());
 } catch { /* */ }
 };

 const openFixCenter = (t: typeof fixCenterTab) => { setFixCenterTab(t); setShowFixCenter(true); };

 const fetchResults = async () => {
 setLoading(true);
 setResultsError(null);
 const params = new URLSearchParams({ workspace_id: String(getUrlWorkspaceId()) });
 if (filter.category !== "all") params.set("category", filter.category);
 if (filter.severity !== "all") params.set("severity", filter.severity);
 params.set("page", String(page));
 params.set("per_page", "30");

 const result = await apiFetch<any>(`${API_BASE}/api/v1/seo-audit/results/${sessionId}?${params}`);
 if (result.ok) {
 setData(result.data.session);
 setIssues(result.data.issues || []);
 setPagination(result.data.pagination || {});
 } else {
 setResultsError(result.error);
 }
 setLoading(false);
 };

 const fetchPages = async () => {
 setPagesLoading(true);
 setPagesError(null);
 const params = new URLSearchParams({ sort_by: pageSort, order: pageSortOrder, per_page: "100", workspace_id: String(getUrlWorkspaceId()) });
 if (pageLinkHealth !== "all") params.set("link_health", pageLinkHealth);
 if (pageMinClicks && Number(pageMinClicks) > 0) params.set("min_clicks", pageMinClicks);
 if (pagePosRange !== "all") params.set("position_range", pagePosRange);
 const result = await apiFetch<any>(`${API_BASE}/api/v1/seo-audit/results/${sessionId}/pages?${params}`);
 if (result.ok) {
 setPages(result.data.pages || []);
 setLinkHealthSummary(result.data.link_health_summary || {});
 } else {
 setPagesError(result.error);
 }
 setPagesLoading(false);
 };

 const handleMarkFixed = async (issueId: number) => {
 try {
 const res = await fetch(`${API_BASE}/api/v1/seo-audit/issues/${issueId}/fix?workspace_id=${getUrlWorkspaceId()}`, { method: "PATCH" });
 if (!res.ok) throw new Error(`HTTP ${res.status}`);
 setIssues(prev => prev.filter(i => i.id !== issueId));
 } catch (e) {
 toast.error(`Không thể đánh dấu đã sửa — ${e instanceof Error ? e.message : "Lỗi không xác định"}`);
 }
 };

 // ── Export handlers ──────────────────────────────
 const handleExportCSV = async () => {
 setExporting("csv");
 try {
 const res = await fetch(`${API_BASE}/api/v1/seo-audit/export/${sessionId}/csv?workspace_id=${getUrlWorkspaceId()}`);
 if (!res.ok) throw new Error(`HTTP ${res.status}`);
 const blob = await res.blob();
 const url = URL.createObjectURL(blob);
 const a = document.createElement("a");
 a.href = url;
 a.download = `seo-audit-${new Date().toISOString().slice(0, 10)}.csv`;
 a.click();
 URL.revokeObjectURL(url);
 } catch (e) {
 toast.error(`Export CSV thất bại — ${e instanceof Error ? e.message : "Lỗi không xác định"}`);
 }
 finally { setExporting(null); }
 };

 const handleExportPDF = async () => {
 setExporting("pdf");
 try {
 const res = await fetch(`${API_BASE}/api/v1/seo-audit/export/${sessionId}/pdf?workspace_id=${getUrlWorkspaceId()}`);
 if (!res.ok) throw new Error(`HTTP ${res.status}`);
 const blob = await res.blob();
 const url = URL.createObjectURL(new Blob([blob], { type: "application/pdf" }));
 const a = document.createElement("a");
 a.href = url;
 a.download = `seo-audit-report-${new Date().toISOString().slice(0, 10)}.pdf`;
 a.click();
 URL.revokeObjectURL(url);
 } catch (e) {
 toast.error(`Export PDF thất bại — ${e instanceof Error ? e.message : "Lỗi không xác định"}`);
 }
 finally { setExporting(null); }
 };

 const handleWhiteLabelPDF = async () => {
 setExporting("wl");
 try {
 const body = {
 report_data: {
 title: "SEO Performance Report",
 site_url: data?.site_url || "",
 period: data?.created_at ? new Date(data.created_at).toLocaleDateString("vi-VN") : "N/A",
 summary: {
 overall_score: Math.round(data?.overall_score || 0),
 pages_crawled: data?.pages_crawled || 0,
 issues_found: (data?.critical_count || 0) + (data?.high_count || 0) + (data?.medium_count || 0) + (data?.low_count || 0),
 issues_fixed: 0,
 keywords_tracked: 0,
 avg_position: 0,
 total_clicks: 0,
 total_impressions: 0,
 },
 top_issues: issues.slice(0, 10).map((g: any) => ({
 title: g.title, severity: g.severity, count: g.count, category: g.category,
 })),
 recommendations: [
 "Fix all Critical issues first for maximum SEO impact",
 "Optimize page speed (target LCP < 2.5s)",
 "Ensure all pages have unique meta titles and descriptions",
 "Add structured data (Schema.org) to key pages",
 "Fix broken internal links to improve crawlability",
 ],
 },
 brand: { company_name: "GenSeo AI", prepared_by: "SEO Team" },
 };
 const res = await fetch(`${API_BASE}/api/v1/reports/white-label`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify(body),
 });
 const blob = await res.blob();
 const url = URL.createObjectURL(new Blob([blob], { type: "application/pdf" }));
 const a = document.createElement("a");
 a.href = url;
 a.download = `white-label-report-${new Date().toISOString().slice(0, 10)}.pdf`;
 a.click();
 URL.revokeObjectURL(url);
 } catch { /* */ }
 finally { setExporting(null); }
 };

 const handleSaveSchedule = async () => {
 setScheduleSaving(true);
 setScheduleMsg(null);
 try {
 const res = await fetch(`${API_BASE}/api/v1/seo-audit/schedule?workspace_id=${getUrlWorkspaceId()}`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 ...scheduleConfig,
 site_url: data?.site_url || "",
 frequency: "weekly",
 }),
 });
 const json = await res.json();
 setScheduleMsg(json.message || "Schedule saved!");
 setTimeout(() => { setShowSchedule(false); setScheduleMsg(null); }, 2000);
 } catch { setScheduleMsg("Error saving schedule"); }
 finally { setScheduleSaving(false); }
 };

 if (!data && loading) {
 return (
 <div className="flex items-center justify-center py-20">
 <Loader2 size={24} className="animate-spin text-violet-400" />
 </div>
 );
 }

 if (!data) return <div className="text-center text-gray-500 py-20">Không tìm thấy kết quả.</div>;

 const s = data;

 return (
 <div className="animate-fade-in space-y-6">
 {/* Back button */}
 <button onClick={onBack} className="text-xs text-gray-500 hover:text-gray-300 flex items-center gap-1 transition-colors mb-2">
 <ChevronLeft size={14} />Quay lại
 </button>

 {/* ── Score overview ───────────────────────────────── */}
 <div className="grid grid-cols-1 md:grid-cols-6 gap-4">
 {/* Overall score ring */}
 <div className="md:col-span-2 bg-[#1A1D21] border border-gray-800 rounded-2xl p-6 flex flex-col items-center justify-center">
 <ScoreRing score={s.overall_score} size={110} />
 <span className="text-lg font-bold text-white mt-2">{scoreToGrade(s.overall_score)}</span>
 {s.score_change != null && (
 <span className={`text-sm font-medium mt-1 flex items-center gap-1 ${s.score_change >= 0 ? "text-emerald-400" : "text-red-400"}`}>
 {s.score_change >= 0 ? <TrendingUp size={14} /> : <TrendingDown size={14} />}
 {s.score_change >= 0 ? "+" : ""}{s.score_change} vs lần trước
 </span>
 )}
 <div className="flex items-center gap-3 mt-3 text-gray-500 text-xs">
 <span>{s.pages_crawled} trang</span>
 <span>·</span>
 <span>{new Date(s.created_at).toLocaleDateString("vi-VN")}</span>
 </div>
 </div>

 {/* Category scores */}
 <div className="md:col-span-4">
 <div className="rounded-xl border border-gray-800 bg-[#1A1D21] mb-3 overflow-hidden">
 <MetricLegend keys={["audit_overall", "audit_onpage", "audit_technical", "audit_speed", "audit_links", "audit_agent_readiness"]} label="Năm điểm dưới đây được tính thế nào?" />
 </div>
 <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
 {[
 { key: "score_onpage", label: "On-Page", icon: FileText, color: "from-blue-500 to-cyan-500" },
 { key: "score_technical", label: "Technical", icon: Shield, color: "from-emerald-500 to-teal-500" },
 { key: "score_speed", label: "Speed", icon: Zap, color: "from-amber-500 to-orange-500" },
 { key: "score_links", label: "Links", icon: Link2, color: "from-violet-500 to-purple-500" },
 { key: "score_agent_readiness", label: "Agent Readiness", icon: Bot, color: "from-fuchsia-500 to-pink-500" },
 ].map(c => {
 const val = s[c.key] ?? 0;
 return (
 <button key={c.key} onClick={() => { setFilter({ ...filter, category: c.key.replace("score_", "") }); setTab("issues"); }}
 className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 hover:border-gray-700 transition-all text-left group">
 <div className={`w-8 h-8 rounded-lg bg-gradient-to-br ${c.color} flex items-center justify-center mb-3 opacity-80 group-hover:opacity-100 transition-opacity`}>
 <c.icon size={16} className="text-white" />
 </div>
 <div className="text-xl md:text-2xl font-bold text-white mb-1">{Math.round(val)}</div>
 <ScoreBar score={val} />
 <div className="text-gray-500 text-xs mt-2">{c.label}</div>
 </button>
 );
 })}
 </div>
 </div>
 </div>

 {/* ── Issue severity counts ────────────────────────── */}
 <div className="flex flex-wrap gap-3">
 {[
 { key: "critical", label: "Critical", count: s.critical_count || 0, color: "#ef4444" },
 { key: "high", label: "High", count: s.high_count || 0, color: "#f97316" },
 { key: "medium", label: "Medium", count: s.medium_count || 0, color: "#eab308" },
 { key: "low", label: "Low", count: s.low_count || 0, color: "#6b7280" },
 ].map(sev => (
 <button key={sev.key}
 onClick={() => setFilter(f => ({ ...f, severity: f.severity === sev.key ? "all" : sev.key }))}
 className={`flex items-center gap-2.5 px-4 py-2.5 rounded-xl border transition-all ${
 filter.severity === sev.key
 ? "bg-white/5 border-gray-600"
 : "border-gray-800 hover:border-gray-700 bg-[#1A1D21]"
 }`}
 >
 <span className="text-xl font-bold" style={{ color: sev.color }}>{sev.count}</span>
 <span className="text-sm text-gray-400">{sev.label}</span>
 </button>
 ))}
 </div>

 {/* ── Priority Fix Suggestions ────────────────────── */}
 {issues.filter(i => i.severity === "critical" || i.severity === "high").length > 0 && (
 <div className="bg-gradient-to-r from-red-500/5 to-orange-500/5 border border-red-500/20 rounded-xl p-4 flex gap-4">
 <div className="shrink-0 pt-1 text-red-500">
 <Zap size={20} />
 </div>
 <div>
 <h3 className="text-red-400 font-bold mb-2">Priority Fix Suggestions (Top 3)</h3>
 <ul className="text-sm space-y-2 text-gray-300">
 {Object.values(
 issues
 .filter((i: any) => i.severity === "critical" || i.severity === "high")
 .reduce((acc: any, curr: any) => {
 if (!acc[curr.title]) acc[curr.title] = { ...curr, count: 0 };
 acc[curr.title].count++;
 return acc;
 }, {})
 )
 .sort((a: any, b: any) => b.count - a.count)
 .slice(0, 3)
 .map((iss: any, idx: number) => (
 <li key={idx} className="flex gap-2">
 <span className="shrink-0 text-red-500 mt-0.5">•</span>
 <span><strong className="text-white">{iss.title}</strong> ({iss.count} trang bị lỗi): {iss.fix_guide}</span>
 </li>
 ))}
 </ul>
 </div>
 </div>
 )}

 {/* ── Remediation summary (actionability) ──────────── */}
 {remSummary && remSummary.total_issues > 0 && (
 <div className="bg-gradient-to-r from-violet-500/[0.04] to-fuchsia-500/[0.04] border border-violet-500/20 rounded-xl p-4">
 <div className="flex items-center gap-2 mb-3">
 <Bot size={16} className="text-fuchsia-400" />
 <h3 className="text-white font-bold text-sm">Agent Readiness — Remediation</h3>
 <span className="text-[11px] text-gray-500">{remSummary.total_issues} vấn đề có hướng xử lý</span>
 <button onClick={() => openFixCenter("quick_wins")}
 className="ml-auto text-xs text-white bg-gradient-to-r from-violet-500 to-fuchsia-500 hover:from-violet-400 hover:to-fuchsia-400 px-3 py-1.5 rounded-lg transition-all flex items-center gap-1.5 shadow-lg shadow-violet-500/20">
 <Wrench size={12} />Mở Fix Center
 </button>
 </div>
 <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-3">
 {[
 { n: remSummary.buckets?.quick_win ?? remSummary.can_fix_in_tool, label: "Quick Wins", cls: "bg-emerald-500/5 border-emerald-500/20 hover:border-emerald-500/40", num: "text-emerald-400", tab: "quick_wins" },
 { n: remSummary.can_generate_fix, label: "Tạo file sẵn", cls: "bg-blue-500/5 border-blue-500/20 hover:border-blue-500/40", num: "text-blue-400", tab: "generated_files" },
 { n: remSummary.buckets?.dev_required ?? remSummary.needs_developer, label: "Cần developer", cls: "bg-amber-500/5 border-amber-500/20 hover:border-amber-500/40", num: "text-amber-400", tab: "developer_tasks" },
 { n: (remSummary.buckets?.optional_advanced ?? 0) + (remSummary.buckets?.not_relevant ?? 0) || remSummary.optional_for_site, label: "Tuỳ chọn / Không cần", cls: "bg-gray-500/5 border-gray-500/20 hover:border-gray-500/40", num: "text-gray-400", tab: "priority_map" },
 ].map((c: any, i: number) => (
 <button key={i} onClick={() => openFixCenter(c.tab)}
 className={`text-left rounded-lg p-3 border transition-all ${c.cls}`}>
 <div className={`text-2xl font-bold ${c.num}`}>{c.n ?? 0}</div>
 <div className="text-[11px] text-gray-400 mt-0.5">{c.label}</div>
 </button>
 ))}
 </div>
 <div className="flex flex-wrap gap-2">
 {(remSummary.fix_center_links || []).map((l: any) => (
 <button key={l.tab} onClick={() => openFixCenter(l.tab)}
 className="text-xs text-gray-300 hover:text-white px-3 py-1.5 rounded-lg border border-gray-700 hover:border-gray-600 transition-all flex items-center gap-1.5">
 <ArrowRight size={11} />{l.label} ({l.count})
 </button>
 ))}
 </div>
 </div>
 )}

 {/* ── Recovery Progress (Phase 3) ──────────────────── */}
 {recovery && recovery.total > 0 && (recovery.validated > 0 || recovery.awaiting_deployment > 0 || recovery.still_failing > 0) && (
 <div className="bg-gradient-to-r from-emerald-500/[0.04] to-cyan-500/[0.04] border border-emerald-500/20 rounded-xl p-4">
 <div className="flex items-center gap-2 mb-3 flex-wrap">
 <CheckCircle size={16} className="text-emerald-400" />
 <h3 className="text-white font-bold text-sm">Recovery Progress</h3>
 {recovery.previous_score != null && (
 <span className="text-[11px] text-gray-400">
 Score: <span className="text-gray-300">{Math.round(recovery.previous_score)}</span>
 <ArrowRight size={10} className="inline mx-1" />
 <span className="text-emerald-400 font-bold">{Math.round(recovery.estimated_current_score)}</span>
 <span className="text-gray-600 ml-1">({recovery.score_label === "verified_partial" ? "đã recheck một phần" : "ước tính, chưa recheck"})</span>
 </span>
 )}
 </div>
 <div className="grid grid-cols-3 md:grid-cols-6 gap-2">
 {[
 { n: recovery.validated, label: "Đã xác minh", c: "text-emerald-400" },
 { n: recovery.partially_validated, label: "Một phần", c: "text-yellow-400" },
 { n: recovery.still_failing, label: "Vẫn fail", c: "text-red-400" },
 { n: recovery.awaiting_deployment, label: "Chờ deploy", c: "text-cyan-400" },
 { n: recovery.skipped, label: "Bỏ qua", c: "text-gray-500" },
 { n: recovery.not_started, label: "Chưa làm", c: "text-gray-400" },
 ].map((x: any, i: number) => (
 <div key={i} className="bg-[#1A1D21] border border-gray-800 rounded-lg p-2.5 text-center">
 <div className={`text-xl font-bold ${x.c}`}>{x.n ?? 0}</div>
 <div className="text-[10px] text-gray-500 mt-0.5">{x.label}</div>
 </div>
 ))}
 </div>
 {recovery.top_recovery_wins?.length > 0 && (
 <div className="mt-3 text-[11px]">
 <span className="text-emerald-400 font-medium">🏆 Top wins: </span>
 <span className="text-gray-400">{recovery.top_recovery_wins.map((w: any) => w.title).join(" · ")}</span>
 </div>
 )}
 {recovery.still_blocking?.length > 0 && (
 <div className="mt-1.5 text-[11px]">
 <span className="text-red-400 font-medium">⚠ Còn chặn điểm: </span>
 <span className="text-gray-400">{recovery.still_blocking.map((w: any) => w.title).join(" · ")}</span>
 </div>
 )}
 </div>
 )}

 {/* ── Action Bar: Compare + Export + Schedule ──────── */}
 <div className="flex flex-wrap items-center gap-2">
 <div className="flex-1 flex items-center gap-2 text-xs text-gray-500">
 <span>{s.pages_crawled} trang crawled</span>
 <span>·</span>
 <span>{new Date(s.created_at).toLocaleDateString("vi-VN")}</span>
 {s.trigger === "scheduled" && (
 <span className="px-1.5 py-0.5 rounded bg-violet-500/10 text-violet-400 text-[10px] font-medium">Auto</span>
 )}
 </div>
 <button onClick={fetchCompare} disabled={compareLoading}
 className="px-3 py-1.5 rounded-lg text-xs text-gray-400 hover:text-gray-300 border border-gray-700 hover:border-gray-600 transition-all flex items-center gap-1.5 disabled:opacity-40">
 {compareLoading ? <Loader2 size={12} className="animate-spin" /> : <TrendingUp size={12} />}So sanh
 </button>
 <button onClick={() => setShowSchedule(true)}
 className="px-3 py-1.5 rounded-lg text-xs text-gray-400 hover:text-gray-300 border border-gray-700 hover:border-gray-600 transition-all flex items-center gap-1.5">
 <Calendar size={12} />Tu dong hang tuan
 </button>
 <button onClick={handleExportCSV} disabled={exporting === "csv"}
 className="px-3 py-1.5 rounded-lg text-xs text-gray-400 hover:text-gray-300 border border-gray-700 hover:border-gray-600 transition-all flex items-center gap-1.5 disabled:opacity-40">
 <Download size={12} />{exporting === "csv" ? "Dang tai..." : "CSV"}
 </button>
 <button onClick={handleExportPDF} disabled={exporting === "pdf"}
 className="px-3 py-1.5 rounded-lg text-xs text-white bg-gradient-to-r from-violet-500 to-fuchsia-500 hover:from-violet-400 hover:to-fuchsia-400 transition-all flex items-center gap-1.5 shadow-lg shadow-violet-500/20 disabled:opacity-40">
 <FileText size={12} />{exporting === "pdf" ? "Dang tao..." : "PDF Report"}
 </button>
 <button onClick={handleWhiteLabelPDF} disabled={exporting === "wl"}
 className="px-3 py-1.5 rounded-lg text-xs text-white bg-gradient-to-r from-cyan-500 to-blue-500 hover:from-cyan-400 hover:to-blue-400 transition-all flex items-center gap-1.5 shadow-lg shadow-cyan-500/20 disabled:opacity-40">
 <Download size={12} />{exporting === "wl" ? "Dang tao..." : "White-label PDF"}
 </button>
 </div>

 {/* ── Tab switcher ─────────────────────────────────── */}
 <div className="flex items-center gap-1 bg-[#1A1D21] rounded-lg p-1 w-fit border border-gray-800">
 <button onClick={() => setTab("issues")} className={`px-4 py-2 rounded-md text-sm font-medium transition-all ${tab === "issues" ? "bg-white/10 text-white" : "text-gray-400 hover:text-gray-300"}`}>
 <AlertTriangle size={14} className="inline mr-1.5 -mt-0.5" />Issues
 </button>
 <button onClick={() => setTab("pages")} className={`px-4 py-2 rounded-md text-sm font-medium transition-all ${tab === "pages" ? "bg-white/10 text-white" : "text-gray-400 hover:text-gray-300"}`}>
 <Globe size={14} className="inline mr-1.5 -mt-0.5" />Pages
 </button>
 </div>

 {/* ── Issues tab ───────────────────────────────────── */}
 {tab === "issues" && (
 <>
 {/* Category filter + view toggles */}
 <div className="flex items-center justify-between flex-wrap gap-2">
 <div className="flex gap-2">
 {["all", "onpage", "technical", "speed", "links", "agent_readiness"].map(cat => (
 <button key={cat} onClick={() => { setFilter(f => ({ ...f, category: cat })); setPage(1); }}
 className={`px-3 py-1.5 rounded-full text-xs font-medium border transition-all ${
 filter.category === cat
 ? "bg-violet-500/10 text-violet-400 border-violet-500/30"
 : "border-transparent text-gray-500 hover:text-gray-300 hover:bg-white/5"
 }`}
 >
 {cat === "all" ? "Tất cả" : CAT_LABELS[cat]}
 </button>
 ))}
 </div>
 <div className="flex items-center gap-2">
 {/* Group by URL toggle */}
 <button onClick={() => { setGroupByUrl(!groupByUrl); setExpandedUrls(new Set()); }}
 className={`px-2.5 py-1.5 rounded-lg text-xs border transition-all flex items-center gap-1.5 ${
 groupByUrl ? "bg-violet-500/10 text-violet-400 border-violet-500/30" : "text-gray-500 border-gray-800 hover:border-gray-700"
 }`}>
 <Globe size={11} />{groupByUrl ? "Theo URL" : "Nhóm URL"}
 </button>
 <span className="text-xs text-gray-500">{pagination.total || 0} issues</span>
 </div>
 </div>

 {/* Bulk action bar */}
 {selectedIds.size > 0 && (
 <div className="flex items-center gap-3 px-4 py-2.5 bg-violet-500/5 border border-violet-500/20 rounded-xl animate-fade-in">
 <input type="checkbox" checked={selectedIds.size === issues.length} onChange={() => selectedIds.size === issues.length ? deselectAll() : selectAll()} className="accent-violet-500 w-3.5 h-3.5" />
 <span className="text-xs text-violet-300 font-medium">{selectedIds.size} đã chọn</span>
 <button onClick={handleCreateTasks} disabled={taskCreating}
 className="ml-auto text-xs text-blue-400 hover:text-blue-300 px-3 py-1.5 rounded-lg border border-blue-500/20 hover:border-blue-500/40 bg-blue-500/5 hover:bg-blue-500/10 transition-all flex items-center gap-1.5 disabled:opacity-40">
 {taskCreating ? <Loader2 size={11} className="animate-spin" /> : <span>📋</span>}
 Tạo task ({selectedIds.size})
 </button>
 <button onClick={handleBulkFix} disabled={bulkLoading}
 className="text-xs text-emerald-400 hover:text-emerald-300 px-3 py-1.5 rounded-lg border border-emerald-500/20 hover:border-emerald-500/40 bg-emerald-500/5 hover:bg-emerald-500/10 transition-all flex items-center gap-1.5 disabled:opacity-40">
 {bulkLoading ? <Loader2 size={11} className="animate-spin" /> : <Check size={11} />}
 Đánh dấu đã fix ({selectedIds.size})
 </button>
 <button onClick={deselectAll} className="text-xs text-gray-500 hover:text-gray-300 transition-colors">
 <X size={14} />
 </button>
 </div>
 )}

 {/* Issue list — flat or grouped-by-URL */}
 <div className="space-y-2">
 {loading ? (
 Array(5).fill(0).map((_, i) => <div key={i} className="h-14 bg-[#1A1D21] rounded-xl animate-pulse border border-gray-800/50" />)
 ) : resultsError ? (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl p-12 text-center">
 <AlertTriangle size={32} className="text-red-400 mx-auto mb-3" />
 <p className="text-red-400 font-medium">Không thể tải kết quả audit — {resultsError}</p>
 <button onClick={fetchResults} className="mt-4 inline-flex items-center gap-1.5 text-sm bg-[#111315] border border-gray-700 text-gray-300 hover:text-white px-4 py-2 rounded-lg transition-all">
 <RefreshCw size={14} /> Thử lại
 </button>
 </div>
 ) : issues.length === 0 ? (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl p-12 text-center">
 <CheckCircle size={32} className="text-emerald-400 mx-auto mb-3" />
 <p className="text-emerald-400 font-medium">Không có issues nào trong mục này!</p>
 </div>
 ) : groupByUrl ? (
 /* ── GROUP BY URL VIEW ── */
 Object.entries(groupedIssues).map(([url, urlIssues]) => {
 const isExpanded = expandedUrls.has(url);
 const critCount = urlIssues.filter((i: any) => i.severity === "critical").length;
 const highCount = urlIssues.filter((i: any) => i.severity === "high").length;
 return (
 <div key={url} className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 <button onClick={() => setExpandedUrls(prev => { const n = new Set(prev); n.has(url) ? n.delete(url) : n.add(url); return n; })}
 className="w-full flex items-center gap-3 px-4 py-3 hover:bg-white/[0.02] transition-all text-left">
 <Globe size={13} className="text-gray-500 shrink-0" />
 <span className="text-xs text-violet-400 flex-1 truncate">{url}</span>
 <span className="text-xs text-gray-500">{urlIssues.length} issues</span>
 {critCount > 0 && <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-red-500/10 text-red-400">{critCount}</span>}
 {highCount > 0 && <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-orange-500/10 text-orange-400">{highCount}</span>}
 <ChevronDown size={14} className={`text-gray-600 transition-transform ${isExpanded ? "rotate-180" : ""}`} />
 </button>
 {isExpanded && (
 <div className="border-t border-gray-800/60 space-y-1 p-2">
 {urlIssues.map((issue: any) => (
 <IssueRow key={issue.id} issue={issue}
 isActive={activeIssue === issue.id}
 onToggle={() => setActiveIssue(activeIssue === issue.id ? null : issue.id)}
 onMarkFixed={() => handleMarkFixed(issue.id)}
 isSelected={selectedIds.has(issue.id)}
 onSelect={() => toggleSelect(issue.id)}
 onFixRoute={openFixCenter}
 showCheckbox
 />
 ))}
 </div>
 )}
 </div>
 );
 })
 ) : (
 /* ── FLAT LIST VIEW ── */
 issues.map(issue => (
 <IssueRow key={issue.id} issue={issue}
 isActive={activeIssue === issue.id}
 onToggle={() => setActiveIssue(activeIssue === issue.id ? null : issue.id)}
 onMarkFixed={() => handleMarkFixed(issue.id)}
 isSelected={selectedIds.has(issue.id)}
 onSelect={() => toggleSelect(issue.id)}
 onFixRoute={openFixCenter}
 showCheckbox
 />
 ))
 )}
 </div>

 {/* Pagination */}
 {(pagination.total_pages || 0) > 1 && (
 <div className="flex items-center justify-center gap-4 pt-2">
 <button disabled={page <= 1} onClick={() => setPage(p => p - 1)} className="text-sm text-gray-400 hover:text-white disabled:opacity-30 transition-all flex items-center gap-1">
 <ChevronLeft size={14} />Trước
 </button>
 <span className="text-sm text-gray-500">Trang {page} / {pagination.total_pages}</span>
 <button disabled={page >= (pagination.total_pages || 1)} onClick={() => setPage(p => p + 1)} className="text-sm text-gray-400 hover:text-white disabled:opacity-30 transition-all flex items-center gap-1">
 Tiếp<ChevronRight size={14} />
 </button>
 </div>
 )}
 </>
 )}

 {/* ── Pages tab ────────────────────────────────────── */}
 {tab === "pages" && (
 <div className="space-y-4">
 {/* Total Summary Bar */}
 <div className="flex items-center gap-3 text-xs">
 <span className="text-gray-400">📋 <span className="text-white font-bold">{pages.length}</span> trang</span>
 <span className="text-gray-700">|</span>
 <span className="text-red-400">🔴 {linkHealthSummary.orphan || 0} Orphan</span>
 <span className="text-gray-700">|</span>
 <span className="text-amber-400">⚠️ {linkHealthSummary.weak || 0} Yếu</span>
 <span className="text-gray-700">|</span>
 <span className="text-emerald-400">✅ {linkHealthSummary.good || 0} Tốt</span>
 <span className="text-gray-700">|</span>
 <span className="text-violet-400">🌟 {linkHealthSummary.pillar || 0} Pillar</span>
 </div>

 {/* Link Health Summary Cards — compact */}
 <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
 {[
 { key: "orphan", label: "Orphan", emoji: "🔴", color: "from-red-500/20 to-red-600/5 border-red-500/30", textColor: "text-red-400" },
 { key: "weak", label: "Yếu", emoji: "⚠️", color: "from-amber-500/20 to-amber-600/5 border-amber-500/30", textColor: "text-amber-400" },
 { key: "good", label: "Tốt", emoji: "✅", color: "from-emerald-500/20 to-emerald-600/5 border-emerald-500/30", textColor: "text-emerald-400" },
 { key: "pillar", label: "Pillar", emoji: "🌟", color: "from-violet-500/20 to-violet-600/5 border-violet-500/30", textColor: "text-violet-400" },
 ].map(h => (
 <button key={h.key} onClick={() => setPageLinkHealth(pageLinkHealth === h.key ? "all" : h.key)}
 className={`bg-gradient-to-br ${h.color} border rounded-lg px-3 py-2 text-left transition-all hover:scale-[1.02] active:scale-95 flex items-center gap-2 ${pageLinkHealth === h.key ? "ring-1 ring-white/20" : ""}`}>
 <span className="text-sm">{h.emoji}</span>
 <span className={`text-lg font-bold ${h.textColor}`}>{linkHealthSummary[h.key] || 0}</span>
 <span className="text-[10px] text-gray-400">{h.label}</span>
 </button>
 ))}
 </div>

 {/* Filter Bar */}
 <div className="flex flex-wrap items-center gap-2 bg-[#1A1D21] border border-gray-800 rounded-xl p-3">
 {/* Position Range */}
 <select value={pagePosRange} onChange={e => setPagePosRange(e.target.value)}
 className="bg-[#111315] border border-gray-700 rounded-lg px-2.5 py-1.5 text-xs text-gray-300 focus:border-violet-500/50 focus:outline-none">
 <option value="all">📊 Tất cả Position</option>
 <option value="top3">🥇 Top 3</option>
 <option value="page1">📄 Trang 1 (1-10)</option>
 <option value="page2">📄 Trang 2 (11-20)</option>
 <option value="outside20">📉 Ngoài Top 20</option>
 </select>

 {/* Sort */}
 <select value={pageSort} onChange={e => setPageSort(e.target.value)}
 className="bg-[#111315] border border-gray-700 rounded-lg px-2.5 py-1.5 text-xs text-gray-300 focus:border-violet-500/50 focus:outline-none">
 <option value="score">Sort: Score</option>
 <option value="clicks">Sort: Clicks</option>
 <option value="impressions">Sort: Impressions</option>
 <option value="position">Sort: Position</option>
 <option value="inlinks">Sort: Inlinks</option>
 <option value="word_count">Sort: Words</option>
 </select>

 {/* Sort Order */}
 <button onClick={() => setPageSortOrder(o => o === "asc" ? "desc" : "asc")}
 className="px-2.5 py-1.5 rounded-lg text-xs border border-gray-700 text-gray-400 hover:text-white hover:border-gray-600 transition-all flex items-center gap-1">
 {pageSortOrder === "asc" ? <><ChevronUp size={12}/>Tăng</> : <><ChevronDown size={12}/>Giảm</>}
 </button>

 {/* Min Clicks */}
 <div className="flex items-center gap-1.5">
 <span className="text-[10px] text-gray-500">Min Clicks:</span>
 <input type="number" min="0" value={pageMinClicks} onChange={e => setPageMinClicks(e.target.value)}
 placeholder="0" className="w-16 bg-[#111315] border border-gray-700 rounded-lg px-2 py-1.5 text-xs text-gray-300 focus:border-violet-500/50 focus:outline-none" />
 </div>

 {/* Link Health filter pills */}
 <div className="ml-auto flex items-center gap-1.5">
 {["all", "orphan", "weak", "good", "pillar"].map(h => (
 <button key={h} onClick={() => setPageLinkHealth(h)}
 className={`px-2 py-1 rounded-md text-[10px] font-medium transition-all ${
 pageLinkHealth === h
 ? "bg-violet-500/15 text-violet-400 border border-violet-500/30"
 : "text-gray-500 hover:text-gray-300 border border-transparent"
 }`}>
 {h === "all" ? "All" : h === "orphan" ? "🔴" : h === "weak" ? "⚠️" : h === "good" ? "✅" : "🌟"} {h !== "all" ? h.charAt(0).toUpperCase() + h.slice(1) : ""}
 </button>
 ))}
 </div>
 </div>

 {/* Data Table */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl overflow-hidden">
 <div className="overflow-x-auto overflow-y-auto max-h-[600px]">
 <table className="w-full text-sm">
 <thead className="sticky top-0 bg-[#1A1D21] z-10">
 <tr className="border-b border-gray-800 text-gray-500 text-[10px] uppercase tracking-wider">
 <th className="text-left px-4 py-3 font-medium">URL</th>
 <th className="text-center px-2 py-3 font-medium w-14">Score</th>
 <th className="text-center px-2 py-3 font-medium w-16">Clicks</th>
 <th className="text-center px-2 py-3 font-medium w-16">Impr.</th>
 <th className="text-center px-2 py-3 font-medium w-14">CTR</th>
 <th className="text-center px-2 py-3 font-medium w-14">Pos.</th>
 <th className="text-center px-2 py-3 font-medium w-16">Inlinks</th>
 <th className="text-center px-2 py-3 font-medium w-16">Outlinks</th>
 <th className="text-center px-2 py-3 font-medium w-14">Words</th>
 <th className="text-center px-2 py-3 font-medium w-20">Link Health</th>
 <th className="text-center px-2 py-3 font-medium w-20">Action</th>
 </tr>
 </thead>
 <tbody className="divide-y divide-gray-800/60">
 {pagesLoading ? (
 <tr><td colSpan={11} className="text-center py-8 text-gray-500"><Loader2 size={18} className="animate-spin mx-auto" /></td></tr>
 ) : pagesError ? (
 <tr><td colSpan={11} className="text-center py-8 text-gray-500">
 <AlertTriangle size={18} className="text-red-400 mx-auto mb-2" />
 <p className="text-red-400">Không thể tải dữ liệu trang — {pagesError}</p>
 <button onClick={fetchPages} className="mt-2 inline-flex items-center gap-1.5 text-xs bg-[#111315] border border-gray-700 text-gray-300 hover:text-white px-3 py-1.5 rounded-lg transition-all">
 <RefreshCw size={12} /> Thử lại
 </button>
 </td></tr>
 ) : pages.length === 0 ? (
 <tr><td colSpan={11} className="text-center py-8 text-gray-500">Không có dữ liệu</td></tr>
 ) : (
 pages.map(p => {
 const healthConfig: Record<string, { emoji: string; label: string; cls: string }> = {
 orphan: { emoji: "🔴", label: "Orphan", cls: "bg-red-500/10 text-red-400 border-red-500/20" },
 weak: { emoji: "⚠️", label: "Weak", cls: "bg-amber-500/10 text-amber-400 border-amber-500/20" },
 good: { emoji: "✅", label: "Good", cls: "bg-emerald-500/10 text-emerald-400 border-emerald-500/20" },
 pillar: { emoji: "🌟", label: "Pillar", cls: "bg-violet-500/10 text-violet-400 border-violet-500/20" },
 unknown: { emoji: "❓", label: "N/A", cls: "bg-gray-500/10 text-gray-400 border-gray-500/20" },
 };
 const hc = healthConfig[p.link_health] || healthConfig.unknown;
 const showBoostBtn = p.link_health === "orphan" || p.link_health === "weak";
 return (
 <tr key={p.id} className="hover:bg-white/[0.02] transition-colors group">
 <td className="px-4 py-2.5">
 <a href={p.url} target="_blank" rel="noopener noreferrer"
 className="text-xs text-gray-400 hover:text-violet-400 truncate block max-w-[280px] transition-colors">
 {p.url.replace(/https?:\/\//, "").replace(/\/$/, "")}
 </a>
 </td>
 <td className="text-center px-2 py-2.5">
 <span className="text-sm font-bold" style={{ color: scoreColor(p.page_score) }}>{Math.round(p.page_score ?? 0)}</span>
 </td>
 <td className="text-center px-2 py-2.5">
 <span className="text-xs text-cyan-400 font-medium">{(p.gsc_clicks || 0).toLocaleString()}</span>
 </td>
 <td className="text-center px-2 py-2.5">
 <span className="text-xs text-gray-400">{(p.gsc_impressions || 0).toLocaleString()}</span>
 </td>
 <td className="text-center px-2 py-2.5">
 <span className="text-xs text-gray-400">{((p.gsc_ctr || 0) * 100).toFixed(1)}%</span>
 </td>
 <td className="text-center px-2 py-2.5">
 <span className={`text-xs font-medium ${(p.gsc_position || 0) <= 3 ? "text-emerald-400" : (p.gsc_position || 0) <= 10 ? "text-cyan-400" : (p.gsc_position || 0) <= 20 ? "text-amber-400" : "text-red-400"}`}>
 {(p.gsc_position || 0) > 0 ? (p.gsc_position).toFixed(1) : "—"}
 </span>
 </td>
 <td className="text-center px-2 py-2.5">
 <span className={`text-xs font-semibold ${(p.inlinks_count || 0) === 0 ? "text-red-400" : (p.inlinks_count || 0) < 3 ? "text-amber-400" : "text-emerald-400"}`}>
 {p.inlinks_count || 0}
 </span>
 </td>
 <td className="text-center px-2 py-2.5">
 <span className="text-xs text-gray-500">{p.internal_links_count || 0}</span>
 </td>
 <td className="text-center px-2 py-2.5">
 <span className={`text-xs ${(p.word_count ?? 0) >= 300 ? "text-gray-400" : "text-red-400"}`}>
 {p.word_count}
 </span>
 </td>
 <td className="text-center px-2 py-2.5">
 <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-medium border ${hc.cls}`}>
 {hc.emoji} {hc.label}
 </span>
 </td>
 <td className="text-center px-2 py-2.5">
 {showBoostBtn ? (
 <a href={`/internal-links?target_url=${encodeURIComponent(p.url)}`}
 className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[10px] font-medium bg-violet-500/10 text-violet-400 border border-violet-500/20 hover:bg-violet-500/20 hover:border-violet-500/40 transition-all">
 <Link2 size={10} />Bơm Link
 </a>
 ) : (
 <span className="text-gray-600 text-[10px]">—</span>
 )}
 </td>
 </tr>
 );
 })
 )}
 </tbody>
 </table>
 </div>
 </div>

 {/* Aggregate Footer Stats */}
 {pages.length > 0 && (() => {
 const totalClicks = pages.reduce((s: number, p: any) => s + (p.gsc_clicks || 0), 0);
 const totalImpr = pages.reduce((s: number, p: any) => s + (p.gsc_impressions || 0), 0);
 const pagesWithPos = pages.filter((p: any) => (p.gsc_position || 0) > 0);
 const avgPos = pagesWithPos.length > 0 ? pagesWithPos.reduce((s: number, p: any) => s + p.gsc_position, 0) / pagesWithPos.length : 0;
 const avgCtr = pages.length > 0 ? pages.reduce((s: number, p: any) => s + (p.gsc_ctr || 0), 0) / pages.length : 0;
 return (
 <div className="flex items-center gap-4 p-3 bg-[#1A1D21] border border-gray-800 rounded-xl text-xs">
 <span className="text-gray-500 font-medium">📊 Tổng hợp:</span>
 <span className="text-cyan-400 font-bold">{totalClicks.toLocaleString()} Clicks</span>
 <span className="text-gray-700">|</span>
 <span className="text-gray-300">{totalImpr.toLocaleString()} Impressions</span>
 <span className="text-gray-700">|</span>
 <span className="text-amber-400">Avg Pos: {avgPos > 0 ? avgPos.toFixed(1) : "—"}</span>
 <span className="text-gray-700">|</span>
 <span className="text-emerald-400">Avg CTR: {(avgCtr * 100).toFixed(1)}%</span>
 </div>
 );
 })()}
 </div>
 )}

 {/* Fix Center */}
 {showFixCenter && (
 <FixCenter
 sessionId={sessionId}
 siteUrl={data?.site_url || ""}
 issues={allRemIssues}
 initialTab={fixCenterTab}
 onClose={() => setShowFixCenter(false)}
 />
 )}

 {/* Schedule Modal */}
 {showSchedule && (
 <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex items-center justify-center p-4" onClick={() => setShowSchedule(false)}>
 <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl max-w-md w-full shadow-2xl" onClick={e => e.stopPropagation()}>
 <div className="flex items-center justify-between px-6 py-4 border-b border-gray-800">
 <h2 className="text-white font-bold flex items-center gap-2"><Calendar size={18} className="text-violet-400" />Audit tu dong hang tuan</h2>
 <button onClick={() => setShowSchedule(false)} className="text-gray-500 hover:text-gray-300 transition-colors"><X size={18} /></button>
 </div>
 <div className="px-6 py-5 space-y-4">
 <label className="flex items-center justify-between p-3 rounded-lg border border-gray-700 hover:border-gray-600 cursor-pointer transition-all">
 <div>
 <span className="text-sm text-white font-medium block">Bat tu dong audit</span>
 <span className="text-[10px] text-gray-500">Chay moi tuan vao ngay da chon</span>
 </div>
 <input type="checkbox" checked={scheduleConfig.is_active}
 onChange={e => setScheduleConfig(c => ({ ...c, is_active: e.target.checked }))}
 className="accent-violet-500 w-4 h-4" />
 </label>
 <div>
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Ngay chay</label>
 <select value={scheduleConfig.day_of_week}
 onChange={e => setScheduleConfig(c => ({ ...c, day_of_week: e.target.value }))}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-violet-500/50 focus:outline-none transition-all">
 {[["monday","Thu Hai"],["tuesday","Thu Ba"],["wednesday","Thu Tu"],["thursday","Thu Nam"],["friday","Thu Sau"],["saturday","Thu Bay"],["sunday","Chu Nhat"]].map(([v,l]) => (
 <option key={v} value={v}>{l}</option>
 ))}
 </select>
 </div>
 <div>
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Gio chay</label>
 <select value={scheduleConfig.hour}
 onChange={e => setScheduleConfig(c => ({ ...c, hour: parseInt(e.target.value) }))}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-violet-500/50 focus:outline-none transition-all">
 {[1,2,3,6,8,12,18,22].map(h => <option key={h} value={h}>{h}:00</option>)}
 </select>
 </div>
 <div>
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-1.5 font-medium">So trang moi lan</label>
 <select value={scheduleConfig.crawl_limit}
 onChange={e => setScheduleConfig(c => ({ ...c, crawl_limit: parseInt(e.target.value) }))}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-violet-500/50 focus:outline-none transition-all">
 <option value={100}>100 trang</option>
 <option value={500}>500 trang</option>
 <option value={2000}>2,000 trang</option>
 </select>
 </div>
 <div className="flex items-center gap-2 p-3 bg-[#111315] rounded-lg text-sm text-gray-400">
 <Clock size={14} className="text-gray-500" />
 Audit tiep theo: <strong className="text-white">
 {({monday:"Thu Hai",tuesday:"Thu Ba",wednesday:"Thu Tu",thursday:"Thu Nam",friday:"Thu Sau",saturday:"Thu Bay",sunday:"Chu Nhat"} as any)[scheduleConfig.day_of_week]} luc {scheduleConfig.hour}:00
 </strong>
 </div>
 {scheduleMsg && (
 <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 text-xs flex items-center gap-2">
 <Check size={14} />{scheduleMsg}
 </div>
 )}
 </div>
 <div className="flex items-center justify-end gap-3 px-6 py-4 border-t border-gray-800">
 <button onClick={() => setShowSchedule(false)} className="px-4 py-2 rounded-lg text-sm text-gray-400 hover:text-gray-300 transition-colors">Huy</button>
 <button onClick={handleSaveSchedule} disabled={scheduleSaving}
 className="bg-gradient-to-r from-violet-500 to-fuchsia-500 hover:from-violet-400 hover:to-fuchsia-400 text-white font-semibold py-2.5 px-6 rounded-lg transition-all shadow-lg shadow-violet-500/20 active:scale-95 text-sm flex items-center gap-2 disabled:opacity-50">
 {scheduleSaving ? <Loader2 size={14} className="animate-spin" /> : <Check size={14} />}
 Luu Schedule
 </button>
 </div>
 </div>
 </div>
 )}
 {/* Compare Modal */}
 {showCompare && compareData && (
 <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex items-center justify-center p-4" onClick={() => setShowCompare(false)}>
 <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl max-w-2xl w-full shadow-2xl max-h-[85vh] overflow-y-auto" onClick={e => e.stopPropagation()}>
 <div className="flex items-center justify-between px-6 py-4 border-b border-gray-800">
 <h2 className="text-white font-bold flex items-center gap-2"><TrendingUp size={18} className="text-violet-400" />So sanh voi audit truoc</h2>
 <button onClick={() => setShowCompare(false)} className="text-gray-500 hover:text-gray-300 transition-colors"><X size={18} /></button>
 </div>
 <div className="px-6 py-5 space-y-5">
 {compareData.previous ? (
 <>
 {/* Score comparison grid */}
 <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
 {[
 { label: "Overall", curr: compareData.current?.overall_score, prev: compareData.previous?.overall_score },
 { label: "On-Page", curr: compareData.current?.score_onpage, prev: compareData.previous?.score_onpage },
 { label: "Technical", curr: compareData.current?.score_technical, prev: compareData.previous?.score_technical },
 { label: "Speed", curr: compareData.current?.score_speed, prev: compareData.previous?.score_speed },
 { label: "Links", curr: compareData.current?.score_links, prev: compareData.previous?.score_links },
 ].map(c => {
 const diff = Math.round((c.curr ?? 0) - (c.prev ?? 0));
 return (
 <div key={c.label} className="bg-[#111315] rounded-xl p-3 border border-gray-800/60 text-center">
 <div className="text-[10px] text-gray-500 mb-2">{c.label}</div>
 <div className="text-xl font-bold text-white">{Math.round(c.curr ?? 0)}</div>
 <div className={`text-xs font-medium mt-1 ${diff > 0 ? "text-emerald-400" : diff < 0 ? "text-red-400" : "text-gray-500"}`}>
 {diff > 0 ? "+" : ""}{diff}
 </div>
 <div className="text-[10px] text-gray-600 mt-0.5">was {Math.round(c.prev ?? 0)}</div>
 </div>
 );
 })}
 </div>
 {/* Issue counts comparison */}
 <div className="bg-[#111315] rounded-xl p-4 border border-gray-800/60">
 <div className="text-xs text-gray-500 uppercase tracking-wider font-medium mb-3">Issues</div>
 <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
 {[
 { label: "Critical", curr: compareData.current?.critical_count || 0, prev: compareData.previous?.critical_count || 0, color: "#ef4444" },
 { label: "High", curr: compareData.current?.high_count || 0, prev: compareData.previous?.high_count || 0, color: "#f97316" },
 { label: "Medium", curr: compareData.current?.medium_count || 0, prev: compareData.previous?.medium_count || 0, color: "#eab308" },
 { label: "Pages", curr: compareData.current?.pages_crawled || 0, prev: compareData.previous?.pages_crawled || 0, color: "#6b7280" },
 ].map(c => {
 const diff = c.curr - c.prev;
 const isGood = c.label !== "Pages" ? diff <= 0 : diff >= 0;
 return (
 <div key={c.label} className="text-center">
 <div className="text-xs text-gray-500 mb-1">{c.label}</div>
 <div className="text-lg font-bold" style={{ color: c.color }}>{c.curr}</div>
 <div className={`text-[10px] font-medium ${isGood ? "text-emerald-400" : "text-red-400"}`}>
 {diff > 0 ? "+" : ""}{diff} vs truoc
 </div>
 </div>
 );
 })}
 </div>
 </div>
 <div className="text-xs text-gray-600 text-center">
 Audit truoc: {new Date(compareData.previous?.created_at).toLocaleDateString("vi-VN")} · {compareData.previous?.pages_crawled} trang
 </div>
 </>
 ) : (
 <div className="text-center py-8">
 <Info size={28} className="text-gray-600 mx-auto mb-3" />
 <p className="text-gray-400 text-sm">Chua co audit truoc de so sanh.</p>
 <p className="text-gray-600 text-xs mt-1">Chay them 1 audit nua de xem thay doi.</p>
 </div>
 )}
 </div>
 </div>
 </div>
 )}
 </div>
 );
}

// ═══════════════════════════════════════════════════════════════════
// ISSUE ROW
// ═══════════════════════════════════════════════════════════════════

// fix_mode → which Fix Center tab the CTA should open
type FixTab = "quick_wins" | "generated_files" | "redirect_delivery" | "developer_tasks" | "priority_map";
const FIX_MODE_TAB: Record<string, FixTab> = {
 auto_fix: "quick_wins",
 copy_snippet: "generated_files",
 form_based_generate: "generated_files",
 export_config: "developer_tasks",
 external_instruction: "developer_tasks",
};

function IssueRow({ issue, isActive, onToggle, onMarkFixed, isSelected, onSelect, showCheckbox, onFixRoute }: {
 issue: any; isActive: boolean; onToggle: () => void; onMarkFixed: () => void;
 isSelected?: boolean; onSelect?: () => void; showCheckbox?: boolean;
 onFixRoute?: (tab: FixTab) => void;
}) {
 const sev = SEV_COLORS[issue.severity] || SEV_COLORS.low;
 const isAgent = issue.category === "agent_readiness";
 const prio = issue.priority_tier ? PRIORITY_TIER[issue.priority_tier] : null;
 const [aiLoading, setAiLoading] = useState(false);
 const [aiSuggestion, setAiSuggestion] = useState<string | null>(null);

 const handleAiFix = async (e: React.MouseEvent) => {
 e.stopPropagation();
 if (aiLoading) return;
 setAiLoading(true);
 try {
 const res = await fetch(`${API_BASE}/api/v1/seo-audit/ai-fix`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 issue_type: issue.issue_type || issue.title,
 affected_url: issue.affected_url || "",
 current_title: issue.affected_value || "",
 word_count: 0,
 }),
 });
 const json = await res.json();
 setAiSuggestion(json.ai_suggestion || "Không có gợi ý.");
 } catch { setAiSuggestion("Lỗi kết nối. Vui lòng thử lại."); }
 finally { setAiLoading(false); }
 };

 return (
 <div className={`bg-[#1A1D21] border rounded-xl overflow-hidden transition-all ${
 isSelected ? "border-violet-500/40 bg-violet-500/[0.02]" : isActive ? "border-gray-700" : "border-gray-800 hover:border-gray-700/70"
 }`}>
 {/* Row header */}
 <div className="flex items-center gap-3 px-4 py-3 cursor-pointer" onClick={onToggle}>
 {showCheckbox && (
 <input type="checkbox" checked={isSelected || false}
 onChange={e => { e.stopPropagation(); onSelect?.(); }}
 onClick={e => e.stopPropagation()}
 className="accent-violet-500 w-3.5 h-3.5 shrink-0 cursor-pointer" />
 )}
 <div className="w-2 h-2 rounded-full shrink-0" style={{ background: sev.dot }} />
 <span className={`text-[10px] font-medium px-2 py-0.5 rounded ${sev.bg} ${sev.text} shrink-0`}>
 {issue.severity.toUpperCase()}
 </span>
 <span className="text-[10px] text-gray-600 min-w-[60px] shrink-0">{CAT_LABELS[issue.category]}</span>
 <span className="text-sm text-white font-medium flex-1 truncate">{issue.title}</span>
 {prio && (
 <span className={`text-[9px] px-1.5 py-0.5 rounded-full shrink-0 hidden md:inline ${prio.color}`}>{prio.label}</span>
 )}
 {!isAgent && issue.affected_value && (
 <span className="text-[10px] text-gray-500 max-w-[180px] truncate hidden md:inline">{issue.affected_value}</span>
 )}
 <ChevronDown size={14} className={`text-gray-600 transition-transform shrink-0 ${isActive ? "rotate-180" : ""}`} />
 </div>

 {/* Expanded detail */}
 {isActive && (
 <div className="px-4 pb-4 pt-1 border-t border-gray-800/60 space-y-3 animate-fade-in">
 {/* URL */}
 {issue.affected_url && (
 <div className="flex items-center gap-2 text-xs">
 <ExternalLink size={11} className="text-gray-500 shrink-0" />
 <a href={issue.affected_url} target="_blank" rel="noopener noreferrer" className="text-violet-400 hover:text-violet-300 truncate transition-colors">
 {issue.affected_url}
 </a>
 </div>
 )}

 {/* Description */}
 {issue.description && <p className="text-gray-500 text-xs">{issue.description}</p>}

 {/* Fix guide / Why it matters */}
 {issue.fix_guide && (
 <div className="p-3 bg-[#111315] rounded-lg border border-gray-800/60">
 <div className="flex items-center gap-1.5 text-xs text-amber-400 font-medium mb-1.5">
 <Info size={12} />{isAgent ? "Vì sao quan trọng" : "Cách fix"}
 </div>
 <p className="text-xs text-gray-300 leading-relaxed">{issue.fix_guide}</p>
 </div>
 )}

 {/* Remediation routing (Agent Readiness) — never a dead-end */}
 {isAgent && (issue.fix_owner || issue.fix_route) && (
 <div className="p-3 bg-gradient-to-r from-violet-500/[0.04] to-fuchsia-500/[0.04] rounded-lg border border-violet-500/20 space-y-2">
 <div className="flex flex-wrap items-center gap-2 text-[11px]">
 {issue.fix_owner && (
 <span className="px-2 py-0.5 rounded-full bg-blue-500/10 text-blue-400">👤 {issue.fix_owner}</span>
 )}
 {issue.fix_availability && (
 <span className="px-2 py-0.5 rounded-full bg-gray-500/10 text-gray-300">{FIX_AVAIL_LABEL[issue.fix_availability] || issue.fix_availability}</span>
 )}
 </div>
 {issue.fix_route && (
 <div className="text-[11px] text-gray-400 flex items-start gap-1.5">
 <ArrowRight size={11} className="mt-0.5 shrink-0 text-violet-400" />
 <span>{issue.fix_route}</span>
 </div>
 )}
 </div>
 )}

 {/* AI Suggestion */}
 {aiSuggestion && (
 <div className="p-3 bg-gradient-to-r from-violet-500/5 to-fuchsia-500/5 rounded-lg border border-violet-500/20">
 <div className="flex items-center gap-1.5 text-xs text-violet-400 font-medium mb-1.5">
 <Sparkles size={12} />Gợi ý từ AI
 </div>
 <p className="text-xs text-gray-300 leading-relaxed whitespace-pre-line">{aiSuggestion}</p>
 </div>
 )}

 {/* Actions */}
 <div className="flex items-center gap-2 pt-1 flex-wrap">
 {/* Agent Readiness: Next-Action CTA → routes into Fix Center (never a dead-end) */}
 {isAgent && issue.next_action_cta && onFixRoute && (
 <button onClick={(e) => { e.stopPropagation(); const rd = issue.remediation_meta?.redirect?.chain?.length ? "redirect_delivery" : (FIX_MODE_TAB[issue.fix_mode] || "priority_map"); onFixRoute(rd); }}
 className="text-xs text-white bg-gradient-to-r from-violet-500 to-fuchsia-500 hover:from-violet-400 hover:to-fuchsia-400 px-3 py-1.5 rounded-lg transition-all flex items-center gap-1.5 shadow-lg shadow-violet-500/20">
 <Wrench size={11} />{issue.next_action_cta}
 </button>
 )}
 {issue.affected_url && (
 <a href={issue.affected_url} target="_blank" rel="noopener noreferrer"
 className="text-xs text-gray-400 hover:text-gray-300 px-3 py-1.5 rounded-lg border border-gray-700 hover:border-gray-600 transition-all flex items-center gap-1.5">
 <ExternalLink size={11} />Xem trang
 </a>
 )}
 {!isAgent && (
 <button onClick={handleAiFix} disabled={aiLoading}
 className="text-xs text-violet-400 hover:text-violet-300 px-3 py-1.5 rounded-lg border border-violet-500/20 hover:border-violet-500/40 bg-violet-500/5 hover:bg-violet-500/10 transition-all flex items-center gap-1.5 disabled:opacity-50">
 {aiLoading ? <><Loader2 size={11} className="animate-spin" />Đang phân tích...</> : <><Sparkles size={11} />✨ AI Gợi ý</>}
 </button>
 )}
 <button onClick={onMarkFixed}
 className="text-xs text-emerald-400 hover:text-emerald-300 px-3 py-1.5 rounded-lg border border-emerald-500/20 hover:border-emerald-500/40 bg-emerald-500/5 hover:bg-emerald-500/10 transition-all flex items-center gap-1.5">
 <Check size={11} />Đánh dấu đã fix
 </button>
 </div>
 </div>
 )}
 </div>
 );
}

// ═══════════════════════════════════════════════════════════════════
// HISTORY VIEW
// ═══════════════════════════════════════════════════════════════════

function HistoryView({ sessions, onView, onRefresh }: { sessions: any[]; onView: (s: any) => void; onRefresh: () => void }) {
 return (
 <div className="animate-fade-in">
 <div className="flex items-center justify-between mb-4">
 <h2 className="text-white font-bold flex items-center gap-2"><History size={16} className="text-gray-400" />Lịch sử Audit</h2>
 <button onClick={onRefresh} className="text-xs text-gray-400 hover:text-gray-300 flex items-center gap-1.5 transition-colors"><RefreshCw size={12} />Refresh</button>
 </div>

 <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl overflow-hidden">
 {/* Table header */}
 <div className="grid grid-cols-[1.5fr_80px_60px_70px_60px_80px_60px] gap-3 px-4 py-3 border-b border-gray-800 text-[10px] text-gray-500 uppercase tracking-wider font-medium">
 <span>Thời gian</span><span>Trang</span><span>Score</span><span>Critical</span><span>High</span><span>Thay đổi</span><span></span>
 </div>

 {/* Table rows */}
 {sessions.map(s => (
 <div key={s.id} className="grid grid-cols-[1.5fr_80px_60px_70px_60px_80px_60px] gap-3 px-4 py-3 border-b border-gray-800/60 hover:bg-white/[0.02] transition-all items-center text-sm">
 <div>
 <span className="text-gray-300 text-xs">{new Date(s.created_at).toLocaleDateString("vi-VN")}</span>
 <span className="text-gray-600 text-[10px] block">{s.completed_at ? new Date(s.completed_at).toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" }) : "—"}</span>
 </div>
 <span className="text-gray-400 text-xs">{s.pages_crawled}</span>
 <span className="font-bold" style={{ color: scoreColor(s.overall_score) }}>{Math.round(s.overall_score ?? 0)}</span>
 <span className="text-red-400 text-xs font-medium">{s.critical_count || 0}</span>
 <span className="text-orange-400 text-xs font-medium">{s.high_count || 0}</span>
 <span className={`text-xs font-medium ${(s.score_change ?? 0) >= 0 ? "text-emerald-400" : "text-red-400"}`}>
 {s.score_change != null ? `${s.score_change >= 0 ? "+" : ""}${s.score_change}` : "—"}
 </span>
 <button onClick={() => onView(s)} className="text-xs text-violet-400 hover:text-violet-300 transition-colors">Xem</button>
 </div>
 ))}

 {sessions.length === 0 && (
 <div className="text-center py-8 text-gray-500 text-sm">Chưa có audit nào.</div>
 )}
 </div>
 </div>
 );
}

// ═══════════════════════════════════════════════════════════════════
// START MODAL
// ═══════════════════════════════════════════════════════════════════

function StartModal({ onStart, onClose }: { onStart: (c: any) => void; onClose: () => void }) {
 const [crawlLimit, setCrawlLimit] = useState(100);
 const [crawlScope, setCrawlScope] = useState("full");
 const [checkSpeed, setCheckSpeed] = useState(false);
 const [checkLinks, setCheckLinks] = useState(true);

 // Workspace / site URL state
 const [workspaces, setWorkspaces] = useState<any[]>([]);
 const [selectedSiteUrl, setSelectedSiteUrl] = useState("");
 const [loadingWs, setLoadingWs] = useState(true);
 const [customUrl, setCustomUrl] = useState("");
 const [useCustom, setUseCustom] = useState(false);

 // Load workspaces on mount
 useEffect(() => {
 (async () => {
 try {
 const res = await fetch(`${API_BASE}/api/v1/workspaces`);
 const data = await res.json();
 const list = Array.isArray(data) ? data : data.workspaces || [];
 setWorkspaces(list);
 if (list.length > 0) {
 setSelectedSiteUrl(list[0].site_url || "");
 }
 } catch { /* */ }
 finally { setLoadingWs(false); }
 })();
 }, []);

 const activeSiteUrl = useCustom ? customUrl : selectedSiteUrl;

 const estimateTime = () => {
 const base = crawlLimit === 0 ? 60 : crawlLimit <= 100 ? 3 : crawlLimit <= 500 ? 12 : 30;
 return base + (checkSpeed ? 15 : 0) + (checkLinks ? 5 : 0);
 };

 return (
 <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex items-center justify-center p-4" onClick={onClose}>
 <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl max-w-lg w-full shadow-2xl max-h-[90vh] overflow-y-auto" onClick={e => e.stopPropagation()}>
 {/* Header */}
 <div className="flex items-center justify-between px-6 py-4 border-b border-gray-800">
 <h2 className="text-white font-bold flex items-center gap-2"><Settings2 size={18} className="text-violet-400" />Cau hinh SEO Audit</h2>
 <button onClick={onClose} className="text-gray-500 hover:text-gray-300 transition-colors"><X size={18} /></button>
 </div>

 {/* Body */}
 <div className="px-6 py-5 space-y-5">

 {/* ── WEBSITE TO AUDIT ──────────────────────── */}
 <div>
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-2 font-medium">Website can audit</label>
 {loadingWs ? (
 <div className="flex items-center gap-2 p-3 bg-[#111315] rounded-lg text-sm text-gray-500">
 <Loader2 size={14} className="animate-spin" />Dang tai danh sach workspace...
 </div>
 ) : workspaces.length > 0 ? (
 <>
 {/* Workspace selector */}
 <div className="space-y-2">
 {workspaces.map(ws => (
 <button key={ws.id}
 onClick={() => { setSelectedSiteUrl(ws.site_url); setUseCustom(false); }}
 className={`w-full flex items-center gap-3 p-3 rounded-lg border transition-all text-left ${
 !useCustom && selectedSiteUrl === ws.site_url
 ? "border-violet-500/50 bg-violet-500/5"
 : "border-gray-700 hover:border-gray-600 bg-[#111315]"
 }`}
 >
 <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-violet-500/20 to-fuchsia-500/20 flex items-center justify-center shrink-0">
 <Globe size={14} className="text-violet-400" />
 </div>
 <div className="flex-1 min-w-0">
 <span className="text-sm font-medium text-white block truncate">{ws.name}</span>
 <span className="text-[10px] text-gray-500 block truncate">{ws.site_url}</span>
 </div>
 {!useCustom && selectedSiteUrl === ws.site_url && (
 <Check size={16} className="text-violet-400 shrink-0" />
 )}
 </button>
 ))}
 </div>

 {/* Custom URL toggle */}
 <button
 onClick={() => setUseCustom(!useCustom)}
 className={`mt-2 w-full text-left px-3 py-2 rounded-lg text-xs transition-all ${
 useCustom ? "text-violet-400 bg-violet-500/5 border border-violet-500/30" : "text-gray-500 hover:text-gray-400"
 }`}
 >
 + Nhap URL khac
 </button>

 {useCustom && (
 <input
 type="url"
 value={customUrl}
 onChange={e => setCustomUrl(e.target.value)}
 placeholder="https://example.com"
 className="mt-2 w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-violet-500/50 focus:outline-none transition-all placeholder-gray-600"
 autoFocus
 />
 )}
 </>
 ) : (
 /* No workspaces — manual URL input */
 <div className="space-y-2">
 <div className="p-3 rounded-lg bg-amber-500/5 border border-amber-500/20 text-xs text-amber-400 flex items-center gap-2">
 <AlertTriangle size={14} />Chua co workspace nao. Nhap URL thu cong:
 </div>
 <input
 type="url"
 value={customUrl}
 onChange={e => { setCustomUrl(e.target.value); setUseCustom(true); }}
 placeholder="https://example.com"
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-violet-500/50 focus:outline-none transition-all placeholder-gray-600"
 autoFocus
 />
 </div>
 )}

 {/* Current selection preview */}
 {activeSiteUrl && (
 <div className="mt-2 flex items-center gap-2 p-2.5 bg-[#111315] rounded-lg text-xs">
 <Globe size={12} className="text-violet-400 shrink-0" />
 <span className="text-gray-400">Se audit:</span>
 <span className="text-white font-medium truncate">{activeSiteUrl}</span>
 </div>
 )}
 </div>

 {/* Crawl limit */}
 <div>
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-2 font-medium">So trang can audit</label>
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
 {[
 { val: 100, label: "100 trang", sub: "~3 phut", tag: null },
 { val: 500, label: "500 trang", sub: "~12 phut", tag: "Pho bien" },
 { val: 2000, label: "2,000 trang", sub: "~30 phut", tag: null },
 { val: 0, label: "Toan bo site", sub: "60+ phut", tag: null },
 ].map(opt => (
 <button key={opt.val}
 onClick={() => setCrawlLimit(opt.val)}
 className={`relative flex flex-col items-start p-3 rounded-lg border transition-all text-left ${
 crawlLimit === opt.val
 ? "border-violet-500/50 bg-violet-500/5"
 : "border-gray-700 hover:border-gray-600 bg-[#111315]"
 }`}
 >
 <span className="text-sm font-medium text-white">{opt.label}</span>
 <span className="text-[10px] text-gray-500">{opt.sub}</span>
 {opt.tag && (
 <span className="absolute top-2 right-2 text-[9px] px-1.5 py-0.5 rounded-full bg-violet-500 text-white font-medium">{opt.tag}</span>
 )}
 </button>
 ))}
 </div>
 </div>

 {/* Scope */}
 <div>
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-2 font-medium">Pham vi</label>
 <select value={crawlScope} onChange={e => setCrawlScope(e.target.value)}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-violet-500/50 focus:outline-none transition-all">
 <option value="full">Toan bo site</option>
 <option value="blog">Chi Blog (/blog/...)</option>
 <option value="service">Chi Services (/dich-vu/...)</option>
 <option value="product">Chi Products (/san-pham/...)</option>
 </select>
 </div>

 {/* Options */}
 <div>
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-2 font-medium">Kiem tra them</label>
 <div className="space-y-2">
 {[
 { label: "Broken Links", sub: "Kiem tra internal links 404 (+5 phut)", checked: checkLinks, setter: setCheckLinks },
 { label: "Toc do trang (PSI)", sub: "PageSpeed Insights (+15 phut)", checked: checkSpeed, setter: setCheckSpeed },
 ].map(opt => (
 <label key={opt.label} className="flex items-center justify-between p-3 rounded-lg border border-gray-700 hover:border-gray-600 cursor-pointer transition-all">
 <div>
 <span className="text-sm text-white font-medium block">{opt.label}</span>
 <span className="text-[10px] text-gray-500">{opt.sub}</span>
 </div>
 <input type="checkbox" checked={opt.checked} onChange={e => opt.setter(e.target.checked)} className="accent-violet-500 w-4 h-4" />
 </label>
 ))}
 </div>
 </div>

 {/* Estimate */}
 <div className="flex items-center gap-2 p-3 bg-[#111315] rounded-lg text-sm text-gray-400">
 <Clock size={14} className="text-gray-500" />
 Uoc tinh: ~<strong className="text-white">{estimateTime()}</strong> phut
 </div>
 </div>

 {/* Footer */}
 <div className="flex items-center justify-end gap-3 px-6 py-4 border-t border-gray-800">
 <button onClick={onClose} className="px-4 py-2 rounded-lg text-sm text-gray-400 hover:text-gray-300 transition-colors">Huy</button>
 <button
 onClick={() => onStart({ site_url: activeSiteUrl, crawl_limit: crawlLimit, crawl_scope: crawlScope, check_speed: checkSpeed, check_links: checkLinks })}
 disabled={!activeSiteUrl}
 className="bg-gradient-to-r from-violet-500 to-fuchsia-500 hover:from-violet-400 hover:to-fuchsia-400 disabled:from-gray-700 disabled:to-gray-700 disabled:text-gray-500 text-white font-semibold py-2.5 px-6 rounded-lg transition-all shadow-lg shadow-violet-500/20 active:scale-95 text-sm flex items-center gap-2 disabled:shadow-none"
 >
 <Play size={14} />Bat dau Audit
 </button>
 </div>
 </div>
 </div>
 );
}

// ═══════════════════════════════════════════════════════════════════
// SHARED UI COMPONENTS
// ═══════════════════════════════════════════════════════════════════

function ScoreRing({ score, size = 80 }: { score: number | null | undefined; size?: number }) {
 const val = Math.round(score ?? 0);
 const color = scoreColor(val);
 const r = (size - 10) / 2;
 const circ = 2 * Math.PI * r;
 const dash = (val / 100) * circ;

 return (
 <div className="relative" style={{ width: size, height: size }}>
 <svg className="-rotate-90" width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
 <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#1f2937" strokeWidth="6" />
 <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth="6" strokeLinecap="round"
 strokeDasharray={`${dash} ${circ}`}
 style={{ transition: "stroke-dasharray 1.2s ease" }}
 />
 </svg>
 <div className="absolute inset-0 flex flex-col items-center justify-center">
 <span className="font-bold text-white" style={{ fontSize: size * 0.28 }}>{val}</span>
 </div>
 </div>
 );
}

function ScoreBar({ score }: { score: number | null | undefined }) {
 const val = Math.max(0, Math.min(100, Math.round(score ?? 0)));
 return (
 <div className="h-1.5 bg-gray-800 rounded-full overflow-hidden">
 <div className="h-full rounded-full transition-all duration-1000" style={{ width: `${val}%`, background: scoreColor(val) }} />
 </div>
 );
}
