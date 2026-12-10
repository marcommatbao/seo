"use client";
import React, {
 useState, useEffect, useCallback, useMemo, useRef
} from "react";
import {
 Calendar, Zap, AlertTriangle, Lightbulb, FileEdit, PenTool, Eye, CalendarClock, CheckCircle, XCircle, CalendarPlus, Sparkles
} from "lucide-react";
import { WorkspaceSwitcher } from "@/components/WorkspaceSwitcher";
import { useWorkspaceContextSync } from "@/hooks/useWorkspaceContextSync";
import { getUrlWorkspaceId } from "@/lib/workspaceUrl";

import CalendarTab from "./components/CalendarTab";
import KanbanTab from "./components/KanbanTab";
import ListView from "./components/ListView";
import AnalyticsTab from "./components/AnalyticsTab";
import TopicalMapTab from "./components/TopicalMapTab";
import type { ContentItemTab } from "./components/ContentItemModal";
import ContentItemModal from "./components/ContentItemModal";
import PlanSelector from "./components/PlanSelector";
import KpiBar from "./components/KpiBar";

// We need AutoPopulateModal - we can re-create or copy it from content-calendar
import AutoPopulateModal from "./components/AutoPopulateModal";

import { isUnscheduled, latestFirst } from "./backlog";
import styles from "./ContentPlanner.module.css";

const API = process.env.NEXT_PUBLIC_API_URL
 ?? "";

interface WorkspaceOption {
 id: number;
 name: string;
 site_url?: string;
}

// ── Types ──────────────────────────────

type Tab = "calendar" | "kanban" | "list" | "analytics" | "topical-map";

export interface ContentItem {
 id: string;
 article_id?: string | null;
 plan_id?: string;
 workspace_id: string;
 title: string;
 slug?: string;
 content_type: string;
 status: string;
 priority: string;
 assigned_to?: string;
 primary_keyword?: string;
 target_keywords: string[];
 funnel_stage?: string;
 search_intent?: string;
 word_count_target?: number;
 word_count_actual?: number;
 word_count_pct: number;
 publish_date?: string;
 deadline?: string;
 is_overdue: boolean;
 has_brief: boolean;
 notes?: string;
 tags: string[];
 created_at: string;
 updated_at: string;
}

export interface ContentPlan {
 id: string;
 name: string;
 description?: string;
 month: string;
 target_posts: number;
 status: string;
 published_count: number;
 progress_pct: number;
 total_items: number;
}

const STATUS_CFG: Record<string, { label: string; color: string; bg: string; border: string }> = {
 idea: { label: "Ý tưởng", color: "#a78bfa", bg: "rgba(167,139,250,.12)", border: "rgba(167,139,250,.3)" },
 outline: { label: "Outline", color: "#60a5fa", bg: "rgba(96,165,250,.12)", border: "rgba(96,165,250,.3)" },
 writing: { label: "Đang viết", color: "#38bdf8", bg: "rgba(56,189,248,.12)", border: "rgba(56,189,248,.3)" },
 review: { label: "Chờ review", color: "#fbbf24", bg: "rgba(251,191,36,.12)", border: "rgba(251,191,36,.3)" },
 scheduled: { label: "Đã lên lịch",color: "#f97316", bg: "rgba(249,115,22,.12)", border: "rgba(249,115,22,.3)" },
 published: { label: "Đã đăng", color: "#4ade80", bg: "rgba(74,222,128,.12)", border: "rgba(74,222,128,.3)" },
 cancelled: { label: "Đã hủy", color: "#6b7280", bg: "rgba(107,114,128,.12)", border: "rgba(107,114,128,.3)" },
};

const TYPE_COLORS: Record<string, string> = {
 blog: "#4ade80", service: "#60a5fa", product: "#f97316",
 landing: "#a78bfa", case_study: "#f472b6", news: "#fbbf24",
};

const TABS: { id: Tab; label: string }[] = [
 { id: "calendar", label: "📅 Calendar" },
 { id: "kanban", label: "🗂 Kanban" },
 { id: "list", label: "📋 List" },
 { id: "topical-map", label: "🌐 Topical Map" },
 { id: "analytics", label: "📊 Analytics" },
];

// ── Page ───────────────────────────────

export default function ContentPlannerPage() {
 const [workspaces, setWorkspaces] = useState<WorkspaceOption[]>([]);
 // Default to the globally-selected site (store/?workspace=) so an item just
 // saved from another module (e.g. Content Engine's "Lưu vào Planner") shows
 // up here instead of whichever workspace happens to load first.
 const [wsId, setWsId] = useState<string>(String(getUrlWorkspaceId()));

 // Keep this page's site in sync with the global workspace store + URL.
 useWorkspaceContextSync(workspaces, Number(wsId), (id) => setWsId(String(id)));

 // Fetch workspaces on mount
 useEffect(() => {
 fetch(`${API}/api/v1/workspaces/`)
 .then(r => r.ok ? r.json() : Promise.reject(`HTTP ${r.status}`))
 .then(data => {
 const list: WorkspaceOption[] = data.workspaces || data || [];
 setWorkspaces(list);
 if (list.length > 0 && !list.some(w => String(w.id) === wsId)) {
 setWsId(String(list[0].id));
 }
 })
 .catch((err) => {
   console.error("Workspaces load failed:", err);
   setError("Không tải được danh sách workspace. Vui lòng tải lại trang.");
 });
 }, []);

 const [activeTab, setActiveTab]
 = useState<Tab>("calendar");
 const [unscheduledScope, setUnscheduledScope] = useState<string | null>(null);
 const [itemsComplete, setItemsComplete] = useState(false);
 const [loadedScope, setLoadedScope] = useState("");
 const itemsRequest = useRef(0);
 const [items, setItems]
 = useState<ContentItem[]>([]);
 const [plans, setPlans]
 = useState<ContentPlan[]>([]);
 const [currentPlanId,setCurrentPlanId]
 = useState<string | null>(null);
 const [currentMonth, setCurrentMonth]
 = useState(
 new Date().toISOString().slice(0, 7)
 );
 const [loading, setLoading]
 = useState(false);
 const [error, setError]
 = useState<string | null>(null);
 const [initialTab, setInitialTab] = useState<ContentItemTab>("info");
 const [modalOpen, setModalOpen]
 = useState(false);
 const [editingItem, setEditingItem]
 = useState<Partial<ContentItem> | null>(null);

 // New states for UX Upgrade
 const [filters, setFilters] = useState({ page_type: "", status: "", priority: "" });
 const [showAutoModal, setShowAutoModal] = useState(false);
 
 // Overdue banner states
 const [overdueItems, setOverdueItems] = useState<any[]>([]);
 const [overdueDismissed, setOverdueDismissed] = useState(false);
 const [overdueExpanded, setOverdueExpanded] = useState(false);

 const [showSmartSchedule, setShowSmartSchedule] = useState(false);
 const [smartScheduling, setSmartScheduling] = useState(false);

 const [smartSuggestions, setSmartSuggestions] = useState<any[]>([]);
 const [fetchingSchedule, setFetchingSchedule] = useState(false);

 const checkSmartSchedule = async () => {
   if (showSmartSchedule) {
     setShowSmartSchedule(false);
     return;
   }
   setShowSmartSchedule(true);
   setFetchingSchedule(true);
   setSmartSuggestions([]);
   try {
     const unscheduled = items.filter(i =>
       !i.publish_date && !['published', 'cancelled'].includes(i.status)
     );
     if (unscheduled.length === 0) {
       setFetchingSchedule(false);
       return;
     }

     const payload = unscheduled.map(i => ({
       id: i.id,
       title: i.title,
       priority: i.priority,
       primary_keyword: i.primary_keyword,
       content_type: i.content_type
     }));

     const res = await fetch(`${API}/api/v1/content-planner/items/smart-schedule`, {
       method: "POST",
       headers: { "Content-Type": "application/json" },
       body: JSON.stringify({ workspace_id: Number(wsId), items: payload })
     });
     if (!res.ok) throw new Error(`HTTP ${res.status}`);
     const data = await res.json();
     if (data.success && Array.isArray(data.suggestions)) {
       const merged = data.suggestions.map((s: any) => {
         const matched = payload.find(o => String(o.id) === String(s.id));
         return {
           id: s.id,
           suggestedDate: s.suggestedDate,
           reason: s.reason,
           title: matched?.title || "Unknown",
           priority: matched?.priority || "medium",
         };
       });
       setSmartSuggestions(merged);
     }
   } catch(err) {
     console.error(err);
   } finally {
     setFetchingSchedule(false);
   }
 };

 const applySmartSchedule = async () => {
 setSmartScheduling(true);
 try {
 for (const s of smartSuggestions) {
 await handleUpdateItem(s.id, { publish_date: s.suggestedDate, status: 'scheduled' });
 }
 setShowSmartSchedule(false);
 } catch (err) {
   console.error("Apply smart schedule failed:", err);
   setError("Lỗi khi áp dụng lịch, vui lòng thử lại.");
 } finally {
 setSmartScheduling(false);
 }
 };

 const fetchOverdue = useCallback(async () => {
 try {
 const res = await fetch(`${API}/api/v1/content-calendar/overdue?workspace_id=${wsId}`);
 const json = await res.json();
 setOverdueItems(json.items || []);
 } catch { /* */ }
 }, [wsId]);

 useEffect(() => {
 fetchOverdue();
 const timer = setInterval(fetchOverdue, 30 * 60 * 1000); // re-check every 30 min
 return () => clearInterval(timer);
 }, [fetchOverdue]);

 // ── Fetch plans ────────────────────
 const fetchPlans = useCallback(async () => {
 try {
 const res = await fetch(
 `${API}/api/v1/content-planner/plans`
 + `?workspace_id=${wsId}`
 );
 if (!res.ok) return;
 const data = await res.json();
 setPlans(Array.isArray(data) ? data : []);
 } catch (err) {
 console.error("fetchPlans:", err);
 }
 }, [wsId]);

 // ── Fetch items ────────────────────
 const fetchItems = useCallback(async () => {
 const request = ++itemsRequest.current;
 setLoading(true);
 setError(null);
 try {
 const params = new URLSearchParams({
 workspace_id: wsId,
 per_page: "200",
 });
 if (currentPlanId) {
 params.set("plan_id", currentPlanId);
 }
 if (filters.page_type) params.set("content_type", filters.page_type);
 if (filters.status) params.set("status", filters.status);
 if (filters.priority) params.set("priority", filters.priority);
 const res = await fetch(
 `${API}/api/v1/content-planner/items?${params}`
 );
 if (!res.ok) throw new Error(
 `Lỗi ${res.status}: ${res.statusText}`
 );
 const data = await res.json();
 if (request !== itemsRequest.current) return;
 setItems(data.items ?? []);
 setLoadedScope(JSON.stringify([wsId, currentPlanId, filters]));
 setItemsComplete(typeof data.total === "number" && data.total <= (data.items ?? []).length);
 } catch (err: any) {
 if (request === itemsRequest.current) setError(err.message);
 } finally {
 if (request === itemsRequest.current) setLoading(false);
 }
 }, [currentPlanId, wsId, filters, setError]);

 useEffect(() => { fetchPlans(); }, [fetchPlans, wsId]);
 useEffect(() => { fetchItems(); }, [fetchItems, wsId, filters]);

 // ── Update item (optimistic) ───────
 const handleUpdateItem = useCallback(
 async (
 itemId: string,
 payload: Partial<ContentItem>
 ) => {
 // Optimistic: cập nhật UI trước
 setItems(prev =>
 prev.map(i =>
 i.id === itemId
 ? { ...i, ...payload }
 : i
 )
 );
 try {
 const res = await fetch(
 `${API}/api/v1/content-planner/items/${itemId}`
 + `?workspace_id=${wsId}`,
 {
 method: "PATCH",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify(payload),
 }
 );
 if (!res.ok) throw new Error("Update failed");
 const updated: ContentItem = await res.json();
 setItems(prev =>
 prev.map(i =>
 i.id === itemId ? updated : i
 )
 );
 } catch (err) {
 // Rollback nếu lỗi
 fetchItems();
 throw err;
 }
 },
 [fetchItems]
 );

 // ── Delete item ────────────────────
 const handleDeleteItem = useCallback(
 async (itemId: string) => {
 setItems(prev =>
 prev.filter(i => i.id !== itemId)
 );
 try {
 await fetch(
 `${API}/api/v1/content-planner/items/${itemId}`
 + `?workspace_id=${wsId}`,
 { method: "DELETE" }
 );
 } catch {
 fetchItems();
 }
 },
 [fetchItems]
 );

 // ── Bulk update ────────────────────
 const handleBulkUpdate = useCallback(
 async (
 ids: string[],
 payload: Record<string, any>
 ) => {
 const res = await fetch(
 `${API}/api/v1/content-planner/items/bulk`
 + `?workspace_id=${wsId}`,
 {
 method: "PATCH",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ ids, ...payload }),
 }
 );
 if (!res.ok) throw new Error("Bulk update failed");
 await fetchItems();
 },
 [fetchItems]
 );

 // ── Modal helpers ──────────────────
 const openCreate = (
 defaults?: Partial<ContentItem>
 ) => {
 setInitialTab("info");
 setEditingItem(defaults ?? null);
 setModalOpen(true);
 };
 const openEdit = (item: ContentItem, tab: ContentItemTab = "info") => {
 setInitialTab(tab);
 setEditingItem(item);
 setModalOpen(true);
 };

 // ── KPI ────────────────────────────
 const kpis = {
 total: items.length,
 published: items.filter(
 i => i.status === "published"
 ).length,
 inProgress: items.filter(
 i => ["writing","reviewing"].includes(i.status)
 ).length,
 overdue: items.filter(i => i.is_overdue).length,
 progressPct: items.length
 ? Math.round(
 items.filter(
 i => i.status === "published"
 ).length / items.length * 100
 )
 : 0,
 };

 // ── Render ─────────────────────────
 if (error) {
 return (
 <div className={styles.errorState}>
 <p>⚠️ {error}</p>
 <button onClick={fetchItems}>
 Thử lại
 </button>
 </div>
 );
 }

 return (
 <div className={`${styles.plannerControls} min-h-screen bg-[#111315] text-gray-300 font-sans pb-8`}>
 {/* ── OVERDUE BANNER ──────────────────────────────── */}
 {overdueItems.length > 0 && !overdueDismissed && (() => {
 const oldest = overdueItems[0];
 const daysLate = Math.floor((Date.now() - new Date(oldest.deadline_date).getTime()) / 86400000);
 const isCritical = overdueItems.length >= 3;
 return (
 <div className={`sticky top-0 z-40 text-white px-6 py-3 flex items-center gap-4 flex-wrap shadow-lg ${
 isCritical ? "bg-red-500" : "bg-orange-500"
 }`} style={{ animation: "slideDown .3s cubic-bezier(.16,1,.3,1)" }}>
 <div className="flex items-center gap-2 flex-1 min-w-0">
 <AlertTriangle size={18} className="shrink-0" />
 <div>
 <strong className="text-sm block">
 {overdueItems.length === 1 ? "1 bài viết quá deadline" : `${overdueItems.length} bài viết quá deadline`}
 </strong>
 <span className="text-xs opacity-85 block mt-0.5">
 {overdueItems.length === 1
 ? `"${oldest.title}" — trễ ${daysLate} ngày`
 : `Trễ lâu nhất: "${oldest.title}" (${daysLate} ngày)`}
 </span>
 </div>
 </div>
 <div className="flex items-center gap-2 shrink-0">
 {overdueItems.length > 1 && (
 <button onClick={() => setOverdueExpanded(e => !e)}
 className="text-sm px-3 py-1 rounded-lg bg-white/15 hover:bg-white/25 transition-colors">
 {overdueExpanded ? "Thu gọn" : "Xem tất cả"}
 </button>
 )}
 <button onClick={() => { setFilters(f => ({ ...f, status: "" })); setActiveTab("list"); }}
 className="text-sm font-semibold px-3 py-1 rounded-lg bg-white text-red-500 hover:bg-white/90 transition-colors">
 Xử lý ngay
 </button>
 <button onClick={() => setOverdueDismissed(true)} title="Ẩn thông báo"
 className="w-7 h-7 rounded-full bg-white/15 hover:bg-white/30 flex items-center justify-center text-xs transition-colors">✕</button>
 </div>
 {overdueExpanded && (
 <div className="w-full border-t border-white/20 pt-2 flex flex-col gap-1">
 {overdueItems.slice(0, 5).map(item => {
 const d = Math.floor((Date.now() - new Date(item.deadline_date).getTime()) / 86400000);
 return (
 <div key={item.id} onClick={() => { openEdit(item); }}
 className="flex items-center gap-2 px-2 py-1.5 rounded-lg hover:bg-white/10 cursor-pointer text-sm transition-colors">
 <span className="w-2 h-2 rounded-full shrink-0" style={{ background: item.page_type_color }} />
 <span className="flex-1 truncate">{item.title}</span>
 <span className="text-xs font-bold opacity-85">-{d}d</span>
 <span className="text-xs bg-white/15 px-1.5 py-0.5 rounded-full" style={{ color: item.status_color }}>{item.status_label}</span>
 </div>
 );
 })}
 {overdueItems.length > 5 && <div className="text-xs opacity-75 px-2 py-1">+{overdueItems.length - 5} bài nữa...</div>}
 </div>
 )}
 </div>
 );
 })()}

 <div className="px-6 pt-6 w-full">
 {/* Header */}
 <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-6">
 <div className="flex items-center gap-3">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-emerald-500 to-teal-500 flex items-center justify-center shadow-lg shadow-emerald-500/20">
 <Calendar className="text-white" size={20} />
 </div>
 <div className="flex items-center gap-3">
 <div>
 <h1 className="text-xl font-bold text-white leading-tight">Content Planner</h1>
 <p className="text-gray-500 text-xs">Phân bổ nguồn lực & lập kế hoạch chi tiết</p>
 </div>
 <div className="h-6 w-px bg-gray-800 mx-2 hidden md:block" />
 
 {/* Workspace Selector */}
 <WorkspaceSwitcher value={Number(wsId)} onChange={(id) => setWsId(String(id))} />
 
 {/* Plan Selector */}
 <div className="ml-2">
 <PlanSelector
 plans={plans}
 currentPlanId={currentPlanId}
 onSelect={setCurrentPlanId}
 />
 </div>
 </div>
 </div>
 <div className="flex items-center gap-2">
 <button onClick={checkSmartSchedule}
 className="px-3 py-2 rounded-lg text-sm text-violet-400 hover:text-violet-300 border border-violet-500/30 hover:border-violet-500/50 bg-violet-500/10 transition-all flex items-center gap-1.5 focus:outline-none active:scale-95">
 <Sparkles size={14} />AI Schedule
 </button>
 <button onClick={() => setShowAutoModal(true)}
 className="px-3 py-2 rounded-lg text-sm text-gray-400 hover:text-gray-300 border border-gray-700 hover:border-gray-600 transition-all flex items-center gap-1.5 focus:outline-none active:scale-95">
 <Zap size={14} />Auto-populate
 </button>
 <button
 className="bg-gradient-to-r from-emerald-500 to-teal-500 hover:from-emerald-400 hover:to-teal-400 text-white font-semibold py-2 px-4 rounded-lg transition-all flex items-center gap-2 shadow-lg shadow-emerald-500/20 active:scale-95 text-sm h-full"
 onClick={() => openCreate()}
 >
 <span className="text-lg leading-none mt-[-2px]">+</span> Thêm Content
 </button>
 </div>
 </div>

 {/* Main KPI Bar */}
 <KpiBar kpis={kpis} loading={loading} />

 {/* Filters + View Switcher */}
 <div className="flex flex-wrap items-center justify-between gap-3 mb-4 mt-2">
 {/* Fillters */}
 <div className="flex items-center gap-2">
 <select aria-label="Loại trang" value={filters.page_type} onChange={e => setFilters(f => ({ ...f, page_type: e.target.value }))}
 className="bg-[#1A1D21] border border-gray-800 rounded-lg px-3 py-1.5 text-xs text-gray-400 focus:outline-none focus:border-emerald-500/50 transition-all">
 <option value="">Tất cả loại</option>
 <option value="blog">Blog</option><option value="service">Service</option>
 <option value="product">Product</option><option value="landing">Landing</option>
 <option value="case_study">Case Study</option><option value="news">News</option>
 </select>
 <select aria-label="Trạng thái" value={filters.status} onChange={e => setFilters(f => ({ ...f, status: e.target.value }))}
 className="bg-[#1A1D21] border border-gray-800 rounded-lg px-3 py-1.5 text-xs text-gray-400 focus:outline-none focus:border-emerald-500/50 transition-all">
 <option value="">Tất cả status</option>
 {Object.entries(STATUS_CFG).filter(([k]) => k !== "cancelled").map(([k, v]) => (
 <option key={k} value={k}>{v.label}</option>
 ))}
 </select>
 <select aria-label="Độ ưu tiên" value={filters.priority} onChange={e => setFilters(f => ({ ...f, priority: e.target.value }))}
 className="bg-[#1A1D21] border border-gray-800 rounded-lg px-3 py-1.5 text-xs text-gray-400 focus:outline-none focus:border-emerald-500/50 transition-all">
 <option value="">Tất cả ưu tiên</option>
 <option value="low">Low</option><option value="medium">Medium</option>
 <option value="high">High</option><option value="urgent">Urgent</option>
 </select>
 
 {/* Legend */}
 <div className="hidden lg:flex items-center gap-2 ml-4">
 {Object.entries(TYPE_COLORS).slice(0, 4).map(([k, c]) => (
 <span key={k} className="flex items-center gap-1 text-[10px] text-gray-600">
 <span className="w-2 h-2 rounded-full" style={{ background: c }} />{k}
 </span>
 ))}
 </div>
 </div>

 {/* Tab Bar */}
 <div className="flex bg-[#1A1D21] border border-gray-800 rounded-lg overflow-hidden shrink-0">
 {TABS.map(t => {
 const isActive = activeTab === t.id;
 return (
 <button
 key={t.id}
 className={`px-3.5 py-1.5 text-xs font-medium transition-all flex items-center gap-1.5 ${
 isActive ? "bg-emerald-500/15 text-emerald-400" : "text-gray-500 hover:text-gray-300 hover:bg-white/[0.03]"
 }`}
 onClick={() => setActiveTab(t.id)}
 >
 {t.label}
 </button>
 )
 })}
 </div>
 </div>

 {/* Smart Scheduling Panel */}
 {showSmartSchedule && (
 <div className="bg-[#1A1D21] border border-violet-500/30 rounded-xl p-4 mb-4 animate-fade-in">
 <div className="flex items-center justify-between mb-3">
 <h3 className="text-white font-bold text-sm flex items-center gap-2">
 <Sparkles size={16} className="text-violet-400" />AI Smart Schedule — Gợi ý lịch xuất bản
 </h3>
 <button onClick={() => setShowSmartSchedule(false)} className="text-gray-500 hover:text-white text-xs">✕ Đóng</button>
 </div>
 {smartSuggestions.length === 0 ? (
 <p className="text-gray-500 text-xs">✅ Tất cả content đã có ngày publish hoặc đã xuất bản. Không có gì cần lên lịch.</p>
 ) : (
 <>
 <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2 mb-3">
 {smartSuggestions.map(s => (
 <div key={s.id} className="bg-[#111315] border border-gray-800 rounded-lg p-2.5 flex items-center gap-2">
 <span className={`w-2 h-2 rounded-full shrink-0 ${s.priority === 'urgent' ? 'bg-red-500' : s.priority === 'high' ? 'bg-amber-500' : s.priority === 'medium' ? 'bg-blue-500' : 'bg-gray-500'}`} />
 <div className="flex-1 min-w-0">
 <p className="text-gray-300 text-xs font-medium truncate">{s.title}</p>
 <p className="text-[10px] text-gray-600 uppercase">{s.priority}</p>
 {s.reason && <p className="text-[10px] text-violet-300 truncate max-w-full italic flex items-center gap-1 mt-0.5"><Sparkles size={10} /> {s.reason}</p>}
 </div>
 <span className="text-emerald-400 text-xs font-bold shrink-0 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20">
 📅 {s.suggestedDate}
 </span>
 </div>
 ))}
 </div>
 <button onClick={applySmartSchedule} disabled={smartScheduling}
 className="bg-gradient-to-r from-violet-500 to-fuchsia-500 text-white font-bold text-sm px-4 py-2 rounded-lg hover:from-violet-400 hover:to-fuchsia-400 transition-all shadow-lg shadow-violet-500/20 flex items-center gap-2 disabled:opacity-50">
 {smartScheduling ? '⏳ Đang áp dụng...' : `✅ Áp dụng lịch cho ${smartSuggestions.length} bài`}
 </button>
 </>
 )}
 </div>
 )}

 {/* Tab Content */}
 <div className={styles.tabContent} style={{
 "--bg": "#0f0f0f",
 "--surface": "#1a1a1a",
 "--surface-2": "#222222",
 "--surface-3": "#2c2c2c",
 "--surface-hover": "#303030",
 "--border": "rgba(255,255,255,0.07)",
 "--border-strong": "rgba(255,255,255,0.13)",
 "--text": "#e2e2e2",
 "--text-muted": "#888",
 "--text-faint": "#555",
 "--accent": "#4f98a3",
 "--accent-hover": "#63b0bd",
 "--accent-dim": "rgba(79,152,163,0.15)",
 "--accent-dim-2": "rgba(79,152,163,0.25)",
 "--error": "#e05c6e",
 "--error-dim": "rgba(224,92,110,0.15)",
 "--warning": "#e08b3a",
 "--warning-dim": "rgba(224,139,58,0.15)",
 "--success": "#6aaa45",
 "--success-dim": "rgba(106,170,69,0.15)",
 "--gold": "#d4a72c",
 "--radius-sm": "4px",
 "--radius": "8px",
 "--radius-lg": "12px",
 "--radius-xl": "16px",
 "--shadow": "0 2px 8px rgba(0,0,0,0.4)",
 "--shadow-lg": "0 8px 32px rgba(0,0,0,0.6)",
 "--transition": "180ms cubic-bezier(0.16,1,0.3,1)",
 "--font": "'Inter', 'Segoe UI', sans-serif"
 } as React.CSSProperties}>

 {activeTab === "calendar" && (
 <CalendarTab
 key={`${wsId}:${currentPlanId ?? "all"}`}
 scopeKey={JSON.stringify([wsId, currentPlanId])}
 complete={itemsComplete}
 items={loadedScope === JSON.stringify([wsId, currentPlanId, filters]) ? items : []}
 month={currentMonth}
 onMonthChange={setCurrentMonth}
 onShowList={() => { setUnscheduledScope(JSON.stringify([wsId, currentPlanId])); setActiveTab("list"); }}
 onItemClick={openEdit}
 onDateClick={date =>
 openCreate({ publish_date: date })
 }
 onUpdateItem={handleUpdateItem}
 onDeleteItem={handleDeleteItem}
 />
 )}

 {activeTab === "kanban" && (
 <KanbanTab
 items={items}
 onItemClick={openEdit}
 onUpdateItem={handleUpdateItem}
 onDeleteItem={handleDeleteItem}
 onCreateInColumn={status =>
 openCreate({ status })
 }
 />
 )}

 {activeTab === "list" && (
 <ListView
 key={JSON.stringify([wsId, currentPlanId, filters, unscheduledScope])}
 unscheduledOnly={unscheduledScope === JSON.stringify([wsId, currentPlanId])}
 onClearScope={() => setUnscheduledScope(null)}
 complete={itemsComplete}
 items={loadedScope === JSON.stringify([wsId, currentPlanId, filters]) ? (unscheduledScope === JSON.stringify([wsId, currentPlanId]) ? latestFirst(items.filter(isUnscheduled)) : items) : []}
 loading={loading}
 onItemClick={openEdit}
 onCreateItem={() => openCreate()}
 onUpdateItem={handleUpdateItem}
 onDeleteItem={handleDeleteItem}
 onBulkUpdate={handleBulkUpdate}
 />
 )}

 {activeTab === "analytics" && (
 <AnalyticsTab
 workspaceId={wsId}
 planId={currentPlanId ?? undefined}
 />
 )}

 {activeTab === "topical-map" && (
 <TopicalMapTab
 workspaceId={Number(wsId)}
 planId={currentPlanId ? Number(currentPlanId) : undefined}
 />
 )}
 </div>

 {/* Modal */}
 {modalOpen && (
 <ContentItemModal
 initialTab={initialTab}
 item={editingItem}
 workspaceId={wsId}
 planId={currentPlanId ?? undefined}
 plans={plans}
 onClose={() => setModalOpen(false)}
 onSaved={() => {
 setModalOpen(false);
 fetchItems();
 }}
 />
 )}
 {showAutoModal && (() => {
 const matchingPlan = plans.find((p: any) => p.id === currentPlanId);
 const modalMonth = matchingPlan?.month || (() => {
 const d = new Date();
 return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
 })();
 return (
 <AutoPopulateModal
 month={modalMonth}
 onConfirm={() => { setShowAutoModal(false); fetchItems(); }}
 onClose={() => setShowAutoModal(false)}
 workspaceId={Number(wsId)}
 />
 );
 })()}
 </div> {/* wrapper end */}
 </div>
 );
}
