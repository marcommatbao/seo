"use client";

import React, { useState, useCallback } from "react";
import {
 Search, Loader2, AlertCircle, AlertTriangle, Lightbulb, CheckCircle,
 Shield, FileText, Gauge, Code, ChevronDown, ChevronUp, ExternalLink,
 Sparkles, Zap, Eye, Bot, Copy, ArrowRight, TrendingUp,
 Settings, Plug, Undo2, Check,
} from "lucide-react";
import {
 auditURL,
 type URLAuditResponse,
 type AuditIssue,
} from "@/services/api";
import { MetricLegend } from "@/components/MetricLegend";
import { gradeEmoji, gradeLabel } from "@/lib/score-grade";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "";

// ── WP Settings type ─────────────────────────────────────────────────
interface WPSettings {
 site_url: string;
 username: string;
 app_password: string;
 seo_plugin: string;
 connected: boolean;
}

// ── Priority config ──────────────────────────────────────────────────
const PRIORITY_CONFIG: Record<string, { label: string; icon: React.ElementType; color: string; bg: string; border: string }> = {
 critical: { label: "Nghiêm trọng", icon: AlertCircle, color: "text-red-400", bg: "bg-red-500/10", border: "border-red-500/30" },
 warning: { label: "Cảnh báo", icon: AlertTriangle, color: "text-amber-400", bg: "bg-amber-500/10", border: "border-amber-500/30" },
 opportunity: { label: "Cơ hội", icon: Lightbulb, color: "text-blue-400", bg: "bg-blue-500/10", border: "border-blue-500/30" },
 passed: { label: "Đạt", icon: CheckCircle, color: "text-emerald-400", bg: "bg-emerald-500/10", border: "border-emerald-500/30" },
};

// `max` cũ (25/30/25/20) được in ra dưới dạng "/ max 25đ" như thể là trọng số
// chấm điểm, nhưng backend KHÔNG chấm theo nhóm — nó trừ 15/7/3 mỗi lỗi bất kể
// lỗi nằm ở nhóm nào (technical_auditor.py:_calculate_score). Bỏ hẳn.
const LAYER_CONFIG: Record<string, { label: string; icon: React.ElementType }> = {
 crawlability: { label: "Crawlability & Indexability", icon: Shield },
 on_page: { label: "On-Page Optimization", icon: FileText },
 cwv: { label: "Core Web Vitals", icon: Gauge },
 schema: { label: "Structured Data & Schema", icon: Code },
};

const FIX_TYPE_MAP: Record<string, string> = {
 crawlability: "title",
 on_page: "title",
 cwv: "cwv",
 schema: "schema_markup",
};

function gradeColor(grade: string): string {
 if (grade.startsWith("A")) return "text-emerald-400";
 if (grade === "B") return "text-cyan-400";
 if (grade === "C") return "text-amber-400";
 return "text-red-400";
}

// ══════════════════════════════════════════════════════════════════════
// MAIN PAGE
// ══════════════════════════════════════════════════════════════════════

export default function AuditPage() {
 const [url, setUrl] = useState("");
 const [keyword, setKeyword] = useState("");
 const [checkCWV, setCheckCWV] = useState(true);
 const [checkSchema, setCheckSchema] = useState(true);
 const [loading, setLoading] = useState(false);
 const [error, setError] = useState<string | null>(null);
 const [result, setResult] = useState<URLAuditResponse | null>(null);
 const [wpSettings, setWpSettings] = useState<WPSettings>({
 site_url: "", username: "", app_password: "", seo_plugin: "yoast", connected: false,
 });
 const [showWpSettings, setShowWpSettings] = useState(false);

 const handleAudit = useCallback(async () => {
 if (!url.trim()) return;
 setLoading(true); setError(null); setResult(null);
 try {
 const data = await auditURL({
 url: url.trim(),
 target_keyword: keyword.trim() || undefined,
 check_cwv: checkCWV,
 check_schema: checkSchema,
 });
 setResult(data);
 } catch (err: unknown) { setError(err instanceof Error ? err.message : "Đã xảy ra lỗi."); }
 finally { setLoading(false); }
 }, [url, keyword, checkCWV, checkSchema]);

 return (
 <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-3 md:p-6">
 {/* Header */}
 <div className="mb-8">
 <h1 className="text-xl md:text-2xl font-bold text-white flex items-center gap-3">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-emerald-500 to-cyan-500 flex items-center justify-center">
 <Search className="text-gray-900" size={22} />
 </div>
 Technical SEO Audit
 <span className="text-xs px-2 py-0.5 rounded-full bg-purple-500/10 text-purple-400 border border-purple-500/30 font-medium">+ AI Co-Pilot v4.0</span>
 </h1>
 <p className="text-gray-500 mt-2 text-sm">
 Kiểm tra 4 tầng: Crawlability → On-Page → CWV → Schema • AI tự động gợi ý fix cho từng issue
 </p>
 </div>

 {/* WordPress Settings Panel */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl mb-6">
 <button onClick={() => setShowWpSettings(!showWpSettings)}
 className="w-full flex items-center gap-3 p-4 text-left hover:bg-white/[0.02] transition-colors">
 <div className={`w-8 h-8 rounded-lg flex items-center justify-center ${wpSettings.connected ? 'bg-emerald-500/10' : 'bg-gray-800'}`}>
 <Plug size={16} className={wpSettings.connected ? 'text-emerald-400' : 'text-gray-500'} />
 </div>
 <div className="flex-1">
 <span className="text-white text-sm font-medium">WordPress Auto-Apply</span>
 <span className={`ml-2 text-[10px] px-1.5 py-0.5 rounded ${
 wpSettings.connected ? 'bg-emerald-500/10 text-emerald-400' : 'bg-gray-800 text-gray-500'
 }`}>{wpSettings.connected ? '✓ Connected' : 'Not configured'}</span>
 </div>
 {showWpSettings ? <ChevronUp size={16} className="text-gray-500" /> : <ChevronDown size={16} className="text-gray-500" />}
 </button>
 {showWpSettings && <WPSettingsPanel settings={wpSettings} onUpdate={setWpSettings} />}
 </div>

 {/* Input Form */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-6 mb-8">
 <div className="flex flex-col lg:flex-row gap-4">
 <div className="flex-1">
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-2">URL cần kiểm tra</label>
 <div className="relative">
 <ExternalLink size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" />
 <input type="url" placeholder="https://example.com/bai-viet" value={url}
 onChange={(e) => setUrl(e.target.value)} onKeyDown={(e) => e.key === "Enter" && handleAudit()}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-10 py-3 text-white text-sm placeholder:text-gray-600 focus:border-emerald-500/50 focus:outline-none transition-all" />
 </div>
 </div>
 <div className="w-full lg:w-64">
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-2">Từ khóa chính (tùy chọn)</label>
 <input type="text" placeholder="seo optimization" value={keyword}
 onChange={(e) => setKeyword(e.target.value)}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-4 py-3 text-white text-sm placeholder:text-gray-600 focus:border-emerald-500/50 focus:outline-none transition-all" />
 </div>
 </div>
 <div className="flex flex-wrap items-center gap-6 mt-4">
 <label className="flex items-center gap-2 text-sm text-gray-400 cursor-pointer">
 <input type="checkbox" checked={checkCWV} onChange={(e) => setCheckCWV(e.target.checked)} className="accent-emerald-500" />
 Kiểm tra Core Web Vitals
 </label>
 <label className="flex items-center gap-2 text-sm text-gray-400 cursor-pointer">
 <input type="checkbox" checked={checkSchema} onChange={(e) => setCheckSchema(e.target.checked)} className="accent-emerald-500" />
 Kiểm tra Schema Markup
 </label>
 <button onClick={handleAudit} disabled={loading || !url.trim()}
 className="ml-auto bg-emerald-500 hover:bg-emerald-400 disabled:bg-gray-700 disabled:text-gray-500 text-gray-900 font-bold py-2.5 px-6 rounded-lg transition-all duration-300 flex items-center gap-2 shadow-[0_0_15px_rgba(16,185,129,0.2)] active:scale-95 disabled:shadow-none">
 {loading ? <><Loader2 size={18} className="animate-spin" />Đang quét...</> : <><Search size={18} />Bắt đầu Audit</>}
 </button>
 </div>
 </div>

 {error && <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-4 mb-6 flex items-start gap-3"><AlertCircle className="text-red-400 shrink-0" size={18} /><p className="text-red-400 text-sm">{error}</p></div>}
 {loading && <LoadingSpinner />}
 {result && !loading && <AuditResults data={result} auditUrl={url} keyword={keyword} wpSettings={wpSettings} />}
 </div>
 );
}

function LoadingSpinner() {
 return (
 <div className="flex flex-col items-center py-20 gap-4">
 <div className="relative"><div className="w-16 h-16 border-4 border-gray-700 rounded-full" /><div className="absolute inset-0 w-16 h-16 border-4 border-emerald-500 border-t-transparent rounded-full animate-spin" /></div>
 <p className="text-gray-400 text-sm">Đang phân tích URL... Vui lòng chờ...</p>
 <p className="text-gray-600 text-xs">Thời gian ước tính: 10-30 giây</p>
 </div>
 );
}

// ══════════════════════════════════════════════════════════════════════
// AUDIT RESULTS with AI Co-Pilot
// ══════════════════════════════════════════════════════════════════════

function AuditResults({ data, auditUrl, keyword, wpSettings }: { data: URLAuditResponse; auditUrl: string; keyword: string; wpSettings: WPSettings }) {
 const criticalCount = data.issues.filter((i) => i.priority === "critical").length;
 const warningCount = data.issues.filter((i) => i.priority === "warning").length;
 const oppCount = data.issues.filter((i) => i.priority === "opportunity").length;


 return (
 <div className="space-y-6 animate-fade-in">
 {/* Score Card */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-6">
 <div className="flex flex-col md:flex-row items-center gap-6">
 <div className="relative w-32 h-32 shrink-0">
 <svg className="w-32 h-32 -rotate-90" viewBox="0 0 128 128">
 <circle cx="64" cy="64" r="58" fill="none" stroke="#1f2937" strokeWidth="8" />
 <circle cx="64" cy="64" r="58" fill="none" strokeWidth="8" strokeLinecap="round"
 strokeDasharray={`${(data.overall_score / 100) * 364.4} 364.4`}
 className={`stroke-current ${data.overall_score >= 70 ? "text-emerald-500" : data.overall_score >= 50 ? "text-amber-500" : "text-red-500"}`} />
 </svg>
 <div className="absolute inset-0 flex flex-col items-center justify-center">
 <span className="text-3xl font-bold text-white">{data.overall_score}</span>
 <span className={`text-lg font-bold ${gradeColor(data.grade)}`}>{data.grade}</span>
 </div>
 </div>
 <div className="flex-1">
 <h2 className="text-white font-bold text-lg mb-1">
 Kết quả Audit {gradeEmoji(data.grade)}
 <span className="text-gray-500 font-normal text-sm ml-2">{gradeLabel(data.grade)}</span>
 </h2>
 <p className="text-gray-500 text-xs mb-4 truncate">{data.url}</p>
 <div className="flex flex-wrap gap-3 mb-4">
 <StatBadge count={criticalCount} label="Nghiêm trọng" color="red" />
 <StatBadge count={warningCount} label="Cảnh báo" color="amber" />
 <StatBadge count={oppCount} label="Cơ hội" color="blue" />
 </div>
 <div className="space-y-1.5">
 {data.summary.map((s, i) => <p key={i} className="text-sm text-gray-400">{s}</p>)}
 </div>
 <p className="text-gray-600 text-xs mt-3">Thời gian quét: {(data.scan_duration_ms / 1000).toFixed(1)}s</p>
 </div>
 </div>
 <MetricLegend
 keys={["url_audit_score", "url_audit_grade", "audit_severity"]}
 label="Điểm và hạng ở trên được tính thế nào?"
 />
 </div>

 {/* Layer Score Cards with breakdown /25 /30 /25 /20 */}
 <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
 {Object.entries(LAYER_CONFIG).map(([key, config]) => {
 const layerIssues = data.issues.filter((i) => i.layer === key);
 const Icon = config.icon;
 const criticals = layerIssues.filter((i) => i.priority === "critical").length;
 return (
 <div key={key} className={`bg-[#1A1D21] border rounded-xl p-4 transition-all ${criticals > 0 ? "border-red-500/30" : "border-gray-800 hover:border-gray-700"}`}>
 <div className="flex items-center gap-2 mb-3">
 <Icon size={18} className={criticals > 0 ? "text-red-400" : "text-emerald-400"} />
 <span className="text-white font-medium text-sm">{config.label}</span>
 </div>
 <div className="flex items-end gap-2">
 <span className="text-xl md:text-2xl font-bold text-white">{layerIssues.length === 0 ? "✓" : layerIssues.length}</span>
 <span className="text-xs text-gray-500 mb-1">{layerIssues.length === 0 ? "không lỗi" : "lỗi"}</span>
 </div>
 <p className="text-xs text-gray-500 mt-1">
 {layerIssues.length === 0 ? "Không phát hiện lỗi" : `${criticals} nghiêm trọng`}
 </p>
 </div>
 );
 })}
 </div>

 {/* Priority Matrix */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <h3 className="text-white font-bold text-sm mb-4 flex items-center gap-2">
 <TrendingUp size={16} className="text-amber-400" />
 Priority Matrix
 </h3>
 <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
 {([["critical", "🔴 Xử lý 24h"], ["warning", "🟠 Xử lý 1 tuần"], ["opportunity", "🟡 Xử lý 1 tháng"], ["passed", "🟢 Backlog"]] as const).map(([prio, label]) => {
 const count = data.issues.filter(i => i.priority === prio).length;
 const cfg = PRIORITY_CONFIG[prio];
 return (
 <div key={prio} className={`${cfg.bg} border ${cfg.border} rounded-xl p-3 text-center`}>
 <p className={`text-xl font-bold ${cfg.color}`}>{count}</p>
 <p className="text-gray-400 text-[10px] mt-0.5">{label}</p>
 </div>
 );
 })}
 </div>
 </div>

 {/* Issues List with AI Co-Pilot buttons */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 <h3 className="text-white font-bold p-4 border-b border-gray-800 flex items-center gap-2">
 <Bot size={18} className="text-purple-400" />
 AI Co-Pilot — Chi tiết + Gợi ý Fix ({data.issues.length})
 </h3>
 <div className="divide-y divide-gray-800/60">
 {data.issues.length === 0 ? (
 <div className="p-8 text-center">
 <CheckCircle size={32} className="text-emerald-400 mx-auto mb-3" />
 <p className="text-emerald-400 font-medium">Tuyệt vời! Không phát hiện vấn đề nào.</p>
 </div>
 ) : (
 data.issues.map((issue, i) => <IssueRowV3 key={i} issue={issue} auditUrl={auditUrl} keyword={keyword} wpSettings={wpSettings} />)
 )}
 </div>
 </div>

 {/* CWV Detail */}
 {data.core_web_vitals.performance_score !== null && <CWVDetail data={data.core_web_vitals} />}
 </div>
 );
}

// ── IssueRow v3 with AI buttons ──────────────────────────────────────

function IssueRowV3({ issue, auditUrl, keyword, wpSettings }: { issue: AuditIssue; auditUrl: string; keyword: string; wpSettings: WPSettings }) {
 const [expanded, setExpanded] = useState(false);
 const [aiResult, setAiResult] = useState<any>(null);
 const [aiLoading, setAiLoading] = useState(false);
 const [applyLoading, setApplyLoading] = useState(false);
 const [applyResult, setApplyResult] = useState<{ success: boolean; message: string } | null>(null);
 const [copied, setCopied] = useState(false);

 const config = PRIORITY_CONFIG[issue.priority] || PRIORITY_CONFIG.warning;
 const Icon = config.icon;
 const layerLabel = LAYER_CONFIG[issue.layer]?.label || issue.layer;

 const getFixType = (): string => {
 const title = issue.title.toLowerCase();
 if (title.includes("title")) return "title";
 if (title.includes("meta") || title.includes("description")) return "meta_description";
 if (title.includes("heading") || title.includes("h1") || title.includes("h2")) return "headings";
 if (title.includes("alt") || title.includes("image") || title.includes("ảnh")) return "image_alt";
 if (title.includes("schema") || title.includes("structured")) return "schema_markup";
 if (title.includes("internal") || title.includes("link")) return "internal_links";
 if (title.includes("cwv") || title.includes("lcp") || title.includes("cls") || title.includes("web vital")) return "cwv";
 return FIX_TYPE_MAP[issue.layer] || "title";
 };

 const handleAIFix = async () => {
 setAiLoading(true);
 try {
 const fixType = getFixType();
 const res = await fetch(`${API_BASE}/api/v1/copilot/fix`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 fix_type: fixType,
 url: auditUrl,
 primary_keyword: keyword || null,
 current_title: issue.current_value || null,
 current_meta_desc: issue.current_value || null,
 page_type: "article",
 }),
 });
 const data = await res.json();
 setAiResult(data);
 setExpanded(true);
 } catch { setAiResult({ error: "Lỗi kết nối AI Co-Pilot" }); }
 finally { setAiLoading(false); }
 };

 // ⚡ Auto-Apply: AI fix → WordPress PATCH
 const handleAutoApply = async () => {
 if (!wpSettings.connected) {
 setApplyResult({ success: false, message: "Chưa kết nối WordPress. Mở Settings để cấu hình." });
 setExpanded(true);
 return;
 }
 setApplyLoading(true); setApplyResult(null);
 try {
 // Step 1: Generate AI fix first
 let fix = aiResult;
 if (!fix || fix.error) {
 const fixType = getFixType();
 const res = await fetch(`${API_BASE}/api/v1/copilot/fix`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ fix_type: fixType, url: auditUrl, primary_keyword: keyword || null, current_title: issue.current_value || null, current_meta_desc: issue.current_value || null, page_type: "article" }),
 });
 fix = await res.json();
 setAiResult(fix);
 }
 if (fix.error) { setApplyResult({ success: false, message: fix.error }); return; }

 // Step 2: Build auto-apply request
 const applyBody: any = {
 url: auditUrl,
 wp_site_url: wpSettings.site_url,
 wp_username: wpSettings.username,
 wp_app_password: wpSettings.app_password,
 wp_seo_plugin: wpSettings.seo_plugin,
 };

 if (fix.title_fix?.options?.[0]) {
 applyBody.fix_type = "seo_title_meta";
 applyBody.new_title = fix.title_fix.options[0].title;
 } else if (fix.meta_desc_fix?.options?.[0]) {
 applyBody.fix_type = "seo_title_meta";
 applyBody.new_meta_desc = fix.meta_desc_fix.options[0].description;
 } else if (fix.schema_fix?.schema_json_ld) {
 applyBody.fix_type = "schema";
 applyBody.schema_jsonld = fix.schema_fix.schema_json_ld;
 } else if (fix.heading_fix?.restructured?.length) {
 applyBody.fix_type = "content";
 applyBody.new_h1 = fix.heading_fix.restructured.find((h: any) => h.level === "h1")?.text;
 } else {
 setApplyResult({ success: false, message: "Loại fix này chưa hỗ trợ auto-apply. Vui lòng copy thủ công." });
 setExpanded(true);
 return;
 }

 // Step 3: Apply to WordPress
 const applyRes = await fetch(`${API_BASE}/api/v1/copilot/wp/apply-fix`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify(applyBody),
 });
 const applyData = await applyRes.json();

 if (applyData.success) {
 const time = new Date().toLocaleTimeString('vi-VN');
 setApplyResult({ success: true, message: `✅ Đã cập nhật thành công lúc ${time}` });
 } else {
 setApplyResult({ success: false, message: applyData.error || applyData.detail || "Lỗi không xác định" });
 }
 setExpanded(true);
 } catch (err: any) {
 setApplyResult({ success: false, message: err.message || "Lỗi kết nối WordPress" });
 } finally { setApplyLoading(false); }
 };

 const copyToClipboard = (text: string) => {
 navigator.clipboard.writeText(text);
 setCopied(true);
 setTimeout(() => setCopied(false), 2000);
 };

 return (
 <div className="px-4 py-3 hover:bg-white/[0.02] transition-colors">
 <div className="flex items-start gap-3">
 <div className={`mt-0.5 shrink-0 ${config.color}`}><Icon size={16} /></div>
 <div className="flex-1 min-w-0">
 <div className="flex items-center gap-2 mb-0.5">
 <span className={`text-xs px-2 py-0.5 rounded ${config.bg} ${config.color} font-medium`}>{config.label}</span>
 <span className="text-xs text-gray-600">{layerLabel}</span>
 </div>
 <p className="text-white text-sm font-medium">{issue.title}</p>
 <p className="text-gray-500 text-xs mt-0.5">{issue.description}</p>
 {/* Priority Action Tags v4.0 */}
 <div className="flex flex-wrap gap-1.5 mt-1.5">
 <span className={`text-[9px] px-1.5 py-0.5 rounded font-medium ${
 issue.priority === 'critical' ? 'bg-red-500/10 text-red-400' :
 issue.priority === 'warning' ? 'bg-amber-500/10 text-amber-400' :
 'bg-blue-500/10 text-blue-400'
 }`}>
 {issue.priority === 'critical' ? '🔴 Tác động: Cao' : issue.priority === 'warning' ? '🟠 Tác động: TB' : '🟡 Tác động: Thấp'}
 </span>
 <span className="text-[9px] px-1.5 py-0.5 rounded font-medium bg-gray-500/10 text-gray-400">
 🔧 Công sức: {issue.layer === 'crawlability' || issue.layer === 'schema' ? 'TB' : issue.layer === 'cwv' ? 'Cao' : 'Thấp'}
 </span>
 <span className="text-[9px] px-1.5 py-0.5 rounded font-medium bg-gray-500/10 text-gray-400">
 ⏱ ETA: {issue.priority === 'critical' ? '1-2h' : issue.priority === 'warning' ? '2-4h' : '30m'}
 </span>
 <span className={`text-[9px] px-1.5 py-0.5 rounded font-medium ${
 issue.layer === 'cwv' ? 'bg-gray-500/10 text-gray-400' : 'bg-emerald-500/10 text-emerald-400'
 }`}>
 {issue.layer === 'cwv' ? '🔧 Manual' : '⚡ Auto-fix'}
 </span>
 </div>
 </div>
 {/* 3 Action Buttons */}
 <div className="flex items-center gap-1.5 shrink-0">
 <button onClick={() => setExpanded(!expanded)} title="Chi tiết"
 className="p-1.5 rounded-lg text-gray-500 hover:text-cyan-400 hover:bg-cyan-500/10 transition-all">
 <Eye size={14} />
 </button>
 <button onClick={handleAIFix} disabled={aiLoading} title="AI Gợi ý"
 className="p-1.5 rounded-lg text-gray-500 hover:text-purple-400 hover:bg-purple-500/10 transition-all disabled:opacity-50">
 {aiLoading ? <Loader2 size={14} className="animate-spin" /> : <Bot size={14} />}
 </button>
 <button onClick={handleAutoApply} disabled={applyLoading || aiLoading} title={wpSettings.connected ? "AI Sửa Luôn → WordPress" : "Chưa kết nối WP"}
 className={`p-1.5 rounded-lg transition-all disabled:opacity-50 ${wpSettings.connected ? 'text-amber-400 hover:bg-amber-500/10' : 'text-gray-600 cursor-not-allowed'}`}>
 {applyLoading ? <Loader2 size={14} className="animate-spin" /> : <Zap size={14} />}
 </button>
 </div>
 </div>

 {/* Expanded Detail */}
 {expanded && (
 <div className="mt-3 ml-7 space-y-3">
 {/* Issue Detail */}
 <div className="p-3 bg-[#111315] rounded-lg border border-gray-800/60 text-xs space-y-2">
 {issue.current_value && <div className="flex gap-2"><span className="text-gray-500 shrink-0">Hiện tại:</span><span className="text-red-400">{issue.current_value}</span></div>}
 {issue.expected_value && <div className="flex gap-2"><span className="text-gray-500 shrink-0">Khuyến nghị:</span><span className="text-emerald-400">{issue.expected_value}</span></div>}
 <div className="flex gap-2"><span className="text-gray-500 shrink-0">Hành động:</span><span className="text-cyan-400">{issue.action_item}</span></div>
 </div>

 {/* AI Co-Pilot Results */}
 {aiResult && !aiResult.error && <AIFixDisplay result={aiResult} onCopy={copyToClipboard} copied={copied} />}
 {aiResult?.error && <p className="text-red-400 text-xs p-3 bg-red-500/5 rounded-lg">{aiResult.error}</p>}

 {/* Auto-Apply Result Toast */}
 {applyResult && (
 <div className={`mt-2 p-3 rounded-lg text-xs flex items-center gap-2 ${applyResult.success ? 'bg-emerald-500/10 border border-emerald-500/20 text-emerald-400' : 'bg-red-500/10 border border-red-500/20 text-red-400'}`}>
 {applyResult.success ? <Check size={14} /> : <AlertCircle size={14} />}
 {applyResult.message}
 </div>
 )}
 </div>
 )}
 </div>
 );
}

// ── AI Fix Display ───────────────────────────────────────────────────

function AIFixDisplay({ result, onCopy, copied }: { result: any; onCopy: (t: string) => void; copied: boolean }) {
 return (
 <div className="p-4 bg-purple-500/5 border border-purple-500/20 rounded-xl space-y-3">
 <div className="flex items-center gap-2 text-xs">
 <Sparkles size={14} className="text-purple-400" />
 <span className="text-purple-400 font-bold">AI Co-Pilot Fix</span>
 {result.score_delta > 0 && (
 <span
 className="ml-auto text-emerald-400 font-bold"
 title={result.is_typical_estimate === false
 ? "Dự đoán tính riêng cho trang này"
 : "Mức cải thiện điển hình của loại fix này trên nhiều trang, không phải số đo riêng cho trang này"}
 >
 +{result.score_delta}đ {result.is_typical_estimate === false ? "dự đoán" : "(mức cải thiện điển hình)"}
 </span>
 )}
 </div>

 {/* Title Fix */}
 {result.title_fix && (
 <div className="space-y-2">
 <p className="text-gray-400 text-xs">{result.title_fix.explanation}</p>
 {result.title_fix.options.map((opt: any, i: number) => (
 <div key={i} className="flex items-center gap-2 p-2 bg-[#111315] rounded-lg border border-gray-800/60">
 <span className="text-[10px] text-gray-500 shrink-0 w-24">{opt.label}</span>
 <span className="text-emerald-300 text-sm flex-1 font-medium">{opt.title}</span>
 <span className={`text-[10px] px-1.5 py-0.5 rounded ${opt.is_valid_length ? "bg-emerald-500/10 text-emerald-400" : "bg-red-500/10 text-red-400"}`}>{opt.char_count} ký tự</span>
 <button onClick={() => onCopy(opt.title)} className="p-1 hover:bg-gray-700 rounded transition-all">
 <Copy size={12} className={copied ? "text-emerald-400" : "text-gray-500"} />
 </button>
 </div>
 ))}
 </div>
 )}

 {/* Meta Desc Fix */}
 {result.meta_desc_fix && (
 <div className="space-y-2">
 <p className="text-gray-400 text-xs">{result.meta_desc_fix.explanation}</p>
 {result.meta_desc_fix.options.map((opt: any, i: number) => (
 <div key={i} className="p-2 bg-[#111315] rounded-lg border border-gray-800/60">
 <div className="flex items-center justify-between mb-1">
 <span className="text-[10px] text-gray-500">{opt.label}</span>
 <span className={`text-[10px] px-1.5 py-0.5 rounded ${opt.is_valid_length ? "bg-emerald-500/10 text-emerald-400" : "bg-red-500/10 text-red-400"}`}>{opt.char_count} ký tự</span>
 </div>
 <div className="flex items-start gap-2">
 <p className="text-emerald-300 text-xs flex-1">{opt.description}</p>
 <button onClick={() => onCopy(opt.description)} className="p-1 hover:bg-gray-700 rounded transition-all shrink-0"><Copy size={12} className="text-gray-500" /></button>
 </div>
 </div>
 ))}
 </div>
 )}

 {/* Heading Fix */}
 {result.heading_fix && (
 <div className="space-y-2">
 <p className="text-gray-400 text-xs">{result.heading_fix.explanation}</p>
 <div className="p-3 bg-[#111315] rounded-lg border border-gray-800/60 space-y-1">
 {result.heading_fix.restructured.map((h: any, i: number) => (
 <div key={i} className="flex items-center gap-2">
 <span className={`text-[10px] font-mono text-gray-600 w-6 ${h.level === "h1" ? "text-amber-400" : ""}`}>{h.level}</span>
 <span className={`text-sm ${h.level === "h1" ? "text-white font-bold" : "text-gray-300"}`} style={{ marginLeft: `${(parseInt(h.level[1]) - 1) * 16}px` }}>{h.text}</span>
 </div>
 ))}
 </div>
 </div>
 )}

 {/* Schema Fix */}
 {result.schema_fix && (
 <div className="space-y-2">
 <p className="text-gray-400 text-xs">{result.schema_fix.explanation}</p>
 <div className="relative">
 <pre className="p-3 bg-[#111315] rounded-lg border border-gray-800/60 text-xs text-emerald-300 overflow-x-auto max-h-48 whitespace-pre-wrap font-mono">
 {result.schema_fix.schema_json_ld}
 </pre>
 <button onClick={() => onCopy(result.schema_fix.schema_json_ld)} className="absolute top-2 right-2 p-1.5 bg-gray-800 hover:bg-gray-700 rounded-lg transition-all">
 <Copy size={12} className="text-gray-400" />
 </button>
 </div>
 {result.schema_fix.faq_schema && (
 <div className="relative">
 <p className="text-[10px] text-gray-500 mb-1">FAQ Schema:</p>
 <pre className="p-3 bg-[#111315] rounded-lg border border-gray-800/60 text-xs text-cyan-300 overflow-x-auto max-h-36 whitespace-pre-wrap font-mono">{result.schema_fix.faq_schema}</pre>
 </div>
 )}
 </div>
 )}

 {/* Alt Text Fix */}
 {result.alt_text_fix && result.alt_text_fix.suggestions.length > 0 && (
 <div className="space-y-2">
 <p className="text-gray-400 text-xs">{result.alt_text_fix.explanation}</p>
 <div className="overflow-x-auto">
 <table className="w-full text-xs">
 <thead><tr className="text-gray-500 border-b border-gray-800">
 <th className="text-left py-1 px-2">File</th>
 <th className="text-left py-1 px-2">Alt Text Đề Xuất</th>
 <th className="w-8"></th>
 </tr></thead>
 <tbody>{result.alt_text_fix.suggestions.map((s: any, i: number) => (
 <tr key={i} className="border-b border-gray-800/30">
 <td className="py-1.5 px-2 text-gray-400 font-mono">{s.filename}</td>
 <td className="py-1.5 px-2 text-emerald-300">{s.suggested_alt}</td>
 <td><button onClick={() => onCopy(s.suggested_alt)} className="p-1 hover:bg-gray-700 rounded"><Copy size={10} className="text-gray-500" /></button></td>
 </tr>
 ))}</tbody>
 </table>
 </div>
 </div>
 )}

 {/* Internal Links Fix */}
 {result.internal_link_fix && result.internal_link_fix.suggestions.length > 0 && (
 <div className="space-y-2">
 <p className="text-gray-400 text-xs">{result.internal_link_fix.explanation}</p>
 <div className="overflow-x-auto">
 <table className="w-full text-xs">
 <thead><tr className="text-gray-500 border-b border-gray-800">
 <th className="text-left py-1 px-2">Anchor Text</th>
 <th className="text-left py-1 px-2">URL Đích</th>
 <th className="text-left py-1 px-2">Vị trí</th>
 </tr></thead>
 <tbody>{result.internal_link_fix.suggestions.map((s: any, i: number) => (
 <tr key={i} className="border-b border-gray-800/30">
 <td className="py-1.5 px-2 text-amber-300 font-medium">{s.anchor_text}</td>
 <td className="py-1.5 px-2 text-cyan-400 font-mono">{s.target_url}</td>
 <td className="py-1.5 px-2 text-gray-400">{s.placement}</td>
 </tr>
 ))}</tbody>
 </table>
 </div>
 </div>
 )}

 {/* CWV Fix */}
 {result.cwv_fix && result.cwv_fix.fixes.length > 0 && (
 <div className="space-y-2">
 <p className="text-gray-400 text-xs">{result.cwv_fix.explanation}</p>
 {result.cwv_fix.fixes.map((f: any, i: number) => {
 const prioColors: Record<string, string> = { critical: "text-red-400 bg-red-500/10", high: "text-orange-400 bg-orange-500/10", medium: "text-amber-400 bg-amber-500/10", low: "text-gray-400 bg-gray-500/10" };
 const pc = prioColors[f.priority] || prioColors.medium;
 return (
 <div key={i} className="p-2 bg-[#111315] rounded-lg border border-gray-800/60">
 <div className="flex items-center gap-2 mb-1">
 <span className={`text-[10px] px-1.5 py-0.5 rounded font-bold ${pc}`}>{f.priority.toUpperCase()}</span>
 <span className="text-white text-xs font-medium">{f.title}</span>
 <span className="ml-auto text-[10px] text-gray-500">Impact: {f.impact} | Effort: {f.effort}</span>
 </div>
 <p className="text-gray-400 text-xs">{f.description}</p>
 {f.code_snippet && <pre className="mt-1 p-2 bg-gray-900 rounded text-[10px] text-cyan-300 font-mono overflow-x-auto">{f.code_snippet}</pre>}
 </div>
 );
 })}
 </div>
 )}
 </div>
 );
}

// ── Sub Components ───────────────────────────────────────────────────

function StatBadge({ count, label, color }: { count: number; label: string; color: "red" | "amber" | "blue" }) {
 const colors = { red: "bg-red-500/10 text-red-400 border-red-500/30", amber: "bg-amber-500/10 text-amber-400 border-amber-500/30", blue: "bg-blue-500/10 text-blue-400 border-blue-500/30" };
 return <span className={`px-3 py-1 rounded-full border text-xs font-medium ${colors[color]}`}>{count} {label}</span>;
}

function CWVDetail({ data }: { data: URLAuditResponse["core_web_vitals"] }) {
 const metrics = [
 { label: "LCP", full: "Largest Contentful Paint", value: data.lcp_seconds != null ? `${data.lcp_seconds}s` : "N/A", status: data.lcp_status, threshold: "< 2.5s" },
 { label: "CLS", full: "Cumulative Layout Shift", value: data.cls_score != null ? `${data.cls_score}` : "N/A", status: data.cls_status, threshold: "< 0.1" },
 { label: "INP", full: "Interaction to Next Paint", value: data.inp_ms != null ? `${data.inp_ms}ms` : "N/A", status: data.inp_status, threshold: "< 200ms" },
 ];
 const statusColor = (s: string) => s === "good" ? "text-emerald-400" : s === "needs_improvement" ? "text-amber-400" : s === "poor" ? "text-red-400" : "text-gray-500";

 return (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <h3 className="text-white font-bold mb-4 flex items-center gap-2">
 <Gauge size={18} className="text-cyan-400" />Core Web Vitals
 {data.performance_score != null && <span className="text-gray-500 font-normal text-sm ml-auto">Performance: <span className="text-white font-bold">{data.performance_score}/100</span></span>}
 </h3>
 <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
 {metrics.map((m) => (
 <div key={m.label} className="bg-[#111315] rounded-lg p-4 border border-gray-800/60">
 <div className="flex items-center justify-between mb-2">
 <span className="text-gray-400 text-xs font-medium">{m.full}</span>
 <span className={`text-xs font-bold uppercase ${statusColor(m.status)}`}>{m.status === "good" ? "Tốt" : m.status === "needs_improvement" ? "Cần CL" : m.status === "poor" ? "Kém" : "N/A"}</span>
 </div>
 <div className={`text-2xl font-bold ${statusColor(m.status)}`}>{m.value}</div>
 <div className="text-gray-600 text-xs mt-1">Ngưỡng: {m.threshold}</div>
 </div>
 ))}
 </div>
 <div className="-mx-5 -mb-5 mt-4">
 <MetricLegend keys={["cwv_lcp", "cwv_inp", "cwv_cls"]} label="Ba chỉ số này nghĩa là gì?" />
 </div>
 </div>
 );
}

// ── WordPress Settings Panel ─────────────────────────────────────────

function WPSettingsPanel({ settings, onUpdate }: { settings: WPSettings; onUpdate: (s: WPSettings) => void }) {
 const [testing, setTesting] = useState(false);
 const [testResult, setTestResult] = useState<{ connected: boolean; user?: string; error?: string } | null>(null);

 const update = (field: keyof WPSettings, value: string | boolean) => {
 onUpdate({ ...settings, [field]: value });
 };

 const testConnection = async () => {
 setTesting(true); setTestResult(null);
 try {
 const res = await fetch(`${API_BASE}/api/v1/copilot/wp/test-connection`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 site_url: settings.site_url,
 username: settings.username,
 app_password: settings.app_password,
 seo_plugin: settings.seo_plugin,
 }),
 });
 const data = await res.json();
 setTestResult(data);
 onUpdate({ ...settings, connected: data.connected });
 } catch { setTestResult({ connected: false, error: "Lỗi kết nối server" }); }
 finally { setTesting(false); }
 };

 return (
 <div className="p-4 pt-0 border-t border-gray-800 space-y-4">
 <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1">WordPress Site URL</label>
 <input type="url" value={settings.site_url} onChange={(e) => update("site_url", e.target.value)} placeholder="https://your-domain.vn"
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-white text-sm placeholder:text-gray-600 focus:border-emerald-500/50 focus:outline-none transition-all" />
 </div>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1">Username</label>
 <input type="text" value={settings.username} onChange={(e) => update("username", e.target.value)} placeholder="admin"
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-white text-sm placeholder:text-gray-600 focus:border-emerald-500/50 focus:outline-none transition-all" />
 </div>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1">Application Password</label>
 <input type="password" value={settings.app_password} onChange={(e) => update("app_password", e.target.value)} placeholder="xxxx xxxx xxxx xxxx xxxx xxxx"
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-white text-sm placeholder:text-gray-600 focus:border-emerald-500/50 focus:outline-none transition-all" />
 <p className="text-gray-600 text-[10px] mt-1">WP Admin → Users → Profile → Application Passwords</p>
 </div>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1">SEO Plugin</label>
 <select value={settings.seo_plugin} onChange={(e) => update("seo_plugin", e.target.value)}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-white text-sm focus:border-emerald-500/50 focus:outline-none transition-all">
 <option value="yoast">Yoast SEO</option>
 <option value="rankmath">Rank Math</option>
 </select>
 </div>
 </div>

 <div className="flex items-center gap-3">
 <button onClick={testConnection} disabled={testing || !settings.site_url || !settings.username || !settings.app_password}
 className="bg-purple-500/10 text-purple-400 border border-purple-500/30 hover:bg-purple-500/20 disabled:opacity-40 px-4 py-2 rounded-lg text-sm font-medium transition-all flex items-center gap-2">
 {testing ? <Loader2 size={14} className="animate-spin" /> : <Plug size={14} />}
 Test Connection
 </button>

 {testResult && (
 <div className={`flex items-center gap-2 text-xs ${testResult.connected ? 'text-emerald-400' : 'text-red-400'}`}>
 {testResult.connected ? <Check size={14} /> : <AlertCircle size={14} />}
 {testResult.connected ? `✅ Kết nối thành công (${testResult.user})` : `❌ ${testResult.error}`}
 </div>
 )}
 </div>

 <div className="bg-amber-500/5 border border-amber-500/20 rounded-lg p-3">
 <p className="text-amber-400 text-[10px] font-medium mb-1">⚠️ Safety Guards</p>
 <ul className="text-gray-400 text-[10px] space-y-0.5">
 <li>📸 Snapshot nội dung gốc trước khi sửa (hỗ trợ Undo)</li>
 <li>👁️ Preview diff trước/sau khi bấm &quot;Xác nhận&quot;</li>
 <li>🔒 Rate limit: tối đa 10 auto-fix/phút</li>
 <li>🔑 Application Password — an toàn hơn username/password thường</li>
 </ul>
 </div>
 </div>
 );
}
