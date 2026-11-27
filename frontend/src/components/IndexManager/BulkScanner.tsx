"use client";

import React, { useState, useEffect, useCallback, useRef } from "react";
import {
 Globe,
 Play,
 Pause,
 Download,
 CheckCircle,
 XCircle,
 AlertTriangle,
 Clock,
 Loader2,
 Send,
 ExternalLink,
 EyeOff,
 ChevronDown,
 X,
 RefreshCw,
 FileDown,
} from "lucide-react";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "";

// ══════════════════════════════════════════════════════════════════════
// Types
// ══════════════════════════════════════════════════════════════════════

interface Workspace {
 id: number;
 name: string;
 site_url: string;
}

interface ScanProgress {
 status: string;
 progress_pct: number;
 current_url: string;
 eta_seconds: number;
 stats: Record<string, number>;
 checked: number;
 total: number;
}

interface UrlResult {
 id: number;
 workspace_id: number;
 url: string;
 status: string;
 verdict: string;
 coverage_state: string;
 robots_txt_state: string;
 indexing_state: string;
 page_fetch_state: string;
 last_crawl_time: string;
 published_date: string;
 checked_at: string;
 submitted_at: string;
 submission_status: string;
 days_since_checked: number;
}

interface ScanResultsData {
 summary: Record<string, any>;
 urls: UrlResult[];
 paginate: { page: number; per_page: number; total_pages: number; total_items: number };
}

interface SubmitPreview {
 urls_to_submit: { id: number; url: string; reason: string; published_date: string; priority: string }[];
 total: number;
 daily_quota_remaining: number;
 warning: string | null;
}

// ══════════════════════════════════════════════════════════════════════
// Status badges
// ══════════════════════════════════════════════════════════════════════

const STATUS_BADGES: Record<string, { label: string; classes: string; icon: React.ElementType }> = {
 indexed: { label: "Indexed", classes: "bg-emerald-500/15 text-emerald-400 border-emerald-500/30", icon: CheckCircle },
 not_indexed: { label: "Not Indexed", classes: "bg-red-500/15 text-red-400 border-red-500/30", icon: XCircle },
 soft_404: { label: "Soft 404", classes: "bg-orange-500/15 text-orange-400 border-orange-500/30", icon: AlertTriangle },
 excluded: { label: "Blocked", classes: "bg-gray-500/15 text-gray-400 border-gray-500/30", icon: EyeOff },
 pending: { label: "Pending", classes: "bg-blue-500/15 text-blue-400 border-blue-500/30", icon: Clock },
 error: { label: "Error", classes: "bg-amber-500/15 text-amber-400 border-amber-500/30", icon: AlertTriangle },
};

function StatusBadge({ status }: { status: string }) {
 const cfg = STATUS_BADGES[status] || STATUS_BADGES.error;
 const Icon = cfg.icon;
 return (
 <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border ${cfg.classes} ${status === "pending" ? "animate-pulse" : ""}`}>
 <Icon className="w-3 h-3" />
 {cfg.label}
 </span>
 );
}

// ══════════════════════════════════════════════════════════════════════
// Helpers
// ══════════════════════════════════════════════════════════════════════

function formatEta(seconds: number): string {
 if (seconds <= 0) return "—";
 const m = Math.floor(seconds / 60);
 const s = Math.floor(seconds % 60);
 return m > 0 ? `${m}m ${s}s` : `${s}s`;
}

function shortenUrl(url: string, maxLen = 60): string {
 try {
 const u = new URL(url);
 const path = u.pathname + u.search;
 return path.length > maxLen ? path.slice(0, maxLen) + "…" : path;
 } catch {
 return url.length > maxLen ? url.slice(0, maxLen) + "…" : url;
 }
}

// ══════════════════════════════════════════════════════════════════════
// Main Component
// ══════════════════════════════════════════════════════════════════════

export default function BulkScanner() {
 // State
 const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
 const [selectedWs, setSelectedWs] = useState<number | "all">("all");
 const [scanning, setScanning] = useState(false);
 const [sessionIds, setSessionIds] = useState<string[]>([]);
 const [progress, setProgress] = useState<ScanProgress | null>(null);
 const [results, setResults] = useState<ScanResultsData | null>(null);
 const [filterTab, setFilterTab] = useState("all");
 const [currentPage, setCurrentPage] = useState(1);
 const [selectedRows, setSelectedRows] = useState<Set<number>>(new Set());
 const [showModal, setShowModal] = useState(false);
 const [submitPreview, setSubmitPreview] = useState<SubmitPreview | null>(null);
 const [submitting, setSubmitting] = useState(false);
 const [toast, setToast] = useState<string | null>(null);
 const [sortBy, setSortBy] = useState("published_date_desc");
 const pollingRef = useRef<NodeJS.Timeout | null>(null);

 // ── Load workspaces ───────────────────────────────────────────────

 useEffect(() => {
 fetch(`${API_BASE}/api/v1/workspaces/`)
 .then(r => r.json())
 .then(data => {
 const wsList = Array.isArray(data) ? data : data.workspaces || [];
 setWorkspaces(wsList);
 if (wsList.length > 0) setSelectedWs(wsList[0].id);
 })
 .catch(() => setWorkspaces([]));
 }, []);

 // ── Toast auto-dismiss ────────────────────────────────────────────

 useEffect(() => {
 if (toast) {
 const t = setTimeout(() => setToast(null), 5000);
 return () => clearTimeout(t);
 }
 }, [toast]);

 // ── Start scan ────────────────────────────────────────────────────

 const startScan = useCallback(async () => {
 setScanning(true);
 setProgress(null);
 setResults(null);
 setSelectedRows(new Set());

 try {
 const body = selectedWs === "all"
 ? { workspace_id: workspaces[0]?.id || 1, scan_all_sites: true, limit: 500 }
 : { workspace_id: selectedWs, scan_all_sites: false, limit: 500 };

 const res = await fetch(`${API_BASE}/api/v1/index/bulk-scan/start`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify(body),
 });

 if (!res.ok) throw new Error(`HTTP ${res.status}`);
 const data = await res.json();
 setSessionIds(data.session_ids || []);
 setToast("✅ Bulk scan started!");

 // Start polling progress for first session
 if (data.session_ids?.length > 0) {
 startPolling(data.session_ids[0]);
 }
 } catch (err) {
 setToast("❌ Failed to start scan");
 setScanning(false);
 }
 }, [selectedWs, workspaces]);

 // ── Poll progress ─────────────────────────────────────────────────

 const startPolling = useCallback((sessionId: string) => {
 if (pollingRef.current) clearInterval(pollingRef.current);

 pollingRef.current = setInterval(async () => {
 try {
 const res = await fetch(`${API_BASE}/api/v1/index/bulk-scan/progress-poll/${sessionId}`);
 const data: ScanProgress = await res.json();
 setProgress(data);

 if (data.status === "completed" || data.status === "failed") {
 clearInterval(pollingRef.current!);
 pollingRef.current = null;
 setScanning(false);

 if (data.status === "completed") {
 setToast("🎉 Scan completed!");
 loadResults();
 } else {
 setToast("❌ Scan failed");
 }
 }
 } catch {
 // Continue polling on error
 }
 }, 3000);
 }, []);

 // Clean up polling on unmount
 useEffect(() => {
 return () => {
 if (pollingRef.current) clearInterval(pollingRef.current);
 };
 }, []);

 // ── Load results ──────────────────────────────────────────────────

 const loadResults = useCallback(async () => {
 const wsId = selectedWs === "all" ? workspaces[0]?.id : selectedWs;
 if (!wsId) return;

 try {
 const params = new URLSearchParams({
 status: filterTab,
 sort_by: sortBy,
 page: currentPage.toString(),
 per_page: "50",
 });
 const res = await fetch(`${API_BASE}/api/v1/index/bulk-scan/results/${wsId}?${params}`);
 if (!res.ok) throw new Error(`HTTP ${res.status}`);
 const data: ScanResultsData = await res.json();
 setResults(data);
 } catch {
 setToast("❌ Failed to load results");
 }
 }, [selectedWs, workspaces, filterTab, sortBy, currentPage]);

 // Reload when filters change
 useEffect(() => {
 if (!scanning && (results || progress?.status === "completed")) {
 loadResults();
 }
 }, [filterTab, sortBy, currentPage]);

 // ── Submit preview ────────────────────────────────────────────────

 const openSubmitModal = useCallback(async () => {
 const wsId = selectedWs === "all" ? workspaces[0]?.id : selectedWs;
 if (!wsId) return;

 try {
 const res = await fetch(`${API_BASE}/api/v1/index/bulk-scan/preview-submit/${wsId}`);
 if (!res.ok) throw new Error(`HTTP ${res.status}`);
 const data = await res.json();
 setSubmitPreview(data);
 setShowModal(true);
 } catch {
 setToast("❌ Failed to load submit preview");
 }
 }, [selectedWs, workspaces]);

 // ── Confirm submit ────────────────────────────────────────────────

 const confirmSubmit = useCallback(async () => {
 if (!submitPreview) return;
 setSubmitting(true);

 const wsId = selectedWs === "all" ? workspaces[0]?.id : selectedWs;
 const urls = selectedRows.size > 0
 ? results?.urls.filter(u => selectedRows.has(u.id)).map(u => u.url) || []
 : submitPreview.urls_to_submit.map(u => u.url);

 try {
 const res = await fetch(`${API_BASE}/api/v1/index/bulk-scan/confirm-submit`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ workspace_id: wsId, urls }),
 });
 if (!res.ok) throw new Error(`HTTP ${res.status}`);
 const data = await res.json();
 setToast(`✅ Submitted ${data.submitted} URLs (${data.failed} failed)`);
 setShowModal(false);
 setSelectedRows(new Set());
 loadResults();
 } catch {
 setToast("❌ Submit failed");
 } finally {
 setSubmitting(false);
 }
 }, [submitPreview, selectedWs, workspaces, selectedRows, results]);

 // ── Export CSV ─────────────────────────────────────────────────────

 const exportCsv = useCallback(async () => {
 const wsId = selectedWs === "all" ? workspaces[0]?.id : selectedWs;
 if (!wsId) return;

 const a = document.createElement("a");
 a.href = `${API_BASE}/api/v1/index/bulk-scan/export/${wsId}?status=${filterTab}`;
 a.download = `bulk_scan_${wsId}.csv`;
 a.click();
 }, [selectedWs, workspaces, filterTab]);

 // ── Per-row submit ────────────────────────────────────────────────

 const submitSingle = useCallback(async (url: string) => {
 const wsId = selectedWs === "all" ? workspaces[0]?.id : selectedWs;
 try {
 await fetch(`${API_BASE}/api/v1/index/bulk-scan/confirm-submit`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ workspace_id: wsId, urls: [url] }),
 });
 setToast(`✅ Submitted: ${shortenUrl(url, 40)}`);
 loadResults();
 } catch {
 setToast("❌ Submit failed");
 }
 }, [selectedWs, workspaces]);

 // ── Row selection ─────────────────────────────────────────────────

 const toggleRow = (id: number) => {
 setSelectedRows(prev => {
 const next = new Set(prev);
 next.has(id) ? next.delete(id) : next.add(id);
 return next;
 });
 };

 const toggleAll = () => {
 if (!results) return;
 if (selectedRows.size === results.urls.length) {
 setSelectedRows(new Set());
 } else {
 setSelectedRows(new Set(results.urls.map(u => u.id)));
 }
 };

 const summary = results?.summary || {};
 const notIndexedCount = (summary.not_indexed || 0) + (summary.soft_404 || 0);

 // ══════════════════════════════════════════════════════════════════
 // RENDER
 // ══════════════════════════════════════════════════════════════════

 return (
 <div className="space-y-6">
 {/* ── Toast Notification ──────────────────────────────────────── */}
 {toast && (
 <div className="fixed top-4 right-4 z-50 bg-[#1a1d21] border border-white/10 text-white px-5 py-3 rounded-xl shadow-2xl flex items-center gap-3 animate-slide-in">
 <span className="text-sm">{toast}</span>
 <button onClick={() => setToast(null)} className="text-white/40 hover:text-white">
 <X className="w-4 h-4" />
 </button>
 </div>
 )}

 {/* ══ ZONE A — Control Bar ═══════════════════════════════════════ */}
 <div className="bg-[#111315] border border-white/[0.06] rounded-2xl p-5">
 <div className="flex items-center justify-between flex-wrap gap-4">
 {/* Left: Site selector */}
 <div className="flex items-center gap-3">
 <Globe className="w-5 h-5 text-blue-400" />
 <div className="relative">
 <select
 value={selectedWs}
 onChange={(e) => setSelectedWs(e.target.value === "all" ? "all" : Number(e.target.value))}
 className="bg-white/[0.04] border border-white/10 text-white text-sm rounded-lg px-4 py-2.5 pr-8 appearance-none cursor-pointer hover:bg-white/[0.06] transition-colors focus:outline-none focus:ring-1 focus:ring-blue-500/50"
 >
 <option value="all">🌐 All Sites ({workspaces.length})</option>
 {workspaces.map(ws => (
 <option key={ws.id} value={ws.id}>{ws.name || ws.site_url}</option>
 ))}
 </select>
 <ChevronDown className="absolute right-2 top-1/2 -translate-y-1/2 w-4 h-4 text-white/40 pointer-events-none" />
 </div>

 {/* Action buttons */}
 <button
 onClick={startScan}
 disabled={scanning}
 className="flex items-center gap-2 bg-gradient-to-r from-blue-600 to-purple-600 hover:from-blue-500 hover:to-purple-500 disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm font-medium px-5 py-2.5 rounded-lg transition-all"
 >
 {scanning ? (
 <><Loader2 className="w-4 h-4 animate-spin" /> Scanning...</>
 ) : (
 <><Play className="w-4 h-4" /> Start Scan</>
 )}
 </button>

 <button
 onClick={exportCsv}
 disabled={!results || !results.urls.length}
 className="flex items-center gap-2 bg-white/[0.04] border border-white/10 hover:bg-white/[0.08] disabled:opacity-30 text-white/70 text-sm px-4 py-2.5 rounded-lg transition-colors"
 >
 <FileDown className="w-4 h-4" /> Export CSV
 </button>
 </div>

 {/* Right: Next auto-scan info */}
 <div className="flex items-center gap-2 text-white/40 text-xs">
 <RefreshCw className="w-3.5 h-3.5" />
 <span>Next auto-scan: Tomorrow 08:00</span>
 </div>
 </div>
 </div>

 {/* ══ MULTI-SITE VIEW (when "All Sites" selected) ══════════════ */}
 {selectedWs === "all" && !scanning && !results && (
 <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
 {workspaces.map(ws => (
 <div key={ws.id} className="bg-[#111315] border border-white/[0.06] rounded-xl p-5 hover:border-white/10 transition-colors">
 <div className="flex items-center gap-2 mb-3">
 <Globe className="w-4 h-4 text-blue-400" />
 <h3 className="text-white font-medium text-sm truncate">{ws.name || ws.site_url}</h3>
 </div>
 <div className="flex items-baseline gap-1 mb-1">
 <span className="text-xl md:text-2xl font-bold bg-gradient-to-r from-emerald-400 to-blue-400 bg-clip-text text-transparent">—%</span>
 <span className="text-white/30 text-xs">indexed</span>
 </div>
 <p className="text-white/40 text-xs mb-4">No scan data yet</p>
 <button
 onClick={() => { setSelectedWs(ws.id); startScan(); }}
 className="w-full flex items-center justify-center gap-2 bg-white/[0.04] border border-white/10 hover:bg-blue-600/20 hover:border-blue-500/30 text-white/60 hover:text-blue-400 text-sm py-2 rounded-lg transition-all"
 >
 <Play className="w-3.5 h-3.5" /> Scan
 </button>
 </div>
 ))}
 </div>
 )}

 {/* ══ ZONE B — Progress Panel ════════════════════════════════════ */}
 {scanning && progress && (
 <div className="bg-[#111315] border border-white/[0.06] rounded-2xl p-6">
 {/* Progress bar */}
 <div className="mb-4">
 <div className="flex justify-between items-center mb-2">
 <span className="text-white/60 text-sm">Scanning URLs...</span>
 <span className="text-white font-mono text-sm">{progress.progress_pct.toFixed(1)}%</span>
 </div>
 <div className="h-3 bg-white/[0.04] rounded-full overflow-hidden">
 <div
 className="h-full rounded-full bg-gradient-to-r from-blue-500 via-purple-500 to-pink-500 transition-all duration-500 ease-out"
 style={{ width: `${Math.min(progress.progress_pct, 100)}%` }}
 />
 </div>
 </div>

 {/* Current URL */}
 <p className="text-white/40 text-xs font-mono mb-4 truncate">
 → {shortenUrl(progress.current_url || "...", 80)}
 </p>

 {/* Stats row */}
 <div className="flex flex-wrap gap-4 text-sm">
 <StatPill label="Indexed" value={progress.stats?.indexed || 0} color="text-emerald-400" />
 <StatPill label="Not Indexed" value={progress.stats?.not_indexed || 0} color="text-red-400" />
 <StatPill label="Errors" value={progress.stats?.errors || 0} color="text-amber-400" />
 <StatPill label="Pending" value={progress.stats?.pending || 0} color="text-blue-400" />
 <div className="ml-auto flex items-center gap-1.5 text-white/30">
 <Clock className="w-3.5 h-3.5" />
 <span>ETA: {formatEta(progress.eta_seconds)}</span>
 </div>
 <span className="text-white/30">{progress.checked}/{progress.total}</span>
 </div>
 </div>
 )}

 {/* ── Scan Complete Summary Card ────────────────────────────────── */}
 {!scanning && progress?.status === "completed" && (
 <div className="bg-gradient-to-br from-emerald-900/20 to-blue-900/20 border border-emerald-500/20 rounded-2xl p-6">
 <div className="flex items-start justify-between">
 <div>
 <h3 className="text-white font-semibold flex items-center gap-2 mb-1">
 <CheckCircle className="w-5 h-5 text-emerald-400" />
 📊 Scan Complete
 </h3>
 <p className="text-white/40 text-sm">{progress.total} URLs checked</p>
 </div>
 <div className="flex gap-3 text-sm">
 <StatPill label="Indexed" value={progress.stats?.indexed || 0} color="text-emerald-400" />
 <StatPill label="Not Indexed" value={progress.stats?.not_indexed || 0} color="text-red-400" />
 <StatPill label="Errors" value={progress.stats?.errors || 0} color="text-amber-400" />
 </div>
 </div>

 {/* Action buttons */}
 {(progress.stats?.not_indexed || 0) > 0 && (
 <div className="flex items-center gap-3 mt-4 pt-4 border-t border-white/[0.06]">
 <button
 onClick={openSubmitModal}
 className="flex items-center gap-2 bg-gradient-to-r from-red-600 to-orange-600 hover:from-red-500 hover:to-orange-500 text-white text-sm font-medium px-5 py-2.5 rounded-lg transition-all"
 >
 <Send className="w-4 h-4" />
 📬 Submit Not-Indexed ({progress.stats?.not_indexed || 0})
 </button>
 <button
 onClick={exportCsv}
 className="flex items-center gap-2 bg-white/[0.04] border border-white/10 hover:bg-white/[0.08] text-white/60 text-sm px-4 py-2.5 rounded-lg transition-colors"
 >
 <Download className="w-4 h-4" /> Export
 </button>
 </div>
 )}
 </div>
 )}

 {/* ══ ZONE C — Results Table ═════════════════════════════════════ */}
 {results && results.urls.length > 0 && (
 <div className="bg-[#111315] border border-white/[0.06] rounded-2xl overflow-hidden">
 {/* Filter tabs */}
 <div className="flex items-center gap-1 px-5 pt-4 pb-2 border-b border-white/[0.04] overflow-x-auto">
 {[
 { key: "all", label: `All ${summary.total_urls || 0}` },
 { key: "not_indexed", label: `❌ Not Indexed ${(summary.not_indexed || 0) + (summary.soft_404 || 0)}` },
 { key: "error", label: `⚠️ Errors ${summary.errors || 0}` },
 { key: "indexed", label: `✅ Indexed ${summary.indexed || 0}` },
 ].map(tab => (
 <button
 key={tab.key}
 onClick={() => { setFilterTab(tab.key); setCurrentPage(1); }}
 className={`px-4 py-2 text-sm rounded-lg transition-colors whitespace-nowrap ${
 filterTab === tab.key
 ? "bg-white/[0.08] text-white font-medium"
 : "text-white/40 hover:text-white/60 hover:bg-white/[0.03]"
 }`}
 >
 {tab.label}
 </button>
 ))}
 </div>

 {/* Table */}
 <div className="overflow-x-auto">
 <table className="w-full text-sm">
 <thead>
 <tr className="border-b border-white/[0.04]">
 <th className="text-left px-5 py-3 text-white/30 font-medium w-10">
 <input
 type="checkbox"
 checked={selectedRows.size === results.urls.length && results.urls.length > 0}
 onChange={toggleAll}
 className="rounded border-white/20 bg-transparent accent-blue-500"
 />
 </th>
 <th className="text-left px-3 py-3 text-white/30 font-medium">URL</th>
 <th className="text-left px-3 py-3 text-white/30 font-medium w-32">Status</th>
 <th className="text-left px-3 py-3 text-white/30 font-medium w-48">Coverage State</th>
 <th className="text-left px-3 py-3 text-white/30 font-medium w-28 cursor-pointer hover:text-white/60"
 onClick={() => setSortBy(sortBy === "published_date_desc" ? "published_date_asc" : "published_date_desc")}
 >
 Published {sortBy.includes("asc") ? "↑" : "↓"}
 </th>
 <th className="text-left px-3 py-3 text-white/30 font-medium w-28">Last Crawled</th>
 <th className="text-right px-5 py-3 text-white/30 font-medium w-36">Action</th>
 </tr>
 </thead>
 <tbody>
 {results.urls.map((row) => (
 <tr
 key={row.id}
 className={`border-b border-white/[0.03] hover:bg-white/[0.02] transition-colors ${
 selectedRows.has(row.id) ? "bg-blue-500/5" : ""
 }`}
 >
 <td className="px-5 py-3">
 <input
 type="checkbox"
 checked={selectedRows.has(row.id)}
 onChange={() => toggleRow(row.id)}
 className="rounded border-white/20 bg-transparent accent-blue-500"
 />
 </td>
 <td className="px-3 py-3">
 <span className="text-white/80 font-mono text-xs">{shortenUrl(row.url)}</span>
 </td>
 <td className="px-3 py-3">
 <StatusBadge status={row.status} />
 </td>
 <td className="px-3 py-3 text-white/40 text-xs">{row.coverage_state || "—"}</td>
 <td className="px-3 py-3 text-white/40 text-xs">{row.published_date || "—"}</td>
 <td className="px-3 py-3 text-white/40 text-xs">{row.last_crawl_time || "—"}</td>
 <td className="px-5 py-3">
 <div className="flex items-center justify-end gap-1.5">
 {row.status === "not_indexed" && (
 <button
 onClick={() => submitSingle(row.url)}
 className="text-xs text-blue-400 hover:text-blue-300 bg-blue-500/10 hover:bg-blue-500/20 px-2.5 py-1 rounded-md transition-colors"
 >
 <Send className="w-3 h-3 inline mr-1" />Submit
 </button>
 )}
 <a
 href={`https://search.google.com/search-console/inspect?resource_id=${encodeURIComponent(row.url)}`}
 target="_blank"
 rel="noopener noreferrer"
 className="text-xs text-white/30 hover:text-white/60 bg-white/[0.04] hover:bg-white/[0.08] px-2.5 py-1 rounded-md transition-colors"
 >
 <ExternalLink className="w-3 h-3 inline mr-1" />GSC
 </a>
 </div>
 </td>
 </tr>
 ))}
 </tbody>
 </table>
 </div>

 {/* Pagination */}
 {results.paginate && results.paginate.total_pages > 1 && (
 <div className="flex items-center justify-between px-5 py-3 border-t border-white/[0.04]">
 <span className="text-white/30 text-xs">
 Page {results.paginate.page} of {results.paginate.total_pages} ({results.paginate.total_items} URLs)
 </span>
 <div className="flex gap-1.5">
 <button
 onClick={() => setCurrentPage(p => Math.max(1, p - 1))}
 disabled={currentPage <= 1}
 className="px-3 py-1.5 text-xs bg-white/[0.04] border border-white/10 rounded-md text-white/50 hover:bg-white/[0.08] disabled:opacity-30 transition-colors"
 >
 ← Prev
 </button>
 <button
 onClick={() => setCurrentPage(p => Math.min(results.paginate.total_pages, p + 1))}
 disabled={currentPage >= results.paginate.total_pages}
 className="px-3 py-1.5 text-xs bg-white/[0.04] border border-white/10 rounded-md text-white/50 hover:bg-white/[0.08] disabled:opacity-30 transition-colors"
 >
 Next →
 </button>
 </div>
 </div>
 )}

 {/* ── Bulk Action Bar (sticky bottom) ──────────────────────── */}
 {(selectedRows.size > 0 || notIndexedCount > 0) && (
 <div className="sticky bottom-0 bg-[#0d0f11]/95 backdrop-blur-md border-t border-white/[0.06] px-5 py-3 flex items-center justify-between">
 <span className="text-white/50 text-sm">
 {selectedRows.size > 0
 ? `${selectedRows.size} URLs selected`
 : `${notIndexedCount} not-indexed URLs found`
 }
 </span>
 <div className="flex items-center gap-2">
 {selectedRows.size > 0 && (
 <button
 onClick={() => setSelectedRows(new Set())}
 className="text-xs text-white/40 hover:text-white/60 px-3 py-1.5 rounded-md transition-colors"
 >
 Clear Selection
 </button>
 )}
 <button
 onClick={openSubmitModal}
 className="flex items-center gap-2 bg-gradient-to-r from-red-600 to-orange-600 hover:from-red-500 hover:to-orange-500 text-white text-sm font-medium px-4 py-2 rounded-lg transition-all"
 >
 <Send className="w-3.5 h-3.5" />
 Submit {selectedRows.size > 0 ? "Selected" : "All Not-Indexed"}
 </button>
 <button
 onClick={exportCsv}
 className="flex items-center gap-2 bg-white/[0.04] border border-white/10 hover:bg-white/[0.08] text-white/50 text-sm px-4 py-2 rounded-lg transition-colors"
 >
 <FileDown className="w-3.5 h-3.5" /> Export
 </button>
 </div>
 </div>
 )}
 </div>
 )}

 {/* ══ CONFIRMATION MODAL ════════════════════════════════════════ */}
 {showModal && submitPreview && (
 <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm">
 <div className="bg-[#1a1d21] border border-white/10 rounded-2xl w-full max-w-lg mx-4 shadow-2xl">
 {/* Header */}
 <div className="flex items-center justify-between px-6 py-4 border-b border-white/[0.06]">
 <h3 className="text-white font-semibold">Xác nhận Submit {submitPreview.total} URLs?</h3>
 <button onClick={() => setShowModal(false)} className="text-white/40 hover:text-white">
 <X className="w-5 h-5" />
 </button>
 </div>

 {/* Body */}
 <div className="px-6 py-4 max-h-80 overflow-y-auto space-y-2">
 {submitPreview.urls_to_submit.slice(0, 5).map((u, i) => (
 <div key={i} className="flex items-center gap-3 text-sm">
 <span className={`px-1.5 py-0.5 rounded text-xs ${u.priority === 'high' ? 'bg-red-500/20 text-red-400' : 'bg-white/[0.04] text-white/40'}`}>
 {u.priority}
 </span>
 <span className="text-white/60 font-mono text-xs truncate">{shortenUrl(u.url, 45)}</span>
 <span className="text-white/30 text-xs ml-auto whitespace-nowrap">{u.reason}</span>
 </div>
 ))}
 {submitPreview.total > 5 && (
 <p className="text-white/30 text-xs pt-1">... and {submitPreview.total - 5} more URLs</p>
 )}
 </div>

 {/* Quota warning */}
 <div className="px-6 py-3 bg-white/[0.02] border-t border-white/[0.04]">
 <div className="flex items-center gap-2 text-sm">
 <span className="text-white/40">Quota còn lại hôm nay:</span>
 <span className={`font-medium ${submitPreview.daily_quota_remaining < submitPreview.total ? 'text-amber-400' : 'text-emerald-400'}`}>
 {submitPreview.daily_quota_remaining}/200
 </span>
 </div>
 {submitPreview.warning && (
 <p className="text-amber-400 text-xs mt-1">{submitPreview.warning}</p>
 )}
 </div>

 {/* Actions */}
 <div className="flex items-center justify-end gap-3 px-6 py-4 border-t border-white/[0.06]">
 <button
 onClick={() => setShowModal(false)}
 className="px-4 py-2 text-sm text-white/50 hover:text-white/70 transition-colors"
 >
 Cancel
 </button>
 <button
 onClick={confirmSubmit}
 disabled={submitting}
 className="flex items-center gap-2 bg-gradient-to-r from-blue-600 to-purple-600 hover:from-blue-500 hover:to-purple-500 disabled:opacity-50 text-white text-sm font-medium px-5 py-2.5 rounded-lg transition-all"
 >
 {submitting ? (
 <><Loader2 className="w-4 h-4 animate-spin" /> Submitting...</>
 ) : (
 <>Submit {submitPreview.total} URLs →</>
 )}
 </button>
 </div>
 </div>
 </div>
 )}

 {/* ── Inline styles for toast animation ───────────────────────── */}
 <style jsx>{`
 @keyframes slideIn {
 from { transform: translateX(100%); opacity: 0; }
 to { transform: translateX(0); opacity: 1; }
 }
 .animate-slide-in {
 animation: slideIn 0.3s ease-out;
 }
 `}</style>
 </div>
 );
}

// ══════════════════════════════════════════════════════════════════════
// Sub-components
// ══════════════════════════════════════════════════════════════════════

function StatPill({ label, value, color }: { label: string; value: number; color: string }) {
 return (
 <div className="flex items-center gap-1.5">
 <span className={`font-semibold font-mono ${color}`}>{value}</span>
 <span className="text-white/30">{label}</span>
 </div>
 );
}
