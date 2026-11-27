"use client";

import React, { useState, useEffect } from "react";
import { toast } from "sonner";
import { X, Send, Copy, Eye, Edit3, Clock, Mail } from "lucide-react";
import { sanitizeHtml } from "@/lib/sanitize";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

function _fillTemplate(tmpl: string, prospect: any): string {
 if (!tmpl) return "";
 return tmpl
 .replace(/\{\{prospect_name\}\}/g, prospect.contact_name || "bạn")
 .replace(/\{\{prospect_domain\}\}/g, prospect.prospect_domain || "")
 .replace(/\{\{prospect_url\}\}/g, prospect.prospect_url || "")
 .replace(/\{\{your_name\}\}/g, "[Tên bạn]")
 .replace(/\{\{your_site\}\}/g, "[Site bạn]")
 .replace(/\{\{your_url\}\}/g, "[URL bài viết]")
 .replace(/\{\{page_title\}\}/g, "[Tên trang]")
 .replace(/\{\{topic\}\}/g, "[Chủ đề]");
}

export default function EmailComposer({
 prospect, campaign, workspaceId, onSent, onClose,
}: {
 prospect: any;
 campaign: any;
 workspaceId: number;
 onSent: () => void;
 onClose: () => void;
}) {
 const [subject, setSubject] = useState("");
 const [body, setBody] = useState("");
 const [type, setType] = useState("initial");
 const [history, setHistory] = useState<any[]>([]);
 const [sending, setSending] = useState(false);
 const [preview, setPreview] = useState(false);

 // Determine email type based on emails_sent
 useEffect(() => {
 const sent = prospect.emails_sent || 0;
 const emailType = sent === 0 ? "initial" : sent === 1 ? "followup_1" : "followup_2";
 setType(emailType);

 const tmplSubject = emailType === "initial" ? campaign?.email_template_subject : campaign?.followup_template_subject;
 const tmplBody = emailType === "initial" ? campaign?.email_template_body : campaign?.followup_template_body;

 setSubject(_fillTemplate(tmplSubject || "", prospect));
 setBody(_fillTemplate(tmplBody || "", prospect));
 }, [prospect, campaign]);

 // Load email history
 useEffect(() => {
 fetch(`${API}/api/v1/link-building/outreach/prospects/${prospect.id}/emails`)
 .then(r => r.json())
 .then(data => setHistory(data.emails || []))
 .catch(() => {});
 }, [prospect.id]);

 const handleSend = async () => {
 if (!subject.trim() || !body.trim()) { toast.error("Nhập subject và nội dung"); return; }
 setSending(true);
 try {
 // 1. Log email
 await fetch(`${API}/api/v1/link-building/outreach/prospects/${prospect.id}/email?workspace_id=${workspaceId}`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ subject, body, email_type: type }),
 });

 // 2. Update status
 const newStatus = type === "initial" && prospect.status === "new" ? "contacted" : type.startsWith("followup") ? "followed_up" : null;
 if (newStatus) {
 await fetch(`${API}/api/v1/link-building/outreach/prospects/${prospect.id}/status?workspace_id=${workspaceId}`, {
 method: "PATCH", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ status: newStatus }),
 });
 }
 toast.success("Đã lưu bản nháp email và cập nhật trạng thái prospect. Chưa gửi email — hãy gửi thủ công qua Gmail/Outlook.");
 onSent();
 } catch { toast.error("Lỗi"); }
 finally { setSending(false); }
 };

 const switchType = (newType: string) => {
 setType(newType);
 const subj = newType === "initial" ? campaign?.email_template_subject : campaign?.followup_template_subject;
 const bd = newType === "initial" ? campaign?.email_template_body : campaign?.followup_template_body;
 setSubject(_fillTemplate(subj || "", prospect));
 setBody(_fillTemplate(bd || "", prospect));
 };

 const typeLabels: any = {
 initial: { label: "📧 Email lần đầu", color: "blue" },
 followup_1: { label: "📧 Follow-up #1", color: "amber" },
 followup_2: { label: "📧 Follow-up #2", color: "orange" },
 };

 return (
 <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm" onClick={e => { if (e.target === e.currentTarget) onClose(); }}>
 <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl w-full max-w-[900px] shadow-2xl flex flex-col max-h-[90vh] overflow-hidden">
 {/* Header */}
 <div className="flex items-center justify-between px-5 py-4 border-b border-gray-800 shrink-0">
 <div>
 <h2 className="text-lg font-bold text-white flex items-center gap-2"><Mail size={18} className="text-cyan-400" /> Compose Email</h2>
 <span className="text-xs text-gray-500 mt-0.5 block">→ {prospect.prospect_domain}{prospect.contact_email && ` (${prospect.contact_email})`}</span>
 </div>
 <button onClick={onClose} className="p-1.5 rounded-lg text-gray-400 hover:text-white hover:bg-gray-800 transition-colors"><X size={18} /></button>
 </div>

 {/* Email type selector */}
 <div className="flex gap-1 px-5 py-2 border-b border-gray-800 bg-[#111315] shrink-0">
 {Object.entries(typeLabels).map(([k, cfg]: any) => (
 <button key={k} onClick={() => switchType(k)}
 className={`px-3 py-2 rounded-lg text-xs font-semibold transition-all ${type === k ? `bg-${cfg.color}-500/15 text-${cfg.color}-400 border border-${cfg.color}-500/30` : "text-gray-500 hover:text-gray-300 border border-transparent"}`}>
 {cfg.label}
 </button>
 ))}
 </div>

 {/* Body: Compose + History */}
 <div className="flex-1 grid grid-cols-1 md:grid-cols-[1fr_280px] overflow-hidden">
 {/* Left: Compose */}
 <div className="p-5 flex flex-col gap-3 overflow-y-auto border-r border-gray-800">
 {/* To */}
 <div className="flex items-center gap-2 pb-3 border-b border-gray-800 text-sm">
 <span className="text-gray-500 font-medium w-8 shrink-0">To:</span>
 <span className="text-white font-medium flex-1">{prospect.contact_email || "Chưa có email"}</span>
 {prospect.contact_email && (
 <button onClick={() => { navigator.clipboard.writeText(prospect.contact_email); toast.success("Copied email!"); }}
 className="text-[10px] text-gray-400 hover:text-white px-2 py-1 rounded bg-[#111315] border border-gray-800 hover:bg-gray-800 transition-colors flex items-center gap-1">
 <Copy size={10} /> Copy
 </button>
 )}
 </div>

 {/* Subject */}
 <div>
 <label className="block text-xs text-gray-400 mb-1.5 font-medium">Subject</label>
 <input type="text" value={subject} onChange={e => setSubject(e.target.value)}
 className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors" />
 </div>

 {/* Body */}
 <div className="flex-1 flex flex-col">
 <div className="flex items-center justify-between mb-1.5">
 <label className="text-xs text-gray-400 font-medium">Nội dung</label>
 <button onClick={() => setPreview(p => !p)}
 className="text-[10px] text-gray-400 hover:text-white px-2 py-1 rounded bg-[#111315] border border-gray-800 hover:bg-gray-800 transition-colors flex items-center gap-1">
 {preview ? <><Edit3 size={10} /> Edit</> : <><Eye size={10} /> Preview</>}
 </button>
 </div>
 {preview ? (
 <div className="flex-1 bg-[#111315] border border-gray-800 rounded-lg p-4 text-sm text-gray-300 leading-relaxed overflow-y-auto whitespace-pre-wrap min-h-[200px]"
 dangerouslySetInnerHTML={{ __html: sanitizeHtml(body.replace(/\n/g, "<br>")) }} />
 ) : (
 <textarea value={body} onChange={e => setBody(e.target.value)} rows={12}
 className="flex-1 w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors resize-none font-mono leading-relaxed min-h-[200px]" />
 )}
 </div>

 {/* Copy buttons */}
 <div className="flex gap-2 mt-2">
 <button onClick={() => { navigator.clipboard.writeText(subject); toast.success("Copied subject!"); }}
 className="text-xs text-gray-400 hover:text-white px-3 py-1.5 rounded-lg bg-[#111315] border border-gray-800 hover:bg-gray-800 transition-colors flex items-center gap-1.5">
 <Copy size={12} /> Subject
 </button>
 <button onClick={() => { navigator.clipboard.writeText(body); toast.success("Copied body!"); }}
 className="text-xs text-gray-400 hover:text-white px-3 py-1.5 rounded-lg bg-[#111315] border border-gray-800 hover:bg-gray-800 transition-colors flex items-center gap-1.5">
 <Copy size={12} /> Body
 </button>
 <button onClick={() => { navigator.clipboard.writeText(`Subject: ${subject}\n\n${body}`); toast.success("Copied all!"); }}
 className="text-xs text-gray-400 hover:text-white px-3 py-1.5 rounded-lg bg-[#111315] border border-gray-800 hover:bg-gray-800 transition-colors flex items-center gap-1.5">
 <Copy size={12} /> All
 </button>
 </div>

 {/* Hint */}
 <div className="bg-blue-500/5 border-l-2 border-blue-500 px-3 py-2 rounded-r-lg text-[11px] text-gray-400 mt-1">
 💡 Copy nội dung trên và gửi qua Gmail/Outlook của bạn. Nhấn &quot;Mark as Sent&quot; sau khi gửi.
 </div>
 </div>

 {/* Right: History */}
 <div className="p-4 overflow-y-auto flex flex-col gap-3 bg-[#111315]/50">
 <h4 className="text-sm font-bold text-white pb-2 border-b border-gray-800 flex items-center gap-2"><Clock size={14} className="text-gray-500" /> Lịch sử email</h4>
 {history.length === 0 ? (
 <div className="text-gray-500 text-sm py-6 text-center flex flex-col items-center gap-2">
 <Mail size={20} className="opacity-30" />
 Chưa có email nào
 </div>
 ) : (
 <div className="space-y-2">
 {history.map((e: any) => (
 <div key={e.id} className="bg-[#1A1D21] border border-gray-800 rounded-lg p-3 cursor-pointer hover:bg-gray-800/50 transition-colors">
 <div className="flex justify-between items-center mb-1">
 <span className={`text-[10px] font-bold uppercase tracking-wider ${e.direction === "sent" ? "text-blue-400" : "text-emerald-400"}`}>
 {e.direction === "sent" ? "↑ Gửi đi" : "↓ Nhận"}
 </span>
 <span className="text-[10px] text-gray-500">{e.sent_at ? new Date(e.sent_at).toLocaleDateString("vi-VN") : ""}</span>
 </div>
 <div className="text-xs text-gray-200 font-medium truncate">{e.subject}</div>
 <div className="text-[10px] text-gray-500 mt-0.5">{e.email_type}</div>
 </div>
 ))}
 </div>
 )}
 </div>
 </div>

 {/* Footer */}
 <div className="flex justify-end gap-3 px-5 py-4 border-t border-gray-800 shrink-0 bg-[#1A1D21]">
 <button onClick={onClose} className="px-4 py-2 text-sm font-medium text-gray-400 hover:text-white transition-colors">Đóng</button>
 <button onClick={handleSend} disabled={sending}
 className="px-5 py-2 text-sm font-bold bg-emerald-600 text-white rounded-lg hover:bg-emerald-500 disabled:opacity-50 disabled:cursor-not-allowed transition-colors shadow-lg shadow-emerald-500/20 flex items-center gap-2">
 <Send size={14} />
 {sending ? "Đang lưu..." : "✅ Mark as Sent"}
 </button>
 </div>
 </div>
 </div>
 );
}
