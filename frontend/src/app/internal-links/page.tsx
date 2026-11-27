"use client";

import React, { useState, useEffect, useCallback, useRef, Suspense } from "react";
import { useSearchParams } from "next/navigation";
import {
 Link2, Globe, ArrowRight, CheckCircle, XCircle, Loader2,
 Search, RefreshCw, ChevronLeft, ChevronRight, Target, Zap,
 ExternalLink, FileText, TrendingUp, Filter, AlertTriangle,
 Tag, Info,
} from "lucide-react";
import { toast } from "sonner";
import { WorkspaceSwitcher } from "@/components/WorkspaceSwitcher";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

type Opportunity = {
 id: number;
 workspace_id: number;
 target_url: string;
 target_keyword: string | null;
 source_url: string;
 source_title: string | null;
 anchor_text: string | null;
 context_sentence: string | null;
 relevance_score: number;
 status: string;
 category_match: boolean | null;
 apply_note: string | null;
 wp_post_id: number | null;
 created_at: string;
};

type SummaryData = {
 pending: number; approved: number; applied: number; rejected: number; total: number;
};

type PageResult = { page: string; found: number; already?: number; error?: string | null };

type RepairArticle = {
 slug: string; title: string; url: string; links: number;
 targets: { old: string; new: string }[];
};
type RepairProgress = {
 status: string; done?: number; total?: number; links_fixed?: number;
 current?: string; articles_changed?: number; failed?: number;
 error?: string | null;
 results?: { slug: string; ok: boolean; fixed?: number; error?: string; note?: string }[];
};
type RepairScan = {
 articles: RepairArticle[];
 articles_scanned: number;
 fixable_links: number;
 unfixable_links: number;
 unfixable_urls: { url: string; status: number; occurrences: number }[];
};

type ScanProgress = {
 status: string;
 step?: number;
 total_steps?: number;
 pct?: number;
 current_page?: string;
 found_so_far?: number;
 page_results?: PageResult[];
 scan_error?: string | null;
 duplicates_removed?: number;
};

function InternalLinksContent() {
 const [workspaces, setWorkspaces] = useState<any[]>([]);
 const [selectedWs, setSelectedWs] = useState(0);
 const [opportunities, setOpportunities] = useState<Opportunity[]>([]);
 const [summary, setSummary] = useState<SummaryData | null>(null);
 const [pagination, setPagination] = useState({ page: 1, total: 0, total_pages: 0 });
 const [filter, setFilter] = useState<string>("pending");
 const [loading, setLoading] = useState(false);
 const [discovering, setDiscovering] = useState(false);
 const [targetUrl, setTargetUrl] = useState("");
 const [applyingId, setApplyingId] = useState<number | null>(null);
 const [scanProgress, setScanProgress] = useState<ScanProgress | null>(null);
 // Kept after the scan ends: stop() clears scanProgress, and the reason a
 // page produced nothing is the whole point of running the scan.
 const [scanReport, setScanReport] = useState<ScanProgress | null>(null);
 // Sửa link nội bộ hỏng — luôn là 2 bước: xem trước (không ghi) rồi mới áp dụng.
 const [repair, setRepair] = useState<RepairScan | null>(null);
 const [repairBusy, setRepairBusy] = useState<"" | "scan" | "apply">("");
 const [repairPicked, setRepairPicked] = useState<Set<string>>(new Set());
 const [repairDone, setRepairDone] = useState<string | null>(null);
 const [repairProgress, setRepairProgress] = useState<RepairProgress | null>(null);
 const repairPollRef = useRef<ReturnType<typeof setInterval> | null>(null);
 const progressRef = useRef<ReturnType<typeof setInterval> | null>(null);
 const [fromAudit, setFromAudit] = useState(false);
 const [targetScanMsg, setTargetScanMsg] = useState<{type: "success" | "error" | "info", text: string} | null>(null);
 // Dòng vừa gắn link xong: "ok" = sáng viền xanh cho người dùng kịp thấy,
 // "fade" = mờ dần rồi biến mất. Trước đây gắn xong là danh sách tải lại
 // ngay, dòng biến mất không kèn không trống nên không ai biết đã gắn chưa.
 const [flashRow, setFlashRow] = useState<Record<number, "ok" | "fade">>({});

 // Read target_url from query params (from Bơm Link)
 const searchParams = useSearchParams();
 useEffect(() => {
 const urlParam = searchParams.get("target_url");
 if (urlParam) {
 setTargetUrl(urlParam);
 setFromAudit(true);
 }
 }, [searchParams]);

 useEffect(() => {
 fetch(`${API}/api/v1/workspaces/`)
 .then(r => r.json())
 .then(d => {
 const ws = d.workspaces || [];
 setWorkspaces(ws);
 if (ws.length > 0 && selectedWs === 0) setSelectedWs(ws[0].id);
 })
 .catch(() => {});
 }, []);

 useEffect(() => {
 if (selectedWs) loadOpportunities(1);
 }, [selectedWs, filter]);

 // Cleanup progress polling on unmount
 useEffect(() => {
 return () => {
 if (progressRef.current) clearInterval(progressRef.current);
 };
 }, []);

 const loadOpportunities = useCallback(async (page = 1, silent = false) => {
 if (!selectedWs) return;
 if (!silent) setLoading(true);
 try {
 const params = new URLSearchParams({ page: String(page), per_page: "20" });
 if (filter !== "all") params.set("status", filter);
 const res = await fetch(`${API}/api/v1/internal-links/list/${selectedWs}?${params}`);
 if (!res.ok) throw new Error(`HTTP ${res.status}`);
 const data = await res.json();
 setOpportunities(data.opportunities || []);
 setSummary(data.summary || null);
 setPagination(data.pagination || { page: 1, total: 0, total_pages: 0 });
 } catch (e: any) {
 setTargetScanMsg({ type: "error", text: `Không tải được danh sách liên kết: ${e.message || e}` });
 } finally { setLoading(false); }
 }, [selectedWs, filter]);

 // ── Progress polling ──
 const startProgressPoll = useCallback(() => {
 if (progressRef.current) clearInterval(progressRef.current);
 // A silently-swallowed poll error used to leave `discovering` true forever,
 // so the spinner span. Give up after a few consecutive failures and say so.
 let consecutiveFailures = 0;
 progressRef.current = setInterval(async () => {
 const stop = () => {
 clearInterval(progressRef.current!);
 progressRef.current = null;
 setScanProgress(null);
 setDiscovering(false);
 };
 try {
 const res = await fetch(`${API}/api/v1/internal-links/scan-progress/${selectedWs}`);
 if (!res.ok) throw new Error(`HTTP ${res.status}`);
 consecutiveFailures = 0;
 const prog: ScanProgress = await res.json();
 setScanProgress(prog);
 if (prog.status === "completed" || prog.status === "idle") {
 if (prog.status === "completed") setScanReport(prog);
 stop();
 loadOpportunities(1);
 }
 } catch (e: any) {
 if (++consecutiveFailures >= 5) {
 stop();
 setTargetScanMsg({ type: "error", text: `Mất kết nối khi theo dõi tiến độ quét: ${e.message || e}` });
 }
 }
 }, 2000);
 }, [selectedWs, loadOpportunities]);

 const handleDiscoverAll = async () => {
 if (!selectedWs || discovering) return;
 setDiscovering(true);
 setScanReport(null);
 setScanProgress({ status: "starting", pct: 0 });
 startProgressPoll();
 try {
 await fetch(`${API}/api/v1/internal-links/discover-all/${selectedWs}`, { method: "POST" });
 // Polling will detect completion automatically
 } catch {
 setDiscovering(false);
 setScanProgress(null);
 }
 };

 const handleDiscoverTarget = async () => {
 if (!selectedWs || !targetUrl || discovering) return;
 setDiscovering(true);
 setTargetScanMsg({ type: "info", text: "Đang phân tích nội dung trang..." });
 try {
 const res = await fetch(`${API}/api/v1/internal-links/discover`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ workspace_id: selectedWs, target_url: targetUrl }),
 });
 const data = await res.json();
 if (!res.ok) throw new Error(data.detail || "Scan failed");
 
 setTargetUrl("");
 setTargetScanMsg({ type: "success", text: `Đã tìm thấy ${data.opportunities_found || 0} cơ hội chèn link!` });
 setTimeout(() => setTargetScanMsg(null), 5000);
 loadOpportunities(1);
 } catch (err: any) {
 setTargetScanMsg({ type: "error", text: err.message || "Lỗi quét. Vui lòng thử lại." });
 setTimeout(() => setTargetScanMsg(null), 5000);
 } finally { setDiscovering(false); }
 };

 const handleRepairScan = async () => {
 if (!selectedWs || repairBusy) return;
 setRepairBusy("scan"); setRepairDone(null);
 try {
 const res = await fetch(`${API}/api/v1/internal-links/link-repair/scan/${selectedWs}`, { method: "POST" });
 const data = await res.json();
 if (!res.ok) throw new Error(data.detail || "Quét thất bại");
 setRepair(data);
 setRepairPicked(new Set(data.articles.map((a: RepairArticle) => a.slug)));
 } catch (e: any) {
 setTargetScanMsg({ type: "error", text: e.message || "Không quét được link hỏng." });
 setTimeout(() => setTargetScanMsg(null), 6000);
 } finally { setRepairBusy(""); }
 };

 // Ghi 300 bài mất vài phút nên chạy nền — giao diện lấy tiến trình bằng polling.
 const startRepairPoll = useCallback(() => {
 if (repairPollRef.current) clearInterval(repairPollRef.current);
 repairPollRef.current = setInterval(async () => {
 try {
 const res = await fetch(`${API}/api/v1/internal-links/link-repair/progress/${selectedWs}`);
 const p: RepairProgress = await res.json();
 setRepairProgress(p);
 if (p.status === "done" || p.status === "idle") {
 clearInterval(repairPollRef.current!); repairPollRef.current = null;
 setRepairBusy("");
 if (p.error) {
 setTargetScanMsg({ type: "error", text: p.error });
 } else {
 setRepairDone(`Đã sửa ${p.links_fixed ?? 0} link trong ${p.articles_changed ?? 0} bài.` +
 ((p.failed ?? 0) > 0 ? ` ${p.failed} bài không sửa được.` : ""));
 setRepair(null); setRepairPicked(new Set());
 }
 }
 } catch { /* thử lại ở nhịp sau */ }
 }, 2000);
 }, [selectedWs]);

 const handleRepairApply = async () => {
 if (!selectedWs || repairBusy || repairPicked.size === 0) return;
 const n = repairPicked.size;
 if (!confirm(`Sẽ sửa link hỏng trong ${n} bài viết ĐANG CHẠY trên website.\n\nChỉ phần href của link hỏng bị thay, nội dung còn lại giữ nguyên.\n\nTiếp tục?`)) return;
 setRepairBusy("apply"); setRepairDone(null); setRepairProgress(null);
 try {
 const res = await fetch(`${API}/api/v1/internal-links/link-repair/apply/${selectedWs}`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ slugs: Array.from(repairPicked) }),
 });
 const data = await res.json();
 if (!res.ok) throw new Error(data.detail || "Áp dụng thất bại");
 startRepairPoll();
 } catch (e: any) {
 setRepairBusy("");
 setTargetScanMsg({ type: "error", text: e.message || "Không áp dụng được." });
 setTimeout(() => setTargetScanMsg(null), 6000);
 }
 };

 // ── 1-Click Approve & Apply ──
 const handleApproveApply = async (id: number) => {
 const opp = opportunities.find(o => o.id === id);
 setApplyingId(id);
 try {
 const res = await fetch(`${API}/api/v1/internal-links/approve-apply/${id}`, { method: "POST" });
 const result = await res.json();
 // Only the real success path returns status:"applied" — every failure
 // path (missing WP creds, post not found, spam-check block, etc) returns
 // success:false with no status field, so `result.status || "approved"`
 // used to show a fake "approved" state even when nothing was applied.
 setOpportunities(prev => prev.map(o =>
 o.id === id ? { ...o, status: result.success ? (result.status || "applied") : o.status, apply_note: result.apply_note || result.error || null } : o
 ));

 if (!result.success) {
 const msg = result.error || "Áp dụng thất bại.";
 // Băng thông báo cũ nằm trong thẻ ở ĐẦU trang — bấm ở dòng thứ 20 thì
 // không nhìn thấy. Toast nổi ở góc màn hình nên luôn thấy.
 toast.error(msg, { duration: 8000 });
 setTargetScanMsg({ type: "error", text: msg });
 setTimeout(() => setTargetScanMsg(null), 5000);
 loadOpportunities(pagination.page);
 setApplyingId(null);
 return;
 }

 // ── Gắn thành công ──
 const nguon = opp?.source_title || opp?.source_url || `gợi ý #${id}`;
 toast.success(`Đã gắn link vào "${nguon}"`, {
 description: result.apply_note
 || `anchor "${opp?.anchor_text || ""}" → ${opp?.target_url || ""}`,
 duration: 7000,
 action: opp?.source_url
 ? { label: "Xem bài", onClick: () => window.open(opp.source_url, "_blank", "noopener") }
 : undefined,
 });

 // Sáng viền xanh ~1,8s cho người dùng kịp nhìn, rồi mờ dần và biến mất.
 setFlashRow(f => ({ ...f, [id]: "ok" }));
 setTimeout(() => setFlashRow(f => ({ ...f, [id]: "fade" })), 1800);
 setTimeout(() => {
 // Bỏ dòng khỏi danh sách tại chỗ rồi mới đồng bộ lại — tải lại im lặng
 // để không dựng khung xương làm chớp cả trang giữa chừng.
 setOpportunities(prev => prev.filter(o => o.id !== id));
 setFlashRow(f => { const n = { ...f }; delete n[id]; return n; });
 loadOpportunities(pagination.page, true);
 }, 2500);
 } catch (e: any) {
 const msg = `Áp dụng thất bại: ${e.message || e}`;
 toast.error(msg, { duration: 8000 });
 setTargetScanMsg({ type: "error", text: msg });
 setTimeout(() => setTargetScanMsg(null), 5000);
 loadOpportunities(pagination.page);
 } finally { setApplyingId(null); }
 };

 const handleUpdateStatus = async (id: number, status: string) => {
 const opp = opportunities.find(o => o.id === id);
 const nguon = opp?.source_title || opp?.source_url || `gợi ý #${id}`;
 try {
 const r = await fetch(`${API}/api/v1/internal-links/update/${id}?status=${status}`, { method: "POST" });
 if (!r.ok) throw new Error(`HTTP ${r.status}`);
 toast.success(
 status === "approved" ? `Đã duyệt "${nguon}" — chưa gắn link vào bài`
 : status === "rejected" ? `Đã bỏ qua "${nguon}"`
 : `Đã đổi trạng thái "${nguon}"`,
 { duration: 4000 },
 );
 // Dòng rời khỏi bộ lọc hiện tại — cho nó mờ dần thay vì biến mất đột ngột.
 setFlashRow(f => ({ ...f, [id]: "fade" }));
 setTimeout(() => {
 setOpportunities(prev => prev.filter(o => o.id !== id));
 setFlashRow(f => { const n = { ...f }; delete n[id]; return n; });
 loadOpportunities(pagination.page, true);
 }, 700);
 } catch (e: any) {
 const msg = `Không đổi được trạng thái: ${e.message || e}`;
 toast.error(msg, { duration: 8000 });
 setTargetScanMsg({ type: "error", text: msg });
 setTimeout(() => setTargetScanMsg(null), 5000);
 }
 };

 // ── Render apply_note badge ──
 const renderApplyNote = (note: string | null) => {
 if (!note) return null;
 let color = "gray";
 let Icon = Info;
 if (note.startsWith("✅")) { color = "emerald"; Icon = CheckCircle; }
 else if (note.startsWith("⚠️")) { color = "amber"; Icon = AlertTriangle; }
 else if (note.startsWith("❌")) { color = "red"; Icon = XCircle; }
 return (
 <div className={`mt-2 flex items-start gap-1.5 text-[11px] text-${color}-400 bg-${color}-500/5 border border-${color}-500/10 rounded-lg px-3 py-1.5`}>
 <Icon size={12} className="shrink-0 mt-0.5" />
 <span>{note}</span>
 </div>
 );
 };

 return (
 <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-3 md:p-6">
 {/* Header */}
 <div className="flex items-start justify-between mb-6">
 <div>
 <h1 className="text-xl md:text-2xl font-bold text-white flex items-center gap-3">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-indigo-500 to-purple-500 flex items-center justify-center">
 <Link2 className="text-white" size={22} />
 </div>
 Internal Link Automation
 <span className="text-[10px] bg-indigo-500/10 text-indigo-400 px-2 py-0.5 rounded-full font-semibold">v2.0</span>
 </h1>
 <p className="text-gray-500 mt-1.5 text-sm">
 Tự động tìm cơ hội chèn Internal Link — 4 lớp bảo vệ ngữ cảnh + Anti-spam
 </p>
 </div>
 <WorkspaceSwitcher value={selectedWs} onChange={setSelectedWs} />
 </div>

 {/* Banner: From SEO Audit */}
 {fromAudit && targetUrl && (
 <div className="mb-4 p-3 bg-gradient-to-r from-violet-500/10 to-fuchsia-500/10 border border-violet-500/20 rounded-xl flex items-center gap-3">
 <span className="text-lg">🎯</span>
 <div className="flex-1">
 <p className="text-sm text-white font-medium">Đang tìm cơ hội chèn link cho URL từ SEO Audit</p>
 <p className="text-xs text-violet-400 truncate">{targetUrl}</p>
 </div>
 <button onClick={() => { setFromAudit(false); setTargetUrl(""); }}
 className="text-gray-500 hover:text-white text-xs px-2 py-1 rounded-md border border-gray-700 hover:border-gray-600 transition-all">
 ✕ Bỏ qua
 </button>
 </div>
 )}

 {/* Discovery Actions */}
 <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-5">
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
 <h3 className="text-white text-sm font-bold mb-2 flex items-center gap-2">
 <Zap size={16} className="text-indigo-400" /> Quét toàn bộ Site
 </h3>
 <p className="text-gray-500 text-xs mb-3">Phân tích Top 10 pages (GSC) và tìm link opportunities trên toàn bộ WordPress.</p>

 {/* Progress Bar */}
 {discovering && scanProgress && scanProgress.status === "running" ? (
 <div className="space-y-2">
 <div className="flex items-center justify-between text-xs">
 <span className="text-indigo-400 flex items-center gap-1">
 <Loader2 size={12} className="animate-spin" />
 Step {scanProgress.step}/{scanProgress.total_steps}
 </span>
 <span className="text-white font-bold">{scanProgress.pct}%</span>
 </div>
 <div className="w-full bg-gray-800 rounded-full h-2 overflow-hidden">
 <div
 className="h-full bg-gradient-to-r from-indigo-500 to-purple-500 rounded-full transition-all duration-500"
 style={{ width: `${scanProgress.pct || 0}%` }}
 />
 </div>
 <p className="text-[10px] text-gray-500 truncate">
 📄 {scanProgress.current_page} — Đã tìm thấy {scanProgress.found_so_far} cơ hội
 </p>
 </div>
 ) : (
 <button onClick={handleDiscoverAll} disabled={discovering}
 className="bg-gradient-to-r from-indigo-500 to-purple-500 hover:from-indigo-400 hover:to-purple-400 disabled:from-gray-700 disabled:to-gray-700 text-white disabled:text-gray-500 font-bold py-2 px-4 rounded-lg text-sm transition-all flex items-center gap-2">
 {discovering ? <><Loader2 size={16} className="animate-spin" />Đang khởi tạo...</>
 : <><Search size={16} />Quét Toàn Bộ</>}
 </button>
 )}

 {/* Kết quả lần quét vừa rồi — trước đây quét xong ra 0 mà không nói lý do */}
 {!discovering && scanReport && (
 <div className="mt-3 border border-gray-800 rounded-lg overflow-hidden">
 <div className="px-3 py-2 bg-black/30 flex items-center justify-between">
 <span className="text-xs text-gray-300 font-semibold">
 Kết quả quét: {scanReport.found_so_far ?? 0} cơ hội
 {typeof scanReport.total_steps === "number" && ` / ${scanReport.total_steps} trang`}
 </span>
 <button onClick={() => setScanReport(null)}
 className="text-[10px] text-gray-600 hover:text-gray-400">Ẩn</button>
 </div>

 {scanReport.scan_error && (
 <p className="px-3 py-2 text-[11px] text-amber-400 bg-amber-500/5">{scanReport.scan_error}</p>
 )}

 {(scanReport.duplicates_removed ?? 0) > 0 && (
 <p className="px-3 py-2 text-[11px] text-gray-400 bg-black/20">
 🧹 Đã dọn {scanReport.duplicates_removed} gợi ý trùng còn sót từ các lần quét trước.
 </p>
 )}

 {(scanReport.page_results?.length ?? 0) > 0 && (
 <div className="max-h-56 overflow-y-auto divide-y divide-gray-800/60">
 {scanReport.page_results!.map((r, i) => (
 <div key={i} className="px-3 py-2">
 <div className="flex items-start gap-2">
 <span className={`text-[10px] px-1.5 py-0.5 rounded shrink-0 ${
 r.error ? "bg-amber-500/10 text-amber-400"
 : r.found > 0 ? "bg-emerald-500/10 text-emerald-400"
 : "bg-gray-700/30 text-gray-500"
 }`}>
 {r.error ? "Bỏ qua"
   : r.found > 0 ? `${r.found} cơ hội mới`
   : (r.already ?? 0) > 0 ? "không có gì mới"
   : "0 cơ hội"}
 </span>
 <span className="text-[11px] text-gray-400 break-all">{r.page}</span>
 </div>
 {r.error && (
 <p className="text-[10px] text-amber-400/80 mt-1 pl-1">{r.error}</p>
 )}
 {!r.error && (r.already ?? 0) > 0 && (
 <p className="text-[10px] text-gray-600 mt-1 pl-1">
 Đã có sẵn {r.already} gợi ý cho trang này từ lần quét trước — không tạo thêm bản trùng.
 </p>
 )}
 </div>
 ))}
 </div>
 )}

 {!scanReport.scan_error && (scanReport.page_results?.length ?? 0) === 0 && (
 <p className="px-3 py-2 text-[11px] text-gray-500">Không có trang nào được quét.</p>
 )}
 </div>
 )}
 </div>

 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 flex flex-col">
 <h3 className="text-white text-sm font-bold mb-2 flex items-center gap-2">
 <Target size={16} className="text-purple-400" /> Quét cho URL cụ thể
 </h3>
 <div className="flex gap-2 mb-2">
 <input value={targetUrl} onChange={e => setTargetUrl(e.target.value)}
 placeholder="https://example.com/bai-viet-can-boost"
 className="flex-1 bg-black/30 border border-gray-700 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-600 focus:border-indigo-500/50 focus:outline-none" />
 <button onClick={handleDiscoverTarget} disabled={discovering || !targetUrl}
 className="bg-purple-500/10 text-purple-400 px-4 py-2 rounded-lg text-sm hover:bg-purple-500/20 transition-all disabled:opacity-30 flex items-center gap-1 border border-purple-500/20 whitespace-nowrap">
 {discovering ? <Loader2 size={14} className="animate-spin" /> : <ArrowRight size={14} />} Quét
 </button>
 </div>
 {/* Target Scan Feedback Message */}
 {targetScanMsg ? (
 <div className={`mt-auto text-[11px] px-3 py-2 rounded-lg flex items-center gap-1.5 ${
 targetScanMsg.type === "success" ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20" :
 targetScanMsg.type === "error" ? "bg-red-500/10 text-red-400 border border-red-500/20" :
 "bg-purple-500/10 text-purple-400 border border-purple-500/20"
 }`}>
 {targetScanMsg.type === "success" ? <CheckCircle size={12} /> : targetScanMsg.type === "error" ? <XCircle size={12} /> : <Loader2 size={12} className="animate-spin" />}
 {targetScanMsg.text}
 </div>
 ) : <div className="mt-auto hidden" />}
 </div>
 </div>

 {/* Summary Cards */}
 {summary && (
 <div className="grid grid-cols-2 md:grid-cols-5 gap-3 mb-5">
 {[
 { label: "Chờ duyệt", value: summary.pending, color: "indigo" },
 { label: "Đã duyệt", value: summary.approved, color: "blue" },
 { label: "Đã áp dụng", value: summary.applied, color: "emerald" },
 { label: "Đã bỏ qua", value: summary.rejected, color: "gray" },
 { label: "Tổng", value: summary.total, color: "purple" },
 ].map(c => (
 <div key={c.label} className={`bg-${c.color}-500/10 border border-${c.color}-500/20 rounded-xl p-3 text-center`}>
 <p className={`text-xl font-bold text-${c.color}-400`}>{c.value}</p>
 <p className="text-gray-500 text-[10px] uppercase tracking-wider mt-1">{c.label}</p>
 </div>
 ))}
 </div>
 )}

 {/* Filter */}
 <div className="flex items-center gap-2 mb-4">
 <Filter size={14} className="text-gray-500" />
 {["pending", "approved", "applied", "rejected", "all"].map(f => (
 <button key={f} onClick={() => setFilter(f)}
 className={`px-3 py-1 rounded-lg text-xs ${
 filter === f
 ? "bg-indigo-500/10 text-indigo-400 border border-indigo-500/30"
 : "text-gray-500 hover:text-gray-300 border border-gray-800"
 }`}>{f === "all" ? "Tất cả" : f === "pending" ? "Chờ duyệt" : f === "approved" ? "Đã duyệt" : f === "applied" ? "Đã áp dụng" : "Bỏ qua"}</button>
 ))}
 <button onClick={() => loadOpportunities(1)} className="ml-auto p-1.5 text-gray-500 hover:text-white">
 <RefreshCw size={14} />
 </button>
 </div>

 {/* ── Sửa link nội bộ hỏng ── */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 mb-4">
 <div className="flex items-start justify-between gap-4 flex-wrap">
 <div>
 <h3 className="text-white font-bold text-sm flex items-center gap-2 mb-1">
 🔧 Sửa link nội bộ hỏng
 </h3>
 <p className="text-gray-500 text-xs">
 Tìm link trong bài đang trỏ tới URL cũ đã 404, đổi sang URL hiện tại. Chỉ đổi phần địa chỉ của link.
 </p>
 </div>
 <div className="flex gap-2">
 <button onClick={handleRepairScan} disabled={!!repairBusy}
 className="bg-gray-700/40 hover:bg-gray-700/70 disabled:opacity-50 text-gray-200 font-semibold py-2 px-4 rounded-lg text-xs flex items-center gap-2 transition-all">
 {repairBusy === "scan" ? <><Loader2 size={14} className="animate-spin" />Đang quét…</> : <><Search size={14} />Xem trước (không ghi)</>}
 </button>
 {repair && repair.articles.length > 0 && (
 <button onClick={handleRepairApply} disabled={!!repairBusy || repairPicked.size === 0}
 className="bg-amber-600 hover:bg-amber-500 disabled:bg-gray-700 disabled:text-gray-500 text-white font-bold py-2 px-4 rounded-lg text-xs flex items-center gap-2 transition-all">
 {repairBusy === "apply" ? <><Loader2 size={14} className="animate-spin" />Đang sửa…</> : <>Áp dụng cho {repairPicked.size} bài</>}
 </button>
 )}
 </div>
 </div>

 {repairDone && (
 <p className="mt-3 text-xs text-emerald-400 bg-emerald-500/5 border border-emerald-500/20 rounded-lg px-3 py-2">
 ✅ {repairDone}
 </p>
 )}

 {repairBusy === "apply" && repairProgress && (
 <div className="mt-3 space-y-2">
 <div className="flex items-center justify-between text-xs">
 <span className="text-amber-400 flex items-center gap-1">
 <Loader2 size={12} className="animate-spin" />
 Đang sửa {repairProgress.done ?? 0}/{repairProgress.total ?? 0} bài
 </span>
 <span className="text-white font-bold">{repairProgress.links_fixed ?? 0} link đã sửa</span>
 </div>
 <div className="w-full bg-gray-800 rounded-full h-2 overflow-hidden">
 <div className="h-full bg-amber-500 rounded-full transition-all duration-500"
 style={{ width: `${Math.round(((repairProgress.done ?? 0) / Math.max(1, repairProgress.total ?? 1)) * 100)}%` }} />
 </div>
 <p className="text-[10px] text-gray-500 truncate">{repairProgress.current}</p>
 </div>
 )}

 {repair && (
 <div className="mt-3 space-y-2">
 <div className="text-xs text-gray-400">
 Đã đọc {repair.articles_scanned} bài · <strong className="text-white">{repair.fixable_links} link sửa được</strong> trong {repair.articles.length} bài
 {repair.unfixable_links > 0 && <> · <span className="text-amber-400">{repair.unfixable_links} link không sửa được</span> (nội dung đã mất)</>}
 </div>

 {repair.articles.length > 0 && (
 <>
 <div className="flex gap-3 text-[11px]">
 <button className="text-indigo-400 hover:text-indigo-300"
 onClick={() => setRepairPicked(new Set(repair.articles.map(a => a.slug)))}>Chọn tất cả</button>
 <button className="text-gray-500 hover:text-gray-300"
 onClick={() => setRepairPicked(new Set())}>Bỏ chọn tất cả</button>
 </div>
 <div className="max-h-72 overflow-y-auto border border-gray-800 rounded-lg divide-y divide-gray-800/60">
 {repair.articles.map(a => (
 <label key={a.slug} className="flex items-start gap-3 px-3 py-2 hover:bg-white/5 cursor-pointer">
 <input type="checkbox" className="mt-1 accent-amber-500" checked={repairPicked.has(a.slug)}
 onChange={(e) => setRepairPicked(prev => {
 const next = new Set(prev);
 if (e.target.checked) next.add(a.slug); else next.delete(a.slug);
 return next;
 })} />
 <div className="min-w-0 flex-1">
 <div className="flex items-center gap-2">
 <span className="text-[10px] px-1.5 py-0.5 rounded bg-amber-500/10 text-amber-400 shrink-0">{a.links} link</span>
 <span className="text-xs text-white truncate">{a.title}</span>
 </div>
 {a.targets.slice(0, 2).map((t, i) => (
 <p key={i} className="text-[10px] text-gray-600 mt-0.5 break-all">
 {t.old} <span className="text-gray-500">→</span> <span className="text-emerald-500/80">{t.new}</span>
 </p>
 ))}
 </div>
 </label>
 ))}
 </div>
 </>
 )}

 {repair.unfixable_urls.length > 0 && (
 <details className="text-[11px] text-gray-500">
 <summary className="cursor-pointer hover:text-gray-300">
 {repair.unfixable_urls.length} URL không sửa được — nội dung không còn tồn tại
 </summary>
 <div className="mt-1 space-y-0.5 pl-3">
 {repair.unfixable_urls.slice(0, 20).map((u, i) => (
 <p key={i} className="break-all">{u.occurrences} bài trỏ tới <span className="text-amber-400/80">{u.url}</span> (HTTP {u.status})</p>
 ))}
 </div>
 </details>
 )}
 </div>
 )}
 </div>

 {/* List */}
 <div className="space-y-2">
 {loading && (
 <div className="flex items-center justify-center py-16 gap-3 text-gray-500">
 <Loader2 className="animate-spin" size={24} /><span>Đang tải...</span>
 </div>
 )}

 {!loading && opportunities.length === 0 && (
 <div className="flex flex-col items-center py-16 gap-3 text-gray-500">
 <Link2 size={36} className="text-gray-600" />
 <p>Chưa có cơ hội internal link nào.</p>
 <p className="text-xs">Nhấn &quot;Quét Toàn Bộ&quot; để bắt đầu.</p>
 </div>
 )}

 {!loading && opportunities.map(opp => (
 <div key={opp.id}
 className={`bg-[#1A1D21] border rounded-xl p-4 transition-all duration-700 ${
 flashRow[opp.id] === "fade"
 ? "opacity-0 scale-[0.97] border-emerald-500/40"
 : flashRow[opp.id] === "ok"
 ? "border-emerald-500/60 ring-1 ring-emerald-500/30 bg-emerald-500/5"
 : "border-gray-800 hover:border-indigo-500/20"
 }`}>
 <div className="flex items-start justify-between gap-4">
 <div className="flex-1 min-w-0">
 {/* Target */}
 <div className="flex items-center gap-2 mb-1">
 <Target size={12} className="text-indigo-400 shrink-0" />
 <span className="text-[10px] text-gray-500 uppercase">Đích (nhận link):</span>
 <a href={opp.target_url} target="_blank" rel="noreferrer"
 className="text-xs text-indigo-400 hover:text-indigo-300 truncate max-w-full md:w-[400px]">{opp.target_url}</a>
 </div>
 {/* Source */}
 <div className="flex items-center gap-2 mb-2">
 <FileText size={12} className="text-purple-400 shrink-0" />
 <span className="text-[10px] text-gray-500 uppercase">Nguồn (chứa link):</span>
 <a href={opp.source_url} target="_blank" rel="noreferrer"
 className="text-xs text-white hover:text-purple-300 truncate max-w-full md:w-[400px]">
 {opp.source_title || opp.source_url}
 </a>
 <ExternalLink size={10} className="text-gray-600" />
 </div>

 {/* Keyword, Score, Category badge */}
 <div className="flex items-center gap-3 mb-2 flex-wrap">
 <span className="bg-indigo-500/10 text-indigo-400 text-[10px] px-2 py-0.5 rounded-full border border-indigo-500/20">
 🔑 {opp.target_keyword || "N/A"}
 </span>
 <span className="text-[10px] text-gray-500">
 Score: <strong className="text-white">{(opp.relevance_score * 100).toFixed(0)}%</strong>
 </span>
 {/* Category match badge */}
 {opp.category_match !== null && (
 <span className={`text-[10px] px-2 py-0.5 rounded-full border flex items-center gap-1 ${
 opp.category_match
 ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
 : "bg-amber-500/10 text-amber-400 border-amber-500/20"
 }`}>
 <Tag size={9} />
 {opp.category_match ? "Cùng chuyên mục" : "Khác chuyên mục"}
 </span>
 )}
 </div>

 {/* Context */}
 {opp.context_sentence && (
 <p className="text-xs text-gray-500 italic bg-black/20 rounded-lg px-3 py-2 border-l-2 border-indigo-500/30">
 &quot;...{opp.context_sentence.slice(0, 200)}...&quot;
 </p>
 )}

 {/* Apply Note */}
 {renderApplyNote(opp.apply_note)}
 </div>

 {/* Actions */}
 <div className="flex flex-col gap-1.5 shrink-0">
 {opp.status === "pending" && (
 <>
 <button
 onClick={() => handleApproveApply(opp.id)}
 disabled={applyingId === opp.id}
 className="px-3 py-1.5 bg-gradient-to-r from-emerald-500/20 to-blue-500/20 text-emerald-400 rounded-lg text-[11px] hover:from-emerald-500/30 hover:to-blue-500/30 transition-all border border-emerald-500/20 flex items-center gap-1 font-semibold disabled:opacity-50">
 {applyingId === opp.id
 ? <><Loader2 size={12} className="animate-spin" /> Đang gắn...</>
 : <><Zap size={12} /> Duyệt & Gắn Link</>}
 </button>
 <button onClick={() => handleUpdateStatus(opp.id, "approved")}
 className="px-3 py-1 bg-blue-500/10 text-blue-400 rounded-lg text-[10px] hover:bg-blue-500/20 transition-all border border-blue-500/20 flex items-center gap-1">
 <CheckCircle size={10} /> Chỉ duyệt
 </button>
 <button onClick={() => handleUpdateStatus(opp.id, "rejected")}
 className="px-3 py-1 bg-gray-800 text-gray-400 rounded-lg text-[10px] hover:text-red-400 transition-all flex items-center gap-1">
 <XCircle size={10} /> Bỏ qua
 </button>
 </>
 )}
 {opp.status === "approved" && (
 <>
 <button
 onClick={() => handleApproveApply(opp.id)}
 disabled={applyingId === opp.id}
 className="px-3 py-1.5 bg-blue-500/10 text-blue-400 rounded-lg text-[11px] hover:bg-blue-500/20 transition-all border border-blue-500/20 flex items-center gap-1 disabled:opacity-50">
 {applyingId === opp.id
 ? <><Loader2 size={12} className="animate-spin" /> Đang gắn...</>
 : <><Zap size={12} /> Gắn Link</>}
 </button>
 </>
 )}
 {opp.status === "applied" && (
 <span className={`text-[10px] text-emerald-400 flex items-center gap-1 ${
 flashRow[opp.id] ? "font-bold" : ""
 }`}>
 <CheckCircle size={10} /> {flashRow[opp.id] ? "Đã gắn link ✓" : "Đã áp dụng"}
 </span>
 )}
 {opp.status === "rejected" && (
 <span className="text-[10px] text-gray-500 flex items-center gap-1">
 <XCircle size={10} /> Đã bỏ qua
 </span>
 )}
 </div>
 </div>
 </div>
 ))}
 </div>

 {/* Pagination */}
 {pagination.total_pages > 1 && (
 <div className="mt-4 flex items-center justify-between">
 <span className="text-xs text-gray-500">{pagination.total} items — Trang {pagination.page}/{pagination.total_pages}</span>
 <div className="flex gap-1">
 <button onClick={() => loadOpportunities(pagination.page - 1)} disabled={pagination.page <= 1}
 className="p-1.5 rounded bg-gray-800 text-gray-400 disabled:opacity-30 hover:bg-gray-700">
 <ChevronLeft size={14} />
 </button>
 <button onClick={() => loadOpportunities(pagination.page + 1)} disabled={pagination.page >= pagination.total_pages}
 className="p-1.5 rounded bg-gray-800 text-gray-400 disabled:opacity-30 hover:bg-gray-700">
 <ChevronRight size={14} />
 </button>
 </div>
 </div>
 )}
 </div>
 );
}

export default function InternalLinksPage() {
 return (
 <Suspense fallback={<div className="min-h-screen bg-[#111315] flex items-center justify-center"><Loader2 className="animate-spin text-indigo-400" size={32} /></div>}>
 <InternalLinksContent />
 </Suspense>
 );
}
