"use client";

import React, { useState, useEffect, useCallback, useMemo, useRef } from "react";
import {
 Calendar, Loader2, ChevronLeft, ChevronRight, X, Plus, Save,
 FileText, ExternalLink, Clock, Pencil, Trash2, Zap, Eye,
 CalendarClock, BarChart3, List, LayoutGrid, CalendarDays,
 AlertTriangle, Check, Filter, Search, GripVertical, Tag,
 Lightbulb, FileEdit, PenTool, CheckCircle, Send, Rocket,
 XCircle, MessageSquare, History, ArrowRight,
} from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";
import BriefGeneratorForm from "@/components/ContentPlanner/BriefGeneratorForm";
import { useWorkspaceContextSync } from "@/hooks/useWorkspaceContextSync";

// ═══════════════════════════════════════════════════════════════════
// CONSTANTS
// ═══════════════════════════════════════════════════════════════════

const STATUS_CFG: Record<string, { label: string; color: string; bg: string; border: string; icon: any }> = {
 idea: { label: "Ý tưởng", color: "#a78bfa", bg: "rgba(167,139,250,.12)", border: "rgba(167,139,250,.3)", icon: Lightbulb },
 outline: { label: "Outline", color: "#60a5fa", bg: "rgba(96,165,250,.12)", border: "rgba(96,165,250,.3)", icon: FileEdit },
 writing: { label: "Đang viết", color: "#38bdf8", bg: "rgba(56,189,248,.12)", border: "rgba(56,189,248,.3)", icon: PenTool },
 review: { label: "Chờ review", color: "#fbbf24", bg: "rgba(251,191,36,.12)", border: "rgba(251,191,36,.3)", icon: Eye },
 scheduled: { label: "Đã lên lịch",color: "#f97316", bg: "rgba(249,115,22,.12)", border: "rgba(249,115,22,.3)", icon: CalendarClock },
 published: { label: "Đã đăng", color: "#4ade80", bg: "rgba(74,222,128,.12)", border: "rgba(74,222,128,.3)", icon: CheckCircle },
 cancelled: { label: "Đã hủy", color: "#6b7280", bg: "rgba(107,114,128,.12)", border: "rgba(107,114,128,.3)", icon: XCircle },
};

const TYPE_COLORS: Record<string, string> = {
 blog: "#4ade80", service: "#60a5fa", product: "#f97316",
 landing: "#a78bfa", case_study: "#f472b6", news: "#fbbf24",
};

const PRIORITY_COLORS: Record<string, string> = {
 low: "#6b7280", medium: "#3b82f6", high: "#f97316", urgent: "#ef4444",
};

const DAYS = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"];
const MONTHS = ["", "Tháng 1", "Tháng 2", "Tháng 3", "Tháng 4", "Tháng 5", "Tháng 6",
 "Tháng 7", "Tháng 8", "Tháng 9", "Tháng 10", "Tháng 11", "Tháng 12"];

type ViewMode = "month" | "week" | "list";

// ═══════════════════════════════════════════════════════════════════
// MAIN PAGE
// ═══════════════════════════════════════════════════════════════════

export default function ContentCalendarPage() {
 const [view, setView] = useState<ViewMode>("month");
 const [year, setYear] = useState(() => new Date().getFullYear());
 const [month, setMonth] = useState(() => new Date().getMonth() + 1);
 const [weekStart, setWeekStart] = useState(() => getMonday(new Date()));
 const [data, setData] = useState<any>(null);
 const [loading, setLoading] = useState(false);
 const [filters, setFilters] = useState({ page_type: "", status: "", priority: "" });

 // Workspace context — syncs with global store + URL param
 const [workspaces, setWorkspaces] = useState<any[]>([]);
 const [workspaceId, setWorkspaceId] = useState(1);
 useWorkspaceContextSync(workspaces, workspaceId, setWorkspaceId);

 useEffect(() => {
   fetch(`${API}/api/v1/workspaces/`)
     .then(r => r.json())
     .then(d => setWorkspaces(d.workspaces || []))
     .catch(() => {});
 }, []);

 // Modal states
 const [showItemModal, setShowItemModal] = useState(false);
 const [editItem, setEditItem] = useState<any>(null);
 const [defaultDate, setDefaultDate] = useState<string>("");
 const [showAutoModal, setShowAutoModal] = useState(false);

 // Overdue banner
 const [overdueItems, setOverdueItems] = useState<any[]>([]);
 const [overdueDismissed, setOverdueDismissed] = useState(false);
 const [overdueExpanded, setOverdueExpanded] = useState(false);

 const fetchOverdue = useCallback(async () => {
 try {
 const res = await fetch(`${API}/api/v1/content-calendar/overdue?workspace_id=${workspaceId}`);
 const json = await res.json();
 setOverdueItems(json.items || []);
 } catch { /* */ }
 }, [workspaceId]);

 useEffect(() => {
 fetchOverdue();
 const timer = setInterval(fetchOverdue, 30 * 60 * 1000); // re-check every 30 min
 return () => clearInterval(timer);
 }, [fetchOverdue]);

 // ── Fetch ──────────────────────────────────────────
 const fetchData = useCallback(async () => {
 setLoading(true);
 try {
 const params = new URLSearchParams({ workspace_id: String(workspaceId) });
 if (filters.page_type) params.set("page_type", filters.page_type);
 if (filters.status) params.set("status", filters.status);
 if (filters.priority) params.set("priority", filters.priority);

 let url = "";
 if (view === "month") {
 url = `${API}/api/v1/content-calendar/month/${year}/${month}?${params}`;
 } else if (view === "week") {
 params.set("start_date", weekStart);
 url = `${API}/api/v1/content-calendar/week?${params}`;
 } else {
 params.set("per_page", "50");
 url = `${API}/api/v1/content-calendar/list?${params}`;
 }
 const res = await fetch(url);
 const json = await res.json();
 setData(json);
 } catch { /* */ }
 finally { setLoading(false); }
 }, [view, year, month, weekStart, filters, workspaceId]);

 useEffect(() => { fetchData(); }, [fetchData]);

 // ── Navigation ─────────────────────────────────────
 const goToPrev = () => {
 if (view === "month") {
 if (month === 1) { setMonth(12); setYear(y => y - 1); }
 else setMonth(m => m - 1);
 } else if (view === "week") {
 const d = new Date(weekStart);
 d.setDate(d.getDate() - 7);
 setWeekStart(d.toISOString().slice(0, 10));
 }
 };
 const goToNext = () => {
 if (view === "month") {
 if (month === 12) { setMonth(1); setYear(y => y + 1); }
 else setMonth(m => m + 1);
 } else if (view === "week") {
 const d = new Date(weekStart);
 d.setDate(d.getDate() + 7);
 setWeekStart(d.toISOString().slice(0, 10));
 }
 };
 const goToday = () => {
 const now = new Date();
 setYear(now.getFullYear());
 setMonth(now.getMonth() + 1);
 setWeekStart(getMonday(now));
 };

 // ── Handlers ───────────────────────────────────────
 const handleDayClick = (dateStr: string) => {
 setEditItem(null);
 setDefaultDate(dateStr);
 setShowItemModal(true);
 };
 const handleItemClick = (item: any) => {
 setEditItem(item);
 setDefaultDate("");
 setShowItemModal(true);
 };
 const handleItemSaved = () => {
 setShowItemModal(false);
 fetchData();
 fetchOverdue();
 };
 const handleDrop = async (itemId: number, newDate: string) => {
 try {
 await fetch(`${API}/api/v1/content-calendar/items/${itemId}/move?workspace_id=${workspaceId}`, {
 method: "PATCH",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ item_id: itemId, new_date: newDate }),
 });
 fetchData();
 } catch { /* */ }
 };

 // ── Header label ───────────────────────────────────
 const headerLabel = view === "month"
 ? `${MONTHS[month]} ${year}`
 : view === "week"
 ? (() => {
 const s = new Date(weekStart);
 const e = new Date(s); e.setDate(e.getDate() + 6);
 return `${s.getDate()}/${s.getMonth()+1} – ${e.getDate()}/${e.getMonth()+1}/${e.getFullYear()}`;
 })()
 : "Danh sách bài viết";

 const stats = data?.stats;

 return (
 <div className="min-h-screen bg-[#111315] text-gray-300 font-sans">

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
 <button onClick={() => { setFilters(f => ({ ...f, status: "" })); }}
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
 <div key={item.id} onClick={() => { setEditItem(item); setShowItemModal(true); }}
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

 <div className="p-6">
 {/* ── HEADER ─────────────────────────────────────── */}
 <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-6">
 <div className="flex items-center gap-3">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-blue-500 to-cyan-500 flex items-center justify-center shadow-lg shadow-blue-500/20">
 <Calendar className="text-white" size={20} />
 </div>
 <div>
 <h1 className="text-xl font-bold text-white">Content Calendar</h1>
 <p className="text-gray-500 text-xs">Lên lịch · Theo dõi pipeline · Deadline tracking</p>
 </div>
 </div>
 <div className="flex items-center gap-2">
 {workspaces.length > 1 && (
 <select
 value={workspaceId}
 onChange={e => setWorkspaceId(Number(e.target.value))}
 className="bg-[#1A1D21] border border-gray-700 rounded-lg px-3 py-1.5 text-xs text-gray-300 focus:outline-none focus:border-blue-500/50 transition-all"
 >
 {workspaces.map((ws: any) => (
 <option key={ws.id} value={ws.id}>{ws.name || ws.site_url || `Workspace ${ws.id}`}</option>
 ))}
 </select>
 )}
 <button onClick={() => setShowAutoModal(true)}
 className="px-3 py-2 rounded-lg text-sm text-gray-400 hover:text-gray-300 border border-gray-700 hover:border-gray-600 transition-all flex items-center gap-1.5">
 <Zap size={14} />Auto-populate
 </button>
 <button onClick={() => { setEditItem(null); setDefaultDate(new Date().toISOString().slice(0,10)); setShowItemModal(true); }}
 className="bg-gradient-to-r from-blue-500 to-cyan-500 hover:from-blue-400 hover:to-cyan-400 text-white font-semibold py-2 px-4 rounded-lg transition-all flex items-center gap-2 shadow-lg shadow-blue-500/20 active:scale-95 text-sm">
 <Plus size={16} />Thêm bài
 </button>
 </div>
 </div>

 {/* ── TOOLBAR ────────────────────────────────────── */}
 <div className="flex flex-wrap items-center gap-3 mb-4">
 {/* Nav */}
 <div className="flex items-center gap-1 bg-[#1A1D21] border border-gray-800 rounded-lg px-1 py-1">
 <button onClick={goToPrev} className="w-7 h-7 rounded-md flex items-center justify-center text-gray-400 hover:bg-white/5 hover:text-white transition-all">
 <ChevronLeft size={16} />
 </button>
 <button onClick={goToday} className="px-2.5 py-1 rounded-md text-xs text-gray-400 hover:bg-white/5 hover:text-white transition-all font-medium">
 Hôm nay
 </button>
 <button onClick={goToNext} className="w-7 h-7 rounded-md flex items-center justify-center text-gray-400 hover:bg-white/5 hover:text-white transition-all">
 <ChevronRight size={16} />
 </button>
 </div>
 <span className="text-white font-bold text-sm min-w-[140px]">{headerLabel}</span>

 {/* Stats */}
 {stats && (
 <div className="flex items-center gap-3 ml-auto text-xs">
 {stats.published != null && (
 <span className="flex items-center gap-1.5"><span className="text-lg font-bold text-emerald-400">{stats.published}</span><span className="text-gray-500">Đã đăng</span></span>
 )}
 {(stats.writing != null || stats.scheduled != null) && (
 <>
 <span className="w-px h-4 bg-gray-700" />
 <span className="flex items-center gap-1.5"><span className="text-lg font-bold text-blue-400">{(stats.writing || 0) + (stats.scheduled || 0) + (stats.outline || 0)}</span><span className="text-gray-500">Đang làm</span></span>
 </>
 )}
 {stats.overdue > 0 && (
 <>
 <span className="w-px h-4 bg-gray-700" />
 <span className="flex items-center gap-1.5"><span className="text-lg font-bold text-red-400">{stats.overdue}</span><span className="text-gray-500">Quá hạn</span></span>
 </>
 )}
 {stats.target > 0 && (
 <>
 <span className="w-px h-4 bg-gray-700" />
 <span className="text-gray-500">{stats.total}/{stats.target} target</span>
 </>
 )}
 </div>
 )}
 </div>

 {/* Filters + View Switcher */}
 <div className="flex flex-wrap items-center gap-2 mb-4">
 <select value={filters.page_type} onChange={e => setFilters(f => ({ ...f, page_type: e.target.value }))}
 className="bg-[#1A1D21] border border-gray-800 rounded-lg px-3 py-1.5 text-xs text-gray-400 focus:outline-none focus:border-blue-500/50 transition-all">
 <option value="">Tất cả loại</option>
 <option value="blog">Blog</option><option value="service">Service</option>
 <option value="product">Product</option><option value="landing">Landing</option>
 <option value="case_study">Case Study</option><option value="news">News</option>
 </select>
 <select value={filters.status} onChange={e => setFilters(f => ({ ...f, status: e.target.value }))}
 className="bg-[#1A1D21] border border-gray-800 rounded-lg px-3 py-1.5 text-xs text-gray-400 focus:outline-none focus:border-blue-500/50 transition-all">
 <option value="">Tất cả status</option>
 {Object.entries(STATUS_CFG).filter(([k]) => k !== "cancelled").map(([k, v]) => (
 <option key={k} value={k}>{v.label}</option>
 ))}
 </select>
 <select value={filters.priority} onChange={e => setFilters(f => ({ ...f, priority: e.target.value }))}
 className="bg-[#1A1D21] border border-gray-800 rounded-lg px-3 py-1.5 text-xs text-gray-400 focus:outline-none focus:border-blue-500/50 transition-all">
 <option value="">Tất cả ưu tiên</option>
 <option value="low">Low</option><option value="medium">Medium</option>
 <option value="high">High</option><option value="urgent">Urgent</option>
 </select>

 {/* Legend */}
 <div className="hidden md:flex items-center gap-2 ml-2">
 {Object.entries(TYPE_COLORS).slice(0, 4).map(([k, c]) => (
 <span key={k} className="flex items-center gap-1 text-[10px] text-gray-600">
 <span className="w-2 h-2 rounded-full" style={{ background: c }} />{k}
 </span>
 ))}
 </div>

 {/* View switcher */}
 <div className="flex bg-[#1A1D21] border border-gray-800 rounded-lg overflow-hidden ml-auto">
 {([
 { key: "month" as ViewMode, label: "Tháng", Icon: LayoutGrid },
 { key: "week" as ViewMode, label: "Tuần", Icon: CalendarDays },
 { key: "list" as ViewMode, label: "Danh sách", Icon: List },
 ]).map(v => (
 <button key={v.key} onClick={() => setView(v.key)}
 className={`px-3 py-1.5 text-xs flex items-center gap-1.5 transition-all ${
 view === v.key ? "bg-blue-500/15 text-blue-400" : "text-gray-500 hover:text-gray-300"
 }`}>
 <v.Icon size={13} />{v.label}
 </button>
 ))}
 </div>
 </div>

 {/* ── CALENDAR BODY ──────────────────────────────── */}
 <div className="relative min-h-[500px]">
 {loading && (
 <div className="absolute inset-0 flex items-center justify-center bg-[#111315]/80 z-10 rounded-xl">
 <Loader2 size={28} className="animate-spin text-blue-400" />
 </div>
 )}

 {data && view === "month" && (
 <MonthView data={data} onDayClick={handleDayClick} onItemClick={handleItemClick} onDrop={handleDrop} />
 )}
 {data && view === "week" && (
 <WeekView data={data} onDayClick={handleDayClick} onItemClick={handleItemClick} onDrop={handleDrop} />
 )}
 {data && view === "list" && (
 <ListView data={data} onItemClick={handleItemClick} onRefresh={fetchData} workspaceId={workspaceId} />
 )}
 </div>

 {/* ── MODALS ─────────────────────────────────────── */}
 {showItemModal && (
 <ItemModal item={editItem} defaultDate={defaultDate} onSave={handleItemSaved} onClose={() => setShowItemModal(false)} workspaceId={workspaceId} />
 )}
 {showAutoModal && (
 <AutoPopulateModal month={`${year}-${String(month).padStart(2, "0")}`} onConfirm={() => { setShowAutoModal(false); fetchData(); }} onClose={() => setShowAutoModal(false)} workspaceId={workspaceId} />
 )}
 </div>{/* close p-6 wrapper */}
 </div>
 );
}


// ═══════════════════════════════════════════════════════════════════
// MONTH VIEW
// ═══════════════════════════════════════════════════════════════════

function MonthView({ data, onDayClick, onItemClick, onDrop }: any) {
 const handleDragOver = (e: React.DragEvent) => { e.preventDefault(); e.currentTarget.classList.add("ring-1", "ring-blue-500/50"); };
 const handleDragLeave = (e: React.DragEvent) => { e.currentTarget.classList.remove("ring-1", "ring-blue-500/50"); };
 const handleDropEvt = (e: React.DragEvent, date: string) => {
 e.preventDefault(); e.currentTarget.classList.remove("ring-1", "ring-blue-500/50");
 const id = e.dataTransfer.getData("itemId");
 if (id) onDrop(parseInt(id), date);
 };

 return (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 {/* Day headers */}
 <div className="grid grid-cols-7 border-b border-gray-800 bg-[#171a1d]">
 {DAYS.map(d => (
 <div key={d} className="text-center text-[10px] font-bold text-gray-500 uppercase py-2.5 tracking-wider">{d}</div>
 ))}
 </div>
 {/* Weeks */}
 {(data.weeks || []).map((week: any[], wi: number) => (
 <div key={wi} className="grid grid-cols-7 border-b border-gray-800/50 last:border-b-0">
 {week.map((day: any, di: number) => {
 const today = day.is_today;
 return (
 <div key={di}
 className={`min-h-[110px] p-1.5 border-r border-gray-800/30 last:border-r-0 cursor-pointer transition-colors group relative ${
 !day.is_current_month ? "bg-[#141618] opacity-50" : today ? "bg-blue-500/[0.03]" : !day.is_working_day ? "bg-[#161819]" : ""
 } ${day.overdue_count > 0 ? "border-t-2 border-t-red-500/30" : ""}`}
 onClick={() => onDayClick(day.date)}
 onDragOver={handleDragOver} onDragLeave={handleDragLeave}
 onDrop={e => handleDropEvt(e, day.date)}
 >
 {/* Date number */}
 <div className="flex items-center justify-between mb-1">
 <span className={`text-xs font-medium ${today ? "w-6 h-6 rounded-full bg-blue-500 text-white flex items-center justify-center text-[11px] font-bold" : "text-gray-500"}`}>
 {new Date(day.date).getDate()}
 </span>
 {day.overdue_count > 0 && (
 <span className="text-[9px] bg-red-500 text-white rounded-full px-1.5 font-bold">{day.overdue_count}</span>
 )}
 </div>
 {/* Items */}
 <div className="space-y-0.5">
 {(day.items || []).slice(0, 3).map((item: any) => (
 <CalendarChip key={item.id} item={item} onClick={(e: React.MouseEvent) => { e.stopPropagation(); onItemClick(item); }} />
 ))}
 {(day.items || []).length > 3 && (
 <div className="text-[10px] text-gray-500 pl-1 hover:text-blue-400 cursor-pointer" onClick={e => { e.stopPropagation(); onDayClick(day.date); }}>
 +{day.items.length - 3} bài
 </div>
 )}
 </div>
 {/* Add button */}
 <button className="absolute bottom-1 right-1 w-5 h-5 rounded-full bg-blue-500 text-white text-xs flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity"
 onClick={e => { e.stopPropagation(); onDayClick(day.date); }}>+</button>
 </div>
 );
 })}
 </div>
 ))}
 </div>
 );
}


// ═══════════════════════════════════════════════════════════════════
// CALENDAR CHIP
// ═══════════════════════════════════════════════════════════════════

function CalendarChip({ item, onClick }: { item: any; onClick: (e: React.MouseEvent) => void }) {
 const sc = STATUS_CFG[item.status] || STATUS_CFG.idea;
 const typeColor = TYPE_COLORS[item.page_type] || "#6b7280";

 return (
 <div className="flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] cursor-grab active:cursor-grabbing transition-all hover:brightness-125"
 style={{ background: sc.bg, borderLeft: `3px solid ${typeColor}` }}
 draggable onDragStart={e => { e.dataTransfer.setData("itemId", String(item.id)); e.stopPropagation(); }}
 onClick={onClick} title={item.title}>
 <span className="w-1.5 h-1.5 rounded-full shrink-0" style={{ background: sc.color }} />
 <span className="truncate text-gray-300 font-medium">{item.title}</span>
 {item.is_overdue && <span className="text-red-400 font-bold">!</span>}
 {item.assigned_to_name && (
 <span className="w-4 h-4 rounded-full bg-blue-500 text-white text-[8px] font-bold flex items-center justify-center shrink-0 ml-auto">
 {item.assigned_to_name.charAt(0).toUpperCase()}
 </span>
 )}
 </div>
 );
}


// ═══════════════════════════════════════════════════════════════════
// WEEK VIEW
// ═══════════════════════════════════════════════════════════════════

function WeekView({ data, onDayClick, onItemClick, onDrop }: any) {
 const handleDragOver = (e: React.DragEvent) => { e.preventDefault(); e.currentTarget.classList.add("ring-1", "ring-blue-500/50"); };
 const handleDragLeave = (e: React.DragEvent) => { e.currentTarget.classList.remove("ring-1", "ring-blue-500/50"); };
 const handleDropEvt = (e: React.DragEvent, date: string) => {
 e.preventDefault(); e.currentTarget.classList.remove("ring-1", "ring-blue-500/50");
 const id = e.dataTransfer.getData("itemId");
 if (id) onDrop(parseInt(id), date);
 };

 return (
 <div className="grid grid-cols-7 gap-2">
 {(data.days || []).map((day: any, i: number) => (
 <div key={i}
 className={`bg-[#1A1D21] border rounded-xl overflow-hidden min-h-[400px] flex flex-col transition-colors ${
 day.is_today ? "border-blue-500/50" : day.is_weekend ? "border-gray-800 opacity-75" : "border-gray-800"
 }`}
 onDragOver={handleDragOver} onDragLeave={handleDragLeave}
 onDrop={e => handleDropEvt(e, day.date)}
 >
 {/* Column header */}
 <div className="flex items-center gap-2 px-3 py-2.5 border-b border-gray-800 cursor-pointer hover:bg-white/[0.02] transition-all"
 onClick={() => onDayClick(day.date)}>
 <span className="text-[10px] text-gray-500 font-medium">{day.day_name}</span>
 <span className={`text-sm font-bold ${day.is_today ? "w-7 h-7 rounded-full bg-blue-500 text-white flex items-center justify-center" : "text-white"}`}>
 {new Date(day.date).getDate()}
 </span>
 {(day.items || []).length > 0 && (
 <span className="ml-auto text-[10px] bg-gray-800 text-gray-400 rounded-full px-1.5 py-0.5">{day.items.length}</span>
 )}
 </div>
 {/* Items */}
 <div className="flex-1 p-2 space-y-2 overflow-y-auto">
 {(day.items || []).map((item: any) => {
 const sc = STATUS_CFG[item.status] || STATUS_CFG.idea;
 const typeColor = TYPE_COLORS[item.page_type] || "#6b7280";
 return (
 <div key={item.id}
 className="p-2 rounded-lg cursor-grab active:cursor-grabbing transition-all hover:brightness-110"
 style={{ background: typeColor + "11", border: `1px solid ${typeColor}33` }}
 draggable onDragStart={e => e.dataTransfer.setData("itemId", String(item.id))}
 onClick={() => onItemClick(item)}
 >
 <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded-full inline-block mb-1" style={{ background: sc.bg, color: sc.color }}>{sc.label}</span>
 <div className="text-xs font-medium text-white leading-snug mb-1">
 {item.is_overdue && <span className="text-red-400 mr-1">⚠</span>}
 {item.title}
 </div>
 <div className="space-y-0.5">
 {item.target_keyword && <div className="text-[10px] text-gray-500 truncate">🔑 {item.target_keyword}</div>}
 {item.assigned_to_name && <div className="text-[10px] text-gray-500">👤 {item.assigned_to_name}</div>}
 </div>
 {item.priority === "urgent" && (
 <span className="inline-block mt-1 text-[9px] font-bold bg-red-500 text-white px-1.5 py-0.5 rounded-full">URGENT</span>
 )}
 </div>
 );
 })}
 </div>
 {/* Add button */}
 <button className="mx-2 mb-2 py-1.5 text-[10px] text-gray-500 border border-dashed border-gray-700 rounded-lg hover:border-blue-500 hover:text-blue-400 transition-all"
 onClick={() => onDayClick(day.date)}>+ Thêm</button>
 </div>
 ))}
 </div>
 );
}


// ═══════════════════════════════════════════════════════════════════
// LIST VIEW
// ═══════════════════════════════════════════════════════════════════

function ListView({ data, onItemClick, onRefresh, workspaceId = 1 }: any) {
 const [selected, setSelected] = useState<Set<number>>(new Set());
 const [bulkStatus, setBulkStatus] = useState("");
 const items = data?.items || [];

 const toggleSelect = (id: number) => setSelected(prev => {
 const n = new Set(prev); n.has(id) ? n.delete(id) : n.add(id); return n;
 });

 const handleBulk = async () => {
 if (!bulkStatus || selected.size === 0) return;
 try {
 await fetch(`${API}/api/v1/content-calendar/bulk/status?workspace_id=${workspaceId}`, {
 method: "PATCH",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ item_ids: [...selected], new_status: bulkStatus }),
 });
 } catch { /* */ }
 setSelected(new Set()); setBulkStatus(""); onRefresh();
 };

 return (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 {/* Bulk bar */}
 {selected.size > 0 && (
 <div className="flex items-center gap-3 px-4 py-2.5 bg-blue-500/5 border-b border-blue-500/20 text-sm">
 <span className="text-blue-300 font-medium text-xs">Đã chọn {selected.size}</span>
 <select value={bulkStatus} onChange={e => setBulkStatus(e.target.value)}
 className="bg-[#111315] border border-gray-700 rounded-lg px-2 py-1 text-xs text-gray-300 focus:outline-none">
 <option value="">Đổi status...</option>
 {Object.entries(STATUS_CFG).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
 </select>
 <button onClick={handleBulk} disabled={!bulkStatus}
 className="text-xs bg-blue-500 text-white px-3 py-1 rounded-lg disabled:opacity-40 hover:bg-blue-400 transition-all">Áp dụng</button>
 <button onClick={() => setSelected(new Set())} className="text-xs text-gray-500 hover:text-gray-300 ml-auto"><X size={14} /></button>
 </div>
 )}
 {/* Header */}
 <div className="grid grid-cols-[28px_3fr_80px_100px_75px_75px_120px_50px_50px] gap-2 px-4 py-2.5 text-[10px] text-gray-500 uppercase tracking-wider font-medium border-b border-gray-800 bg-[#171a1d]">
 <span /><span>Tiêu đề</span><span>Loại</span><span>Status</span><span>Ngày</span><span>Deadline</span><span>Keyword</span><span>SV</span><span />
 </div>
 {/* Rows */}
 {items.length === 0 ? (
 <div className="text-center py-16 text-gray-500">
 <Calendar size={36} className="mx-auto mb-3 text-gray-700" />
 <p className="font-medium text-sm">Chưa có bài viết nào</p>
 <p className="text-xs text-gray-600 mt-1">Thêm bài mới hoặc dùng Auto-populate</p>
 </div>
 ) : (
 items.map((item: any) => {
 const sc = STATUS_CFG[item.status] || STATUS_CFG.idea;
 const typeColor = TYPE_COLORS[item.page_type] || "#6b7280";
 return (
 <div key={item.id}
 className={`grid grid-cols-[28px_3fr_80px_100px_75px_75px_120px_50px_50px] gap-2 px-4 py-2.5 text-sm border-b border-gray-800/50 hover:bg-white/[0.02] transition-all cursor-pointer items-center ${
 item.is_overdue ? "bg-red-500/[0.03]" : ""} ${selected.has(item.id) ? "bg-blue-500/[0.05]" : ""
 }`}>
 <input type="checkbox" checked={selected.has(item.id)} onChange={() => toggleSelect(item.id)}
 onClick={e => e.stopPropagation()} className="accent-blue-500 w-3.5 h-3.5" />
 <div className="flex items-center gap-2 min-w-0" onClick={() => onItemClick(item)}>
 <span className="w-2 h-2 rounded-full shrink-0" style={{ background: typeColor }} />
 <span className="truncate text-white font-medium text-xs">{item.title}</span>
 {item.is_overdue && <span className="text-[9px] bg-red-500/20 text-red-400 rounded-full px-1.5 font-semibold shrink-0">Quá hạn</span>}
 {item.priority === "urgent" && <span className="text-[9px] bg-orange-500/20 text-orange-400 rounded-full px-1.5 font-semibold shrink-0">Urgent</span>}
 </div>
 <span className="text-[10px] px-2 py-0.5 rounded-full text-center font-medium" style={{ background: typeColor + "22", color: typeColor }}>{item.page_type}</span>
 <span className="text-[10px] px-2 py-0.5 rounded-full text-center font-medium" style={{ background: sc.bg, color: sc.color }}>{sc.label}</span>
 <span className="text-xs text-gray-500">{item.scheduled_date ? new Date(item.scheduled_date).toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit" }) : "—"}</span>
 <span className={`text-xs ${item.is_overdue ? "text-red-400 font-semibold" : "text-gray-500"}`}>{item.deadline_date ? new Date(item.deadline_date).toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit" }) : "—"}</span>
 <span className="text-xs text-gray-500 truncate">{item.target_keyword || "—"}</span>
 <span className="text-xs text-gray-500">{item.search_volume > 0 ? item.search_volume.toLocaleString() : "—"}</span>
 <button onClick={() => onItemClick(item)} className="text-[10px] text-blue-400 hover:text-blue-300 transition-colors">Sửa</button>
 </div>
 );
 })
 )}
 {/* Pagination */}
 {(data?.total_pages || 0) > 1 && (
 <div className="px-4 py-2.5 text-xs text-gray-500 text-right border-t border-gray-800">{data.total} bài viết · Trang {data.page}/{data.total_pages}</div>
 )}
 </div>
 );
}


// ═══════════════════════════════════════════════════════════════════
// ITEM MODAL — Full CRUD + Status Pipeline + Tabs
// ═══════════════════════════════════════════════════════════════════

const STATUSES_ORDER = ["idea", "outline", "writing", "review", "scheduled", "published"];
const STATUS_ICONS: Record<string, string> = { idea: "💡", outline: "📋", writing: "✍️", review: "👀", scheduled: "📅", published: "✅", cancelled: "❌" };
const NEXT_STATUS: Record<string, string> = { idea: "outline", outline: "writing", writing: "review", review: "scheduled", scheduled: "published" };

function ItemModal({ item, defaultDate, onSave, onClose, workspaceId = 1 }: { item: any; defaultDate: string; onSave: () => void; onClose: () => void; workspaceId?: number }) {
 const isEdit = !!item;
 const [tab, setTab] = useState<"info" | "seo" | "brief" | "team" | "notes">("info");
 const [form, setForm] = useState({
 title: item?.title || "",
 description: item?.description || "",
 target_keyword: item?.target_keyword || "",
 target_url: item?.target_url || "",
 page_type: item?.page_type || "blog",
 status: item?.status || "idea",
 priority: item?.priority || "medium",
 scheduled_date: item?.scheduled_date || defaultDate || "",
 scheduled_time: item?.scheduled_time || "",
 deadline_date: item?.deadline_date || "",
 assigned_to_name: item?.assigned_to_name || "",
 reviewer_name: item?.reviewer_name || "",
 notes: item?.notes || "",
 tags: item?.tags?.join?.(", ") || (typeof item?.tags === "string" ? item.tags : ""),
 word_count_target: item?.word_count_target || 1500,
 word_count_actual: item?.word_count_actual || 0,
 search_volume: item?.search_volume || 0,
 difficulty: item?.difficulty || 0,
 estimated_traffic: item?.estimated_traffic || 0,
 published_url: item?.published_url || "",
 });
 const [saving, setSaving] = useState(false);
 const [deleting, setDeleting] = useState(false);

 const up = (key: string, val: any) => setForm(f => ({ ...f, [key]: val }));
 const typeColor = TYPE_COLORS[form.page_type] || "#6b7280";
 const sc = STATUS_CFG[form.status] || STATUS_CFG.idea;

 const autoDeadline = (date: string) => {
 if (!date) return "";
 const d = new Date(date);
 d.setDate(d.getDate() - 2);
 return d.toISOString().slice(0, 10);
 };

 const handleSave = async () => {
 if (!form.title.trim()) return;
 setSaving(true);
 try {
 const payload = { ...form, tags: form.tags ? form.tags.split(",").map((t: string) => t.trim()).filter(Boolean) : [] };
 if (isEdit) {
 await fetch(`${API}/api/v1/content-calendar/items/${item.id}?workspace_id=${workspaceId}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
 } else {
 await fetch(`${API}/api/v1/content-calendar/items?workspace_id=${workspaceId}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
 }
 onSave();
 } catch { /* */ }
 finally { setSaving(false); }
 };

 const handleNextStatus = async () => {
 const next = NEXT_STATUS[form.status];
 if (!next) return;
 up("status", next);
 if (isEdit) {
 try { await fetch(`${API}/api/v1/content-calendar/items/${item.id}?workspace_id=${workspaceId}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ status: next }) }); onSave(); } catch { /* */ }
 }
 };

 const handleDelete = async () => {
 if (!item || !confirm("Hủy bài viết này?")) return;
 setDeleting(true);
 try { await fetch(`${API}/api/v1/content-calendar/items/${item.id}`, { method: "DELETE" }); onSave(); } catch { /* */ }
 finally { setDeleting(false); }
 };

 const nextSt = NEXT_STATUS[form.status] ? STATUS_CFG[NEXT_STATUS[form.status]] : null;
 const wordPct = form.word_count_target > 0 ? Math.min(100, (form.word_count_actual / form.word_count_target) * 100) : 0;

 return (
 <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex items-center justify-center p-4" onClick={onClose}>
 <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl max-w-[680px] w-full shadow-2xl max-h-[90vh] flex flex-col overflow-hidden animate-in" onClick={e => e.stopPropagation()}>

 {/* ── HEADER ── */}
 <div className="flex items-center justify-between px-6 py-3.5 border-b border-gray-800 shrink-0">
 <div className="flex items-center gap-3">
 <span className="text-xs font-semibold px-2.5 py-1 rounded-full border" style={{ borderColor: typeColor, color: typeColor }}>{form.page_type}</span>
 <h2 className="text-white font-bold text-sm">{isEdit ? "Chi tiết bài viết" : "Thêm bài viết mới"}</h2>
 </div>
 <div className="flex items-center gap-2">
 {nextSt && isEdit && (
 <button onClick={handleNextStatus} className="text-xs font-medium px-3 py-1.5 rounded-lg transition-all flex items-center gap-1.5 hover:brightness-125" style={{ background: nextSt.bg, color: nextSt.color, border: `1px solid ${nextSt.border}` }}>
 <ArrowRight size={12} />→ {nextSt.label}
 </button>
 )}
 <button onClick={() => window.open(item?.article_id ? `/article-manager?id=${item.article_id}` : `/content-engine?title=${encodeURIComponent(form.title)}&keyword=${encodeURIComponent(form.target_keyword)}`, "_blank")}
 className="text-xs text-gray-400 hover:text-gray-300 px-2.5 py-1.5 rounded-lg border border-gray-700 hover:border-gray-600 transition-all flex items-center gap-1">
 <PenTool size={11} />Viết bài
 </button>
 {isEdit && (
 <button onClick={handleDelete} disabled={deleting} className="text-xs text-red-400/60 hover:text-red-400 p-1.5 rounded-lg hover:bg-red-500/10 transition-all disabled:opacity-40">
 <Trash2 size={14} />
 </button>
 )}
 <button onClick={onClose} className="text-gray-500 hover:text-gray-300 p-1 transition-colors"><X size={18} /></button>
 </div>
 </div>

 {/* ── STATUS PIPELINE ── */}
 <div className="flex items-center px-6 py-3 border-b border-gray-800 shrink-0 overflow-x-auto gap-0">
 {STATUSES_ORDER.map((sKey, i) => {
 const s = STATUS_CFG[sKey];
 const currentIdx = STATUSES_ORDER.indexOf(form.status);
 const thisIdx = i;
 const isDone = thisIdx < currentIdx;
 const isCurrent = sKey === form.status;
 return (
 <React.Fragment key={sKey}>
 <div className="flex items-center gap-1.5 cursor-pointer shrink-0" onClick={() => up("status", sKey)}>
 <div className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold transition-all ${isCurrent ? "shadow-lg" : ""}`}
 style={isCurrent ? { background: s.color, color: "white", boxShadow: `0 0 0 3px ${s.color}33` } : isDone ? { background: s.color, color: "white" } : { background: "#1f2937", border: "2px solid #374151", color: "#6b7280" }}>
 {isDone ? "✓" : STATUS_ICONS[sKey]}
 </div>
 <span className="text-[10px] font-medium whitespace-nowrap" style={{ color: isCurrent ? s.color : isDone ? s.color : "#6b7280" }}>{s.label}</span>
 </div>
 {i < 5 && <div className="w-4 h-0.5 mx-1 shrink-0 rounded-full" style={{ background: isDone ? s.color : "#374151" }} />}
 </React.Fragment>
 );
 })}
 </div>

 {/* ── TABS ── */}
 <div className="flex border-b border-gray-800 px-6 shrink-0">
 {([["info", "Thông tin"], ["seo", "SEO"], ["brief", "AI Planner"], ["team", "Team"], ["notes", "Ghi chú"]] as const).map(([k, l]) => (
 <button key={k} onClick={() => setTab(k as any)}
 className={`px-3 py-2 text-xs font-medium border-b-2 transition-all -mb-px ${tab === k ? "text-blue-400 border-blue-400" : "text-gray-500 border-transparent hover:text-gray-300"}`}>
 {l}
 </button>
 ))}
 </div>

 {/* ── TAB CONTENT ── */}
 <div className="flex-1 overflow-y-auto px-6 py-5 space-y-4">

 {/* ─── TAB: INFO ─── */}
 {tab === "info" && (<>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Tiêu đề *</label>
 <input value={form.title} onChange={e => up("title", e.target.value)} placeholder="Nhập tiêu đề..." autoFocus={!isEdit}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all" />
 </div>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Mô tả ngắn</label>
 <textarea value={form.description} onChange={e => up("description", e.target.value)} rows={2} placeholder="Brief / Mô tả ý tưởng..."
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all resize-none" />
 </div>
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Ngày đăng</label>
 <input type="date" value={form.scheduled_date} onChange={e => { up("scheduled_date", e.target.value); if (!form.deadline_date) up("deadline_date", autoDeadline(e.target.value)); }}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all" />
 </div>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Giờ đăng</label>
 <input type="time" value={form.scheduled_time} onChange={e => up("scheduled_time", e.target.value)}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all" />
 </div>
 </div>
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Deadline hoàn thành</label>
 <input type="date" value={form.deadline_date} onChange={e => up("deadline_date", e.target.value)}
 className={`w-full bg-[#111315] border rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all ${item?.is_overdue ? "border-red-500/50" : "border-gray-700"}`} />
 {item?.is_overdue && <p className="text-red-400 text-[10px] mt-1">⚠ Đã quá deadline!</p>}
 </div>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Độ ưu tiên</label>
 <select value={form.priority} onChange={e => up("priority", e.target.value)}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all">
 <option value="low">🔵 Thấp</option><option value="medium">🟡 Trung bình</option>
 <option value="high">🟠 Cao</option><option value="urgent">🔴 Khẩn cấp</option>
 </select>
 </div>
 </div>
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Loại trang</label>
 <select value={form.page_type} onChange={e => up("page_type", e.target.value)}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all">
 <option value="blog">Blog</option><option value="service">Service</option><option value="product">Product</option>
 <option value="landing">Landing</option><option value="case_study">Case Study</option><option value="news">News</option>
 </select>
 </div>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Mục tiêu số từ</label>
 <input type="number" value={form.word_count_target} onChange={e => up("word_count_target", parseInt(e.target.value) || 0)} min={100} step={100}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all" />
 </div>
 </div>
 {/* Word progress */}
 {isEdit && form.word_count_actual > 0 && (
 <div>
 <div className="flex items-center justify-between mb-1.5">
 <label className="text-[10px] text-gray-500 uppercase tracking-wider font-medium">Tiến độ viết</label>
 <span className="text-[10px] text-gray-500">{form.word_count_actual}/{form.word_count_target} từ</span>
 </div>
 <div className="h-1.5 bg-gray-800 rounded-full overflow-hidden">
 <div className="h-full rounded-full bg-blue-500 transition-all duration-500" style={{ width: `${wordPct}%` }} />
 </div>
 </div>
 )}
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Tags</label>
 <input value={form.tags} onChange={e => up("tags", e.target.value)} placeholder="hosting, domain, ssl (dấu phẩy)"
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all" />
 </div>
 {form.status === "published" && (
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">URL đã đăng</label>
 <input value={form.published_url} onChange={e => up("published_url", e.target.value)} placeholder="https://..."
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all" />
 </div>
 )}
 </>)}

 {/* ─── TAB: SEO ─── */}
 {tab === "seo" && (<>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Keyword mục tiêu</label>
 <input value={form.target_keyword} onChange={e => up("target_keyword", e.target.value)} placeholder="vd: hosting giá rẻ"
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all" />
 </div>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">URL đích</label>
 <input value={form.target_url} onChange={e => up("target_url", e.target.value)} placeholder="/blog/ten-bai"
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all" />
 </div>
 <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Search Volume</label>
 <input type="number" value={form.search_volume} onChange={e => up("search_volume", parseInt(e.target.value) || 0)}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all" />
 <p className="text-[9px] text-gray-600 mt-1">lượt/tháng</p>
 </div>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Difficulty</label>
 <input type="number" min={0} max={100} value={form.difficulty} onChange={e => up("difficulty", parseInt(e.target.value) || 0)}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all" />
 {form.difficulty > 0 && <p className={`text-[9px] mt-1 font-medium ${form.difficulty >= 70 ? "text-red-400" : form.difficulty >= 40 ? "text-amber-400" : "text-emerald-400"}`}>{form.difficulty >= 70 ? "Khó" : form.difficulty >= 40 ? "Trung bình" : "Dễ"}</p>}
 </div>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Traffic ước tính</label>
 <input type="number" value={form.estimated_traffic} onChange={e => up("estimated_traffic", parseInt(e.target.value) || 0)}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all" />
 <p className="text-[9px] text-gray-600 mt-1">lượt/tháng</p>
 </div>
 </div>
 {/* SERP Preview */}
 {(form.title || form.target_keyword) && (
 <div className="p-4 bg-[#111315] border border-gray-800/60 rounded-xl">
 <p className="text-[9px] text-gray-600 uppercase tracking-wider mb-2 font-medium">Xem trước SERP</p>
 <p className="text-xs text-emerald-400">yoursite.com{form.target_url || "/blog/..."}</p>
 <p className="text-sm text-blue-400 font-semibold mt-0.5 leading-snug">{form.title || "Tiêu đề bài viết"}</p>
 <p className="text-xs text-gray-500 mt-1 leading-relaxed line-clamp-2">{form.description || "Mô tả bài viết sẽ hiển thị ở đây..."}</p>
 </div>
 )}
 </>)}

 {/* ─── TAB: BRIEF ─── */}
 {tab === "brief" && (
 <div className="-mx-6 -my-5 h-full relative">
 {isEdit ? (
 <div className="p-4 h-full bg-[#1A1D2D]">
 <BriefGeneratorForm workspaceId={workspaceId} itemId={item.id} initialKeyword={form.target_keyword || form.title} />
 </div>
 ) : (
 <div className="flex flex-col items-center justify-center h-full p-8 text-center bg-[#1A1D21]">
 <PenTool size={36} className="text-gray-600 mb-3" />
 <p className="text-white font-medium mb-1">Vui lòng lưu bài viết trước</p>
 <p className="text-gray-500 text-sm">Bạn cần Lưu (Tạo bài viết) trước khi có thể sử dụng AI sinh Brief Outline.</p>
 </div>
 )}
 </div>
 )}

 {/* ─── TAB: TEAM ─── */}
 {tab === "team" && (<>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Writer</label>
 <input value={form.assigned_to_name} onChange={e => up("assigned_to_name", e.target.value)} placeholder="Tên người viết"
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all" />
 </div>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Reviewer</label>
 <input value={form.reviewer_name} onChange={e => up("reviewer_name", e.target.value)} placeholder="Tên người review"
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all" />
 <p className="text-[9px] text-gray-600 mt-1">Reviewer nhận thông báo khi bài chuyển sang "Review"</p>
 </div>
 {(form.assigned_to_name || form.reviewer_name) && (
 <div className="p-3 bg-[#111315] rounded-xl border border-gray-800/60 space-y-3">
 {form.assigned_to_name && (
 <div className="flex items-center gap-3">
 <div className="w-8 h-8 rounded-full bg-blue-500 text-white text-xs font-bold flex items-center justify-center">{form.assigned_to_name.charAt(0).toUpperCase()}</div>
 <div><p className="text-white text-xs font-medium">{form.assigned_to_name}</p><p className="text-[10px] text-gray-500">✍️ Writer</p></div>
 </div>
 )}
 {form.reviewer_name && (
 <div className="flex items-center gap-3">
 <div className="w-8 h-8 rounded-full bg-purple-500 text-white text-xs font-bold flex items-center justify-center">{form.reviewer_name.charAt(0).toUpperCase()}</div>
 <div><p className="text-white text-xs font-medium">{form.reviewer_name}</p><p className="text-[10px] text-gray-500">👀 Reviewer</p></div>
 </div>
 )}
 </div>
 )}
 </>)}

 {/* ─── TAB: NOTES ─── */}
 {tab === "notes" && (
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Ghi chú / Brief</label>
 <textarea value={form.notes} onChange={e => up("notes", e.target.value)} rows={12} placeholder="Brief chi tiết, yêu cầu đặc biệt, internal links cần thêm..."
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all resize-none" />
 </div>
 )}
 </div>

 {/* ── FOOTER ── */}
 <div className="flex items-center justify-between px-6 py-3.5 border-t border-gray-800 shrink-0">
 <div className="flex items-center gap-2">
 {item?.source && item.source !== "manual" && (
 <span className="text-[10px] px-2 py-0.5 rounded-full bg-gray-800 text-gray-500">{item.source === "cluster_plan" ? "📊 Cluster Plan" : item.source === "article_manager" ? "📝 Article Manager" : "🔍 Keyword Intel"}</span>
 )}
 </div>
 <div className="flex items-center gap-3">
 <button onClick={onClose} className="px-4 py-2 rounded-lg text-sm text-gray-400 hover:text-gray-300 transition-colors">Hủy</button>
 <button onClick={handleSave} disabled={saving || !form.title.trim()}
 className="bg-gradient-to-r from-blue-500 to-cyan-500 hover:from-blue-400 hover:to-cyan-400 disabled:from-gray-700 disabled:to-gray-700 disabled:text-gray-500 text-white font-semibold py-2.5 px-6 rounded-lg transition-all shadow-lg shadow-blue-500/20 active:scale-95 text-sm flex items-center gap-2 disabled:shadow-none">
 {saving ? <Loader2 size={14} className="animate-spin" /> : <Save size={14} />}
 {isEdit ? "Lưu thay đổi" : "Thêm bài"}
 </button>
 </div>
 </div>
 </div>
 </div>
 );
}


// ═══════════════════════════════════════════════════════════════════
// AUTO-POPULATE MODAL — Suggest from Cluster Plan
// ═══════════════════════════════════════════════════════════════════

function AutoPopulateModal({ month, onConfirm, onClose, workspaceId = 1 }: { month: string; onConfirm: () => void; onClose: () => void; workspaceId?: number }) {
 const [suggestions, setSuggestions] = useState<any[]>([]);
 const [selected, setSelected] = useState<Set<number>>(new Set());
 const [loading, setLoading] = useState(true);
 const [confirming, setConfirming] = useState(false);
 const [meta, setMeta] = useState<any>({});

 useEffect(() => { fetchSuggestions(); }, []);

 const fetchSuggestions = async () => {
 setLoading(true);
 try {
 const res = await fetch(`${API}/api/v1/content-calendar/auto-populate`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ workspace_id: workspaceId, month }),
 });
 const json = await res.json();
 const items = json.suggestions || [];
 setSuggestions(items);
 setSelected(new Set(items.map((_: any, i: number) => i)));
 setMeta({ free_days: json.free_days || 0, total: json.total || items.length, message: json.message || "" });
 } catch { /* */ }
 finally { setLoading(false); }
 };

 const toggleSelect = (idx: number) => setSelected(prev => { const n = new Set(prev); n.has(idx) ? n.delete(idx) : n.add(idx); return n; });

 const handleConfirm = async () => {
 if (selected.size === 0) return;
 setConfirming(true);
 try {
 const items = [...selected].map(idx => ({ ...suggestions[idx], workspace_id: workspaceId }));
 await fetch(`${API}/api/v1/content-calendar/auto-populate/confirm?workspace_id=${workspaceId}`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify(items),
 });
 onConfirm();
 } catch { /* */ }
 finally { setConfirming(false); }
 };

 return (
 <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex items-center justify-center p-4" onClick={onClose}>
 <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl max-w-[720px] w-full shadow-2xl max-h-[90vh] flex flex-col overflow-hidden" onClick={e => e.stopPropagation()}>

 {/* Header */}
 <div className="flex items-start justify-between px-6 py-4 border-b border-gray-800 shrink-0">
 <div>
 <h2 className="text-white font-bold flex items-center gap-2"><Zap size={16} className="text-amber-400" />Auto-populate Calendar</h2>
 <p className="text-gray-500 text-xs mt-1">{MONTHS[parseInt(month.split("-")[1])]} {month.split("-")[0]} — Gợi ý bài từ Keyword Clusters</p>
 </div>
 <button onClick={onClose} className="text-gray-500 hover:text-gray-300"><X size={18} /></button>
 </div>

 {loading ? (
 <div className="flex flex-col items-center justify-center py-16 text-gray-500">
 <Loader2 size={24} className="animate-spin text-amber-400 mb-3" />
 <p className="text-sm">Đang phân tích keyword gaps...</p>
 </div>
 ) : suggestions.length === 0 ? (
 <div className="text-center py-16 px-6">
 <CheckCircle size={36} className="text-emerald-400 mx-auto mb-3" />
 <p className="text-white font-medium text-sm">Tất cả keyword đã có content!</p>
 <p className="text-gray-500 text-xs mt-1.5">Thêm keyword mới vào Cluster Plan để nhận gợi ý</p>
 </div>
 ) : (<>
 {/* Stats */}
 <div className="flex items-center gap-8 px-6 py-3 border-b border-gray-800 shrink-0">
 <div><span className="text-lg font-bold text-white">{meta.free_days}</span><span className="text-[10px] text-gray-500 ml-1.5">Ngày trống</span></div>
 <div><span className="text-lg font-bold text-white">{suggestions.length}</span><span className="text-[10px] text-gray-500 ml-1.5">Bài gợi ý</span></div>
 <div><span className="text-lg font-bold text-blue-400">{selected.size}</span><span className="text-[10px] text-gray-500 ml-1.5">Đã chọn</span></div>
 </div>

 {/* Toolbar */}
 <div className="flex items-center gap-2 px-6 py-2 border-b border-gray-800/60 shrink-0">
 <button onClick={() => setSelected(new Set(suggestions.map((_: any, i: number) => i)))} className="text-[10px] text-gray-400 hover:text-gray-200 px-2 py-1 rounded border border-gray-700 hover:border-gray-600 transition-all">Chọn tất cả</button>
 <button onClick={() => setSelected(new Set())} className="text-[10px] text-gray-400 hover:text-gray-200 px-2 py-1 rounded border border-gray-700 hover:border-gray-600 transition-all">Bỏ chọn</button>
 <span className="text-[9px] text-gray-600 ml-auto">💡 Kéo để đổi ngày sau khi thêm</span>
 </div>

 {/* Suggestions list */}
 <div className="flex-1 overflow-y-auto">
 {suggestions.map((s: any, i: number) => {
 const isSel = selected.has(i);
 const d = new Date(s.scheduled_date);
 return (
 <div key={i} onClick={() => toggleSelect(i)}
 className={`flex items-center gap-3 px-6 py-3 border-b border-gray-800/40 cursor-pointer transition-all hover:bg-white/[0.02] ${isSel ? "bg-blue-500/[0.04]" : ""}`}>
 <input type="checkbox" checked={isSel} onChange={() => toggleSelect(i)} onClick={e => e.stopPropagation()} className="accent-blue-500 w-3.5 h-3.5 shrink-0" />
 {/* Date badge */}
 <div className="w-10 h-10 rounded-lg bg-[#111315] border border-gray-800/60 flex flex-col items-center justify-center shrink-0">
 <span className="text-sm font-bold text-white leading-none">{d.getDate()}</span>
 <span className="text-[9px] text-gray-500">T{d.getMonth() + 1}</span>
 </div>
 {/* Info */}
 <div className="flex-1 min-w-0">
 <p className="text-white text-xs font-medium truncate">{s.title || s.target_keyword}</p>
 <div className="flex items-center gap-3 mt-0.5 flex-wrap">
 {s.target_keyword && <span className="text-[10px] text-gray-500">🔑 {s.target_keyword}</span>}
 {s.search_volume > 0 && <span className="text-[10px] text-gray-500">📈 {s.search_volume?.toLocaleString()}/tháng</span>}
 {s.difficulty > 0 && (
 <span className={`text-[10px] font-medium ${s.difficulty >= 70 ? "text-red-400" : s.difficulty >= 40 ? "text-amber-400" : "text-emerald-400"}`}>
 KD {s.difficulty}
 </span>
 )}
 {s.estimated_traffic > 0 && <span className="text-[10px] text-blue-400">🚀 ~{s.estimated_traffic.toLocaleString()}</span>}
 </div>
 </div>
 {/* Priority */}
 {s.priority && (
 <span className={`text-[9px] font-semibold px-2 py-0.5 rounded-full shrink-0 ${s.priority === "high" || s.priority === "urgent" ? "bg-orange-500/15 text-orange-400" : "bg-gray-800 text-gray-500"}`}>
 {s.priority === "high" || s.priority === "urgent" ? "Cao" : "TB"}
 </span>
 )}
 </div>
 );
 })}
 </div>

 {/* Footer */}
 <div className="flex items-center justify-between px-6 py-3.5 border-t border-gray-800 shrink-0">
 <span className="text-[10px] text-gray-600">💡 Deadline tự động = 2 ngày trước ngày đăng</span>
 <div className="flex items-center gap-3">
 <button onClick={onClose} className="px-4 py-2 rounded-lg text-sm text-gray-400 hover:text-gray-300 transition-colors">Hủy</button>
 <button onClick={handleConfirm} disabled={confirming || selected.size === 0}
 className="bg-gradient-to-r from-emerald-500 to-teal-500 hover:from-emerald-400 hover:to-teal-400 disabled:from-gray-700 disabled:to-gray-700 disabled:text-gray-500 text-white font-semibold py-2.5 px-6 rounded-lg text-sm flex items-center gap-2 disabled:shadow-none transition-all shadow-lg shadow-emerald-500/15 active:scale-95">
 {confirming ? <Loader2 size={14} className="animate-spin" /> : <Check size={14} />}
 Thêm {selected.size} bài
 </button>
 </div>
 </div>
 </>)}
 </div>
 </div>
 );
}


// ═══════════════════════════════════════════════════════════════════
// HELPERS
// ═══════════════════════════════════════════════════════════════════

function getMonday(d: Date): string {
 const date = new Date(d);
 const day = date.getDay();
 const diff = date.getDate() - day + (day === 0 ? -6 : 1);
 date.setDate(diff);
 return date.toISOString().slice(0, 10);
}
