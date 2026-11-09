"use client";

import React, { useState, useEffect, useCallback } from "react";
import { toast } from "sonner";
import { Search, Loader2, Download, Info, ExternalLink } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

const FIX_STATUS_OPTS = [
 { value: "", label: "Tất cả" },
 { value: "detected", label: "Mới phát hiện" },
 { value: "notified", label: "Đã thông báo" },
 { value: "fixed", label: "Đã fix" },
 { value: "ignored", label: "Bỏ qua" },
];

export default function BrokenLinksTab({ workspaceId, onFixChange }: { workspaceId: number; onFixChange: () => void }) {
 const [items, setItems] = useState<any[]>([]);
 const [total, setTotal] = useState(0);
 const [loading, setLoading] = useState(true);
 const [page, setPage] = useState(1);
 const [filter, setFilter] = useState("");
 const [exporting, setExporting] = useState(false);

 const fetchBroken = useCallback(async () => {
 if (!workspaceId) return;
 setLoading(true);
 try {
 const params = new URLSearchParams({ workspace_id: workspaceId.toString(), page: page.toString(), per_page: "50" });
 if (filter) params.set("fix_status", filter);
 const res = await fetch(`${API}/api/v1/link-building/broken-links?${params.toString()}`);
 if (res.ok) { const data = await res.json(); setItems(data.items || []); setTotal(data.total || 0); }
 } catch { /* ignore */ }
 finally { setLoading(false); }
 }, [workspaceId, filter, page]);

 useEffect(() => { fetchBroken(); }, [fetchBroken]);

 // NOTE: không có handleScan. Hệ thống CHƯA có trình quét broken link tự động
 // (backend không có endpoint /broken-links/scan, và chỉ POST /broken-links mới
 // tạo được bản ghi). Nút "Scan ngay" cũ gọi vào endpoint không tồn tại rồi báo
 // "đang scan..." dù request 404 — đã gỡ thay vì giả vờ đang chạy.

 const handleFixStatus = async (id: number, status: string) => {
 try {
 await fetch(`${API}/api/v1/link-building/broken-links/${id}?workspace_id=${workspaceId}`, {
 method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ fix_status: status }),
 });
 const label: any = { notified: "✅ Đã đánh dấu thông báo", fixed: "✅ Đã đánh dấu fixed", ignored: "🚫 Đã bỏ qua" };
 toast.success(label[status] || "Đã cập nhật");
 fetchBroken();
 onFixChange();
 } catch { toast.error("Lỗi"); }
 };

 const handleExport = async () => {
 setExporting(true);
 try {
 const params = new URLSearchParams({ workspace_id: workspaceId.toString() });
 if (filter) params.set("fix_status", filter);
 const res = await fetch(`${API}/api/v1/link-building/broken-links/export?${params.toString()}`);
 if (!res.ok) {
 // Hỏng thì phải thấy hỏng: trước đây lỗi 404 bị nuốt im lặng.
 let detail = "";
 try { detail = (await res.json())?.detail || ""; } catch { /* không phải JSON */ }
 toast.error(`Export CSV thất bại (HTTP ${res.status})${detail ? ` — ${detail}` : ""}`);
 return;
 }
 const blob = await res.blob();
 const url = URL.createObjectURL(blob);
 const a = document.createElement("a"); a.href = url; a.download = "broken-links.csv"; a.click();
 URL.revokeObjectURL(url);
 toast.success(`✅ Đã tải CSV ${total} broken link đang lưu`);
 } catch (e: any) {
 toast.error(`Export thất bại: ${e?.message || "lỗi kết nối server"}`);
 } finally { setExporting(false); }
 };

 const totalPages = Math.ceil(total / 50);
 const detected = items.filter(i => i.fix_status === "detected").length;
 const notified = items.filter(i => i.fix_status === "notified").length;
 const fixed = items.filter(i => i.fix_status === "fixed").length;

 return (
 <div className="flex flex-col gap-4">
 {/* Header */}
 <div className="flex items-center justify-between">
 <div>
 <h2 className="text-lg font-bold text-white flex items-center gap-2">🔴 Broken Links</h2>
 <p className="text-xs text-gray-500 mt-0.5">Links trỏ về site bạn nhưng bị 404/lỗi</p>
 </div>
 <div className="flex gap-2">
 <button onClick={handleExport} disabled={exporting} className="flex items-center gap-1.5 px-3 py-2 text-xs font-semibold text-gray-300 bg-gray-800/50 hover:bg-gray-800 rounded-lg transition-colors border border-gray-700 disabled:opacity-50">
 {exporting ? <><Loader2 size={13} className="animate-spin" /> Đang xuất...</> : <><Download size={13} /> Export CSV</>}
 </button>
 </div>
 </div>

 {/* Trạng thái thật của tính năng: chưa có trình quét tự động */}
 <div className="flex items-start gap-2 bg-amber-500/5 border border-amber-500/20 rounded-lg px-3 py-2.5">
 <Info size={14} className="text-amber-400 mt-0.5 shrink-0" />
 <p className="text-[11px] text-amber-200/80 leading-relaxed">
 <strong className="text-amber-300">Chưa có quét broken link tự động.</strong> Hệ thống không tự đi crawl site để phát hiện link hỏng — danh sách dưới đây chỉ gồm các bản ghi đã được thêm thủ công qua API{" "}
 <code className="px-1 py-0.5 rounded bg-black/30 text-amber-200 font-mono text-[10px]">POST /api/v1/link-building/broken-links</code>. Nút &quot;Scan ngay&quot; trước đây gọi vào endpoint không tồn tại nên đã được gỡ bỏ.
 </p>
 </div>

 {/* Stats */}
 <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
 {[
 { label: "Mới phát hiện", value: detected, border: "border-red-500/20", color: "text-red-400" },
 { label: "Đã thông báo", value: notified, border: "border-amber-500/20", color: "text-amber-400" },
 { label: "Đã fix", value: fixed, border: "border-emerald-500/20", color: "text-emerald-400" },
 { label: "Bỏ qua", value: total - detected - notified - fixed, border: "border-gray-700", color: "text-gray-400" },
 ].map((s, i) => (
 <div key={i} className={`bg-[#1A1D21] border ${s.border} rounded-lg p-3 text-center`}>
 <div className={`text-xl font-extrabold tabular-nums ${s.color}`}>{s.value}</div>
 <div className="text-[10px] text-gray-500 mt-1">{s.label}</div>
 </div>
 ))}
 </div>

 {/* Filter tabs */}
 <div className="flex items-center justify-between gap-3">
 <div className="flex gap-1 flex-wrap">
 {FIX_STATUS_OPTS.map(o => (
 <button key={o.value} onClick={() => { setFilter(o.value); setPage(1); }}
 className={`px-3 py-1 rounded-full text-xs font-medium border transition-all cursor-pointer ${filter === o.value ? "bg-blue-500/15 border-blue-500/30 text-blue-400 font-semibold" : "border-gray-800 text-gray-500 hover:text-gray-300 hover:bg-gray-800/50"}`}>
 {o.label}
 </button>
 ))}
 </div>
 <span className="text-xs text-gray-500 font-medium">{total} broken links</span>
 </div>

 {/* Table */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden overflow-x-auto min-h-[300px]">
 {loading ? (
 <div className="flex items-center justify-center py-16 text-gray-500 text-sm gap-2"><Loader2 size={16} className="animate-spin" /> Đang tải...</div>
 ) : (
 <table className="w-full text-xs text-left whitespace-nowrap min-w-[900px]">
 <thead>
 <tr className="bg-[#111315] border-b border-gray-800 text-gray-500 uppercase tracking-wider font-semibold text-[10px]">
 <th className="p-3">Referring Domain</th>
 <th className="p-3 text-center">DR</th>
 <th className="p-3">Source URL</th>
 <th className="p-3">Target URL (broken)</th>
 <th className="p-3 text-center">HTTP</th>
 <th className="p-3">Phát hiện</th>
 <th className="p-3">Fix Status</th>
 <th className="p-3 text-right">Actions</th>
 </tr>
 </thead>
 <tbody>
 {items.map(item => <BrokenRow key={item.id} item={item} onFixStatus={handleFixStatus} />)}
 {items.length === 0 && (
 <tr><td colSpan={8} className="p-16 text-center text-gray-500">
 <div className="text-3xl mb-2 opacity-50">✅</div>
 <p>Không có broken link nào!</p>
 <p className="text-[10px] text-gray-600 mt-1">Chưa có bản ghi nào được thêm (hệ thống chưa tự quét).</p>
 </td></tr>
 )}
 </tbody>
 </table>
 )}
 </div>

 {/* Pagination */}
 {totalPages > 1 && (
 <div className="flex items-center justify-center gap-4 mt-2">
 <button disabled={page === 1} onClick={() => setPage(p => p - 1)} className="px-3 py-1.5 rounded-lg border border-gray-700 bg-gray-800 text-gray-300 text-xs font-semibold disabled:opacity-30 hover:bg-gray-700 transition">← Trước</button>
 <span className="text-xs text-gray-400 font-medium">Trang {page} / {totalPages}</span>
 <button disabled={page === totalPages} onClick={() => setPage(p => p + 1)} className="px-3 py-1.5 rounded-lg border border-gray-700 bg-gray-800 text-gray-300 text-xs font-semibold disabled:opacity-30 hover:bg-gray-700 transition">Tiếp →</button>
 </div>
 )}

 {/* Tips */}
 <div className="bg-[#111315] border border-gray-800 rounded-xl p-5">
 <h4 className="text-sm font-bold text-white mb-3">💡 Cách xử lý Broken Links</h4>
 <ol className="space-y-2 pl-5 list-decimal">
 {[
 { title: "Kiểm tra target URL", desc: "— Trang có thực sự bị xóa không, hay chỉ bị đổi URL?" },
 { title: "Thông báo webmaster", desc: "— Email chủ site nguồn, đề xuất cập nhật link mới." },
 { title: "Redirect 301", desc: "— Nếu URL đã đổi, setup redirect từ URL cũ sang mới." },
 { title: "Tái tạo nội dung", desc: "— Nếu trang bị xóa, cân nhắc tạo lại với URL tương tự." },
 ].map((t, i) => (
 <li key={i} className="text-sm text-gray-400"><strong className="text-gray-200">{t.title}</strong> {t.desc}</li>
 ))}
 </ol>
 </div>
 </div>
 );
}

function BrokenRow({ item, onFixStatus }: any) {
 const httpColor = (item.http_code || 0) >= 500 ? "text-red-500" : (item.http_code || 0) >= 400 ? "text-orange-500" : "text-amber-500";
 const fixCfg: any = ({
 detected: { label: "Mới", color: "#ef4444" },
 notified: { label: "Đã thông báo", color: "#f59e0b" },
 fixed: { label: "Fixed", color: "#4ade80" },
 ignored: { label: "Bỏ qua", color: "#6b7280" },
 } as Record<string, any>)[item.fix_status] || { label: "—", color: "#6b7280" };

 return (
 <tr className="border-b border-gray-800/50 hover:bg-gray-800/30 transition-colors group">
 <td className="p-3">
 <div className="flex items-center gap-2">
 {/* eslint-disable-next-line @next/next/no-img-element */}
 <img src={`https://www.google.com/s2/favicons?domain=${item.referring_domain}&sz=16`} width={16} height={16} loading="lazy" alt="" className="rounded-sm opacity-80" onError={e => (e.currentTarget.style.display = "none")} />
 <span className="text-gray-200 font-medium">{item.referring_domain}</span>
 </div>
 </td>
 <td className="p-3 text-center">
 <span className={`font-bold ${(item.domain_rating || 0) >= 50 ? "text-amber-500" : (item.domain_rating || 0) >= 20 ? "text-blue-400" : "text-gray-500"}`}>{item.domain_rating}</span>
 </td>
 <td className="p-3">
 <a href={item.source_url} target="_blank" rel="noopener noreferrer" className="text-gray-300 hover:text-blue-400 truncate max-w-[180px] block text-xs" title={item.source_url}>
 {item.source_url}
 </a>
 </td>
 <td className="p-3">
 <span className="text-red-400 font-mono text-[10px] truncate max-w-[160px] block" title={item.target_url}>{item.target_url}</span>
 </td>
 <td className="p-3 text-center">
 <span className={`font-extrabold tabular-nums ${httpColor}`}>{item.http_code || "timeout"}</span>
 </td>
 <td className="p-3 text-[10px] text-gray-500">{item.detected_at ? new Date(item.detected_at).toLocaleDateString("vi-VN") : "—"}</td>
 <td className="p-3">
 <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold whitespace-nowrap" style={{ color: fixCfg.color, background: fixCfg.color + "1a", border: `1px solid ${fixCfg.color}44` }}>{fixCfg.label}</span>
 </td>
 <td className="p-3 text-right">
 <div className="flex items-center justify-end gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
 {item.fix_status === "detected" && (
 <button onClick={() => onFixStatus(item.id, "notified")} className="p-1.5 text-gray-400 hover:text-amber-400 hover:bg-amber-500/10 rounded-md transition text-xs" title="Mark đã thông báo">📨</button>
 )}
 {["detected", "notified"].includes(item.fix_status) && (
 <button onClick={() => onFixStatus(item.id, "fixed")} className="p-1.5 text-gray-400 hover:text-emerald-400 hover:bg-emerald-500/10 rounded-md transition text-xs" title="Mark fixed">✅</button>
 )}
 {item.fix_status !== "ignored" && (
 <button onClick={() => onFixStatus(item.id, "ignored")} className="p-1.5 text-gray-400 hover:text-gray-300 hover:bg-gray-700/50 rounded-md transition text-xs" title="Bỏ qua">🚫</button>
 )}
 </div>
 </td>
 </tr>
 );
}
