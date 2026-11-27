"use client";

import React, { useState } from "react";
import { toast } from "sonner";
import { X, Settings, Mail, Clock, Copy } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

const DEFAULT_INITIAL_TEMPLATE = `Xin chào {{prospect_name}},

Tôi là {{your_name}} từ {{your_site}}.

Tôi vừa đọc bài "{{page_title}}" trên {{prospect_domain}} và thấy rất hữu ích.

Chúng tôi vừa xuất bản bài viết về {{topic}} tại {{your_url}} — có thể sẽ phù hợp để bổ sung vào bài của bạn.

Bạn có thể xem qua và cân nhắc thêm link không?

Trân trọng,
{{your_name}}`;

const DEFAULT_FOLLOWUP_TEMPLATE = `Xin chào {{prospect_name}},

Tôi muốn theo dõi email trước về việc thêm link từ {{your_url}} vào bài của bạn.

Nếu bạn cần thêm thông tin, tôi sẵn sàng hỗ trợ.

Cảm ơn bạn đã đọc!

{{your_name}}`;

const VARS = [
 "{{prospect_name}}", "{{prospect_domain}}",
 "{{your_name}}", "{{your_site}}",
 "{{your_url}}", "{{page_title}}", "{{topic}}",
];

export default function CampaignModal({
 campaign, workspaceId, onSave, onClose,
}: {
 campaign: any;
 workspaceId: number;
 onSave: (c?: any) => void;
 onClose: () => void;
}) {
 const isNew = !campaign;
 const [saving, setSaving] = useState(false);
 const [tab, setTab] = useState("info");

 const [form, setForm] = useState({
 name: campaign?.name || "",
 description: campaign?.description || "",
 goal: campaign?.goal || "backlink",
 target_links: campaign?.target_links || 10,
 status: campaign?.status || "active",
 followup_days: campaign?.followup_days || 7,
 max_followups: campaign?.max_followups || 2,
 email_template_subject: campaign?.email_template_subject || "Đề xuất cộng tác — {{your_site}}",
 email_template_body: campaign?.email_template_body || DEFAULT_INITIAL_TEMPLATE,
 followup_template_subject: campaign?.followup_template_subject || "Re: Đề xuất cộng tác — {{your_site}}",
 followup_template_body: campaign?.followup_template_body || DEFAULT_FOLLOWUP_TEMPLATE,
 });

 const set = (k: string, v: any) => setForm(f => ({ ...f, [k]: v }));

 const handleSave = async () => {
 if (!form.name.trim()) { toast.error("Nhập tên campaign"); return; }
 setSaving(true);
 try {
 if (isNew) {
 await fetch(`${API}/api/v1/link-building/outreach/campaigns?workspace_id=${workspaceId}`, {
 method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(form),
 });
 toast.success("Đã tạo campaign!");
 } else {
 await fetch(`${API}/api/v1/link-building/outreach/campaigns/${campaign.id}?workspace_id=${workspaceId}`, {
 method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(form),
 });
 toast.success("Đã cập nhật!");
 }
 onSave();
 } catch { toast.error("Lỗi lưu"); }
 finally { setSaving(false); }
 };

 const tabs = [
 { key: "info", label: "Thông tin", icon: <Settings size={12} /> },
 { key: "template", label: "Email Templates", icon: <Mail size={12} /> },
 { key: "followup", label: "Follow-up", icon: <Clock size={12} /> },
 ];

 return (
 <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm" onClick={e => { if (e.target === e.currentTarget) onClose(); }}>
 <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl w-full max-w-[680px] shadow-2xl flex flex-col max-h-[90vh]">
 {/* Header */}
 <div className="flex items-center justify-between p-5 border-b border-gray-800 shrink-0 sticky top-0 bg-[#1A1D21] z-10 rounded-t-2xl">
 <h2 className="text-lg font-bold text-white">{isNew ? "✨ Tạo Campaign mới" : "⚙️ Cài đặt Campaign"}</h2>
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
 {/* ── INFO TAB ── */}
 {tab === "info" && (<>
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Tên campaign <span className="text-red-400">*</span></label>
 <input type="text" placeholder="vd: Guest Post Q2 2026" value={form.name} onChange={e => set("name", e.target.value)}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" autoFocus />
 </div>
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Mô tả</label>
 <textarea value={form.description} onChange={e => set("description", e.target.value)} rows={2} placeholder="Mục tiêu, chiến lược..."
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors resize-none" />
 </div>
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Loại campaign</label>
 <select value={form.goal} onChange={e => set("goal", e.target.value)}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500">
 <option value="backlink">🔗 Xin backlink</option>
 <option value="guest_post">✍️ Guest Post</option>
 <option value="resource_link">📚 Resource Page</option>
 <option value="broken_link_fix">🔧 Broken Link Fix</option>
 </select>
 </div>
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Mục tiêu số link</label>
 <input type="number" value={form.target_links} onChange={e => set("target_links", +e.target.value)} min={1}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500" />
 </div>
 </div>
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Trạng thái</label>
 <select value={form.status} onChange={e => set("status", e.target.value)}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500">
 <option value="active">▶ Active</option>
 <option value="paused">⏸ Paused</option>
 <option value="completed">✅ Completed</option>
 </select>
 </div>
 </div>
 </>)}

 {/* ── TEMPLATE TAB ── */}
 {tab === "template" && (<>
 <div className="bg-violet-500/5 border border-violet-500/10 rounded-xl p-3">
 <span className="text-[10px] text-gray-400 font-medium uppercase tracking-wider block mb-2">Variables có sẵn (click để copy):</span>
 <div className="flex flex-wrap gap-1.5">
 {VARS.map(v => (
 <code key={v} onClick={() => { navigator.clipboard.writeText(v); toast.success(`Copied: ${v}`); }}
 className="bg-[#111315] border border-gray-700 rounded px-2 py-0.5 text-[11px] font-mono text-violet-400 cursor-pointer hover:bg-violet-500/10 hover:border-violet-500/30 transition-colors">
 {v}
 </code>
 ))}
 </div>
 </div>
 <div className="border-t border-gray-800 pt-4">
 <h4 className="text-sm font-bold text-white mb-3 flex items-center gap-2"><Mail size={14} className="text-cyan-400" /> Email lần đầu</h4>
 <div className="mb-3">
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Subject</label>
 <input type="text" value={form.email_template_subject} onChange={e => set("email_template_subject", e.target.value)}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 </div>
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Nội dung</label>
 <textarea value={form.email_template_body} onChange={e => set("email_template_body", e.target.value)} rows={10}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors resize-none font-mono leading-relaxed" spellCheck={false} />
 </div>
 </div>
 </>)}

 {/* ── FOLLOW-UP TAB ── */}
 {tab === "followup" && (<>
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Follow-up sau (ngày)</label>
 <input type="number" value={form.followup_days} onChange={e => set("followup_days", +e.target.value)} min={1} max={30}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 <span className="text-[10px] text-gray-500 mt-1 block">Số ngày sau email đầu tiên thì gửi follow-up</span>
 </div>
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Tối đa follow-up</label>
 <input type="number" value={form.max_followups} onChange={e => set("max_followups", +e.target.value)} min={1} max={5}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 <span className="text-[10px] text-gray-500 mt-1 block">Sau số lần này → tự mark Lost</span>
 </div>
 </div>

 {/* Follow-up sequence visual */}
 <div className="bg-[#111315] border border-gray-800 rounded-xl p-5 flex flex-col items-center gap-1.5 mt-2">
 <div className="bg-[#1A1D21] border border-gray-700 rounded-lg px-5 py-2.5 text-sm font-medium text-white flex items-center gap-2 min-w-[260px] justify-center">📧 Email lần đầu <span className="text-[10px] text-gray-500 ml-2">Ngày 0</span></div>
 <div className="text-gray-600 text-lg">↓</div>
 <div className="bg-[#1A1D21] border border-dashed border-gray-700 rounded-lg px-5 py-2 text-sm text-gray-400 min-w-[260px] text-center">⏰ Wait {form.followup_days} ngày</div>
 <div className="text-gray-600 text-lg">↓</div>
 <div className="bg-[#1A1D21] border border-gray-700 rounded-lg px-5 py-2.5 text-sm font-medium text-white flex items-center gap-2 min-w-[260px] justify-center">📧 Follow-up #1 <span className="text-[10px] text-gray-500 ml-2">Ngày {form.followup_days}</span></div>
 {form.max_followups >= 2 && (<>
 <div className="text-gray-600 text-lg">↓</div>
 <div className="bg-[#1A1D21] border border-dashed border-gray-700 rounded-lg px-5 py-2 text-sm text-gray-400 min-w-[260px] text-center">⏰ Wait {form.followup_days} ngày</div>
 <div className="text-gray-600 text-lg">↓</div>
 <div className="bg-[#1A1D21] border border-gray-700 rounded-lg px-5 py-2.5 text-sm font-medium text-white flex items-center gap-2 min-w-[260px] justify-center">📧 Follow-up #2 <span className="text-[10px] text-gray-500 ml-2">Ngày {form.followup_days * 2}</span></div>
 </>)}
 <div className="text-gray-600 text-lg">↓</div>
 <div className="bg-[#1A1D21] border border-red-500/30 rounded-lg px-5 py-2.5 text-sm font-medium text-red-400 min-w-[260px] text-center opacity-80">❌ Mark as Lost (nếu không reply)</div>
 </div>

 {/* Follow-up template */}
 <div className="border-t border-gray-800 pt-4 mt-4">
 <h4 className="text-sm font-bold text-white mb-3 flex items-center gap-2"><Clock size={14} className="text-amber-400" /> Template Follow-up</h4>
 <div className="mb-3">
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Subject</label>
 <input type="text" value={form.followup_template_subject} onChange={e => set("followup_template_subject", e.target.value)}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 </div>
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Nội dung</label>
 <textarea value={form.followup_template_body} onChange={e => set("followup_template_body", e.target.value)} rows={8}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors resize-none font-mono leading-relaxed" spellCheck={false} />
 </div>
 </div>
 </>)}
 </div>

 {/* Footer */}
 <div className="flex justify-end gap-3 p-5 border-t border-gray-800 shrink-0 sticky bottom-0 bg-[#1A1D21] rounded-b-2xl">
 <button onClick={onClose} className="px-4 py-2 text-sm font-medium text-gray-400 hover:text-white transition-colors">Hủy</button>
 <button onClick={handleSave} disabled={saving}
 className="px-5 py-2 text-sm font-bold bg-blue-600 text-white rounded-lg hover:bg-blue-500 disabled:opacity-50 disabled:cursor-not-allowed transition-colors shadow-lg shadow-blue-500/20">
 {saving ? "Đang lưu..." : isNew ? "✨ Tạo Campaign" : "💾 Lưu thay đổi"}
 </button>
 </div>
 </div>
 </div>
 );
}
