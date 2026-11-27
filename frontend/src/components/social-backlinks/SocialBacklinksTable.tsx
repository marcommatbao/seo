"use client";

import React, { useState, useEffect } from "react";
import { Search, Plus, Loader2, ExternalLink, Edit2, Trash2, CheckCircle, AlertTriangle } from "lucide-react";
import { toast } from "sonner";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

export function SocialBacklinksTable({ workspaceId }: { workspaceId: number }) {
 const [links, setLinks] = useState<any[]>([]);
 const [platforms, setPlatforms] = useState<any[]>([]);
 const [loading, setLoading] = useState(true);
 const [search, setSearch] = useState("");
 const [filterPlatform, setFilterPlatform] = useState("");
 const [filterStatus, setFilterStatus] = useState("");
 const [filterIndex, setFilterIndex] = useState("");

 // ── Add Form State ──
 const [showForm, setShowForm] = useState(false);
 const [formPlatform, setFormPlatform] = useState("");
 const [formProfileUrl, setFormProfileUrl] = useState("");
 const [formTargetUrl, setFormTargetUrl] = useState("");
 const [formAnchor, setFormAnchor] = useState("");
 const [submitting, setSubmitting] = useState(false);

 useEffect(() => {
 fetch(`${API}/api/v1/social-backlinks/platforms`).then(r => r.json()).then(setPlatforms).catch(() => {});
 }, []);

 const fetchLinks = async () => {
 try {
 setLoading(true);
 let url = `${API}/api/v1/social-backlinks/backlinks?workspace_id=${workspaceId}`;
 if (filterPlatform) url += `&platform_id=${filterPlatform}`;
 if (filterStatus) url += `&status=${filterStatus}`;
 if (search) url += `&search=${encodeURIComponent(search)}`;
 const res = await fetch(url);
 if (res.ok) {
 const data = await res.json();
 setLinks(data.items || []);
 }
 } catch (e) {
 toast.error("Lỗi tải dữ liệu");
 } finally {
 setLoading(false);
 }
 };

 useEffect(() => { fetchLinks(); }, [workspaceId, filterPlatform, filterStatus]);

 const handleAddBacklink = async () => {
 if (!formPlatform || !formProfileUrl) {
 toast.error("Vui lòng chọn Platform và nhập Profile URL");
 return;
 }
 try {
 setSubmitting(true);
 const res = await fetch(`${API}/api/v1/social-backlinks/backlinks`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 workspace_id: workspaceId,
 platform_id: parseInt(formPlatform),
 profile_url: formProfileUrl,
 target_url: formTargetUrl || "/",
 anchor_text: formAnchor || "",
 }),
 });
 if (res.ok) {
 toast.success("✅ Đã thêm backlink thành công!");
 setFormPlatform(""); setFormProfileUrl(""); setFormTargetUrl(""); setFormAnchor("");
 setShowForm(false);
 fetchLinks();
 } else {
 toast.error("Lỗi khi thêm backlink");
 }
 } catch (e) {
 toast.error("Lỗi kết nối server");
 } finally {
 setSubmitting(false);
 }
 };

 const handleDeleteBacklink = async (id: number) => {
 if (!confirm("Bạn chắc chắn muốn xoá backlink này?")) return;
 try {
 const res = await fetch(`${API}/api/v1/social-backlinks/backlinks/${id}`, { method: "DELETE" });
 if (res.ok) {
 toast.success("Đã xoá backlink");
 fetchLinks();
 }
 } catch (e) { toast.error("Lỗi khi xoá"); }
 };

 const filteredLinks = links.filter(l => {
 if (search && !(
 l.profile_url?.toLowerCase().includes(search.toLowerCase()) ||
 l.target_url?.toLowerCase().includes(search.toLowerCase()) ||
 l.anchor_text?.toLowerCase().includes(search.toLowerCase()) ||
 l.platform_name?.toLowerCase().includes(search.toLowerCase())
 )) return false;
 if (filterIndex === "indexed" && !l.is_indexed) return false;
 if (filterIndex === "pending" && l.is_indexed) return false;
 return true;
 });

 return (
 <div>
 {/* Add Backlink Form */}
 {showForm && (
 <div className="mb-4 bg-gradient-to-r from-pink-900/20 to-violet-900/10 border border-pink-500/30 rounded-xl p-5 animate-in fade-in">
 <h3 className="text-sm font-semibold text-pink-300 mb-4 flex items-center gap-2">
 <Plus size={16} /> Thêm Backlink Mới
 </h3>
 <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
 <div>
 <label className="text-[10px] uppercase tracking-wider text-gray-500 mb-1 block">Platform *</label>
 <select value={formPlatform} onChange={e => setFormPlatform(e.target.value)}
 className="w-full bg-[#16191c] border border-gray-700 text-sm text-white rounded-lg px-3 py-2.5 focus:outline-none focus:border-pink-500">
 <option value="">Chọn platform...</option>
 {platforms.map((p: any) => <option key={p.id} value={p.id}>{p.name} ({p.domain})</option>)}
 </select>
 </div>
 <div>
 <label className="text-[10px] uppercase tracking-wider text-gray-500 mb-1 block">Profile URL *</label>
 <input type="url" value={formProfileUrl} onChange={e => setFormProfileUrl(e.target.value)}
 placeholder="https://youtube.com/@your-channel"
 className="w-full bg-[#16191c] border border-gray-700 text-sm text-white rounded-lg px-3 py-2.5 focus:outline-none focus:border-pink-500" />
 </div>
 <div>
 <label className="text-[10px] uppercase tracking-wider text-gray-500 mb-1 block">Target URL</label>
 <input type="url" value={formTargetUrl} onChange={e => setFormTargetUrl(e.target.value)}
 placeholder="https://yoursite.com/page"
 className="w-full bg-[#16191c] border border-gray-700 text-sm text-white rounded-lg px-3 py-2.5 focus:outline-none focus:border-pink-500" />
 </div>
 <div>
 <label className="text-[10px] uppercase tracking-wider text-gray-500 mb-1 block">Anchor Text</label>
 <input type="text" value={formAnchor} onChange={e => setFormAnchor(e.target.value)}
 placeholder="Tên thương hiệu, từ khoá..."
 className="w-full bg-[#16191c] border border-gray-700 text-sm text-white rounded-lg px-3 py-2.5 focus:outline-none focus:border-pink-500" />
 </div>
 </div>
 <div className="mt-4 flex gap-2">
 <button onClick={handleAddBacklink} disabled={submitting}
 className="bg-pink-600 hover:bg-pink-500 text-white font-bold py-2 px-5 rounded-lg text-sm disabled:opacity-50 transition-all flex items-center gap-2">
 {submitting ? <Loader2 size={14} className="animate-spin" /> : <Plus size={14} />}
 {submitting ? "Đang thêm..." : "Thêm Backlink"}
 </button>
 <button onClick={() => setShowForm(false)}
 className="bg-gray-800 hover:bg-gray-700 text-gray-300 py-2 px-4 rounded-lg text-sm transition-colors">
 Huỷ
 </button>
 </div>
 </div>
 )}

 {/* Filters */}
 <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3 mb-4">
 <div className="flex gap-2 flex-wrap">
 <div className="relative">
 <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" />
 <input
 type="text"
 placeholder="Tìm kiếm URL, anchor..."
 value={search}
 onChange={e => setSearch(e.target.value)}
 className="bg-[#16191c] border border-gray-700 text-sm text-white rounded-lg pl-9 pr-3 py-2 w-64 focus:outline-none focus:border-pink-500 transition-colors"
 />
 </div>
 <select value={filterPlatform} onChange={e => setFilterPlatform(e.target.value)}
 className="bg-[#16191c] border border-gray-700 text-sm text-white rounded-lg px-3 py-2">
 <option value="">Tất cả platform</option>
 {platforms.map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}
 </select>
 <select value={filterStatus} onChange={e => setFilterStatus(e.target.value)}
 className="bg-[#16191c] border border-gray-700 text-sm text-white rounded-lg px-3 py-2">
 <option value="">Trạng thái</option>
 <option value="active">Active</option>
 <option value="broken">Broken</option>
 <option value="pending">Pending</option>
 </select>
 <select value={filterIndex} onChange={e => setFilterIndex(e.target.value)}
 className="bg-[#16191c] border border-gray-700 text-sm text-white rounded-lg px-3 py-2">
 <option value="">Index Status</option>
 <option value="indexed">Đã Index</option>
 <option value="pending">Chưa Index</option>
 </select>
 </div>

 <div className="flex items-center gap-3">
 <div className="text-gray-500 text-xs">
 Tổng: <strong className="text-white">{filteredLinks.length}</strong> links
 </div>
 {!showForm && (
 <button onClick={() => setShowForm(true)}
 className="bg-pink-600 hover:bg-pink-500 text-white font-bold py-2 px-4 rounded-lg text-sm flex items-center gap-2 transition-all">
 <Plus size={14} /> Thêm Backlink
 </button>
 )}
 </div>
 </div>

 {/* Table */}
 <div className="bg-[#16191c] border border-gray-800 rounded-xl overflow-hidden">
 {loading ? (
 <div className="p-16 flex justify-center"><Loader2 className="animate-spin text-pink-500" size={28} /></div>
 ) : filteredLinks.length === 0 ? (
 <div className="p-16 text-center">
 <div className="text-gray-500 mb-4">Chưa có backlink nào</div>
 {!showForm && (
 <button onClick={() => setShowForm(true)}
 className="bg-pink-600/20 hover:bg-pink-600/30 text-pink-400 font-medium py-2.5 px-6 rounded-lg text-sm border border-pink-500/30 flex items-center gap-2 mx-auto transition-all">
 <Plus size={16} /> Thêm Backlink đầu tiên
 </button>
 )}
 </div>
 ) : (
 <div className="overflow-x-auto">
 <table className="w-full text-xs">
 <thead>
 <tr className="text-gray-500 border-b border-gray-800 bg-[#13161a]">
 <th className="p-3 text-left">Platform</th>
 <th className="p-3 text-left">Profile URL</th>
 <th className="p-3 text-left">Target</th>
 <th className="p-3 text-left">Anchor Text</th>
 <th className="p-3 text-center">DA</th>
 <th className="p-3 text-center">Type</th>
 <th className="p-3 text-center">Status</th>
 <th className="p-3 text-center">Index</th>
 <th className="p-3 text-right">Actions</th>
 </tr>
 </thead>
 <tbody>
 {filteredLinks.map((l, i) => (
 <tr key={l.id || i} className="border-b border-gray-800/50 hover:bg-gray-800/30 transition-colors">
 <td className="p-3">
 <div className="font-bold text-pink-400">{l.platform_name}</div>
 <div className="text-gray-600 text-[10px]">{l.category}</div>
 </td>
 <td className="p-3">
 <a href={l.profile_url} target="_blank" rel="noopener noreferrer"
 className="text-blue-400 hover:underline truncate max-w-[200px] block flex items-center gap-1">
 {l.profile_url?.replace(/https?:\/\//, "").slice(0, 40)}
 <ExternalLink size={10} className="shrink-0 opacity-50" />
 </a>
 </td>
 <td className="p-3 text-gray-400 truncate max-w-[120px]">{l.target_url}</td>
 <td className="p-3 text-gray-300 truncate max-w-[120px]">{l.anchor_text || "—"}</td>
 <td className="p-3 text-center">
 <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
 l.da_score >= 60 ? "bg-emerald-500/10 text-emerald-400"
 : l.da_score >= 30 ? "bg-amber-500/10 text-amber-400"
 : "bg-red-500/10 text-red-400"
 }`}>{l.da_score}</span>
 </td>
 <td className="p-3 text-center">
 {l.link_type === "dofollow"
 ? <span className="text-emerald-400 font-bold text-[10px]">DoFollow</span>
 : l.link_type === "mix"
 ? <span className="text-amber-400 font-bold text-[10px]">Mix</span>
 : <span className="text-gray-500 text-[10px]">NoFollow</span>
 }
 </td>
 <td className="p-3 text-center">
 <span className={`text-[10px] ${l.status === "active" ? "text-emerald-400" : "text-red-400"}`}>
 {l.status === "active" ? "● Active" : "● Broken"}
 </span>
 </td>
 <td className="p-3 text-center">
 {l.is_indexed
 ? <span className="bg-emerald-500/20 text-emerald-400 px-2 py-0.5 rounded-full text-[10px] font-bold inline-flex items-center gap-1"><CheckCircle size={10} /> Indexed</span>
 : <span className="bg-red-500/10 text-red-400 px-2 py-0.5 rounded-full text-[10px] inline-flex items-center gap-1"><AlertTriangle size={10} /> Pending</span>
 }
 </td>
 <td className="p-3 text-right space-x-2">
 <button className="text-gray-500 hover:text-blue-400 p-1 transition-colors" title="Edit">
 <Edit2 size={14} />
 </button>
 <button onClick={() => handleDeleteBacklink(l.id)} className="text-gray-500 hover:text-red-400 p-1 transition-colors" title="Delete">
 <Trash2 size={14} />
 </button>
 </td>
 </tr>
 ))}
 </tbody>
 </table>
 </div>
 )}
 </div>
 </div>
 );
}
