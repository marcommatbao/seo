"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
 Activity, RefreshCw, Loader2, CheckCircle, XCircle,
 AlertTriangle, Zap, RotateCcw, Trash2, Clock,
 Server, Wifi, WifiOff, Database, Layers, Shield,
} from "lucide-react";
import { apiFetch } from "@/lib/apiFetch";
import { MetricLegend } from "@/components/MetricLegend";
import { glossaryTitle } from "@/lib/metric-glossary";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

const STATE_STYLE: Record<string, { icon: string; color: string; label: string }> = {
 closed: { icon: "🟢", color: "emerald", label: "CLOSED" },
 half_open: { icon: "🟡", color: "amber", label: "HALF-OPEN" },
 open: { icon: "🔴", color: "red", label: "OPEN" },
};

export default function HealthMonitorPage() {
 const [report, setReport] = useState<any>(null);
 const [loading, setLoading] = useState(true);
 const [refreshing, setRefreshing] = useState(false);
 const [activeTab, setActiveTab] = useState<"circuits" | "dlq" | "pipelines" | "apihealth">("circuits");
 const [dlqTasks, setDlqTasks] = useState<any[]>([]);
 const [apiHealth, setApiHealth] = useState<any[]>([]);
 const [loadError, setLoadError] = useState<string | null>(null);

 const fetchData = useCallback(async () => {
 const [statusResult, dlqResult, quotaResult] = await Promise.all([
 apiFetch<any>(`${API}/api/v1/health/status`),
 apiFetch<any>(`${API}/api/v1/health/dlq`),
 apiFetch<any>(`${API}/api/v1/health/quota-history`),
 ]);
 if (!statusResult.ok) {
 setLoadError(statusResult.error);
 } else {
 setLoadError(null);
 setReport(statusResult.data);
 setDlqTasks(dlqResult.ok ? (dlqResult.data?.tasks || []) : []);
 setApiHealth(quotaResult.ok ? (quotaResult.data?.services || []) : []);
 }
 setLoading(false); setRefreshing(false);
 }, []);

 useEffect(() => { fetchData(); const i = setInterval(fetchData, 30000); return () => clearInterval(i); }, [fetchData]);

 const refresh = () => { setRefreshing(true); fetchData(); };
 const resetCircuit = async (apiName: string) => {
 await fetch(`${API}/api/v1/health/circuits/${apiName}/reset`, { method: "POST" });
 refresh();
 };
 const retryDlq = async (taskId: string) => {
 await fetch(`${API}/api/v1/health/dlq/${taskId}/retry`, { method: "POST" });
 refresh();
 };
 const dismissDlq = async (taskId: string) => {
 await fetch(`${API}/api/v1/health/dlq/${taskId}/dismiss`, { method: "POST" });
 refresh();
 };

 const circuits = report?.api_health || [];
 const queues = report?.queue_health || {};
 const pipelines = report?.pipeline_status || {};
 const dlqStats = report?.dlq_status || {};
 const sysStatus = report?.system_status || {};

 if (loading) return <div className="min-h-screen bg-[#111315] flex items-center justify-center"><Loader2 className="text-cyan-400 animate-spin" size={32} /></div>;

 if (loadError) return (
 <div className="min-h-screen bg-[#111315] flex flex-col items-center justify-center gap-3 text-gray-500 p-6">
 <AlertTriangle size={40} className="text-red-400" />
 <p className="text-red-400 text-sm">Không thể tải trạng thái hệ thống — {loadError}</p>
 <button onClick={refresh} className="bg-cyan-500 hover:bg-cyan-400 text-white font-bold py-2 px-4 rounded-lg flex items-center gap-2 text-sm">
 <RefreshCw size={14} />Thử lại
 </button>
 </div>
 );

 return (
 <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-3 md:p-6">
 {/* Header */}
 <div className="mb-5 flex flex-col md:flex-row md:items-start md:justify-between gap-3">
 <div>
 <h1 className="text-xl md:text-2xl font-bold text-white flex items-center gap-3">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-cyan-500 to-blue-600 flex items-center justify-center"><Activity size={20} className="text-white" /></div>
 System Health Monitor
 <span className="text-xs bg-cyan-500/10 text-cyan-400 border border-cyan-500/30 px-2 py-0.5 rounded-full">v7.0 Infrastructure</span>
 </h1>
 <p className="text-gray-500 mt-1 text-sm">Circuit Breakers • Dead Letter Queue • Pipelines • Real-time</p>
 </div>
 <div className="flex gap-2 items-center">
 <span className="text-[10px] text-gray-600">Auto-refresh 30s</span>
 <button onClick={refresh} disabled={refreshing} className="bg-cyan-500 hover:bg-cyan-400 text-white font-bold py-2 px-4 rounded-lg flex items-center gap-2 text-sm disabled:opacity-50">
 {refreshing ? <Loader2 size={14} className="animate-spin" /> : <RefreshCw size={14} />}Refresh
 </button>
 </div>
 </div>

 {/* Overall Status Banner */}
 <div className={`mb-5 rounded-xl p-4 border ${sysStatus.status === "healthy" ? "bg-emerald-500/5 border-emerald-500/20" : sysStatus.status === "warning" ? "bg-amber-500/5 border-amber-500/20" : sysStatus.status === "recovering" ? "bg-amber-500/5 border-amber-500/20" : "bg-red-500/5 border-red-500/20"}`}>
 <div className="flex items-center justify-between">
 <div className="flex items-center gap-3">
 {sysStatus.status === "healthy" ? <CheckCircle size={20} className="text-emerald-400" /> :
 sysStatus.status === "warning" ? <AlertTriangle size={20} className="text-amber-400" /> :
 <XCircle size={20} className="text-red-400" />}
 <div>
 <h3 className="text-white font-bold text-sm">{sysStatus.message || "Loading..."}</h3>
 <p className="text-[10px] text-gray-500 mt-0.5">Last check: {report?.timestamp ? new Date(report.timestamp).toLocaleString("vi-VN") : "—"}</p>
 </div>
 </div>
 <span className={`text-xs px-3 py-1 rounded-full ${sysStatus.status === "healthy" ? "bg-emerald-500/10 text-emerald-400" : sysStatus.status === "warning" ? "bg-amber-500/10 text-amber-400" : "bg-red-500/10 text-red-400"}`}>
 {(sysStatus.status || "—").toUpperCase()}
 </span>
 </div>
 </div>

 {/* Quick Stats Row */}
 <div className="grid grid-cols-2 md:grid-cols-5 gap-3 mb-5">
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3 text-center">
 <p className="text-xl font-bold text-emerald-400">{circuits.filter((c: any) => c.state === "closed").length}</p>
 <p className="text-[10px] text-gray-500 mt-1">🟢 APIs OK</p>
 </div>
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3 text-center">
 <p className="text-xl font-bold text-red-400">{circuits.filter((c: any) => c.state === "open").length}</p>
 <p className="text-[10px] text-gray-500 mt-1">🔴 APIs Down</p>
 </div>
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3 text-center">
 <p className="text-xl font-bold text-amber-400">{dlqStats.pending_retry || 0}</p>
 <p className="text-[10px] text-gray-500 mt-1">DLQ Pending</p>
 </div>
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3 text-center">
 <p className="text-xl font-bold text-violet-400">{pipelines.total_active || 0}</p>
 <p className="text-[10px] text-gray-500 mt-1">Active Pipelines</p>
 </div>
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3 text-center">
 <p className="text-xl font-bold text-red-400">{pipelines.total_failed || 0}</p>
 <p className="text-[10px] text-gray-500 mt-1">Failed Pipelines</p>
 </div>
 </div>

 {/* Queue Status */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 mb-5">
 <h3 className="text-white font-bold text-sm mb-3 flex items-center gap-2"><Layers size={14} className="text-cyan-400" />Celery Queue Status</h3>
 <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
 {Object.entries(queues).map(([name, q]: [string, any]) => (
 <div key={name} className="bg-[#111315] border border-gray-800/50 rounded-lg p-3">
 <div className="flex items-center justify-between mb-1">
 <span className="text-gray-400 text-xs capitalize">{name.replace("_", " ")}</span>
 <span className={`text-[9px] px-1.5 py-0.5 rounded ${q.status === "ok" ? "bg-emerald-500/10 text-emerald-400" : q.status === "warning" ? "bg-amber-500/10 text-amber-400" : "bg-gray-500/10 text-gray-400"}`}>{q.status}</span>
 </div>
 <p className="text-white font-bold">{q.pending || 0} <span className="text-gray-600 text-xs font-normal">pending</span></p>
 </div>
 ))}
 </div>
 </div>

 {/* Tabs */}
 <div className="flex gap-2 mb-4 overflow-x-auto pb-2">
 {[
 { key: "circuits", label: `Circuit Breakers (${circuits.length})`, icon: <Zap size={12} /> },
 { key: "dlq", label: `Dead Letter Queue (${dlqStats.total || 0})`, icon: <Database size={12} /> },
 { key: "pipelines", label: `Pipelines (${pipelines.total_active || 0})`, icon: <Server size={12} /> },
 { key: "apihealth", label: `API Quota & Health (${apiHealth.length})`, icon: <Wifi size={12} /> },
 ].map(t => (
 <button key={t.key} onClick={() => setActiveTab(t.key as any)}
 className={`px-4 py-2 rounded-lg text-xs font-medium flex items-center gap-1.5 ${activeTab === t.key ? "bg-cyan-500/20 text-cyan-400 border border-cyan-500/30" : "bg-[#1A1D21] text-gray-500 border border-gray-800"}`}>
 {t.icon}{t.label}
 </button>
 ))}
 </div>

 {/* Content */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 {/* ── Circuits Tab ── */}
 {activeTab === "circuits" && (
 <>
 <MetricLegend
 keys={["hm_status", "hm_failures", "hm_cooldown", "hm_trips", "hm_fallback"]}
 label="Cầu dao API — các cột này nghĩa là gì?"
 />
 <div className="overflow-x-auto">
 <table className="w-full text-xs">
 <thead><tr className="text-gray-500 border-b border-gray-800">
 <th className="p-3 text-left whitespace-nowrap">API</th><th className="p-3 whitespace-nowrap cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("hm_status")}>Status</th><th className="p-3 whitespace-nowrap cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("hm_failures")}>Failures</th><th className="p-3 whitespace-nowrap cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("hm_failures")}>Threshold</th><th className="p-3 whitespace-nowrap cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("hm_cooldown")}>Cooldown</th><th className="p-3 whitespace-nowrap cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("hm_trips")}>Trips</th><th className="p-3 whitespace-nowrap cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("hm_fallback")}>Fallback</th><th className="p-3 whitespace-nowrap">Action</th>
 </tr></thead>
 <tbody>{circuits.map((c: any, i: number) => {
 const st = STATE_STYLE[c.state] || STATE_STYLE.closed;
 return (
 <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/20">
 <td className="p-3 text-white font-medium">{c.api_name}</td>
 <td className="p-3 text-center"><span className={`text-${st.color}-400 text-[10px] font-bold`}>{st.icon} {st.label}</span></td>
 <td className="p-3 text-center"><span className={`${c.failures > 0 ? "text-amber-400" : "text-gray-600"}`}>{c.failures}</span></td>
 <td className="p-3 text-center text-gray-500">{c.failure_threshold}</td>
 <td className="p-3 text-center text-gray-500">{Math.round(c.recovery_timeout / 60)}m</td>
 <td className="p-3 text-center">{c.total_trips > 0 ? <span className="text-red-400">{c.total_trips}</span> : <span className="text-gray-600">0</span>}</td>
 <td className="p-3 text-center">{c.using_fallback ? <span className="text-amber-400 text-[10px]">⚡ Active</span> : c.has_fallback ? <span className="text-gray-600 text-[10px]">Ready</span> : <span className="text-gray-700 text-[10px]">None</span>}</td>
 <td className="p-3 text-center">{c.state !== "closed" && <button onClick={() => resetCircuit(c.api_name)} className="text-[10px] text-cyan-400 hover:text-cyan-300 flex items-center gap-1 mx-auto"><RotateCcw size={10} />Reset</button>}</td>
 </tr>
 );
 })}</tbody>
 </table>
 </div>
 </>
 )}

 {/* ── DLQ Tab ── */}
 {activeTab === "dlq" && (
 dlqTasks.length === 0 ? (
 <div className="p-10 text-center text-gray-600"><Database size={32} className="mx-auto mb-2 opacity-30" /><p>Dead Letter Queue rỗng</p><p className="text-xs mt-1">Tất cả tasks đang xử lý bình thường.</p></div>
 ) : (
 <div className="overflow-x-auto">
 <table className="w-full text-xs">
 <thead><tr className="text-gray-500 border-b border-gray-800">
 <th className="p-3 text-left whitespace-nowrap">Task Type</th><th className="p-3 whitespace-nowrap">Status</th><th className="p-3 whitespace-nowrap cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("hm_retry")}>Attempts</th><th className="p-3 whitespace-nowrap">Last Error</th><th className="p-3 whitespace-nowrap cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("hm_retry")}>Next Retry</th><th className="p-3 whitespace-nowrap">Actions</th>
 </tr></thead>
 <tbody>{dlqTasks.map((t: any, i: number) => (
 <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/20">
 <td className="p-3 text-white">{t.type || "unknown"}<br /><span className="text-[10px] text-gray-600">{t.id?.slice(0, 8)}...</span></td>
 <td className="p-3 text-center"><span className={`text-[10px] px-1.5 py-0.5 rounded ${t.status === "pending_retry" ? "bg-amber-500/10 text-amber-400" : t.status === "permanent_failure" ? "bg-red-500/10 text-red-400" : t.status === "resolved" ? "bg-emerald-500/10 text-emerald-400" : "bg-gray-500/10 text-gray-400"}`}>{t.status}</span></td>
 <td className="p-3 text-center">{t.attempts}/{t.max_attempts}</td>
 <td className="p-3 text-red-400 truncate max-w-[200px]" title={t.last_error}>{(t.last_error || "—").slice(0, 40)}</td>
 <td className="p-3 text-center text-gray-500 text-[10px]">{t.next_retry_at ? new Date(t.next_retry_at).toLocaleTimeString("vi-VN") : "—"}</td>
 <td className="p-3 text-center flex gap-1 justify-center">
 {t.status === "pending_retry" && <button onClick={() => retryDlq(t.id)} className="text-[10px] text-cyan-400 hover:text-cyan-300 flex items-center gap-0.5"><RotateCcw size={9} />Retry</button>}
 {t.status !== "resolved" && <button onClick={() => dismissDlq(t.id)} className="text-[10px] text-gray-500 hover:text-gray-300 flex items-center gap-0.5"><Trash2 size={9} />Dismiss</button>}
 </td>
 </tr>
 ))}</tbody>
 </table>
 </div>
 )
 )}

 {/* ── Pipelines Tab ── */}
 {activeTab === "pipelines" && (
 (pipelines.running || []).length === 0 && (pipelines.failed || []).length === 0 ? (
 <div className="p-10 text-center text-gray-600"><Server size={32} className="mx-auto mb-2 opacity-30" /><p>Không có pipeline nào đang chạy.</p></div>
 ) : (
 <div className="divide-y divide-gray-800/50">
 {[...(pipelines.running || []), ...(pipelines.failed || [])].map((p: any, i: number) => (
 <div key={i} className="p-4 hover:bg-gray-800/20">
 <div className="flex items-center justify-between mb-2">
 <div className="flex items-center gap-2">
 <span className={`w-2 h-2 rounded-full ${p.status === "running" ? "bg-emerald-400 animate-pulse" : "bg-red-400"}`} />
 <span className="text-white font-medium text-sm">{p.pipeline_type}</span>
 <span className="text-gray-600 text-[10px]">{p.pipeline_id?.slice(0, 8)}...</span>
 </div>
 <span className={`text-[10px] px-2 py-0.5 rounded ${p.status === "running" ? "bg-emerald-500/10 text-emerald-400" : "bg-red-500/10 text-red-400"}`}>{p.status}</span>
 </div>
 <div className="flex items-center gap-4 text-[10px] text-gray-500">
 <span>WS: {p.workspace_id}</span>
 <span>Steps: {p.completed_steps}/{p.total_steps}</span>
 <span>Updated: {p.last_updated ? new Date(p.last_updated).toLocaleString("vi-VN") : "—"}</span>
 </div>
 <div className="mt-2 w-full bg-gray-800 rounded-full h-1">
 <div className={`h-1 rounded-full ${p.status === "running" ? "bg-emerald-500" : "bg-red-500"}`} style={{ width: `${(p.completed_steps / Math.max(p.total_steps, 1)) * 100}%` }} />
 </div>
 </div>
 ))}
 </div>
 )
 )}

 {/* ── API Quota & Health Tab ── */}
 {activeTab === "apihealth" && (
 apiHealth.length === 0 ? (
 <div className="p-10 text-center text-gray-600">
 <Wifi size={32} className="mx-auto mb-2 opacity-30" />
 <p>Chưa có dữ liệu kiểm tra API.</p>
 <p className="text-xs mt-1">Job kiểm tra tự động chạy hàng ngày lúc 08:30 (ICT) — hoặc bấm "Test" ở trang Cài đặt để chạy ngay.</p>
 </div>
 ) : (
 <div className="overflow-x-auto">
 <table className="w-full text-xs">
 <thead><tr className="text-gray-500 border-b border-gray-800">
 <th className="p-3 text-left whitespace-nowrap">Dịch vụ</th><th className="p-3 whitespace-nowrap">Trạng thái</th><th className="p-3 text-left whitespace-nowrap">Chi tiết</th><th className="p-3 whitespace-nowrap">Kiểm tra lúc</th>
 </tr></thead>
 <tbody>{apiHealth.map((h: any, i: number) => {
 const chipClass = !h.configured
 ? "bg-gray-500/10 text-gray-400"
 : h.connected
 ? "bg-emerald-500/10 text-emerald-400"
 : "bg-amber-500/10 text-amber-400";
 const chipIcon = !h.configured ? "⚪" : h.connected ? "🟢" : "🟡";
 const chipLabel = !h.configured ? "Chưa cấu hình" : h.connected ? "Kết nối OK" : "Lỗi kết nối";
 return (
 <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/20">
 <td className="p-3 text-white font-medium whitespace-nowrap">{h.service}</td>
 <td className="p-3 text-center"><span className={`text-[10px] px-2 py-0.5 rounded whitespace-nowrap ${chipClass}`}>{chipIcon} {chipLabel}</span></td>
 <td className="p-3 text-gray-400 truncate max-w-[360px]" title={h.message || ""}>{h.message || "—"}</td>
 <td className="p-3 text-center text-gray-500 text-[10px] whitespace-nowrap">{h.checked_at ? new Date(h.checked_at).toLocaleString("vi-VN") : "—"}</td>
 </tr>
 );
 })}</tbody>
 </table>
 </div>
 )
 )}
 </div>
 </div>
 );
}
