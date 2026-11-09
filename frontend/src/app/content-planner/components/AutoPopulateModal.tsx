"use client";

import React, { useState, useEffect } from "react";
import { Zap, X, Loader2, CheckCircle, Check } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

const MONTHS = ["", "Tháng 1", "Tháng 2", "Tháng 3", "Tháng 4", "Tháng 5", "Tháng 6",
 "Tháng 7", "Tháng 8", "Tháng 9", "Tháng 10", "Tháng 11", "Tháng 12"];

export default function AutoPopulateModal({ month, onConfirm, onClose, workspaceId = 1 }: { month: string; onConfirm: () => void; onClose: () => void; workspaceId?: number }) {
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

 const [y, mStr] = month.split("-");
 const monthInt = parseInt(mStr) || 1;

 return (
 <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex items-center justify-center p-4" onClick={onClose}>
 <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl max-w-[720px] w-full shadow-2xl max-h-[90vh] flex flex-col overflow-hidden animate-in zoom-in-95 duration-200" onClick={e => e.stopPropagation()}>

 {/* Header */}
 <div className="flex items-start justify-between px-6 py-4 border-b border-gray-800 shrink-0">
 <div>
 <h2 className="text-white font-bold flex items-center gap-2 text-base"><Zap size={16} className="text-emerald-400" />Auto-populate Planner</h2>
 <p className="text-gray-500 text-xs mt-1">{MONTHS[monthInt]} {y} — Gợi ý bài từ Keyword Clusters chưa lên lịch</p>
 </div>
 <button onClick={onClose} className="text-gray-500 hover:text-gray-300"><X size={18} /></button>
 </div>

 {loading ? (
 <div className="flex flex-col items-center justify-center py-16 text-gray-500">
 <Loader2 size={24} className="animate-spin text-emerald-400 mb-3" />
 <p className="text-sm">Đang phân tích keyword gaps & cluster plan...</p>
 </div>
 ) : suggestions.length === 0 ? (
 <div className="text-center py-16 px-6">
 <CheckCircle size={36} className="text-emerald-400 mx-auto mb-3" />
 <p className="text-white font-medium text-sm">Tất cả keyword đã có content!</p>
 <p className="text-gray-500 text-xs mt-1.5">Thêm keyword mới vào Keyword Intelligence → Cluster Plan để nhận gợi ý</p>
 </div>
 ) : (<>
 {/* Stats */}
 <div className="flex items-center gap-8 px-6 py-3 border-b border-gray-800 shrink-0">
 <div><span className="text-lg font-bold text-white">{meta.free_days}</span><span className="text-[10px] text-gray-500 ml-1.5">Ngày trống</span></div>
 <div><span className="text-lg font-bold text-white">{suggestions.length}</span><span className="text-[10px] text-gray-500 ml-1.5">Bài gợi ý</span></div>
 <div><span className="text-lg font-bold text-emerald-400">{selected.size}</span><span className="text-[10px] text-gray-500 ml-1.5">Đã chọn</span></div>
 </div>

 {/* Toolbar */}
 <div className="flex items-center gap-2 px-6 py-2 border-b border-gray-800/60 shrink-0">
 <button onClick={() => setSelected(new Set(suggestions.map((_: any, i: number) => i)))} className="text-[10px] text-gray-400 hover:text-gray-200 px-2 py-1 rounded border border-gray-700 hover:border-gray-600 transition-all">Chọn tất cả</button>
 <button onClick={() => setSelected(new Set())} className="text-[10px] text-gray-400 hover:text-gray-200 px-2 py-1 rounded border border-gray-700 hover:border-gray-600 transition-all">Bỏ chọn</button>
 <span className="text-[9px] text-gray-600 ml-auto">💡 List các bài viết sẽ được thêm vào Planner</span>
 </div>

 {/* Suggestions list */}
 <div className="flex-1 overflow-y-auto">
 {suggestions.map((s: any, i: number) => {
 const isSel = selected.has(i);
 const d = s.scheduled_date ? new Date(s.scheduled_date) : null;
 return (
 <div key={i} onClick={() => toggleSelect(i)}
 className={`flex items-center gap-3 px-6 py-3 border-b border-gray-800/40 cursor-pointer transition-all hover:bg-white/[0.02] ${isSel ? "bg-emerald-500/[0.04]" : ""}`}>
 <input type="checkbox" checked={isSel} onChange={() => toggleSelect(i)} onClick={e => e.stopPropagation()} className="accent-emerald-500 w-3.5 h-3.5 shrink-0" />
 
 {/* Date badge */}
 {d ? (
 <div className="w-10 h-10 rounded-lg bg-[#111315] border border-gray-800/60 flex flex-col items-center justify-center shrink-0">
 <span className="text-sm font-bold text-white leading-none">{d.getDate()}</span>
 <span className="text-[9px] text-gray-500">T{d.getMonth() + 1}</span>
 </div>
 ) : (
 <div className="w-10 h-10 rounded-lg bg-[#111315] border border-gray-800/60 flex flex-col items-center justify-center shrink-0">
 <span className="text-[9px] text-gray-500">N/A</span>
 </div>
 )}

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
 {s.estimated_traffic > 0 && <span className="text-[10px] text-emerald-400">🚀 ~{s.estimated_traffic.toLocaleString()}</span>}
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
 <span className="text-[10px] text-gray-600">💡 Có thể drag & drop đổi ngày tháng sau</span>
 <div className="flex items-center gap-3">
 <button onClick={onClose} className="px-4 py-2 rounded-lg text-sm text-gray-400 hover:text-gray-300 transition-colors">Hủy</button>
 <button onClick={handleConfirm} disabled={confirming || selected.size === 0}
 className="bg-gradient-to-r from-emerald-500 to-teal-500 hover:from-emerald-400 hover:to-teal-400 disabled:from-gray-700 disabled:to-gray-700 disabled:text-gray-500 text-white font-semibold py-2.5 px-6 rounded-lg text-sm flex items-center gap-2 disabled:shadow-none transition-all shadow-lg shadow-emerald-500/15 active:scale-95">
 {confirming ? <Loader2 size={14} className="animate-spin" /> : <Check size={14} />}
 Ghi nhớ ({selected.size})
 </button>
 </div>
 </div>
 </>)}
 </div>
 </div>
 );
}
