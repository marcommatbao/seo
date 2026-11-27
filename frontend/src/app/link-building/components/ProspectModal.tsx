"use client";

import React, { useState } from "react";
import { toast } from "sonner";
import { X, Globe, User, AtSign, Linkedin, Twitter } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

export default function ProspectModal({
 prospect, campaign, workspaceId, onSave, onClose,
}: {
 prospect: any;
 campaign: any;
 workspaceId: number;
 onSave: () => void;
 onClose: () => void;
}) {
 const isNew = !prospect;
 const [saving, setSaving] = useState(false);

 const [form, setForm] = useState({
 prospect_url: prospect?.prospect_url || "",
 prospect_domain: prospect?.prospect_domain || "",
 domain_rating: prospect?.domain_rating || 0,
 domain_authority: prospect?.domain_authority || 0,
 traffic_estimate: prospect?.traffic_estimate || 0,
 spam_score: prospect?.spam_score || 0,
 contact_name: prospect?.contact_name || "",
 contact_email: prospect?.contact_email || "",
 contact_twitter: prospect?.contact_twitter || "",
 contact_linkedin: prospect?.contact_linkedin || "",
 priority: prospect?.priority || "medium",
 notes: prospect?.notes || "",
 tags: prospect?.tags?.join(", ") || "",
 });

 const set = (k: string, v: any) => setForm(f => ({ ...f, [k]: v }));

 const handleUrlChange = (url: string) => {
 set("prospect_url", url);
 try {
 const domain = new URL(url).hostname.replace("www.", "");
 set("prospect_domain", domain);
 } catch { /* ignore invalid urls */ }
 };

 const handleSave = async () => {
 if (!form.prospect_url.trim()) { toast.error("Nhập URL"); return; }
 setSaving(true);
 try {
 const payload = {
 ...form,
 tags: form.tags ? form.tags.split(",").map((t: string) => t.trim()).filter(Boolean) : [],
 };

 if (isNew) {
 await fetch(`${API}/api/v1/link-building/outreach/campaigns/${campaign.id}/prospects?workspace_id=${workspaceId}`, {
 method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
 });
 toast.success("Đã thêm prospect!");
 } else {
 await fetch(`${API}/api/v1/link-building/outreach/prospects/${prospect.id}?workspace_id=${workspaceId}`, {
 method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
 });
 toast.success("Đã cập nhật!");
 }
 onSave();
 } catch { toast.error("Lỗi lưu"); }
 finally { setSaving(false); }
 };

 return (
 <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm" onClick={e => { if (e.target === e.currentTarget) onClose(); }}>
 <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl w-full max-w-[620px] shadow-2xl flex flex-col max-h-[90vh]">
 {/* Header */}
 <div className="flex items-center justify-between p-5 border-b border-gray-800 shrink-0">
 <h2 className="text-lg font-bold text-white">{isNew ? "➕ Thêm Prospect" : "✏️ Sửa Prospect"}</h2>
 <button onClick={onClose} className="p-1.5 rounded-lg text-gray-400 hover:text-white hover:bg-gray-800 transition-colors"><X size={18} /></button>
 </div>

 {/* Form */}
 <div className="p-5 overflow-y-auto flex-1 space-y-4">
 {/* URL */}
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">URL trang target <span className="text-red-400">*</span></label>
 <div className="relative">
 <Globe size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" />
 <input type="url" placeholder="https://example.com/page" value={form.prospect_url} onChange={e => handleUrlChange(e.target.value)}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg pl-9 pr-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" autoFocus={isNew} />
 </div>
 </div>

 {/* Domain + DR */}
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Domain</label>
 <input type="text" value={form.prospect_domain} onChange={e => set("prospect_domain", e.target.value)}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 </div>
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Domain Rating (DR)</label>
 <input type="number" value={form.domain_rating} onChange={e => set("domain_rating", +e.target.value)} min={0} max={100}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 </div>
 </div>

 {/* Traffic + Spam */}
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Traffic ước tính</label>
 <input type="number" value={form.traffic_estimate} onChange={e => set("traffic_estimate", +e.target.value)} min={0}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 </div>
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Spam Score (%)</label>
 <input type="number" value={form.spam_score} onChange={e => set("spam_score", +e.target.value)} min={0} max={100}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 </div>
 </div>

 {/* Separator */}
 <div className="border-t border-gray-800 pt-4 mt-2">
 <span className="text-[10px] text-gray-500 uppercase tracking-wider font-semibold flex items-center gap-2"><User size={12} /> Thông tin liên hệ</span>
 </div>

 {/* Contact Name + Email */}
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Tên contact</label>
 <input type="text" placeholder="Nguyễn Văn A" value={form.contact_name} onChange={e => set("contact_name", e.target.value)}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 </div>
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Email</label>
 <div className="relative">
 <AtSign size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" />
 <input type="email" placeholder="name@example.com" value={form.contact_email} onChange={e => set("contact_email", e.target.value)}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg pl-9 pr-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 </div>
 </div>
 </div>

 {/* Social */}
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Twitter</label>
 <input type="text" placeholder="@handle" value={form.contact_twitter} onChange={e => set("contact_twitter", e.target.value)}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 </div>
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">LinkedIn</label>
 <input type="url" placeholder="linkedin.com/in/..." value={form.contact_linkedin} onChange={e => set("contact_linkedin", e.target.value)}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 </div>
 </div>

 {/* Priority + Tags */}
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Độ ưu tiên</label>
 <select value={form.priority} onChange={e => set("priority", e.target.value)}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500">
 <option value="low">🔵 Thấp</option>
 <option value="medium">🟡 Trung bình</option>
 <option value="high">🟠 Cao</option>
 </select>
 </div>
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Tags</label>
 <input type="text" placeholder="tech, saas, ..." value={form.tags} onChange={e => set("tags", e.target.value)}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 </div>
 </div>

 {/* Notes */}
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Ghi chú</label>
 <textarea value={form.notes} onChange={e => set("notes", e.target.value)} rows={3} placeholder="Thông tin bổ sung..."
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors resize-none" />
 </div>
 </div>

 {/* Footer */}
 <div className="flex justify-end gap-3 p-5 border-t border-gray-800 shrink-0">
 <button onClick={onClose} className="px-4 py-2 text-sm font-medium text-gray-400 hover:text-white transition-colors">Hủy</button>
 <button onClick={handleSave} disabled={saving}
 className="px-5 py-2 text-sm font-bold bg-blue-600 text-white rounded-lg hover:bg-blue-500 disabled:opacity-50 disabled:cursor-not-allowed transition-colors shadow-lg shadow-blue-500/20">
 {saving ? "Đang lưu..." : isNew ? "➕ Thêm Prospect" : "💾 Lưu"}
 </button>
 </div>
 </div>
 </div>
 );
}
