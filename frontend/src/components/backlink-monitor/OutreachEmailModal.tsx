import React, { useState, useEffect } from "react";
import { X, Mail, Loader2, Copy, CheckCircle2 } from "lucide-react";
import { toast } from "sonner";

interface OutreachEmailModalProps {
 workspaceId: number;
 sourceDomain: string;
 targetUrl: string;
 onClose: () => void;
}

export function OutreachEmailModal({
 workspaceId,
 sourceDomain,
 targetUrl,
 onClose,
}: OutreachEmailModalProps) {
 const [loading, setLoading] = useState(true);
 const [emailData, setEmailData] = useState<{ subject: string; body: string } | null>(null);
 const [copied, setCopied] = useState(false);

 useEffect(() => {
 const generateEmail = async () => {
 try {
 const API = process.env.NEXT_PUBLIC_API_URL ?? "";
 const res = await fetch(`${API}/api/v1/backlinks/outreach`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 workspace_id: workspaceId,
 source_domain: sourceDomain,
 target_url: targetUrl,
 }),
 });

 if (res.ok) {
 setEmailData(await res.json());
 } else {
 toast.error("Không thể tạo email outreach");
 onClose();
 }
 } catch (err) {
 console.error(err);
 toast.error("Lỗi kết nối");
 onClose();
 } finally {
 setLoading(false);
 }
 };

 generateEmail();
 }, [workspaceId, sourceDomain, targetUrl, onClose]);

 const handleCopy = () => {
 if (!emailData) return;
 navigator.clipboard.writeText(`Subject: ${emailData.subject}\n\n${emailData.body}`);
 setCopied(true);
 toast.success("Đã copy nội dung email!");
 setTimeout(() => setCopied(false), 2000);
 };

 return (
 <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-50 p-4">
 <div className="bg-[#1A1D21] border border-gray-800 w-full max-w-2xl rounded-2xl shadow-2xl flex flex-col max-h-[90vh]">
 
 {/* Header */}
 <div className="flex items-center justify-between p-5 border-b border-gray-800">
 <div className="flex items-center gap-3">
 <div className="w-10 h-10 rounded-xl bg-indigo-500/10 flex items-center justify-center border border-indigo-500/20">
 <Mail className="text-indigo-400" size={20} />
 </div>
 <div>
 <h3 className="text-lg font-bold text-white">Outreach Email Generator</h3>
 <p className="text-xs text-gray-500 mt-0.5">Xin lại link bị mất từ {sourceDomain}</p>
 </div>
 </div>
 <button
 onClick={onClose}
 className="p-2 text-gray-400 hover:text-white hover:bg-gray-800 rounded-lg transition-colors"
 >
 <X size={20} />
 </button>
 </div>

 {/* Body */}
 <div className="p-6 overflow-y-auto custom-scrollbar">
 {loading ? (
 <div className="flex flex-col items-center justify-center py-12">
 <Loader2 className="w-8 h-8 text-indigo-400 animate-spin mb-4" />
 <p className="text-gray-400">Đang nhờ AI soạn email xin link...</p>
 </div>
 ) : emailData ? (
 <div className="space-y-4">
 <div className="bg-[#111315] border border-gray-800 rounded-xl p-4">
 <p className="text-xs text-gray-500 mb-1">Subject</p>
 <p className="text-white font-medium">{emailData.subject}</p>
 </div>
 <div className="bg-[#111315] border border-gray-800 rounded-xl p-4">
 <p className="text-xs text-gray-500 mb-2">Body</p>
 <div className="text-gray-300 text-sm whitespace-pre-wrap leading-relaxed">
 {emailData.body}
 </div>
 </div>
 </div>
 ) : null}
 </div>

 {/* Footer */}
 <div className="p-5 border-t border-gray-800 bg-[#1A1D21] flex justify-end gap-3 rounded-b-2xl">
 <button
 onClick={onClose}
 className="px-4 py-2 rounded-lg text-sm font-medium text-gray-400 hover:text-white hover:bg-gray-800 transition-colors"
 >
 Đóng
 </button>
 <button
 onClick={handleCopy}
 disabled={loading || !emailData}
 className="px-4 py-2 rounded-lg text-sm font-medium bg-indigo-500 hover:bg-indigo-400 text-white flex items-center gap-2 transition-colors disabled:opacity-50"
 >
 {copied ? <CheckCircle2 size={16} /> : <Copy size={16} />}
 {copied ? "Đã copy" : "Copy Email"}
 </button>
 </div>
 </div>
 </div>
 );
}
