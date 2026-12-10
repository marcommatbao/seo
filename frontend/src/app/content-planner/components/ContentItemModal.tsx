"use client";
import React, { useState } from "react";
import { X, Save, Trash2, Loader2, ArrowRight, Shield } from "lucide-react";
import { toast } from "sonner";
import { ContentItem, ContentPlan } from "../page";
import BriefGeneratorForm from "@/components/ContentPlanner/BriefGeneratorForm";
import DraftReviewPanel from "@/components/draft-review/DraftReviewPanel";
import EvidencePanel from "@/components/content-evidence/EvidencePanel";
import { wording as evidenceWording } from "@/components/content-evidence/wording";
import styles from "../ContentPlanner.module.css";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

export type ContentItemTab = "info" | "seo" | "brief" | "evidence" | "review" | "team" | "notes";

interface Props {
 initialTab?: ContentItemTab;
 item: Partial<ContentItem> | null;
 workspaceId: string;
 planId?: string;
 plans: ContentPlan[];
 onClose: () => void;
 onSaved: () => void;
}

const STATUS_ORDER = ["idea","researching","briefing","writing","reviewing","approved","published"];
const STATUS_ICONS: Record<string,string> = {
 idea:"💡", researching:"🔍", briefing:"📋", writing:"✍️",
 reviewing:"👀", approved:"✅", published:"🚀", archived:"📦",
};
const STATUS_COLORS: Record<string,string> = {
 idea:"#94a3b8", researching:"#60a5fa", briefing:"#a78bfa",
 writing:"#fb923c", reviewing:"#facc15", approved:"#34d399",
 published:"#10b981", archived:"#d1d5db",
};
const NEXT_STATUS: Record<string,string> = {
 idea:"researching", researching:"briefing", briefing:"writing",
 writing:"reviewing", reviewing:"approved", approved:"published",
};

export default function ContentItemModal({
 item, workspaceId, planId, plans, onClose, onSaved, initialTab = "info",
}: Props) {
 const isEdit = !!(item && item.id);
 const [tab, setTab] = useState<ContentItemTab>(initialTab);
 const [form, setForm] = useState({
 title: item?.title || "",
 content_type: item?.content_type || "blog_post",
 status: item?.status || "idea",
 priority: item?.priority || "medium",
 primary_keyword: item?.primary_keyword || "",
 funnel_stage: item?.funnel_stage || "tofu",
 search_intent: item?.search_intent || "informational",
 assigned_to: item?.assigned_to || "",
 publish_date: item?.publish_date || "",
 deadline: item?.deadline || "",
 word_count_target: item?.word_count_target || 1500,
 word_count_actual: item?.word_count_actual || 0,
 notes: item?.notes || "",
 tags: item?.tags?.join(", ") || "",
 plan_id: item?.plan_id || planId || "",
 });
 const [saving, setSaving] = useState(false);
 const [deleting, setDeleting] = useState(false);
 const [qualityChecking, setQualityChecking] = useState(false);
 const [qualityResult, setQualityResult] = useState<any>(null);

 const up = (key: string, val: any) => setForm(f => ({ ...f, [key]: val }));
 const statusColor = STATUS_COLORS[form.status] || "#6b7280";

 const handleSave = async () => {
 if (!form.title.trim()) { toast.error("Vui lòng nhập tiêu đề"); return; }
 setSaving(true);
 try {
 const payload: Record<string, any> = {
 ...form,
 workspace_id: workspaceId,
 tags: form.tags ? form.tags.split(",").map((t: string) => t.trim()).filter(Boolean) : [],
 };

 // Convert empty strings to null for backend Pydantic validation
 if (!payload.plan_id) payload.plan_id = null;
 if (!payload.assigned_to) payload.assigned_to = null;
 if (!payload.publish_date) payload.publish_date = null;
 if (!payload.deadline) payload.deadline = null;
 const url = isEdit
 ? `${API}/api/v1/content-planner/items/${item!.id}?workspace_id=${workspaceId}`
 : `${API}/api/v1/content-planner/items?workspace_id=${workspaceId}`;
 const method = isEdit ? "PATCH" : "POST";
 const res = await fetch(url, {
 method,
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify(payload),
 });
 if (!res.ok) throw new Error(`${res.status}`);
 toast.success(isEdit ? "Đã lưu thay đổi" : "Đã tạo content mới");
 onSaved();
 } catch (err: any) {
 toast.error(`Lỗi: ${err.message}`);
 } finally {
 setSaving(false);
 }
 };

 const handleDelete = async () => {
 if (!item?.id || !confirm("Xoá content item này?")) return;
 setDeleting(true);
 try {
 await fetch(`${API}/api/v1/content-planner/items/${item.id}?workspace_id=${workspaceId}`, { method: "DELETE" });
 toast.success("Đã xoá");
 onSaved();
 } catch { toast.error("Không thể xoá"); }
 finally { setDeleting(false); }
 };

 const handleNextStatus = async () => {
 const next = NEXT_STATUS[form.status];
 if (!next) return;
 up("status", next);
 if (isEdit && item?.id) {
 try {
 await fetch(`${API}/api/v1/content-planner/items/${item.id}?workspace_id=${workspaceId}`, {
 method: "PATCH",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ status: next }),
 });
 toast.success(`→ ${next}`);
 } catch { /* */ }
 }
 };

 const nextSt = NEXT_STATUS[form.status];
 const wordPct = form.word_count_target > 0 ? Math.min(100, (form.word_count_actual / form.word_count_target) * 100) : 0;

 const handleQualityCheck = async () => {
 if (!item?.id) return;
 setQualityChecking(true);
 setQualityResult(null);
 try {
 const res = await fetch(
 `${API}/api/v1/content-planner/items/${item.id}/quality-check?workspace_id=${workspaceId}`,
 { method: "POST" }
 );
 if (!res.ok) {
 const errData = await res.json().catch(() => ({}));
 throw new Error(errData.detail || `HTTP ${res.status}`);
 }
 const data = await res.json();
 setQualityResult(data);
 const verdictLabels: Record<string, string> = {
 safe: "🟢 An toàn",
 warning: "🟡 Cần chỉnh sửa",
 danger: "🔴 Dễ bị phát hiện AI",
 };
 toast.success(`Quality Check: ${verdictLabels[data.verdict] || data.verdict}`);
 } catch (err: any) {
 toast.error(`Lỗi quality check: ${err.message}`);
 } finally {
 setQualityChecking(false);
 }
 };

 return (
 <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex items-center justify-center p-4" onClick={onClose}>
 <div className={`${styles.plannerControls} bg-[#1A1D21] border border-gray-800 rounded-2xl max-w-[720px] w-full shadow-2xl max-h-[90vh] flex flex-col overflow-hidden`} onClick={e => e.stopPropagation()}>

 {/* Header */}
 <div className="flex items-center justify-between px-6 py-3.5 border-b border-gray-800 shrink-0">
 <div className="flex items-center gap-3">
 <span className="text-xs font-semibold px-2.5 py-1 rounded-full border" style={{ borderColor: statusColor, color: statusColor }}>
 {form.status}
 </span>
 <h2 className="text-white font-bold text-sm">{isEdit ? "Chi tiết Content" : "Tạo Content mới"}</h2>
 </div>
 <div className="flex items-center gap-2">
 {nextSt && isEdit && (
 <button onClick={handleNextStatus}
 className="text-xs font-medium px-3 py-1.5 rounded-lg transition-all flex items-center gap-1.5 hover:brightness-125"
 style={{ background: STATUS_COLORS[nextSt] + "22", color: STATUS_COLORS[nextSt], border: `1px solid ${STATUS_COLORS[nextSt]}44` }}>
 <ArrowRight size={12} />→ {nextSt}
 </button>
 )}
 {isEdit && (
 <button onClick={handleDelete} disabled={deleting}
 className="text-xs text-red-400/60 hover:text-red-400 p-1.5 rounded-lg hover:bg-red-500/10 transition-all disabled:opacity-40">
 <Trash2 size={14} />
 </button>
 )}
 <button onClick={onClose} className="text-gray-500 hover:text-gray-300 p-1"><X size={18} /></button>
 </div>
 </div>

 {/* Status Pipeline */}
 <div className="flex items-center px-6 py-3 border-b border-gray-800 shrink-0 overflow-x-auto gap-0">
 {STATUS_ORDER.map((sKey, i) => {
 const currentIdx = STATUS_ORDER.indexOf(form.status);
 const isDone = i < currentIdx;
 const isCurrent = sKey === form.status;
 const sc = STATUS_COLORS[sKey] || "#6b7280";
 return (
 <React.Fragment key={sKey}>
 <div className="flex items-center gap-1.5 cursor-pointer shrink-0" onClick={() => up("status", sKey)}>
 <div className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold transition-all ${isCurrent ? "shadow-lg" : ""}`}
 style={isCurrent ? { background: sc, color: "white", boxShadow: `0 0 0 3px ${sc}33` } : isDone ? { background: sc, color: "white" } : { background: "#1f2937", border: "2px solid #374151", color: "#6b7280" }}>
 {isDone ? "✓" : STATUS_ICONS[sKey]}
 </div>
 <span className="text-[10px] font-medium whitespace-nowrap" style={{ color: isCurrent || isDone ? sc : "#6b7280" }}>{sKey}</span>
 </div>
 {i < STATUS_ORDER.length - 1 && <div className="w-4 h-0.5 mx-1 shrink-0 rounded-full" style={{ background: isDone ? sc : "#374151" }} />}
 </React.Fragment>
 );
 })}
 </div>

 {/* Tabs */}
 <div className="flex border-b border-gray-800 px-6 shrink-0 overflow-x-auto">
 {([["info","Thông tin"],["seo","SEO"],["brief","AI Planner"],["evidence",evidenceWording.title],["review","Duyệt bản nháp"],["team","Team"],["notes","Ghi chú"]] as const).map(([k, l]) => (
 <button key={k} onClick={() => setTab(k as any)}
 className={`shrink-0 whitespace-nowrap px-3 py-2 text-xs font-medium border-b-2 transition-all -mb-px ${tab === k ? "text-blue-400 border-blue-400" : "text-gray-500 border-transparent hover:text-gray-300"}`}>
 {l}
 </button>
 ))}
 </div>

 {/* Tab Content */}
 <div className="flex-1 overflow-y-auto px-6 py-5 space-y-4">

 {tab === "info" && (<>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Tiêu đề *</label>
 <input value={form.title} onChange={e => up("title", e.target.value)} placeholder="Nhập tiêu đề..."
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all" />
 </div>
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Loại Content</label>
 <select value={form.content_type} onChange={e => up("content_type", e.target.value)}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all">
 <option value="blog_post">Blog Post</option>
 <option value="landing_page">Landing Page</option>
 <option value="product_page">Product Page</option>
 <option value="pillar_page">Pillar Page</option>
 <option value="cluster_page">Cluster Page</option>
 <option value="faq_page">FAQ Page</option>
 <option value="comparison_page">So sánh</option>
 </select>
 </div>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Độ ưu tiên</label>
 <select value={form.priority} onChange={e => up("priority", e.target.value)}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all">
 <option value="low">⚪ Low</option>
 <option value="medium">🟡 Medium</option>
 <option value="high">🟠 High</option>
 <option value="urgent">🔴 Urgent</option>
 </select>
 </div>
 </div>
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Ngày đăng</label>
 <input type="date" value={form.publish_date} onChange={e => up("publish_date", e.target.value)}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all" />
 </div>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Deadline</label>
 <input type="date" value={form.deadline} onChange={e => up("deadline", e.target.value)}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all" />
 </div>
 </div>
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Plan</label>
 <select value={form.plan_id} onChange={e => up("plan_id", e.target.value)}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all">
 <option value="">— Không gán plan —</option>
 {plans.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
 </select>
 </div>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Mục tiêu số từ</label>
 <input type="number" value={form.word_count_target} onChange={e => up("word_count_target", parseInt(e.target.value) || 0)} min={100} step={100}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all" />
 </div>
 </div>
 {isEdit && form.word_count_actual > 0 && (
 <div>
 <div className="flex items-center justify-between mb-1.5">
 <label className="text-[10px] text-gray-500 uppercase tracking-wider font-medium">Tiến độ viết</label>
 <span className="text-[10px] text-gray-500">{form.word_count_actual}/{form.word_count_target} từ</span>
 </div>
 <div className="h-1.5 bg-gray-800 rounded-full overflow-hidden">
 <div className="h-full rounded-full bg-blue-500 transition-all duration-500" style={{ width: `${wordPct}%` }} />
 </div>
 </div>
 )}
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Tags</label>
 <input value={form.tags} onChange={e => up("tags", e.target.value)} placeholder="seo, content, keyword (dấu phẩy)"
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all" />
 </div>
 </>)}

 {tab === "seo" && (<>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Keyword chính</label>
 <input value={form.primary_keyword} onChange={e => up("primary_keyword", e.target.value)} placeholder="vd: hosting giá rẻ"
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all" />
 </div>
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Funnel Stage</label>
 <select value={form.funnel_stage} onChange={e => up("funnel_stage", e.target.value)}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all">
 <option value="tofu">Top of Funnel</option>
 <option value="mofu">Middle of Funnel</option>
 <option value="bofu">Bottom of Funnel</option>
 </select>
 </div>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Search Intent</label>
 <select value={form.search_intent} onChange={e => up("search_intent", e.target.value)}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all">
 <option value="informational">Informational</option>
 <option value="commercial">Commercial</option>
 <option value="transactional">Transactional</option>
 <option value="navigational">Navigational</option>
 </select>
 </div>
 </div>
 </>)}

 {tab === "brief" && (
 <div className="-mx-6 -my-5 relative">
 {isEdit ? (
 <div className="p-4 bg-[#1A1D2D]">
 <BriefGeneratorForm workspaceId={parseInt(workspaceId)} itemId={parseInt(item!.id!)} initialKeyword={form.primary_keyword || form.title} />
 </div>
 ) : (
 <div className="flex flex-col items-center justify-center p-12 text-center bg-[#1A1D21]">
 <p className="text-white font-medium mb-1">Vui lòng lưu content trước</p>
 <p className="text-gray-500 text-sm">Bạn cần tạo content item trước khi sử dụng AI Brief Generator.</p>
 </div>
 )}
 </div>
 )}

 {tab === "evidence" && (isEdit ? <EvidencePanel workspace={Number(workspaceId)} item={Number(item!.id)} /> : <p>{evidenceWording.empty}</p>)}
 {tab === "review" && (isEdit ? <DraftReviewPanel workspace={Number(workspaceId)} item={Number(item!.id)} /> : <p>Vui lòng lưu content trước khi duyệt bản nháp.</p>)}
 {tab === "team" && (<>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Assigned To</label>
 <input value={form.assigned_to} onChange={e => up("assigned_to", e.target.value)} placeholder="Tên người viết"
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all" />
 </div>
 </>)}

 {tab === "notes" && (
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Ghi chú / Brief</label>
 <textarea value={form.notes} onChange={e => up("notes", e.target.value)} rows={12} placeholder="Brief chi tiết, yêu cầu đặc biệt..."
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all resize-none" />
 </div>
 )}
 </div>

 {/* Quality Check Results */}
 {qualityResult && (
 <div className="px-6 py-3 border-t border-gray-800 bg-[#111315] shrink-0">
 <div className="flex items-center gap-4 flex-wrap">
 <div className="flex items-center gap-2">
 <span className="text-[10px] text-gray-500 uppercase tracking-wider font-medium">AI Score</span>
 <span style={{
 color: qualityResult.ai_score >= 0.8 ? '#ef4444' : qualityResult.ai_score >= 0.5 ? '#facc15' : '#10b981',
 fontWeight: 700, fontSize: '13px',
 }}>
 {(qualityResult.ai_score * 100).toFixed(0)}%
 </span>
 </div>
 <div className="w-px h-5 bg-gray-700" />
 <div className="flex items-center gap-2">
 <span className="text-[10px] text-gray-500 uppercase tracking-wider font-medium">Plagiarism</span>
 <span style={{
 color: qualityResult.plagiarism_score > 20 ? '#ef4444' : qualityResult.plagiarism_score > 5 ? '#facc15' : '#10b981',
 fontWeight: 700, fontSize: '13px',
 }}>
 {qualityResult.plagiarism_score.toFixed(1)}%
 </span>
 </div>
 <div className="w-px h-5 bg-gray-700" />
 <div className="flex items-center gap-2">
 <span className="text-[10px] text-gray-500 uppercase tracking-wider font-medium">Verdict</span>
 <span style={{
 color: qualityResult.verdict === 'safe' ? '#10b981' : qualityResult.verdict === 'warning' ? '#facc15' : '#ef4444',
 fontWeight: 700, fontSize: '13px',
 }}>
 {qualityResult.verdict === 'safe' ? '🟢 An toàn' : qualityResult.verdict === 'warning' ? '🟡 Cần sửa' : '🔴 Nguy hiểm'}
 </span>
 </div>
 {qualityResult.flagged_count > 0 && (
 <>
 <div className="w-px h-5 bg-gray-700" />
 <span className="text-[10px] text-red-400">⚠ {qualityResult.flagged_count} câu bị flagged</span>
 </>
 )}
 {qualityResult.error && (
 <>
 <div className="w-px h-5 bg-gray-700" />
 <span className="text-[10px] text-amber-400 truncate max-w-[200px]" title={qualityResult.error}>⚠ {qualityResult.error}</span>
 </>
 )}
 </div>
 </div>
 )}

 {/* Footer */}
 <div className="flex items-center justify-between px-6 py-3.5 border-t border-gray-800 shrink-0">
 <div className="flex items-center gap-2">
 {isEdit && (
 <button
 onClick={() => {
 sessionStorage.setItem('content_engine_prefill', JSON.stringify({
 primary_keyword: form.primary_keyword || item?.title || '',
 content_type: form.content_type || 'blog_post',
 funnel_stage: form.funnel_stage || 'MOFU',
 search_intent: form.search_intent || 'informational',
 language: 'Tiếng Việt',
 word_count: form.word_count_target || 1500,
 workspace_id: workspaceId,
 planner_item_id: item?.id,
 }));
 window.location.href = `/content-engine?planner_item_id=${item?.id}&workspace_id=${workspaceId}${item?.article_id ? `&id=${encodeURIComponent(item.article_id)}` : ""}`;
 }}
 className="flex items-center gap-2 bg-indigo-500/10 text-indigo-400 hover:bg-indigo-500/20 px-4 py-2 rounded-lg text-sm font-semibold transition-all border border-indigo-500/30"
 >
 {item?.article_id ? 'Mở bản nháp' : '🚀 Viết bài với AI'}
 </button>
 )}
 {isEdit && (
 <button
 onClick={handleQualityCheck}
 disabled={qualityChecking}
 className="flex items-center gap-2 bg-emerald-500/10 text-emerald-400 hover:bg-emerald-500/20 px-4 py-2 rounded-lg text-sm font-semibold transition-all border border-emerald-500/30 disabled:opacity-50"
 >
 {qualityChecking ? <Loader2 size={14} className="animate-spin" /> : <Shield size={14} />}
 Quality Check
 </button>
 )}
 </div>
 <div className="flex items-center gap-3">
 <button onClick={onClose} className="px-4 py-2 rounded-lg text-sm text-gray-400 hover:text-gray-300 transition-colors">Hủy</button>
 <button onClick={handleSave} disabled={saving || !form.title.trim()}
 className="bg-gradient-to-r from-blue-500 to-cyan-500 hover:from-blue-400 hover:to-cyan-400 disabled:from-gray-700 disabled:to-gray-700 disabled:text-gray-500 text-white font-semibold py-2.5 px-6 rounded-lg transition-all shadow-lg shadow-blue-500/20 active:scale-95 text-sm flex items-center gap-2 disabled:shadow-none">
 {saving ? <Loader2 size={14} className="animate-spin" /> : <Save size={14} />}
 {isEdit ? "Lưu thay đổi" : "Tạo content"}
 </button>
 </div>
 </div>
 </div>
 </div>
 );
}
