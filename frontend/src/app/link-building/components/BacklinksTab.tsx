"use client";

import React, { useState, useEffect, useCallback } from "react";
import { toast } from "sonner";
import { Search, Loader2, RefreshCw, Upload, Plus, Trash2, Edit3, ExternalLink, X, ShieldAlert, Star } from "lucide-react";
import ImportModal from "./ImportModal";
import BacklinkModal from "./BacklinkModal";

const STATUS_OPTS = [
 { value: "", label: "Tất cả" },
 { value: "active", label: "Active" },
 { value: "lost", label: "Lost" },
 { value: "broken", label: "Broken" },
 { value: "redirect", label: "Redirect" },
 { value: "pending", label: "Pending" },
];
const CAT_OPTS = [
 { value: "", label: "Tất cả loại" },
 { value: "guest_post", label: "Guest Post" },
 { value: "directory", label: "Directory" },
 { value: "forum", label: "Forum" },
 { value: "social", label: "Social" },
 { value: "news", label: "News" },
 { value: "sponsor", label: "Sponsored" },
 { value: "resource", label: "Resource" },
 { value: "other", label: "Other" },
];
const TIER_OPTS = [
 { value: "", label: "Tất cả tier" },
 { value: "1", label: "Tier 1 (DR 50+)" },
 { value: "2", label: "Tier 2 (DR 20-49)" },
 { value: "3", label: "Tier 3 (DR <20)" },
];

export default function BacklinksTab({
 workspaceId, onLinkChange,
}: {
 workspaceId: number;
 onLinkChange: () => void;
}) {
 const [items, setItems] = useState<any[]>([]);
 const [total, setTotal] = useState(0);
 const [loading, setLoading] = useState(true);
 const [page, setPage] = useState(1);
 const [selected, setSelected] = useState<number[]>([]);

 // Filters
 const [filters, setFilters] = useState({
 status: "", category: "", tier: "", search: "",
 dr_min: "", dr_max: "", sort_by: "first_seen_date", sort_dir: "desc",
 });

 // Modals
 const [showAdd, setShowAdd] = useState(false);
 const [showImport, setShowImport] = useState(false);
 const [editItem, setEditItem] = useState<any>(null);
 const [checking, setChecking] = useState(false);

 const API = process.env.NEXT_PUBLIC_API_URL ?? "";

 const setFilter = (k: string, v: string) => setFilters(f => ({ ...f, [k]: v }));

 const fetchLinks = useCallback(async () => {
 if (!workspaceId) return;
 setLoading(true);
 try {
 const queryParams = new URLSearchParams({
 workspace_id: workspaceId.toString(),
 page: page.toString(),
 per_page: "50",
 ...Object.fromEntries(Object.entries(filters).filter(([_, v]) => v !== ""))
 });
 const res = await fetch(`${API}/api/v1/link-building/backlinks?${queryParams.toString()}`);
 if (res.ok) {
 const data = await res.json();
 setItems(data.items || []);
 setTotal(data.total || 0);
 }
 } catch (e) {
 console.error(e);
 } finally {
 setLoading(false);
 }
 }, [workspaceId, page, filters, API]);

 useEffect(() => { fetchLinks(); }, [fetchLinks]);

 // Bulk check health
 const handleCheckAll = async () => {
 setChecking(true);
 try {
 await fetch(`${API}/api/v1/link-building/check-now?workspace_id=${workspaceId}`, { method: "POST" });
 toast.info("Đang kiểm tra tất cả links... (mất vài phút)");
 } catch {
 toast.error("Lỗi khi kiểm tra links");
 } finally {
 setChecking(false);
 }
 };

 const handleCheckIndex = async () => {
 try {
 const res = await fetch(`${API}/api/v1/link-building/indexing/check-backlinks?workspace_id=${workspaceId}`, { method: "POST" });
 if (res.ok) {
 const data = await res.json();
 if (data.success === false) {
 toast.error(data.message || "Chưa thể kiểm tra index thật.");
 } else {
 // "đã được Google index" — không phải "index thành công" (hệ thống chỉ KIỂM, không ép)
 toast.success(data.message || `Đã kiểm ${data.checked} link: ${data.indexed} đã được Google index.`);
 fetchLinks();
 }
 } else {
 toast.error("Không kiểm tra được index — thử lại sau");
 }
 } catch { toast.error("Lỗi kiểm tra Index"); }
 };

 // Check single link
 const handleCheckOne = async (id: number) => {
 try {
 const r = await fetch(`${API}/api/v1/link-building/backlinks/${id}/check?workspace_id=${workspaceId}`, { method: "POST" });
 if (!r.ok) throw new Error(`HTTP ${r.status}`);
 toast.success("Đang kiểm tra link...");
 setTimeout(fetchLinks, 3000);
 } catch (e: any) { toast.error(`Không kiểm tra được link: ${e.message || e}`); }
 };

 // Delete
 const handleDelete = async (id: number) => {
 if (!window.confirm("Xóa backlink này?")) return;
 try {
 const r = await fetch(`${API}/api/v1/link-building/backlinks/${id}`, { method: "DELETE" });
 if (!r.ok) throw new Error(`HTTP ${r.status}`);
 toast.success("Đã xóa");
 fetchLinks();
 onLinkChange();
 } catch (e: any) { toast.error(`Xóa thất bại: ${e.message || e}`); }
 };

 const handleBulkAction = async (updates: any) => {
 if (!selected.length) return;
 try {
 const res = await fetch(`${API}/api/v1/link-building/backlinks/bulk?workspace_id=${workspaceId}`, {
 method: "PATCH",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ link_ids: selected, ...updates })
 });
 if (res.ok) {
 toast.success(`Đã cập nhật ${selected.length} links!`);
 setSelected([]);
 fetchLinks();
 onLinkChange();
 } else {
 toast.error("Có lỗi xảy ra");
 }
 } catch {
 toast.error("Lỗi kết nối");
 }
 };

 const totalPages = Math.ceil(total / 50);

 return (
 <div className="flex flex-col gap-4">
 {/* ── TOOLBAR ── */}
 <div className="flex flex-wrap items-center gap-3 bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
 {/* Search */}
 <div className="relative">
 <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" />
 <input
 type="text"
 placeholder="Tìm domain, anchor..."
 className="w-56 bg-[#111315] border border-gray-800 text-sm text-white rounded-lg pl-9 pr-3 py-2 w-full focus:outline-none focus:border-blue-500 transition-colors"
 value={filters.search}
 onChange={e => setFilter("search", e.target.value)}
 />
 </div>

 {/* Filters */}
 <select className="bg-[#111315] border border-gray-800 text-sm text-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:border-blue-500"
 value={filters.status} onChange={e => setFilter("status", e.target.value)}>
 {STATUS_OPTS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
 </select>
 <select className="bg-[#111315] border border-gray-800 text-sm text-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:border-blue-500"
 value={filters.category} onChange={e => setFilter("category", e.target.value)}>
 {CAT_OPTS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
 </select>
 <select className="bg-[#111315] border border-gray-800 text-sm text-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:border-blue-500"
 value={filters.tier} onChange={e => setFilter("tier", e.target.value)}>
 {TIER_OPTS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
 </select>

 {/* DR Range */}
 <div className="flex items-center gap-1 text-gray-500">
 <input type="number" placeholder="DR min" className="w-16 bg-[#111315] border border-gray-800 text-sm text-white rounded-lg px-2 py-2 text-center focus:outline-none focus:border-blue-500"
 value={filters.dr_min} onChange={e => setFilter("dr_min", e.target.value)} min={0} max={100} />
 <span>-</span>
 <input type="number" placeholder="DR max" className="w-16 bg-[#111315] border border-gray-800 text-sm text-white rounded-lg px-2 py-2 text-center focus:outline-none focus:border-blue-500"
 value={filters.dr_max} onChange={e => setFilter("dr_max", e.target.value)} min={0} max={100} />
 </div>

 {/* Sort */}
 <select className="bg-[#111315] border border-gray-800 text-sm text-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:border-blue-500"
 value={`${filters.sort_by}:${filters.sort_dir}`}
 onChange={e => {
 const [by, dir] = e.target.value.split(":");
 setFilter("sort_by", by);
 setFilter("sort_dir", dir);
 }}
 >
 <option value="first_seen_date:desc">Mới nhất</option>
 <option value="domain_rating:desc">DR cao nhất</option>
 <option value="referring_traffic:desc">Traffic cao nhất</option>
 <option value="lost_date:desc">Mất gần nhất</option>
 </select>

 {/* Actions Menu */}
 <div className="flex items-center gap-2 ml-auto">
 <button onClick={handleCheckIndex} className="flex items-center gap-1.5 px-3 py-2 text-xs font-semibold text-blue-400 bg-blue-500/10 border border-blue-500/30 hover:bg-blue-500/20 rounded-lg transition-colors">
 Kiểm tra Index
 </button>
 <button onClick={handleCheckAll} disabled={checking} className="flex items-center gap-1.5 px-3 py-2 text-xs font-semibold text-gray-300 bg-gray-800/50 hover:bg-gray-800 rounded-lg transition-colors disabled:opacity-50 border border-gray-700">
 {checking ? <Loader2 size={14} className="animate-spin" /> : <RefreshCw size={14} />}
 {checking ? "Checking..." : "Check All"}
 </button>
 <button onClick={() => setShowImport(true)} className="flex items-center gap-1.5 px-3 py-2 text-xs font-semibold text-white bg-blue-500/20 border border-blue-500/30 hover:bg-blue-500/30 rounded-lg transition-colors">
 <Upload size={14} className="text-blue-400" />
 Import CSV
 </button>
 <button onClick={() => setShowAdd(true)} className="flex items-center gap-1.5 px-3 py-2 text-xs font-semibold text-white bg-blue-600 hover:bg-blue-500 rounded-lg transition-colors border border-blue-500">
 <Plus size={14} />
 Thêm link
 </button>
 </div>
 </div>

 {/* ── STATS ROW ── */}
 <div className="flex items-center gap-3 text-xs">
 <span className="text-gray-500 font-medium">{total.toLocaleString()} backlinks</span>
 {selected.length > 0 && (
 <span className="bg-blue-500/20 text-blue-400 px-2.5 py-0.5 rounded-full font-semibold border border-blue-500/30">
 {selected.length} đang chọn
 </span>
 )}
 </div>

 {/* ── TABLE ── */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden overflow-x-auto min-h-[400px]">
 {loading ? (
 <div className="flex items-center justify-center h-full min-h-[300px] text-gray-500 text-sm gap-2">
 <Loader2 size={16} className="animate-spin" /> Đang tải...
 </div>
 ) : (
 <table className="w-full text-xs text-left whitespace-nowrap min-w-[1000px]">
 <thead>
 <tr className="bg-[#111315] border-b border-gray-800 text-gray-500 uppercase tracking-wider font-semibold">
 <th className="p-3 w-10 text-center">
 <input type="checkbox" className="accent-blue-500 cursor-pointer"
 onChange={e => setSelected(e.target.checked ? items.map(i => i.id) : [])}
 checked={selected.length === items.length && items.length > 0}
 />
 </th>
 <th className="p-3">Referring Domain</th>
 <th className="p-3 text-center">DR</th>
 <th className="p-3 max-w-[200px]">Anchor Text</th>
 <th className="p-3">Type</th>
 <th className="p-3">Category</th>
 <th className="p-3 text-center">Tier</th>
 <th className="p-3">Status</th>
 <th className="p-3 text-center">Indexed</th>
 <th className="p-3">First Seen</th>
 <th className="p-3 text-right">Actions</th>
 </tr>
 </thead>
 <tbody>
 {items.map(item => (
 <BacklinkRow
 key={item.id}
 item={item}
 isSelected={selected.includes(item.id)}
 onSelect={(id: number) => setSelected(s => s.includes(id) ? s.filter(x => x !== id) : [...s, id])}
 onEdit={() => setEditItem(item)}
 onCheck={() => handleCheckOne(item.id)}
 onDelete={() => handleDelete(item.id)}
 />
 ))}
 {items.length === 0 && (
 <tr>
 <td colSpan={10} className="p-16 text-center text-gray-500">
 <div className="text-4xl mb-3 opacity-50">🔗</div>
 <p className="mb-4">Chưa có backlink nào phù hợp với bộ lọc</p>
 <button onClick={() => setShowAdd(true)} className="px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-sm font-semibold transition-colors">
 + Thêm backlink đầu tiên
 </button>
 </td>
 </tr>
 )}
 </tbody>
 </table>
 )}
 </div>

 {/* ── PAGINATION ── */}
 {totalPages > 1 && (
 <div className="flex items-center justify-center gap-4 mt-2">
 <button disabled={page === 1} onClick={() => setPage(p => p - 1)} className="px-3 py-1.5 rounded-lg border border-gray-700 bg-gray-800 text-gray-300 text-xs font-semibold disabled:opacity-30 disabled:cursor-not-allowed hover:bg-gray-700 transition">
 ← Trước
 </button>
 <span className="text-xs text-gray-400 font-medium tracking-wide">
 Trang {page} / {totalPages}
 </span>
 <button disabled={page === totalPages} onClick={() => setPage(p => p + 1)} className="px-3 py-1.5 rounded-lg border border-gray-700 bg-gray-800 text-gray-300 text-xs font-semibold disabled:opacity-30 disabled:cursor-not-allowed hover:bg-gray-700 transition">
 Tiếp →
 </button>
 </div>
 )}

 {showImport && (
 <ImportModal
 workspaceId={workspaceId}
 onDone={() => {
 setShowImport(false);
 fetchLinks();
 onLinkChange();
 }}
 onClose={() => setShowImport(false)}
 />
 )}

 {(showAdd || editItem) && (
 <BacklinkModal
 item={editItem}
 workspaceId={workspaceId}
 onSave={() => {
 setShowAdd(false);
 setEditItem(null);
 fetchLinks();
 onLinkChange();
 }}
 onClose={() => {
 setShowAdd(false);
 setEditItem(null);
 }}
 />
 )}
 
 {/* ── BULK ACTION TOOLBAR ── */}
 {selected.length > 0 && (
 <div className="fixed bottom-6 left-1/2 -translate-x-1/2 bg-[#1A1D21] border border-blue-500/50 shadow-2xl shadow-blue-500/20 px-6 py-3 rounded-2xl flex items-center gap-4 z-50 animate-in slide-in-from-bottom-5 fade-in duration-300">
 <div className="text-sm font-bold text-white bg-blue-500/20 px-3 py-1 rounded-full border border-blue-500/30 shadow-inner">
 {selected.length} selected
 </div>
 <div className="h-6 w-px bg-gray-700"></div>
 <button onClick={() => handleBulkAction({ is_vip: true })} className="text-xs font-semibold text-amber-500 hover:text-amber-400 hover:bg-amber-500/10 px-2 py-1.5 rounded-lg flex items-center gap-1 transition-colors"><Star size={14}/> Mark VIP</button>
 <button onClick={() => handleBulkAction({ is_vip: false })} className="text-xs font-semibold text-gray-300 hover:text-white hover:bg-gray-800 px-2 py-1.5 rounded-lg flex items-center gap-1 transition-colors">Unmark VIP</button>
 <div className="h-6 w-px bg-gray-700"></div>
 <button onClick={() => handleBulkAction({ is_disavowed: true })} className="text-xs font-semibold text-red-500 hover:text-red-400 hover:bg-red-500/10 px-2 py-1.5 rounded-lg flex items-center gap-1 transition-colors"><ShieldAlert size={14}/> Disavow</button>
 <button onClick={() => handleBulkAction({ is_disavowed: false })} className="text-xs font-semibold text-gray-300 hover:text-white hover:bg-gray-800 px-2 py-1.5 rounded-lg flex items-center gap-1 transition-colors">Undisavow</button>
 <div className="h-6 w-px bg-gray-700"></div>
 <select onChange={e => {
 if (e.target.value) { handleBulkAction({ status: e.target.value }); e.target.value = ""; }
 }} 
 className="bg-[#111315] border border-gray-700 text-xs font-semibold text-gray-300 rounded-lg px-3 py-1.5 focus:outline-none focus:border-blue-500 cursor-pointer hover:bg-gray-800 transition-colors">
 <option value="">Thay đổi Status...</option>
 <option value="active">Active</option>
 <option value="lost">Lost</option>
 <option value="redirect">Redirect</option>
 </select>
 <button onClick={() => setSelected([])} className="ml-2 p-1 bg-gray-800 hover:bg-red-500/20 text-gray-400 hover:text-red-400 rounded-full transition-colors">
 <X size={16}/>
 </button>
 </div>
 )}
 </div>
 );
}

// ── Backlink Row ───────────────────────
function BacklinkRow({ item, isSelected, onSelect, onEdit, onCheck, onDelete }: any) {
 const statusCfg: any = ({
 active: { color: "text-emerald-400", bg: "bg-emerald-500/10", icon: "✅" },
 lost: { color: "text-red-400", bg: "bg-red-500/10", icon: "❌" },
 broken: { color: "text-amber-500", bg: "bg-amber-500/10", icon: "🔴" },
 redirect: { color: "text-blue-400", bg: "bg-blue-500/10", icon: "↩️" },
 pending: { color: "text-gray-400", bg: "bg-gray-500/10", icon: "⏳" },
 } as Record<string, any>)[item.status] || { color: "text-gray-400", bg: "bg-gray-500/10", icon: "•" };

 return (
 <tr className={`border-b border-gray-800/50 hover:bg-gray-800/30 transition-colors group ${isSelected ? "bg-blue-500/5 hover:bg-blue-500/10 border-blue-500/10" : ""}`}>
 <td className="p-3 text-center">
 <input type="checkbox" className="accent-blue-500 cursor-pointer" checked={isSelected} onChange={() => onSelect(item.id)} />
 </td>

 <td className="p-3">
 <div className="flex items-center gap-2">
 {/* eslint-disable-next-line @next/next/no-img-element */}
 <img src={`https://www.google.com/s2/favicons?domain=${item.source_domain}&sz=16`} width={16} height={16} loading="lazy" alt="" className="rounded-sm opacity-80" onError={e => (e.currentTarget.style.display = "none")} />
 <a href={item.source_url} target="_blank" rel="noopener noreferrer" className="text-gray-200 hover:text-blue-400 font-medium truncate max-w-[180px] inline-block align-bottom group" title={item.source_url}>
 {item.source_domain}
 <ExternalLink size={10} className="inline ml-1 opacity-0 group-hover:opacity-100 transition-opacity" />
 </a>
 </div>
 </td>

 <td className="p-3 text-center">
 <span className={`inline-flex items-center justify-center px-1.5 py-0.5 rounded text-[10px] font-bold ${item.domain_rating >= 60 ? "text-amber-500" : item.domain_rating >= 40 ? "text-emerald-500" : item.domain_rating >= 20 ? "text-blue-500" : "text-gray-400"}`}>
 {item.domain_rating}
 </span>
 </td>

 <td className="p-3 max-w-[200px] truncate text-gray-300" title={item.anchor_text}>
 {item.anchor_text || <span className="text-gray-600 italic">No anchor</span>}
 </td>

 <td className="p-3">
 <span className={`px-2 py-0.5 rounded-full text-[9px] font-bold uppercase tracking-wider ${item.link_type === "dofollow" ? "bg-emerald-500/10 text-emerald-400" : "bg-gray-500/10 text-gray-400"}`}>
 {item.link_type}
 </span>
 </td>

 <td className="p-3">
 <span className="px-2 py-0.5 bg-gray-800 text-gray-400 rounded-full text-[10px]">
 {item.category_label || item.category || "N/A"}
 </span>
 </td>

 <td className="p-3 text-center">
 <span className={`text-[10px] font-bold ${item.tier === 1 ? "text-amber-500" : item.tier === 2 ? "text-blue-500" : "text-gray-500"}`}>
 T{item.tier}
 </span>
 </td>

 <td className="p-3">
 <span className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-bold border border-transparent ${statusCfg.bg} ${statusCfg.color}`}>
 <span>{statusCfg.icon}</span> <span className="capitalize">{item.status}</span>
 </span>
 </td>

 <td className="p-3 text-center">
 {item.is_indexed === true && <span className="text-emerald-500" title="Đã index!">✅</span>}
 {item.is_indexed === false && <span className="text-red-500" title="Missing index">❌</span>}
 {item.is_indexed == null && <span className="text-gray-600">—</span>}
 </td>

 <td className="p-3 text-gray-500 text-[10px]">
 {item.first_seen_date ? new Date(item.first_seen_date).toLocaleDateString() : "—"}
 </td>

 <td className="p-3 text-right">
 <div className="flex items-center justify-end gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
 <button onClick={onCheck} className="p-1.5 text-gray-400 hover:text-blue-400 hover:bg-blue-500/10 rounded-md transition" title="Check link health">
 <RefreshCw size={12} />
 </button>
 <button onClick={onEdit} className="p-1.5 text-gray-400 hover:text-amber-400 hover:bg-amber-500/10 rounded-md transition" title="Edit manual">
 <Edit3 size={12} />
 </button>
 <button onClick={onDelete} className="p-1.5 text-gray-400 hover:text-red-400 hover:bg-red-500/10 rounded-md transition" title="Delete">
 <Trash2 size={12} />
 </button>
 </div>
 </td>
 </tr>
 );
}
