"use client";

import React, { useState } from "react";
import { toast } from "sonner";
import { X, Link2, BarChart3, FileText } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

const LINK_TYPES = ["dofollow", "nofollow", "ugc", "sponsored"];
const CATEGORIES = [
 { value: "guest_post", label: "Guest Post" },
 { value: "directory", label: "Directory" },
 { value: "forum", label: "Forum" },
 { value: "social", label: "Social" },
 { value: "news", label: "News / PR" },
 { value: "sponsor", label: "Sponsored" },
 { value: "resource", label: "Resource" },
 { value: "other", label: "Other" },
];
const STATUS_OPTS = ["active", "pending", "lost", "broken", "redirect"];

export default function BacklinkModal({
 item, workspaceId, onSave, onClose,
}: {
 item: any;
 workspaceId: number;
 onSave: () => void;
 onClose: () => void;
}) {
 const isNew = !item;
 const [saving, setSaving] = useState(false);
 const [tab, setTab] = useState("basic");

 const [form, setForm] = useState({
 source_url: item?.source_url || "",
 source_domain: item?.source_domain || "",
 target_url: item?.target_url || "",
 anchor_text: item?.anchor_text || "",
 link_type: item?.link_type || "dofollow",
 category: item?.category || "other",
 status: item?.status || "active",
 domain_rating: item?.domain_rating || 0,
 domain_authority: item?.domain_authority || 0,
 page_authority: item?.page_authority || 0,
 spam_score: item?.spam_score || 0,
 referring_traffic: item?.referring_traffic || 0,
 first_seen_date: item?.first_seen_date || "",
 last_checked_at: item?.last_checked_at || "",
 lost_date: item?.lost_date || "",
 notes: item?.notes || "",
 tags: item?.tags?.join(", ") || "",
 monthly_cost: item?.monthly_cost || 0,
 currency: item?.currency || "USD",
 });

 const set = (k: string, v: any) => setForm(f => ({ ...f, [k]: v }));

 const handleSourceUrl = (url: string) => {
 set("source_url", url);
 try { const domain = new URL(url).hostname.replace("www.", ""); set("source_domain", domain); } catch { /* ignore */ }
 };

 const handleSave = async () => {
 if (!form.source_url.trim() || !form.target_url.trim()) { toast.error("Nhập Source URL và Target URL"); return; }
 setSaving(true);
 try {
 const payload = {
 ...form,
 tags: form.tags ? form.tags.split(",").map((t: string) => t.trim()).filter(Boolean) : [],
 monthly_cost: +form.monthly_cost || null,
 };
 if (isNew) {
 await fetch(`${API}/api/v1/link-building/backlinks?workspace_id=${workspaceId}`, {
 method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
 });
 toast.success("✅ Đã thêm backlink!");
 } else {
 await fetch(`${API}/api/v1/link-building/backlinks/${item.id}?workspace_id=${workspaceId}`, {
 method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
 });
 toast.success("✅ Đã cập nhật!");
 }
 onSave();
 } catch { toast.error("Lỗi lưu"); }
 finally { setSaving(false); }
 };

 const tabs = [
 { key: "basic", label: "URL & Link", icon: <Link2 size={12} /> },
 { key: "metrics", label: "Metrics", icon: <BarChart3 size={12} /> },
 { key: "meta", label: "Metadata", icon: <FileText size={12} /> },
 ];

 return (
 <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm" onClick={e => { if (e.target === e.currentTarget) onClose(); }}>
 <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl w-full max-w-[640px] shadow-2xl flex flex-col max-h-[90vh]">
 {/* Header */}
 <div className="flex items-center justify-between p-5 border-b border-gray-800 shrink-0 sticky top-0 bg-[#1A1D21] z-10 rounded-t-2xl">
 <h2 className="text-lg font-bold text-white">{isNew ? "🔗 Thêm Backlink" : "✏️ Sửa Backlink"}</h2>
 <button onClick={onClose} className="p-1.5 rounded-lg text-gray-400 hover:text-white hover:bg-gray-800 transition-colors"><X size={18} /></button>
 </div>

 {/* Tabs */}
 <div className="flex gap-1 px-5 py-2 border-b border-gray-800 bg-[#111315] shrink-0">
 {tabs.map(t => (
 <button key={t.key} onClick={() => setTab(t.key)}
 className={`px-3 py-2 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition-all ${tab === t.key ? "bg-blue-500/15 text-blue-400 border border-blue-500/30" : "text-gray-500 hover:text-gray-300 hover:bg-gray-800/50 border border-transparent"}`}>
 {t.icon} {t.label}
 </button>
 ))}
 </div>

 {/* Body */}
 <div className="p-5 overflow-y-auto flex-1 space-y-4">
 {/* ── BASIC ── */}
 {tab === "basic" && (<>
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Source URL <span className="text-red-400">*</span></label>
 <input type="url" placeholder="https://example.com/page" value={form.source_url} onChange={e => handleSourceUrl(e.target.value)}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" autoFocus={isNew} />
 </div>
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Source Domain</label>
 <input type="text" value={form.source_domain} onChange={e => set("source_domain", e.target.value)} placeholder="example.com (tự điền)"
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 </div>
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Target URL (trang nhận link) <span className="text-red-400">*</span></label>
 <input type="url" placeholder="https://yoursite.com/page" value={form.target_url} onChange={e => set("target_url", e.target.value)}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 </div>
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Anchor Text</label>
 <input type="text" placeholder="Click here, brand name..." value={form.anchor_text} onChange={e => set("anchor_text", e.target.value)}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 </div>
 <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Loại link</label>
 <select value={form.link_type} onChange={e => set("link_type", e.target.value)}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500">
 {LINK_TYPES.map(t => <option key={t} value={t}>{t}</option>)}
 </select>
 </div>
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Category</label>
 <select value={form.category} onChange={e => set("category", e.target.value)}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500">
 {CATEGORIES.map(c => <option key={c.value} value={c.value}>{c.label}</option>)}
 </select>
 </div>
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Status</label>
 <select value={form.status} onChange={e => set("status", e.target.value)}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500">
 {STATUS_OPTS.map(s => <option key={s} value={s}>{s}</option>)}
 </select>
 </div>
 </div>
 </>)}

 {/* ── METRICS ── */}
 {tab === "metrics" && (<>
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Domain Rating (DR)</label>
 <input type="number" value={form.domain_rating} onChange={e => set("domain_rating", +e.target.value)} min={0} max={100}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 <div className="h-1 bg-gray-800 rounded-full overflow-hidden mt-1.5">
 <div className="h-full rounded-full transition-all" style={{ width: `${form.domain_rating}%`, background: form.domain_rating >= 60 ? "#f59e0b" : form.domain_rating >= 40 ? "#4ade80" : "#60a5fa" }} />
 </div>
 </div>
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Domain Authority (DA)</label>
 <input type="number" value={form.domain_authority} onChange={e => set("domain_authority", +e.target.value)} min={0} max={100}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 <div className="h-1 bg-gray-800 rounded-full overflow-hidden mt-1.5">
 <div className="h-full rounded-full bg-blue-500 transition-all" style={{ width: `${form.domain_authority}%` }} />
 </div>
 </div>
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Page Authority (PA)</label>
 <input type="number" value={form.page_authority} onChange={e => set("page_authority", +e.target.value)} min={0} max={100}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 </div>
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Spam Score (%)</label>
 <input type="number" value={form.spam_score} onChange={e => set("spam_score", +e.target.value)} min={0} max={100}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 </div>
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Traffic ước tính/tháng</label>
 <input type="number" value={form.referring_traffic} onChange={e => set("referring_traffic", +e.target.value)} min={0}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 </div>
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Chi phí/tháng</label>
 <div className="flex gap-1">
 <select value={form.currency} onChange={e => set("currency", e.target.value)}
 className="w-20 bg-[#111315] border border-gray-800 rounded-lg px-2 py-2.5 text-xs text-white focus:outline-none focus:border-blue-500 shrink-0">
 <option>USD</option><option>VND</option><option>EUR</option>
 </select>
 <input type="number" value={form.monthly_cost} onChange={e => set("monthly_cost", +e.target.value)} min={0} placeholder="0 = miễn phí"
 className="flex-1 bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 </div>
 </div>
 </div>
 </>)}

 {/* ── META ── */}
 {tab === "meta" && (<>
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">First Seen Date</label>
 <input type="date" value={form.first_seen_date} onChange={e => set("first_seen_date", e.target.value)}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 </div>
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Last Checked</label>
 <input type="date" value={form.last_checked_at} onChange={e => set("last_checked_at", e.target.value)}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 </div>
 {form.status === "lost" && (
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Lost Date</label>
 <input type="date" value={form.lost_date} onChange={e => set("lost_date", e.target.value)}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 </div>
 )}
 </div>
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Tags</label>
 <input type="text" placeholder="tech, saas, competitor, ..." value={form.tags} onChange={e => set("tags", e.target.value)}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 <span className="text-[10px] text-gray-500 mt-1 block">Phân cách bằng dấu phẩy</span>
 </div>
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Ghi chú</label>
 <textarea value={form.notes} onChange={e => set("notes", e.target.value)} rows={4} placeholder="Ghi chú về backlink này..."
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors resize-none" />
 </div>
 </>)}
 </div>

 {/* Footer */}
 <div className="flex justify-end gap-3 p-5 border-t border-gray-800 shrink-0 sticky bottom-0 bg-[#1A1D21] rounded-b-2xl">
 <button onClick={onClose} className="px-4 py-2 text-sm font-medium text-gray-400 hover:text-white transition-colors">Hủy</button>
 <button onClick={handleSave} disabled={saving}
 className="px-5 py-2 text-sm font-bold bg-blue-600 text-white rounded-lg hover:bg-blue-500 disabled:opacity-50 disabled:cursor-not-allowed transition-colors shadow-lg shadow-blue-500/20">
 {saving ? "Đang lưu..." : isNew ? "🔗 Thêm Backlink" : "💾 Lưu thay đổi"}
 </button>
 </div>
 </div>
 </div>
 );
}
