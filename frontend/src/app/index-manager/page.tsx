"use client";

import React, { useState, useCallback, useEffect, useLayoutEffect, useRef } from "react";
import {
 ListChecks, Loader2, AlertCircle, CheckCircle, XCircle,
 AlertTriangle, Clock, Zap, Download, Upload, Send, Shield,
 Search, RefreshCw, ChevronLeft, ChevronRight,
 BarChart3, History, Globe, TrendingUp,
 Scan, Database, FileWarning, Ban, SquareCheck, Square,
} from "lucide-react";

import { useWorkspaceContextSync } from "@/hooks/useWorkspaceContextSync";
import { WorkspaceSwitcher } from "@/components/WorkspaceSwitcher";
import { AIPolicyBlock } from "@/components/knowledge/AIPolicyBlock";
import { RequestChannel, requestJson, REQUEST_ERROR, MUTATION_ERROR } from "@/lib/moduleRequests";
import { MetricLegend } from "@/components/MetricLegend";
import { glossaryTitle } from "@/lib/metric-glossary";
import { GoogleMeasurement, SourceQuality, measuredRate, rateLabel, googleRowsMeasurement, parseSourceQuality, sourceHandoff, rowProvenance, hybridStatusLabel, gscDiagnosticLabel } from "@/lib/indexDataQuality";
import { historicalCount, legacySummary } from "@/lib/cmsInspection";
import { CmsUrlSource } from "./components/CmsUrlSource";
import { useAuth } from "@/hooks/useAuth";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

// ── Animated counter hook ──
function useAnimatedCount(target: number, duration = 800) {
 const [count, setCount] = useState(0);
 const prevTarget = useRef(0);
 useEffect(() => {
 if (target === prevTarget.current) return;
 const start = prevTarget.current;
 prevTarget.current = target;
 const diff = target - start;
 const startTime = performance.now();
 const step = (now: number) => {
 const elapsed = now - startTime;
 const progress = Math.min(elapsed / duration, 1);
 const eased = 1 - Math.pow(1 - progress, 3); // easeOutCubic
 setCount(Math.round(start + diff * eased));
 if (progress < 1) requestAnimationFrame(step);
 };
 requestAnimationFrame(step);
 }, [target, duration]);
 return count;
}

// ══════════════════════════════════════
// Status configs
// ══════════════════════════════════════

const STATUS_CONFIG: Record<string, { label: string; color: string; bg: string; icon: React.ElementType }> = {
 indexed: { label: "INDEXED", color: "text-emerald-400", bg: "bg-emerald-500/10", icon: CheckCircle },
 not_indexed: { label: "NOT INDEXED", color: "text-red-400", bg: "bg-red-500/10", icon: XCircle },
 excluded: { label: "EXCLUDED", color: "text-orange-400", bg: "bg-orange-500/10", icon: Ban },
 soft_404: { label: "SOFT 404", color: "text-amber-400", bg: "bg-amber-500/10", icon: FileWarning },
 pending: { label: "PENDING", color: "text-blue-400", bg: "bg-blue-500/10", icon: Clock },
 error: { label: "ERROR", color: "text-gray-400", bg: "bg-gray-500/10", icon: AlertCircle },
};

const URL_TYPE_CONFIG: Record<string, { label: string; color: string }> = {
 friendly: { label: "Friendly", color: "text-emerald-400 bg-emerald-500/10" },
 non_friendly: { label: "Non-friendly", color: "text-amber-400 bg-amber-500/10" },
 backlink: { label: "Backlink", color: "text-purple-400 bg-purple-500/10" },
};

type TabKey = "dashboard" | "check" | "accelerate" | "history";

interface Workspace { id: number; name: string; site_url: string; }
interface DashboardData extends GoogleMeasurement {
 workspace_id: number; site_name: string; site_url: string;
 total_urls: number; indexed: number; not_indexed: number;
 soft_404: number; excluded: number; pending: number; errors: number;
 index_rate: number; has_service_account: boolean;
 last_scan: LastScan | null; status_breakdown: Record<string, number>;
 method_breakdown?: { gsc_api: number; crawler: number; unknown: number; errors?: number };
}
interface LastScan {
 id?: string; session_id?: string; status: string;
 started_at: string; checked_urls: number; total_urls: number;
}
interface CheckResultRow {
 url: string; url_type: string; status: string; reason?: string;
 has_sitemap_entry?: boolean; suggestion?: string;
}
interface CheckSummary {
 total: number; indexed: number; not_indexed: number; excluded: number;
 soft_404: number; pending: number; errors: number;
}
interface CheckResult {
 total_unique: number; summary: CheckSummary; results: CheckResultRow[];
}
interface HybridRow {
 url: string; status: string; check_method: string; reason?: string;
 confidence?: number; layers_tried?: string[];
 verdict?: string; diagnostics?: { gsc_api?: { attempt_status?: string; reason_code?: string | null; http_status?: number; site_url_used?: string } };
}
interface AccelRow {
 url: string; url_type: string; google_api_submitted?: boolean;
 status?: string; actions_taken?: string[];
}
interface AccelResult {
 total_processed: number; summary?: string[]; action_plan?: string[]; results: AccelRow[];
}
interface SAStatus { success: boolean; message?: string; client_email?: string; daily_quota?: number; }
interface Pagination { page: number; total: number; total_pages: number; }
type WorkspaceStatusResponse = DashboardData;
interface ScanHistoryResponse { sessions?: ScanSession[]; }
interface WorkspaceUrlsResponse { urls?: URLRecord[]; pagination?: Pagination; }

function errorText(e: unknown): string { void e; return REQUEST_ERROR; }

interface ScanSession {
 id: string; workspace_id: number; status: string;
 started_at: string; completed_at: string | null;
 total_urls: number; checked_urls: number; results_summary: unknown;
}
interface URLRecord {
 id: number; url: string; status: string; verdict: string;
 coverage_state: string; robots_txt_state: string;
 // "gsc_api" = Google xác nhận | "crawler" = heuristic suy đoán | null = không rõ
 check_method: string | null;
 source?: string | null; site_url_used?: string | null; observed_at?: string | null;
 last_crawl_time: string; checked_at: string; days_since_checked: number;
}

// Nhãn nguồn dữ liệu cho từng dòng kết quả quét — một kết quả suy đoán bằng
// crawler KHÔNG được hiển thị giống như một verdict thật từ GSC.
const CHECK_METHOD_BADGE: Record<string, { label: string; title: string; color: string }> = {
 gsc_api: {
 label: "GSC",
 title: "Google Search Console URL Inspection — dữ liệu do Google trả về",
 color: "text-emerald-400 bg-emerald-500/10 border-emerald-500/20",
 },
 crawler: {
 label: "Suy đoán",
 title: "Crawler heuristic — chưa hỏi Google, chỉ suy đoán từ HTTP/noindex/canonical",
 color: "text-orange-400 bg-orange-500/10 border-orange-500/20",
 },
};

const UNKNOWN_METHOD_BADGE = {
 label: "Không rõ",
 title: "Chưa có kết quả kiểm tra đủ điều kiện để xác định nguồn dữ liệu",
 color: "text-gray-400 bg-gray-500/10 border-gray-500/20",
};

const ERROR_METHOD_BADGE = {
 label: "Lỗi kiểm tra",
 title: "Lần kiểm tra thất bại — chưa có kết quả xác minh",
 color: "text-red-400 bg-red-500/10 border-red-500/20",
};

function rowMethodBadge(row: Parameters<typeof rowProvenance>[0]) {
 const provenance = rowProvenance(row);
 return provenance === "error" ? ERROR_METHOD_BADGE
 : row.check_method === "google_search" ? { label: "Tín hiệu Search", color: "text-cyan-400 bg-cyan-500/10", title: "Kết quả tìm kiếm, chưa được GSC xác minh" }
 : provenance === "google_verified" ? CHECK_METHOD_BADGE.gsc_api
 : provenance === "crawler" ? CHECK_METHOD_BADGE.crawler : UNKNOWN_METHOD_BADGE;
}

// ══════════════════════════════════════
// Main Page
// ══════════════════════════════════════

export default function IndexManagerPage() {
 const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
 const [selectedWs, setSelectedWs] = useState(0);
 useWorkspaceContextSync(workspaces, selectedWs, setSelectedWs);
 useEffect(() => {
 const controller = new AbortController();
 requestJson<{ workspaces: Workspace[] }>(`${API}/api/v1/workspaces/`, { signal: controller.signal }, value => Array.isArray(value.workspaces))
 .then(data => { if (!controller.signal.aborted) setWorkspaces(data.workspaces); }).catch(() => {});
 return () => controller.abort();
 }, []);
 return <IndexWorkspace key={selectedWs} selectedWs={selectedWs} setSelectedWs={setSelectedWs} />;
}
function IndexWorkspace({ selectedWs, setSelectedWs }: { selectedWs: number; setSelectedWs: (id: number) => void }) {
 const { user } = useAuth();
 const canUploadServiceAccount = user?.role === "admin" || user?.role === "superadmin";
 const [tab, setTab] = useState<TabKey>("dashboard");
 const dashboardRequest = useRef(new RequestChannel());
 const urlsRequest = useRef(new RequestChannel());
 const pollRequest = useRef(new RequestChannel());
 const scanRequest = useRef(new RequestChannel());
 const alive = useRef(true);
 const refreshReads = useRef<() => void>(() => {});
 const [loading, setLoading] = useState(false);

 // Dashboard state
 const [dashboard, setDashboard] = useState<DashboardData | null>(null);
 const [dashboardLoading, setDashboardLoading] = useState(false);
 const [urlsLoading, setUrlsLoading] = useState(false);
 const [urlsDataKey, setUrlsDataKey] = useState<string | null>(null);
 const [dashboardError, setDashboardError] = useState<string | null>(null);
 const [urlsError, setUrlsError] = useState<string | null>(null);

 // Check/Accel state
 const [urls, setUrls] = useState("");
 const [domain, setDomain] = useState("");
 const [sitemapUrl, setSitemapUrl] = useState("");
 const [checkResult, setCheckResult] = useState<CheckResult | null>(null);
 const [accelResult, setAccelResult] = useState<AccelResult | null>(null);
 const [error, setError] = useState<string | null>(null);

 // SA state
 const [saStatus, setSaStatus] = useState<SAStatus | null>(null);
 const [uploadingSA, setUploadingSA] = useState(false);

 // History state
 const [scanHistory, setScanHistory] = useState<ScanSession[]>([]);

 // URL table state
 const [urlRecords, setUrlRecords] = useState<URLRecord[]>([]);
 const [urlPagination, setUrlPagination] = useState({ page: 1, total: 0, total_pages: 0 });
 const [urlFilter, setUrlFilter] = useState("all");
 const [urlSearch, setUrlSearch] = useState("");

 // Bulk scan progress
 const [scanning, setScanning] = useState(false);
 const [scanProgress, setScanProgress] = useState<number | null>(null);
 const [scanStatus, setScanStatus] = useState("");
 const [sourceQuality, setSourceQuality] = useState<SourceQuality | null>(null);
 const scanIntervalRef = React.useRef<NodeJS.Timeout | null>(null);

 // Clear interval on unmount
 useEffect(() => {
 alive.current = true;
 const channels = [dashboardRequest.current, urlsRequest.current, pollRequest.current, scanRequest.current];
 return () => {
 alive.current = false;
 if (scanIntervalRef.current) clearInterval(scanIntervalRef.current);
 channels.forEach(channel => channel.cancel());
 };
 }, []);

 const stopPolling = useCallback(() => {
 pollRequest.current.cancel();
 if (scanIntervalRef.current) clearInterval(scanIntervalRef.current);
 setScanning(false);
 setScanStatus("Đã huỷ quét.");
 }, []);

 const resumePolling = useCallback((sid: string) => {
 if (scanIntervalRef.current) clearInterval(scanIntervalRef.current);
 pollRequest.current.cancel();
 let inFlight = false;
 let pollAttempts = 0;
 const MAX_POLL_ATTEMPTS = 200; // 200 × 3s = 10 min max
 scanIntervalRef.current = setInterval(async () => {
 if (inFlight || !alive.current) return;
 inFlight = true;
 const request = pollRequest.current.begin();
 pollAttempts++;
 if (pollAttempts > MAX_POLL_ATTEMPTS) {
   if (scanIntervalRef.current) clearInterval(scanIntervalRef.current);
   setScanning(false);
   setScanStatus("⏳ Quét quá lâu, kiểm tra lại ở tab Lịch sử.");
   return;
 }
 try {
 const pd = await requestJson<{ status: string; progress_pct?: number; progress?: number; current_url?: string }>(`${API}/api/v1/index/bulk-scan/progress-poll/${sid}`, { signal: request.signal }, value => typeof value.status === "string");
 if (!request.current() || !alive.current) return;
 setScanProgress(typeof pd.progress_pct === "number" ? pd.progress_pct : typeof pd.progress === "number" ? pd.progress : null);
 setScanStatus(pd.current_url || pd.status || "Đang quét...");
 if (pd.status === "completed" || pd.status === "failed" || pd.status === "done") {
 if (scanIntervalRef.current) clearInterval(scanIntervalRef.current);
 setScanning(false);
 refreshReads.current();
 }
 } catch {
 if (request.current() && alive.current) {
 if (scanIntervalRef.current) clearInterval(scanIntervalRef.current);
 setScanning(false); setScanStatus(REQUEST_ERROR);
 }
 } finally { inFlight = false; }
 }, 3000);
 }, []);

 // Batch selection
 const [selectedIds, setSelectedIds] = useState<Set<number>>(new Set());
 const toggleSelect = (id: number) => setSelectedIds(prev => {
 const next = new Set(prev);
 if (next.has(id)) next.delete(id); else next.add(id);
 return next;
 });
 const toggleAll = () => setSelectedIds(prev =>
 prev.size === urlRecords.length ? new Set() : new Set(urlRecords.map(r => r.id))
 );
 const handleBatchAccelerate = useCallback(async () => {
 const selectedUrls = urlRecords.filter(r => selectedIds.has(r.id)).map(r => r.url);
 if (!selectedWs || !selectedUrls.length) return;
 setLoading(true); setError(null);
 try {
 const res = await fetch(`${API}/api/v1/index/accelerate`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ urls: selectedUrls, sitemap_url: sitemapUrl || null, use_google_api: true, ping_bing: true }),
 });
 const data = await res.json();
 if (!alive.current) return;
 if (!res.ok) throw new Error(MUTATION_ERROR);
 setSelectedIds(new Set());
 setTab("accelerate");
 setAccelResult(data);
 } catch (e: unknown) { if (!alive.current) return; setError(errorText(e)); }
 finally { if (alive.current) setLoading(false); }
 }, [selectedIds, urlRecords, sitemapUrl, selectedWs]);

 const loadDashboard = useCallback(async () => {
 if (!selectedWs) return;
 const request = dashboardRequest.current.begin();
 setDashboardLoading(true);
 setDashboard(null); setScanHistory([]); setDashboardError(null);
 try {
 const [data, history] = await Promise.all([
 requestJson<WorkspaceStatusResponse>(`${API}/api/v1/index/workspace-status/${selectedWs}`, { signal: request.signal }, value => value.workspace_id === selectedWs && Number.isFinite(value.total_urls)),
 requestJson<ScanHistoryResponse>(`${API}/api/v1/index/scan-history/${selectedWs}?limit=10`, { signal: request.signal }, value => Array.isArray(value.sessions)),
 ]);
 if (!request.current() || !alive.current) return;

 setDashboard(data);
 // Auto fill domain for check tab
 if (data.site_url) {
 try {
 const u = new URL(data.site_url);
 setDomain(u.hostname);
 setSitemapUrl(`${data.site_url.replace(/\/$/, "")}/sitemap.xml`);
 } catch { /* site_url không parse được — bỏ qua tự điền domain */ }
 }

 // Resume polling if active scan
 if (data.last_scan && (data.last_scan.status === "running" || data.last_scan.status === "queued")) {
 setScanning(true);
 resumePolling(String(data.last_scan.id || data.last_scan.session_id || ""));
 } else {
 pollRequest.current.cancel();
 setScanning(false);
 if (scanIntervalRef.current) clearInterval(scanIntervalRef.current);
 }
 setScanHistory(history.sessions || []);
 } catch { if (request.current() && alive.current) { setDashboard(null); setScanHistory([]); setDashboardError(REQUEST_ERROR); } }
 finally { if (request.current() && alive.current) setDashboardLoading(false); }
 }, [selectedWs, resumePolling]);

 useEffect(() => { const channel = dashboardRequest.current; loadDashboard(); return () => channel.cancel(); }, [loadDashboard]);

 // ── Load URL table ──
 const urlKey = JSON.stringify([selectedWs, tab, urlFilter, urlSearch]);
 const currentUrlKey = useRef(urlKey);
 useLayoutEffect(() => { currentUrlKey.current = urlKey; }, [urlKey]);
 const loadUrls = useCallback(async (page = 1) => {
 const key = JSON.stringify([selectedWs, tab, urlFilter, urlSearch]);
 if (currentUrlKey.current !== key || !alive.current) return;
 const request = urlsRequest.current.begin();
 setUrlsLoading(true); setUrlsDataKey(null);
 setUrlRecords([]); setSelectedIds(new Set());
 setUrlPagination({ page, total: 0, total_pages: 0 });
 if (!selectedWs) { setUrlsLoading(false); return; }
 setUrlsError(null);
 const params = new URLSearchParams({
 status: urlFilter,
 search: urlSearch,
 page: String(page),
 per_page: "50",
 });
 try {
 const data = await requestJson<WorkspaceUrlsResponse>(`${API}/api/v1/index/workspace-urls/${selectedWs}?${params}`, { signal: request.signal }, value => Array.isArray(value.urls) && !!value.pagination && value.pagination.page === page);
 if (request.current() && alive.current && currentUrlKey.current === key) {
 setUrlsDataKey(key); setUrlRecords(data.urls || []); setUrlPagination(data.pagination!);
 }
 } catch { if (request.current() && alive.current && currentUrlKey.current === key) { setUrlRecords([]); setUrlsDataKey(key); setUrlsError(REQUEST_ERROR); } }
 finally { if (request.current() && alive.current && currentUrlKey.current === key) setUrlsLoading(false); }
 }, [selectedWs, tab, urlFilter, urlSearch]);
 useEffect(() => {
 const channel = urlsRequest.current;
 if (tab === "dashboard" && selectedWs) loadUrls(1);
 return () => channel.cancel();
 }, [tab, selectedWs, loadUrls]);
 useLayoutEffect(() => { refreshReads.current = () => { loadDashboard(); if (tab === "dashboard") loadUrls(1); }; }, [loadDashboard, loadUrls, tab]);

 const onCmsSaved = useCallback(() => { refreshReads.current(); }, []);

 // ── Service Account Upload ──
 const handleSAUpload = useCallback(async (e: React.ChangeEvent<HTMLInputElement>) => {
 const file = e.target.files?.[0];
 if (!file) return;
 setUploadingSA(true);
 try {
 const form = new FormData();
 form.append("file", file);
 const res = await fetch(`${API}/api/v1/index/upload-service-account`, { method: "POST", body: form });
 const data = await res.json();
 if (!alive.current) return;
 setSaStatus(data);
 loadDashboard();
 } catch { if (alive.current) setSaStatus({ success: false, message: REQUEST_ERROR }); }
 finally { if (alive.current) setUploadingSA(false); }
 }, [loadDashboard]);

 // ── Index Check ──
 const handleCheck = useCallback(async () => {
 const urlList = urls.split("\n").map(u => u.trim()).filter(Boolean);
 if (!selectedWs || !urlList.length) return;
 setLoading(true); setError(null); setCheckResult(null);
 let allResults: CheckResultRow[] = [];
 const summary: CheckSummary = { total: 0, indexed: 0, not_indexed: 0, excluded: 0, soft_404: 0, pending: 0, errors: 0 };
 try {
 for (let i = 0; i < urlList.length; i += 50) {
 const chunk = urlList.slice(i, i + 50);
 const res = await fetch(`${API}/api/v1/index/check`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ urls: chunk, check_sitemap: i === 0, domain_for_backlinks: domain || null }),
 });
 const data = await res.json();
 if (!alive.current) return;
 if (!res.ok) throw new Error(MUTATION_ERROR);
 if (data.results) allResults = allResults.concat(data.results);
 if (data.summary) {
 summary.indexed += data.summary.indexed || 0;
 summary.not_indexed += data.summary.not_indexed || 0;
 summary.excluded += data.summary.excluded || 0;
 summary.soft_404 += data.summary.soft_404 || 0;
 summary.pending += data.summary.pending || 0;
 summary.errors += data.summary.errors || 0;
 }
 setCheckResult({ 
 total_unique: urlList.length, 
 summary: summary,
 results: allResults 
 });
 if (i + 50 < urlList.length) await new Promise(r => setTimeout(r, 2000));
 }
 } catch { if (!alive.current) return; setError(MUTATION_ERROR); }
 finally { if (alive.current) setLoading(false); }
 }, [urls, domain, selectedWs]);

 // ── Acceleration ──
 const handleAccelerate = useCallback(async () => {
 const urlList = urls.split("\n").map(u => u.trim()).filter(Boolean);
 if (!selectedWs || !urlList.length) return;
 setLoading(true); setError(null); setAccelResult(null);
 let allResults: AccelRow[] = [];
 let totalProcessed = 0;
 try {
 for (let i = 0; i < urlList.length; i += 50) {
 const chunk = urlList.slice(i, i + 50);
 const res = await fetch(`${API}/api/v1/index/accelerate`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ urls: chunk, sitemap_url: sitemapUrl || null, use_google_api: true, ping_bing: true }),
 });
 const data = await res.json();
 if (!alive.current) return;
 if (!res.ok) throw new Error(MUTATION_ERROR);
 if (data.results) allResults = allResults.concat(data.results);
 totalProcessed += data.total_processed || chunk.length;
 setAccelResult({ total_processed: totalProcessed, summary: data.summary, action_plan: data.action_plan, results: allResults });
 if (i + 50 < urlList.length) await new Promise(r => setTimeout(r, 3000));
 }
 } catch { if (!alive.current) return; setError(MUTATION_ERROR); }
 finally { if (alive.current) setLoading(false); }
 }, [urls, sitemapUrl, selectedWs]);

 // ── Start Bulk Scan ──
 const handleBulkScan = useCallback(async () => {
 if (!selectedWs || scanning) return;
 const request = scanRequest.current.begin();
 setSourceQuality(null);
 setScanning(true); setScanProgress(null); setScanStatus("Đang khởi tạo...");
 try {
 const res = await fetch(`${API}/api/v1/index/bulk-scan/start`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 signal: request.signal,
 body: JSON.stringify({ workspace_id: selectedWs, limit: 500 }),
 });
 const data = await res.json();
 if (!alive.current) return;
 if (!request.current() || !alive.current) return;
 const report = parseSourceQuality(data.detail?.report ?? data.source_reports?.find((r: { workspace_id?: number }) => r.workspace_id === Number(selectedWs))?.report);
 if (report) setSourceQuality(report);
 if (!res.ok) {
 if (data.detail?.code === "source_invalid" && report) {
 setError("Cần sửa sitemap nguồn"); setScanStatus("Nguồn sitemap bị chặn"); setScanning(false); return;
 }
 throw new Error(MUTATION_ERROR);
 }

 if (data.session_ids?.[0]) {
 // Poll progress
 resumePolling(data.session_ids[0]);
 } else if (data.session_id) {
 resumePolling(data.session_id);
 } else {
 setScanStatus("Đã gửi lệnh scan. Đợi xử lý...");
 setScanStatus(MUTATION_ERROR); setScanning(false);
 }
 } catch {
 if (!request.current() || !alive.current) return;
 setError(MUTATION_ERROR);
 setScanning(false);
 }
 }, [selectedWs, scanning, resumePolling]);

 // ── CSV Export ──
 const handleExport = useCallback(async () => {
 if (!selectedWs) return;
 try {
 const res = await fetch(`${API}/api/v1/index/bulk-scan/export/${selectedWs}?status=${urlFilter}`);
 if (!res.ok) throw new Error("Chưa có kết quả");
 const blob = await res.blob();
 if (!alive.current) return;
 const u = URL.createObjectURL(blob);
 const a = document.createElement("a"); a.href = u; a.download = `index_results_ws${selectedWs}.csv`; a.click();
 URL.revokeObjectURL(u);
 } catch (e: unknown) { if (!alive.current) return; setError(errorText(e)); }
 }, [selectedWs, urlFilter]);

 const handleSendUnindexed = async () => {
 if (!selectedWs) return;
 try {
 const res = await fetch(`${API}/api/v1/index/workspace-urls/${selectedWs}?status=not_indexed&per_page=500`);
 if (res.ok) {
 const data = await res.json();
 if (!alive.current) return;
 const unindexedUrls = ((data.urls || []) as URLRecord[]).map(r => r.url);
 if (unindexedUrls.length > 0) {
 setUrls(unindexedUrls.join("\n"));
 setTab("accelerate");
 }
 }
 } catch (e: unknown) { if (!alive.current) return; setError(`Không lấy được danh sách URL chưa index: ${errorText(e)}`); }
 };

 const TABS: { key: TabKey; label: string; icon: React.ElementType }[] = [
 { key: "dashboard", label: "Dashboard", icon: BarChart3 },
 { key: "check", label: "Kiểm tra Index", icon: CheckCircle },
 { key: "accelerate", label: "Submit & Monitor", icon: Send },
 { key: "history", label: "Lịch sử Scan", icon: History },
 ];

 return (
 <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-3 md:p-6">
 {/* ── Header ── */}
 <div className="flex flex-wrap items-start justify-between gap-3 mb-6">
 <div>
 <h1 className="text-xl md:text-2xl font-bold text-white flex items-center gap-3">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-amber-500 to-orange-500 flex items-center justify-center">
 <ListChecks className="text-white" size={22} />
 </div>
 Index Lifecycle Manager
 <span className="text-[10px] bg-amber-500/10 text-amber-400 px-2 py-0.5 rounded-full font-semibold">v4.0</span>
 </h1>
 <p className="text-gray-500 mt-1.5 text-sm">
 Quản lý vòng đời Index — Dashboard • Kiểm tra • Submit & Monitor
 </p>
 </div>

 {/* Workspace Selector */}
 <div className="flex items-center gap-3">
 <WorkspaceSwitcher value={selectedWs} onChange={setSelectedWs} />
 </div>
 </div>

 {/* SEO Intelligence OS — active indexing/crawling policies (adapter) */}
 <AIPolicyBlock modules={["index_manager"]} title="Active Index Manager Policies" />

 {/* ── Service Account ── */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 mb-5">
 <div className="flex items-center justify-between">
 <div className="flex items-center gap-3">
 <Shield size={18} className={saStatus?.success || dashboard?.has_service_account ? "text-emerald-400" : "text-gray-500"} />
 <div>
 <p className="text-white text-sm font-medium">Google Service Account</p>
 <p className="text-gray-500 text-xs">
 {saStatus?.success
 ? `✅ ${saStatus.client_email} (${saStatus.daily_quota} req/ngày)`
 : dashboard?.has_service_account
 ? "✅ Đã cấu hình"
 : canUploadServiceAccount ? "Service Account chưa cấu hình — OAuth Search Console có thể dùng theo workspace" : "Kết nối OAuth Search Console theo workspace"}
 </p>
 </div>
 </div>
 {canUploadServiceAccount && (
 <label className="flex items-center gap-2 px-3 py-1.5 bg-amber-500/10 text-amber-400 rounded-lg text-xs hover:bg-amber-500/20 transition-all cursor-pointer">
 {uploadingSA ? <Loader2 size={14} className="animate-spin" /> : <Upload size={14} />}
 Upload JSON
 <input type="file" accept=".json" onChange={handleSAUpload} className="hidden" aria-label="Tải lên Service Account JSON" />
 </label>
 )}
 </div>
 </div>

 {/* ── Tabs ── */}
 <div className="flex gap-2 mb-6">
 {TABS.map(t => (
 <button key={t.key} onClick={() => setTab(t.key)}
 className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all ${
 tab === t.key
 ? "bg-amber-500/10 text-amber-400 border border-amber-500/30 shadow-[0_0_12px_rgba(245,158,11,0.1)]"
 : "text-gray-500 hover:text-gray-300 border border-gray-800"
 }`}>
 <t.icon size={16} />{t.label}
 </button>
 ))}
 </div>

 {error && (
 <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-4 mb-5 flex items-start gap-3">
 <AlertCircle className="text-red-400 shrink-0" size={18} />
 <p role="alert" className="text-red-400 text-sm">{error}</p>
 <button onClick={() => setError(null)} className="ml-auto text-red-400 hover:text-red-300">✕</button>
 </div>
 )}

 {/* ═══════════════ TAB: DASHBOARD ═══════════════ */}
 {sourceQuality && (sourceQuality.accepted === 0 || sourceQuality.rejected > 0 || sourceQuality.sitemaps_rejected > 0) && (
 <div role="alert" className="p-4 border border-amber-500 rounded-xl text-amber-200">
 <strong>Cần sửa sitemap nguồn</strong>
 <p>{sourceHandoff(sourceQuality)}</p>
 <p>Lý do: {Object.entries(sourceQuality.reason_counts).map(([reason, count]) => `${reason}: ${count}`).join(", ")}</p>
 <button type="button" onClick={() => { navigator.clipboard.writeText(sourceHandoff(sourceQuality)).catch(() => setError("Không sao chép được. Hãy chọn và sao chép nội dung thông báo.")); }} className="underline">Sao chép gửi chủ CMS</button>
 </div>
 )}
 {tab === "dashboard" && (
 <DashboardTab
 data={dashboard}
 dashboardLoading={dashboardLoading}
 urlsLoading={urlsLoading || urlsDataKey !== urlKey}
 dashboardError={dashboardError}
 urlsError={urlsError}
 scanning={scanning}
 scanProgress={scanProgress}
 scanStatus={scanStatus}
 onScan={handleBulkScan}
 onStopScan={stopPolling}
 onRefresh={loadDashboard}
 urlRecords={urlsDataKey === urlKey ? urlRecords : []}
 urlPagination={urlPagination}
 urlFilter={urlFilter}
 urlSearch={urlSearch}
 onFilterChange={setUrlFilter}
 onSearchChange={setUrlSearch}
 onPageChange={loadUrls}
 onExport={handleExport}
 selectedIds={selectedIds}
 toggleSelect={toggleSelect}
 toggleAll={toggleAll}
 onBatchAccelerate={handleBatchAccelerate}
 batchLoading={loading}
 onSendUnindexed={handleSendUnindexed}
 />
 )}

 {/* ═══════════════ TAB: CHECK ═══════════════ */}
 {tab === "check" && (
 <CheckTab
 workspaceId={selectedWs}
 onSaved={onCmsSaved}
 urls={urls} setUrls={setUrls}
 domain={domain} setDomain={setDomain}
 loading={loading} result={checkResult}
 onCheck={handleCheck}
 />
 )}

 {/* ═══════════════ TAB: ACCELERATE ═══════════════ */}
 {tab === "accelerate" && (
 <AccelerateTab
 urls={urls} setUrls={setUrls}
 sitemapUrl={sitemapUrl} setSitemapUrl={setSitemapUrl}
 loading={loading} result={accelResult}
 onAccelerate={handleAccelerate}
 />
 )}

 {/* ═══════════════ TAB: HISTORY ═══════════════ */}
 {tab === "history" && (
 <HistoryTab sessions={scanHistory} onRefresh={loadDashboard} />
 )}
 </div>
 );
}


// ══════════════════════════════════════
// DASHBOARD TAB
// ══════════════════════════════════════

function DashboardTab({
 data, dashboardLoading, urlsLoading, dashboardError, urlsError, scanning, scanProgress, scanStatus,
 onScan, onStopScan, onRefresh,
 urlRecords, urlPagination, urlFilter, urlSearch,
 onFilterChange, onSearchChange, onPageChange, onExport,
 selectedIds, toggleSelect, toggleAll, onBatchAccelerate, batchLoading,
 onSendUnindexed,
}: {
 data: DashboardData | null;
 dashboardLoading: boolean; urlsLoading: boolean;
 dashboardError?: string | null; urlsError?: string | null;
 scanning: boolean; scanProgress: number | null; scanStatus: string;
 onScan: () => void; onStopScan: () => void; onRefresh: () => void;
 urlRecords: URLRecord[]; urlPagination: Pagination;
 urlFilter: string; urlSearch: string;
 onFilterChange: (f: string) => void; onSearchChange: (s: string) => void;
 onPageChange: (p: number) => void; onExport: () => void;
 selectedIds: Set<number>; toggleSelect: (id: number) => void;
 toggleAll: () => void; onBatchAccelerate: () => void; batchLoading: boolean;
 onSendUnindexed: () => void;
}) {
 // Animated counters
 const aTotal = useAnimatedCount(data?.total_urls || 0);
 const aIndexed = useAnimatedCount(data?.indexed || 0);
 const aNotIndexed = useAnimatedCount(data?.not_indexed || 0);
 const aExcluded = useAnimatedCount(data?.excluded || 0);
 const aSoft404 = useAnimatedCount(data?.soft_404 || 0);

 if (dashboardError) {
 return (
 <div className="flex flex-col items-center py-20 gap-3 text-gray-500">
 <AlertTriangle size={40} className="text-red-400" />
 <p role="alert" className="text-red-400">Không thể tải Dashboard — {dashboardError}</p>
 <button onClick={onRefresh}
 className="mt-1 px-4 py-2 bg-[#1A1D21] border border-gray-700 rounded-lg text-gray-300 hover:text-white transition-all flex items-center gap-2 text-sm">
 <RefreshCw size={14} /> Thử lại
 </button>
 </div>
 );
 }

 if (!data) {
 return (
 <div className="flex flex-col items-center py-20 gap-4 text-gray-500">
 <Database size={40} className="text-gray-600" />
 <p role="status">{dashboardLoading ? "Đang tải Dashboard..." : "Chọn workspace để xem Dashboard"}</p>
 </div>
 );
 }

 const cards = [
 { label: "Tổng URLs", value: aTotal, color: "gray", icon: Globe },
 { label: "Đã Index (tổng hợp cũ)", value: measuredRate(data) === null ? "Chưa đủ dữ liệu" : aIndexed, color: "emerald", icon: CheckCircle },
 { label: "Chưa Index (tổng hợp cũ)", value: measuredRate(data) === null ? "Chưa đủ dữ liệu" : aNotIndexed, color: "red", icon: XCircle },
 { label: "Excluded (tổng hợp cũ)", value: measuredRate(data) === null ? "Chưa đủ dữ liệu" : aExcluded, color: "orange", icon: Ban },
 { label: "Soft 404 (tổng hợp cũ)", value: measuredRate(data) === null ? "Chưa đủ dữ liệu" : aSoft404, color: "amber", icon: FileWarning },
 { label: "Tỷ lệ Google đã đo", value: rateLabel(data), color: "cyan", icon: TrendingUp },
 ];

 const colorMap: Record<string, string> = {
 gray: "from-gray-500/20 to-gray-600/5 border-gray-700",
 emerald: "from-emerald-500/20 to-emerald-600/5 border-emerald-500/30",
 red: "from-red-500/20 to-red-600/5 border-red-500/30",
 orange: "from-orange-500/20 to-orange-600/5 border-orange-500/30",
 amber: "from-amber-500/20 to-amber-600/5 border-amber-500/30",
 cyan: "from-cyan-500/20 to-cyan-600/5 border-cyan-500/30",
 };
 const textMap: Record<string, string> = {
 gray: "text-white", emerald: "text-emerald-400", red: "text-red-400",
 orange: "text-orange-400", amber: "text-amber-400", cyan: "text-cyan-400",
 };

 // Status bar chart data
 const statusEntries = [
 { key: "indexed", label: "Indexed", count: data.indexed, color: "bg-emerald-500" },
 { key: "not_indexed", label: "Not Indexed", count: data.not_indexed, color: "bg-red-500" },
 { key: "excluded", label: "Excluded", count: data.excluded, color: "bg-orange-500" },
 { key: "soft_404", label: "Soft 404", count: data.soft_404, color: "bg-amber-500" },
 { key: "pending", label: "Pending", count: data.pending, color: "bg-blue-500" },
 { key: "error", label: "Error", count: data.errors, color: "bg-gray-500" },
 ].filter(e => e.count > 0);

 return (
 <div className="space-y-5">
 {/* Action bar */}
 <div className="flex items-center gap-3">
 <button onClick={onScan} disabled={scanning}
 className="bg-gradient-to-r from-amber-500 to-orange-500 hover:from-amber-400 hover:to-orange-400 disabled:from-gray-700 disabled:to-gray-700 text-gray-900 disabled:text-gray-500 font-bold py-2.5 px-6 rounded-lg transition-all flex items-center gap-2 shadow-[0_0_20px_rgba(245,158,11,0.2)] active:scale-95 disabled:shadow-none">
 {scanning ? <><Loader2 size={18} className="animate-spin" />Đang quét... {scanProgress === null ? "—" : `${scanProgress.toFixed(0)}%`}</>
 : <><Scan size={18} />Quét toàn bộ Site</>}
 </button>
 <button onClick={onRefresh} className="px-3 py-2.5 bg-[#1A1D21] border border-gray-700 rounded-lg text-gray-400 hover:text-white transition-all">
 <RefreshCw size={16} />
 </button>
 <button onClick={onExport} className="flex items-center gap-1.5 px-3 py-2.5 bg-cyan-500/10 text-cyan-400 rounded-lg text-xs hover:bg-cyan-500/20 transition-all">
 <Download size={14} />Export CSV
 </button>
 {data.last_scan && (
 <span className="ml-auto text-xs text-gray-500">
 Scan gần nhất: {new Date(data.last_scan.started_at).toLocaleDateString("vi-VN")} 
 — {data.last_scan.checked_urls}/{data.last_scan.total_urls} URLs
 </span>
 )}
 </div>

 {/* Scan progress */}
 {scanning && (
 <div className="bg-[#1A1D21] border border-amber-500/30 rounded-xl p-4">
 <div className="flex items-center justify-between mb-2">
 <span className="text-sm text-amber-400 font-medium">🔍 Đang quét...</span>
 <div className="flex items-center gap-3">
 <span className="text-xs text-gray-400">{scanProgress === null ? "—" : `${scanProgress.toFixed(1)}%`}</span>
 <button onClick={onStopScan} className="text-[10px] bg-red-500/10 text-red-400 px-2 py-1 rounded hover:bg-red-500/20 transition-all font-semibold">Dừng Quét</button>
 </div>
 </div>
 <div className="w-full h-2 bg-gray-800 rounded-full overflow-hidden">
 <div className="h-full bg-gradient-to-r from-amber-500 to-orange-500 rounded-full transition-all duration-500"
 style={{ width: `${Math.min(scanProgress ?? 0, 100)}%` }} />
 </div>
 <p className="text-xs text-gray-500 mt-2 truncate">{scanStatus}</p>
 </div>
 )}

 {/* Overview Cards */}
 <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
 {cards.map(c => (
 <div key={c.label} className={`bg-gradient-to-br ${colorMap[c.color]} border rounded-xl p-4 text-center transition-all hover:scale-[1.02]`}>
 <c.icon size={20} className={`mx-auto mb-2 ${textMap[c.color]} opacity-60`} />
 <p className={`text-2xl font-bold ${textMap[c.color]}`}>{c.value}</p>
 <p className="text-gray-500 text-[10px] mt-1 uppercase tracking-wider">{c.label}</p>
 </div>
 ))}
 </div>

 {/* Status Distribution Bar */}
 {data.total_urls > 0 && (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <h3 className="text-white text-sm font-bold mb-4 flex items-center gap-2">
 <BarChart3 size={16} className="text-amber-400" />Kết quả kiểm tra đã lưu
 </h3>
 {/* Horizontal stacked bar */}
 <div className="w-full h-6 rounded-full overflow-hidden flex mb-3">
 {statusEntries.map(e => (
 <div key={e.key} className={`${e.color} h-full transition-all duration-700`}
 style={{ width: `${(e.count / data.total_urls) * 100}%` }}
 title={`${e.label}: ${e.count}`} />
 ))}
 </div>
 <div className="flex flex-wrap gap-4">
 {statusEntries.map(e => (
 <div key={e.key} className="flex items-center gap-2 text-xs">
 <div className={`w-3 h-3 rounded-sm ${e.color}`} />
 <span className="text-gray-400">{e.label}: <strong className="text-white">{e.count}</strong></span>
 <span className="text-gray-600">({((e.count / data.total_urls) * 100).toFixed(1)}%)</span>
 </div>
 ))}
 </div>
 </div>
 )}

 {/* Nguồn dữ liệu — nói rõ bao nhiêu URL do Google xác nhận, bao nhiêu là suy đoán */}
 {data && data.total_urls > 0 && data.method_breakdown && (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs">
 <span className="text-gray-400 font-medium">Nguồn dữ liệu:</span>
 <span className="text-emerald-400" title={CHECK_METHOD_BADGE.gsc_api.title}>
 ✅ Google xác nhận (GSC API): <strong>{data.method_breakdown.gsc_api}</strong>
 </span>
 <span className="text-orange-400" title={CHECK_METHOD_BADGE.crawler.title}>
 ≈ Suy đoán bằng crawler: <strong>{data.method_breakdown.crawler}</strong>
 </span>
 {data.method_breakdown.unknown > 0 && (
 <span className="text-gray-500" title={UNKNOWN_METHOD_BADGE.title}>
 ? Chưa rõ / đang chờ: <strong>{data.method_breakdown.unknown}</strong>
 </span>
 )}
 {(data.method_breakdown.errors ?? 0) > 0 && (
 <span className="text-red-400">Lỗi kiểm tra: <strong>{data.method_breakdown.errors}</strong></span>
 )}
 {!data.has_service_account && (
 <span className="text-cyan-400 ml-auto">
 Kết nối Google Search Console bằng OAuth của workspace để kiểm tra Google. Service Account là tùy chọn quản trị; Indexing API chỉ hỗ trợ nội dung đủ điều kiện của Google.
 </span>
 )}
 </div>
 )}

 <p className="text-xs text-gray-400">Google đã kiểm tra: {data.google_checked_urls ?? "—"}; chưa xác minh: {data.unknown_urls ?? "—"}; kiểm tra lỗi: {data.check_failed_urls ?? "—"}. Tổng hợp cũ gồm suy đoán crawler: {data.index_rate}%.</p>
 {/* URL Table */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 {/* Table header */}
 <div className="p-4 border-b border-gray-800 flex items-center gap-3 flex-wrap">
 <h3 className="text-white text-sm font-bold flex items-center gap-2">
 <Database size={16} className="text-amber-400" />URL Index Status
 </h3>

 {/* Filter buttons */}
 <div className="flex gap-1 ml-4 items-center flex-wrap">
 {["all", "indexed", "not_indexed", "excluded", "soft_404", "pending", "error"].map(f => {
 const cfg = f === "all" ? { label: "Tất cả", color: "text-gray-400" } : STATUS_CONFIG[f];
 const count = f === "all" ? data?.total_urls : (data?.status_breakdown?.[f] || 0);
 return (
 <button key={f} onClick={() => onFilterChange(f)}
 className={`px-2.5 py-1 rounded-lg text-[10px] font-medium transition-all whitespace-nowrap ${
 urlFilter === f ? "bg-amber-500/10 text-amber-400 border border-amber-500/30"
 : "text-gray-500 hover:text-gray-300 border border-transparent"
 }`}>
 {cfg?.label || f} {count ? `(${count})` : ""}
 </button>
 );
 })}

 {urlFilter === "not_indexed" && (data?.status_breakdown?.not_indexed > 0) && (
 <button
 onClick={onSendUnindexed}
 className="ml-3 flex items-center gap-1.5 px-3 py-1 bg-gradient-to-r from-red-500 to-orange-500 text-white text-[10px] font-bold rounded-md hover:from-red-400 hover:to-orange-400 shadow shadow-red-500/20 active:scale-95 transition-all whitespace-nowrap">
 <Zap size={12} /> Gửi {Math.min(data.status_breakdown.not_indexed, 500)} URL sang Submit & Monitor
 </button>
 )}
 </div>

 {/* Search */}
 <div className="relative ml-auto">
 <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" />
 <input value={urlSearch} onChange={e => onSearchChange(e.target.value)}
 placeholder="Tìm URL..." className="bg-[#111315] border border-gray-700 rounded-lg pl-8 pr-3 py-1.5 text-xs text-white w-48 focus:border-amber-500/50 focus:outline-none" />
 </div>
 </div>

 {/* Batch action bar */}
 {selectedIds.size > 0 && (
 <div className="px-4 py-2.5 border-b border-amber-500/20 bg-amber-500/5 flex items-center gap-3 flex-wrap">
 <span className="text-xs text-amber-400 font-medium">
 <SquareCheck size={14} className="inline mr-1" />{selectedIds.size} URL đã chọn
 </span>
 <button onClick={onBatchAccelerate} disabled={batchLoading}
 className="flex items-center gap-1.5 px-3 py-1 bg-gradient-to-r from-red-500 to-orange-500 text-white text-xs font-bold rounded-lg hover:from-red-400 hover:to-orange-400 transition-all active:scale-95">
 {batchLoading ? <Loader2 size={12} className="animate-spin" /> : <Zap size={12} />}
 Submit & Monitor ({selectedIds.size})
 </button>
 <button onClick={onExport} className="flex items-center gap-1.5 px-3 py-1 bg-cyan-500/10 text-cyan-400 text-xs rounded-lg hover:bg-cyan-500/20 transition-all">
 <Download size={12} />Export
 </button>
 <button onClick={() => toggleAll()} className="ml-auto text-xs text-gray-500 hover:text-gray-300 transition-all">Bỏ chọn tất cả</button>
 </div>
 )}

 {/* Table body */}
 <div className="overflow-x-auto">
 <table className="w-full text-sm">
 <thead>
 <tr className="border-b border-gray-800 text-gray-500 text-xs uppercase">
 <th className="px-3 py-3 w-10">
 <button onClick={toggleAll} className="text-gray-500 hover:text-amber-400 transition-all">
 {selectedIds.size === urlRecords.length && urlRecords.length > 0
 ? <SquareCheck size={16} className="text-amber-400" />
 : <Square size={16} />}
 </button>
 </th>
 <th className="px-3 py-3 text-left">URL</th>
 <th className="px-3 py-3 text-left w-28">Trạng thái</th>
 <th className="px-3 py-3 text-left w-24">Nguồn</th>
 <th className="px-3 py-3 text-left">Chi tiết</th>
 <th className="px-3 py-3 text-left w-28">Checked</th>
 </tr>
 </thead>
 <tbody className="divide-y divide-gray-800/60">
 {urlsLoading ? (
 <tr><td colSpan={6} role="status" className="px-4 py-12 text-center text-gray-500">Đang tải danh sách URL...</td></tr>
 ) : urlsError ? (
 <tr><td colSpan={6} className="px-4 py-12 text-center text-gray-500">
 <AlertTriangle size={24} className="mx-auto mb-2 text-red-400" />
 <p role="alert" className="text-red-400">Không thể tải danh sách URL — {urlsError}</p>
 <button onClick={() => onPageChange(1)}
 className="mt-3 inline-flex items-center gap-1.5 text-[10px] bg-amber-500/10 text-amber-400 border border-amber-500/20 px-3 py-1.5 rounded-lg hover:bg-amber-500/20 transition-all">
 <RefreshCw size={9} /> Thử lại
 </button>
 </td></tr>
 ) : urlRecords.length === 0 ? (
 <tr><td colSpan={6} className="px-4 py-12 text-center text-gray-500">
 {data?.total_urls ? "Không có URL nào khớp filter" : "Chưa có dữ liệu — nhấn 'Quét toàn bộ Site' để bắt đầu"}
 </td></tr>
 ) : urlRecords.map(r => {
 const cfg = STATUS_CONFIG[r.status] || STATUS_CONFIG.error;
 const Icon = cfg.icon;
 const method = rowMethodBadge(r);
 const isSelected = selectedIds.has(r.id);
 return (
 <tr key={r.id} className={`transition-colors cursor-pointer ${isSelected ? "bg-amber-500/5" : "hover:bg-white/[0.02]"}`}
 onClick={() => toggleSelect(r.id)}>
 <td className="px-3 py-3 text-center">
 {isSelected
 ? <SquareCheck size={16} className="text-amber-400" />
 : <Square size={16} className="text-gray-600" />}
 </td>
 <td className="px-3 py-3">
 <a href={r.url} target="_blank" rel="noreferrer"
 onClick={e => e.stopPropagation()}
 className="font-mono text-xs text-gray-300 hover:text-amber-400 transition-colors truncate block max-w-full md:w-[400px]"
 title={r.url}>
 {r.url.replace(/^https?:\/\/[^/]+/, "")}
 </a>
 </td>
 <td className="px-3 py-3">
 <span className={`flex items-center gap-1.5 text-xs font-medium ${cfg.color}`}>
 <Icon size={13} />{cfg.label}
 </span>
 </td>
 <td className="px-3 py-3">
 <span title={method.title}
 className={`inline-block px-1.5 py-0.5 rounded border text-[10px] font-medium whitespace-nowrap ${method.color}`}>
 {method.label}
 </span>
 <p className="text-xs text-gray-500">Nguồn: {r.source ?? "chưa rõ"} · Property thực tế: {r.site_url_used ?? "chưa rõ"} · Quan sát: {r.observed_at ?? "chưa rõ"}</p>
 </td>
 <td className="px-3 py-3 text-xs text-gray-500 max-w-[250px] truncate"
 title={r.verdict || r.coverage_state || ""}>
 {r.verdict || r.coverage_state || "—"}
 </td>
 <td className="px-3 py-3 text-xs text-gray-500">
 {r.checked_at ? new Date(r.checked_at).toLocaleDateString("vi-VN") : "—"}
 {r.days_since_checked > 0 && <span className="text-gray-600 ml-1">({r.days_since_checked}d)</span>}
 </td>
 </tr>
 );
 })}
 </tbody>
 </table>
 </div>

 {/* Pagination */}
 {urlPagination.total_pages > 1 && (
 <div className="p-3 border-t border-gray-800 flex items-center justify-between">
 <span className="text-xs text-gray-500">
 {urlPagination.total} URLs — Trang {urlPagination.page}/{urlPagination.total_pages}
 </span>
 <div className="flex gap-1 mr-20">
 <button onClick={() => onPageChange(urlPagination.page - 1)} disabled={urlPagination.page <= 1}
 className="p-1.5 rounded bg-gray-800 text-gray-400 disabled:opacity-30 hover:bg-gray-700">
 <ChevronLeft size={14} />
 </button>
 <button onClick={() => onPageChange(urlPagination.page + 1)} disabled={urlPagination.page >= urlPagination.total_pages}
 className="p-1.5 rounded bg-gray-800 text-gray-400 disabled:opacity-30 hover:bg-gray-700">
 <ChevronRight size={14} />
 </button>
 </div>
 </div>
 )}
 </div>
 </div>
 );
}


// ══════════════════════════════════════
// CHECK TAB
// ══════════════════════════════════════

interface CheckTabProps {
 onSaved: () => void;
 workspaceId: number;
 urls: string; setUrls: (v: string) => void;
 domain: string; setDomain: (v: string) => void;
 loading: boolean; result: CheckResult | null; onCheck: () => void;
}

function CheckTab({ workspaceId, onSaved, urls, setUrls, domain, setDomain, loading, result, onCheck }: CheckTabProps) {
 const [hybridResults, setHybridResults] = useState<HybridRow[]>([]);
 const [hybridLoading, setHybridLoading] = useState(false);
 const [hybridProgress, setHybridProgress] = useState({ current: 0, total: 0 });
 const [checkMode, setCheckMode] = useState<"fast" | "accurate">("accurate");
 const [hybridError, setHybridError] = useState("");

 // Hybrid check — calls /inspect-bulk for accurate verification
 const handleHybridCheck = async () => {
 const urlList = urls.split("\n").map((u: string) => u.trim()).filter(Boolean);
 if (!urlList.length) return;
 setHybridLoading(true); setHybridResults([]);
 setHybridProgress({ current: 0, total: urlList.length });
 let accumulated: HybridRow[] = [];
 try {
 // Get site_url from domain
 const siteUrl = domain ? `https://${domain.replace(/^https?:\/\//, "")}` : "";
 
 for (let i = 0; i < urlList.length; i += 50) {
 const chunk = urlList.slice(i, i + 50);
 const res = await fetch(`${API}/api/v1/index/inspect-bulk`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ urls: chunk, site_url: siteUrl, workspace_id: workspaceId }),
 });
 const data = await res.json();
 if (!res.ok) throw new Error(`Không hoàn tất kiểm tra (HTTP ${res.status})`);
 if (data.results) {
 accumulated = accumulated.concat(data.results);
 setHybridResults([...accumulated]);
 }
 setHybridProgress({ current: Math.min(i + chunk.length, urlList.length), total: urlList.length });
 if (i + 50 < urlList.length) await new Promise(r => setTimeout(r, 3000));
 }
 } catch (e: unknown) { setHybridError(`Kiểm tra index thất bại: ${errorText(e)}`); }
 finally { setHybridLoading(false); }
 };


 return (
 <div className="space-y-5">
 <CmsUrlSource key={workspaceId} workspaceId={workspaceId} onSaved={onSaved} />
 {hybridError && (
 <div className="flex items-center justify-between gap-3 rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-2.5 text-xs text-red-300">
 <span>⚠️ {hybridError}</span>
 <button onClick={() => setHybridError("")} className="shrink-0 rounded-md border border-red-500/40 px-2.5 py-1 text-[11px] font-semibold text-red-200 hover:bg-red-500/20 transition-colors">Đóng</button>
 </div>
 )}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-6">
 <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
 <div>
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-2">
 Danh sách URLs (mỗi dòng 1 URL, hỗ trợ hàng ngàn URL, quét theo batch 50 điểm/lần)
 </label>
 <textarea value={urls} onChange={(e) => setUrls(e.target.value)}
 placeholder={"https://example.com/bai-viet-1\nhttps://example.com/bai-viet-2"}
 rows={6} className="w-full bg-[#111315] border border-gray-700 rounded-lg px-4 py-3 text-white text-sm placeholder:text-gray-600 focus:border-amber-500/50 focus:outline-none transition-all resize-y font-mono" />
 </div>
 <div className="space-y-4">
 <div>
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-2">Domain chính</label>
 <input value={domain} onChange={e => setDomain(e.target.value)}
 placeholder="example.com" className="w-full bg-[#111315] border border-gray-700 rounded-lg px-4 py-3 text-white text-sm placeholder:text-gray-600 focus:border-amber-500/50 focus:outline-none" />
 </div>
 <div className="bg-[#111315] border border-gray-700/50 rounded-lg p-3 text-xs space-y-1.5">
 <p className="text-amber-400 font-bold">🔍 Hệ thống Kiểm tra 3 Lớp:</p>
 <p className="text-gray-400"><strong className="text-emerald-400">Layer 1:</strong> GSC URL Inspection API — dữ liệu do Google trả về</p>
 <p className="text-gray-400"><strong className="text-blue-400">Layer 2:</strong> Google site: search — chỉ là tín hiệu tham khảo</p>
 <p className="text-gray-400"><strong className="text-orange-400">Layer 3:</strong> Crawler heuristic — suy đoán, chưa hỏi Google</p>
 <div className="border-t border-gray-700/50 pt-1.5 mt-1.5">
 <p className="text-cyan-400 text-[11px]">Kết nối OAuth Search Console của workspace để dùng GSC URL Inspection.</p>
 </div>
 </div>
 </div>
 </div>
 {/* Check mode toggle */}
 <div className="flex flex-wrap items-center gap-3 mb-3">
 <button onClick={() => setCheckMode("accurate")}
 className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all ${checkMode === "accurate" ? "bg-amber-500/20 text-amber-400 border border-amber-500/40" : "bg-gray-800 text-gray-500 border border-gray-700"}`}>
 🎯 Kiểm tra chính xác (3 lớp)
 </button>
 <button onClick={() => setCheckMode("fast")}
 className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all ${checkMode === "fast" ? "bg-amber-500/20 text-amber-400 border border-amber-500/40" : "bg-gray-800 text-gray-500 border border-gray-700"}`}>
 ⚡ Kiểm tra nhanh (crawler)
 </button>
 </div>
 <button
 onClick={checkMode === "accurate" ? handleHybridCheck : onCheck}
 disabled={(checkMode === "accurate" ? hybridLoading : loading) || !urls.trim()}
 className="bg-amber-500 hover:bg-amber-400 disabled:bg-gray-700 disabled:text-gray-500 text-gray-900 font-bold py-2.5 px-6 rounded-lg transition-all flex items-center gap-2 shadow-[0_0_15px_rgba(245,158,11,0.2)] active:scale-95 disabled:shadow-none">
 {(checkMode === "accurate" ? hybridLoading : loading) ? <><Loader2 size={18} className="animate-spin" />Đang kiểm tra...</> : <><CheckCircle size={18} />Kiểm tra Index</>}
 </button>
 </div>

 {/* Progress */}
 {hybridLoading && (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
 <div className="flex flex-wrap items-center gap-3 mb-2">
 <Loader2 size={16} className="animate-spin text-amber-400" />
 <span className="text-sm text-gray-400">Đang kiểm tra {hybridProgress.current}/{hybridProgress.total} URLs...</span>
 </div>
 <div className="w-full bg-gray-800 rounded-full h-1.5">
 <div className="bg-amber-500 h-1.5 rounded-full transition-all duration-300"
 style={{ width: `${hybridProgress.total > 0 ? (hybridProgress.current / hybridProgress.total * 100) : 0}%` }} />
 </div>
 </div>
 )}

 {/* ACCURATE MODE RESULTS */}
 {checkMode === "accurate" && hybridResults.length > 0 && !hybridLoading && (
 <div className="space-y-4">
 {/* Summary cards */}
 <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
 <SummaryCard label="Tổng" value={hybridResults.length} color="gray" />
 <SummaryCard label="Google xác nhận đã index" value={googleRowsMeasurement(hybridResults).google_indexed_urls || 0} color="emerald" />
 <SummaryCard label="Tìm thấy qua Search" value={hybridResults.filter(r => r.check_method === "google_search" && r.status === "indexed").length} color="red" />
 <SummaryCard label="Excluded" value={hybridResults.filter(r => ["excluded", "soft_404"].includes(r.status)).length} color="amber" />
 <SummaryCard label="Tỷ lệ Google đã đo" value={rateLabel(googleRowsMeasurement(hybridResults))} color="cyan" />
 </div>

 {/* Results table */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 <MetricLegend
 keys={["im_status", "im_layers"]}
 label="Độ tin cậy và Layers nghĩa là gì?"
 />
 <div className="overflow-x-auto">
 <table className="w-full text-sm">
 <thead><tr className="border-b border-gray-800 text-gray-500 text-xs uppercase">
 <th className="px-4 py-3 text-left">URL</th>
 <th className="px-3 py-3 text-left cursor-help decoration-dotted underline underline-offset-4 decoration-gray-600" title={glossaryTitle("im_status")}>Trạng thái</th>
 <th className="px-3 py-3 text-left cursor-help decoration-dotted underline underline-offset-4 decoration-gray-600" title={glossaryTitle("im_layers")}>Phương pháp</th>
 <th className="px-3 py-3 text-left cursor-help decoration-dotted underline underline-offset-4 decoration-gray-600" title="Nguồn đo; không phải xác suất chính xác">Phương pháp đo</th>
 <th className="px-3 py-3 text-left cursor-help decoration-dotted underline underline-offset-4 decoration-gray-600" title={glossaryTitle("im_layers")}>Layers</th>
 <th className="px-4 py-3 text-left">Lý do</th>
 </tr></thead>
 <tbody className="divide-y divide-gray-800/60">
 {hybridResults.map((r, i) => {
 const sc = STATUS_CONFIG[r.status] || STATUS_CONFIG.error;
 const mc = rowMethodBadge(r);
 const Icon = sc.icon;

 return (
 <tr key={i} className="hover:bg-white/[0.02]">
 <td className="px-4 py-3 font-mono text-xs text-gray-300 max-w-[240px]"><div className="truncate" title={r.url}>{r.url}</div></td>
 <td className="px-3 py-3"><span className={`flex items-center gap-1.5 text-xs font-medium ${sc.color}`}><Icon size={13} />{hybridStatusLabel(r)}</span></td>
 <td className="px-3 py-3"><span className={`px-2 py-0.5 rounded text-[10px] font-bold ${mc.color}`}>{mc.label}</span></td>
 <td className="px-3 py-3">
 <span className="text-xs text-gray-400">{rowProvenance(r) === "google_verified" ? "GSC URL Inspection" : r.check_method === "google_search" ? "Tín hiệu Search" : "Ước lượng / chưa xác minh"}</span>
 </td>
 <td className="px-3 py-3 text-[10px] text-gray-500">{(r.layers_tried || []).join(" → ")}</td>
 <td className="px-4 py-3 text-xs text-gray-500 max-w-[220px] truncate" title={r.reason}>{r.reason || "—"}<div className="whitespace-normal">{gscDiagnosticLabel(r.diagnostics?.gsc_api)} {r.diagnostics?.gsc_api?.site_url_used && <span>Property: {r.diagnostics.gsc_api.site_url_used}</span>} <a href="/settings/google" className="underline">Kiểm tra kết nối Google</a></div></td>
 </tr>
 );
 })}
 </tbody>
 </table>
 </div>
 </div>
 </div>
 )}

 {/* FAST MODE RESULTS (old) */}
 {checkMode === "fast" && result && !loading && (
 <div className="space-y-4">
 <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
 <SummaryCard label="Tổng" value={result.total_unique} color="gray" />
 <SummaryCard label="Đã Index" value={result.summary?.indexed || 0} color="emerald" />
 <SummaryCard label="Chưa Index" value={(result.summary?.not_indexed || 0) + (result.summary?.excluded || 0)} color="red" />
 <SummaryCard label="Soft 404" value={result.summary?.soft_404 || 0} color="amber" />
 <SummaryCard label="Pending" value={result.summary?.pending || 0} color="blue" />
 <SummaryCard label="Tỉ lệ (trên URL đã kiểm)" value={result.results.length ? `${Math.round(((result.summary?.indexed || 0) / result.results.length) * 100)}%` : "—"} color="cyan" />
 </div>
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 <div className="overflow-x-auto">
 <table className="w-full text-sm">
 <thead><tr className="border-b border-gray-800 text-gray-500 text-xs uppercase">
 <th className="px-4 py-3 text-left">URL</th>
 <th className="px-3 py-3 text-left">Loại</th>
 <th className="px-3 py-3 text-left">Trạng thái</th>
 <th className="px-3 py-3 text-left">Lý do</th>
 <th className="px-3 py-3 text-left">Sitemap</th>
 <th className="px-4 py-3 text-left">Gợi ý</th>
 </tr></thead>
 <tbody className="divide-y divide-gray-800/60">
 {result.results?.map((r, i) => {
 const sc = STATUS_CONFIG[r.status] || STATUS_CONFIG.error;
 const tc = URL_TYPE_CONFIG[r.url_type] || { label: r.url_type, color: "text-gray-400 bg-gray-500/10" };
 const Icon = sc.icon;
 return (
 <tr key={i} className="hover:bg-white/[0.02]">
 <td className="px-4 py-3 font-mono text-xs text-gray-300 max-w-[280px]"><div className="truncate" title={r.url}>{r.url}</div></td>
 <td className="px-3 py-3"><span className={`px-2 py-0.5 rounded text-[10px] font-bold ${tc.color}`}>{tc.label}</span></td>
 <td className="px-3 py-3"><span className={`flex items-center gap-1.5 text-xs font-medium ${sc.color}`}><Icon size={13} />{sc.label}</span></td>
 <td className="px-3 py-3 text-xs text-gray-500 max-w-[160px] truncate">{r.reason || "—"}</td>
 <td className="px-3 py-3 text-xs">{r.has_sitemap_entry ? <span className="text-emerald-400">✓</span> : <span className="text-gray-600">✗</span>}</td>
 <td className="px-4 py-3 text-xs text-gray-500 max-w-[240px]">{r.suggestion}</td>
 </tr>
 );
 })}
 </tbody>
 </table>
 </div>
 </div>
 </div>
 )}

 {loading && <LoadingSpinner />}
 </div>
 );
}


// ══════════════════════════════════════
// ACCELERATE TAB
// ══════════════════════════════════════

interface AccelerateTabProps {
 urls: string; setUrls: (v: string) => void;
 sitemapUrl: string; setSitemapUrl: (v: string) => void;
 loading: boolean; result: AccelResult | null; onAccelerate: () => void;
}

function AccelerateTab({ urls, setUrls, sitemapUrl, setSitemapUrl, loading, result, onAccelerate }: AccelerateTabProps) {
 return (
 <div className="space-y-5">
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-6">
 <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
 <div>
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-2">URLs cần ép Index (Hỗ trợ hàng ngàn URL, quét batch 50 URLs/lượt)</label>
 <textarea value={urls} onChange={e => setUrls(e.target.value)}
 placeholder={"https://example.com/bai-viet-moi-1\nhttps://example.com/bai-viet-moi-2"}
 rows={6} className="w-full bg-[#111315] border border-gray-700 rounded-lg px-4 py-3 text-white text-sm placeholder:text-gray-600 focus:border-amber-500/50 focus:outline-none transition-all resize-y font-mono" />
 </div>
 <div>
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-2">Sitemap URL (để ping Bing)</label>
 <input value={sitemapUrl} onChange={e => setSitemapUrl(e.target.value)}
 placeholder="https://example.com/sitemap.xml"
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-4 py-3 text-white text-sm placeholder:text-gray-600 focus:border-amber-500/50 focus:outline-none" />
 <div className="mt-3 bg-[#111315] border border-gray-700/50 rounded-lg p-3 text-xs text-gray-500 space-y-1.5">
 <p className="text-amber-400 font-bold">⚡ Hệ thống sẽ làm thật:</p>
 <p>• Gửi URL tới Google Indexing API (chỉ website có kênh gửi trực tiếp, URL thuộc website đã xác minh)</p>
 <p>• Ping sitemap tới Bing (Google đã ngừng nhận ping từ 2023)</p>
 <p className="text-gray-400">Kết quả hiện đúng những gì đã gửi được; các việc thủ công nên làm được ghi riêng. Kiểm lại trạng thái index ở tab Kiểm tra sau 3–7 ngày.</p>
 </div>
 </div>
 </div>
 <button onClick={onAccelerate} disabled={loading || !urls.trim()}
 className="bg-gradient-to-r from-red-500 to-orange-500 hover:from-red-400 hover:to-orange-400 disabled:from-gray-700 disabled:to-gray-700 text-white disabled:text-gray-500 font-bold py-2.5 px-6 rounded-lg transition-all flex items-center gap-2 shadow-[0_0_15px_rgba(239,68,68,0.2)] active:scale-95 disabled:shadow-none">
 {loading ? <><Loader2 size={18} className="animate-spin" />Đang gửi...</> : <><Send size={18} />Submit & Monitor</>}
 </button>
 </div>

 {loading && <LoadingSpinner />}

 {result && !loading && (
 <div className="space-y-4">
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <h3 className="text-white font-bold text-sm mb-3 flex items-center gap-2">
 <Zap size={16} className="text-amber-400" />Kết quả — {result.total_processed} URLs
 </h3>
 {result.summary?.map((s: string, i: number) => <p key={i} className="text-sm text-gray-400 mb-1">{s}</p>)}
 </div>
 {(result.action_plan?.length ?? 0) > 0 && (
 <div className="bg-[#1A1D21] border border-amber-500/20 rounded-xl p-5">
 <h3 className="text-amber-400 font-bold text-sm mb-3">⚡ Action Plan</h3>
 {(result.action_plan ?? []).map((p: string, i: number) => <p key={i} className="text-sm text-gray-300 mb-2">{p}</p>)}
 </div>
 )}
 {result.results?.map((r, i) => {
 const tc = URL_TYPE_CONFIG[r.url_type] || { label: r.url_type, color: "text-gray-400 bg-gray-500/10" };
 return (
 <div key={i} className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
 <div className="flex flex-wrap items-center gap-3 mb-2">
 <p className="text-white text-sm font-mono truncate flex-1">{r.url}</p>
 <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${tc.color}`}>{tc.label}</span>
 </div>
 <div className="flex items-center gap-4 text-xs text-gray-500 mb-2">
 <span>Google Indexing API: <strong className={r.google_api_submitted ? "text-emerald-400" : "text-gray-400"}>{r.google_api_submitted ? "đã nhận" : "chưa gửi / không nhận"}</strong></span>
 <span className="text-gray-600">Đã nhận ≠ đã index</span>
 </div>
 <ul className="space-y-1">{r.actions_taken?.map((a: string, j: number) => (
 <li key={j} className="text-xs text-gray-400 flex items-start gap-2"><span className="text-amber-400 shrink-0">→</span>{a}</li>
 ))}</ul>
 </div>
 );
 })}
 </div>
 )}
 </div>
 );
}


// ══════════════════════════════════════
// HISTORY TAB
// ══════════════════════════════════════

function HistoryTab({ sessions, onRefresh }: { sessions: ScanSession[]; onRefresh: () => void }) {
 return (
 <div className="space-y-4">
 <div className="flex items-center justify-between">
 <h3 className="text-white text-sm font-bold flex items-center gap-2">
 <History size={16} className="text-amber-400" />Lịch sử Scan ({sessions.length})
 </h3>
 <button onClick={onRefresh} className="text-gray-500 hover:text-gray-300 transition-all"><RefreshCw size={14} /></button>
 </div>

 {sessions.length === 0 ? (
 <div className="flex flex-col items-center py-16 text-gray-500">
 <Clock size={36} className="text-gray-600 mb-3" />
 <p>Chưa có lịch sử scan. Nhấn &ldquo;Quét toàn bộ Site&rdquo; ở tab Dashboard.</p>
 </div>
 ) : sessions.map(s => {
 const summary = legacySummary(s.results_summary);
 const cms = summary.source === "cms_inspection" && summary.schema_version === 1;
 const indexed = historicalCount(cms ? summary.google_indexed_urls : summary.indexed);
 const rate = cms ? (typeof summary.measured_google_index_rate === "number" ? summary.measured_google_index_rate : "Chưa rõ") : (typeof indexed === "number" && s.total_urls > 0 ? ((indexed / s.total_urls) * 100).toFixed(1) : "Chưa rõ");
 const observations = Array.isArray(summary.observations) ? summary.observations : [];
 const statusColor = s.status === "completed" ? "text-emerald-400" :
 s.status === "running" ? "text-amber-400" : "text-red-400";
 return (
 <div key={s.id} className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
 <div className="flex items-center justify-between mb-3">
 <div className="flex items-center gap-3">
 <div className={`w-2 h-2 rounded-full ${
 s.status === "completed" ? "bg-emerald-400" :
 s.status === "running" ? "bg-amber-400 animate-pulse" : "bg-red-400"
 }`} />
 <span className="text-white text-sm font-medium">
 {s.started_at ? new Date(s.started_at).toLocaleString("vi-VN") : "N/A"}
 </span>
 <span className={`text-xs font-medium ${statusColor} uppercase`}>{s.status}</span>
 </div>
 <span className="text-xs text-gray-500">{s.checked_urls}/{s.total_urls} URLs</span>
 </div>
 {cms && <div className="text-xs text-gray-400 space-y-1">
 <p>Nguồn: cms_inspection · Hợp lệ: {historicalCount(summary.accepted)} · Chưa thử: {historicalCount(summary.unattempted)}. Tỷ lệ chỉ thuộc batch; lỗi lịch sử cũ vẫn còn.</p>
 {observations.map((row, i) => { const o = legacySummary(row); return <p key={i} className="break-all">{typeof o.url === "string" ? o.url : "URL chưa rõ"} · Property thực tế: {typeof o.site_url_used === "string" ? o.site_url_used : "chưa rõ"} · Quan sát: {typeof o.observed_at === "string" ? o.observed_at : "chưa rõ"}</p>; })}
 </div>}
 {/* Mini stats */}
 <div className="flex gap-4 text-xs">
 <span className="text-emerald-400">✅ Indexed: {indexed}</span>
 <span className="text-red-400">❌ Not Indexed: {historicalCount(summary.not_indexed)}</span>
 <span className="text-amber-400">⚠️ Soft 404: {historicalCount(summary.soft_404)}</span>
 <span className="text-orange-400">🚫 Excluded: {historicalCount(summary.excluded)}</span>
 <span className="text-gray-400">❓ Error: {historicalCount(summary.errors)}</span>
 <span className="text-cyan-400 ml-auto font-bold">{cms ? "GSC trong batch" : "Tổng hợp cũ (gồm crawler)"}: {rate}{typeof rate === "number" || rate !== "Chưa rõ" ? "%" : ""}</span>
 </div>
 </div>
 );
 })}
 </div>
 );
}


// ══════════════════════════════════════
// Shared Components
// ══════════════════════════════════════

function LoadingSpinner() {
 return (
 <div className="flex flex-col items-center py-16 gap-4">
 <div className="relative"><div className="w-16 h-16 border-4 border-gray-700 rounded-full" /><div className="absolute inset-0 w-16 h-16 border-4 border-amber-500 border-t-transparent rounded-full animate-spin" /></div>
 <p className="text-gray-400 text-sm">Đang xử lý...</p>
 </div>
 );
}

function SummaryCard({ label, value, color }: { label: string; value: number | string; color: string }) {
 const colors: Record<string, string> = {
 gray: "border-gray-700", emerald: "border-emerald-500/30", red: "border-red-500/30",
 amber: "border-amber-500/30", cyan: "border-cyan-500/30", blue: "border-blue-500/30",
 };
 const textColors: Record<string, string> = {
 gray: "text-white", emerald: "text-emerald-400", red: "text-red-400",
 amber: "text-amber-400", cyan: "text-cyan-400", blue: "text-blue-400",
 };
 return (
 <div className={`bg-[#1A1D21] border ${colors[color]} rounded-xl p-3 text-center`}>
 <p className={`text-xl font-bold ${textColors[color]}`}>{value}</p>
 <p className="text-gray-500 text-[10px] mt-0.5">{label}</p>
 </div>
 );
}
