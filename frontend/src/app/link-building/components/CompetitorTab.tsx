"use client";

import React, { useState, useEffect } from "react";
import { toast } from "sonner";
import { Plus, X, Clock } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

/**
 * Gap Analysis (right panel) was calling three endpoints that don't exist
 * (`competitor-gap`, `competitor-gap/analyze`, `competitor-gap/export`) and
 * reading/writing a `CompetitorBacklink` table that's never populated by
 * any crawler/job in the backend — so results were always silently empty,
 * not "working with no data yet". Disabled with an honest "coming soon"
 * state until a real competitor-backlink crawl pipeline exists. Competitor
 * list management below (add/list/delete) is real, backed by the
 * `CompetitorDomain` model via `/competitors`, and is left untouched.
 */

export default function CompetitorTab({ workspaceId }: { workspaceId: number }) {
 const [competitors, setCompetitors] = useState<any[]>([]);
 const [newComp, setNewComp] = useState("");

 useEffect(() => {
 if (!workspaceId) return;
 fetch(`${API}/api/v1/link-building/competitors?workspace_id=${workspaceId}`)
 .then(r => r.json()).then(data => setCompetitors(data.competitors || [])).catch(() => {});
 }, [workspaceId]);

 const handleAddCompetitor = async () => {
 if (!newComp.trim()) return;
 try {
 await fetch(`${API}/api/v1/link-building/competitors?workspace_id=${workspaceId}`, {
 method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ domain: newComp.trim() }),
 });
 toast.success(`Đã thêm ${newComp}`);
 setNewComp("");
 const res = await fetch(`${API}/api/v1/link-building/competitors?workspace_id=${workspaceId}`);
 if (res.ok) { const data = await res.json(); setCompetitors(data.competitors || []); }
 } catch { toast.error("Lỗi thêm competitor"); }
 };

 const handleRemoveCompetitor = async (id: number) => {
 try {
 await fetch(`${API}/api/v1/link-building/competitors/${id}?workspace_id=${workspaceId}`, { method: "DELETE" });
 setCompetitors(c => c.filter(x => x.id !== id));
 toast.success("Đã xóa");
 } catch { /* ignore */ }
 };

 return (
 <div className="grid grid-cols-1 lg:grid-cols-[260px_1fr] gap-4 min-h-[600px]">
 {/* ── LEFT: Competitor list ── */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 flex flex-col gap-3 h-fit lg:sticky lg:top-4">
 <div className="flex items-center justify-between">
 <h3 className="text-[10px] font-bold text-gray-500 uppercase tracking-widest">Competitors</h3>
 </div>

 {/* Add competitor */}
 <div className="flex gap-1">
 <input type="text" placeholder="competitor.com" value={newComp}
 onChange={e => setNewComp(e.target.value)} onKeyDown={e => e.key === "Enter" && handleAddCompetitor()}
 className="flex-1 bg-[#111315] border border-gray-800 rounded-lg px-3 py-1.5 text-xs text-white focus:outline-none focus:border-blue-500 transition-colors" />
 <button onClick={handleAddCompetitor} disabled={!newComp.trim()}
 className="w-8 h-8 rounded-lg bg-gray-800 text-gray-400 hover:text-white hover:bg-gray-700 flex items-center justify-center transition-colors disabled:opacity-30">
 <Plus size={14} />
 </button>
 </div>

 {/* Competitor list */}
 <div className="space-y-1">
 {competitors.length === 0 ? (
 <div className="py-6 text-center text-sm text-gray-500 flex flex-col gap-2">
 <p>Chưa có competitor</p>
 <p className="text-[10px] text-gray-600">Thêm domain của đối thủ để theo dõi</p>
 </div>
 ) : competitors.map((c: any) => (
 <div key={c.id} className="flex items-center gap-2 p-2 px-3 rounded-lg bg-[#111315] group">
 <div className="flex items-center gap-2 flex-1 overflow-hidden">
 {/* eslint-disable-next-line @next/next/no-img-element */}
 <img src={`https://www.google.com/s2/favicons?domain=${c.domain}&sz=16`} width={16} height={16} loading="lazy" alt="" className="rounded-sm opacity-80 shrink-0" onError={e => (e.currentTarget.style.display = "none")} />
 <span className="text-sm text-gray-200 font-medium truncate">{c.domain}</span>
 </div>
 <button onClick={() => handleRemoveCompetitor(c.id)}
 className="w-5 h-5 rounded text-gray-600 hover:text-red-400 hover:bg-red-500/10 flex items-center justify-center opacity-0 group-hover:opacity-100 transition-all shrink-0">
 <X size={12} />
 </button>
 </div>
 ))}
 </div>
 </div>

 {/* ── RIGHT: Gap analysis — coming soon ── */}
 <div className="flex flex-col gap-4">
 <div className="flex items-center justify-between flex-wrap gap-3">
 <div>
 <h2 className="text-lg font-bold text-white flex items-center gap-3">
 Link Gap Analysis
 <span className="text-xs bg-amber-500/10 text-amber-400 border border-amber-500/30 px-2 py-0.5 rounded-full flex items-center gap-1">
 <Clock size={11} /> Sắp ra mắt
 </span>
 </h2>
 <p className="text-xs text-gray-500 mt-0.5">Domains link tới competitor nhưng chưa link tới bạn</p>
 </div>
 </div>

 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl flex flex-col items-center justify-center gap-2 min-h-[300px] p-8 text-center">
 <div className="text-3xl mb-1 opacity-50">🔍</div>
 <p className="text-sm text-gray-400">Tính năng này cần crawl backlink của đối thủ, chưa có nguồn dữ liệu thật.</p>
 <p className="text-[11px] text-gray-600 max-w-md">Đang tạm ẩn thay vì hiển thị bảng rỗng/số liệu mẫu, để không ai nhầm là đã phân tích xong.</p>
 </div>
 </div>
 </div>
 );
}
