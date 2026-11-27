"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
  Shield, Search, Download, ChevronLeft, ChevronRight,
  ChevronDown, X, Clock, User, Zap, FileText,
  CheckCircle, XCircle, RefreshCw, Filter, AlertTriangle,
} from "lucide-react";
import { apiFetch } from "@/lib/apiFetch";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";
const getToken = () => typeof window !== "undefined" ? localStorage.getItem("access_token") : null;

/* ═══════════ Types ═════════════════════════════════════════════════ */

interface AuditLog {
  id: number;
  created_at: string;
  workspace_id: number | null;
  user_id: number | null;
  user_email: string | null;
  user_role: string | null;
  action: string;
  entity_type: string | null;
  entity_id: string | null;
  entity_name: string | null;
  payload_before: Record<string, unknown> | null;
  payload_after: Record<string, unknown> | null;
  http_method: string | null;
  http_path: string | null;
  status_code: number | null;
  ip_address: string | null;
  status: string;
  error_message: string | null;
}

interface ListResponse {
  total: number;
  page: number;
  limit: number;
  items: AuditLog[];
}

/* ═══════════ Constants ═════════════════════════════════════════════ */

const ACTION_OPTIONS = [
  "CREATE_ARTICLE", "DELETE_ARTICLE", "UPDATE_ARTICLE", "PUBLISH_ARTICLE",
  "CREATE_WORKSPACE", "UPDATE_WORKSPACE", "DELETE_WORKSPACE",
  "CREATE_USER", "UPDATE_USER", "DELETE_USER",
  "LOGIN_SUCCESS", "LOGIN_FAILED", "LOGOUT", "PASSWORD_CHANGE",
];

const ENTITY_OPTIONS = [
  "article", "workspace", "user", "keyword", "api_key", "setting",
];

const ACTION_COLOR: Record<string, string> = {
  CREATE_ARTICLE:    "text-emerald-400 bg-emerald-500/10",
  DELETE_ARTICLE:    "text-red-400 bg-red-500/10",
  UPDATE_ARTICLE:    "text-blue-400 bg-blue-500/10",
  PUBLISH_ARTICLE:   "text-violet-400 bg-violet-500/10",
  CREATE_WORKSPACE:  "text-emerald-400 bg-emerald-500/10",
  UPDATE_WORKSPACE:  "text-blue-400 bg-blue-500/10",
  DELETE_WORKSPACE:  "text-red-400 bg-red-500/10",
  CREATE_USER:       "text-emerald-400 bg-emerald-500/10",
  UPDATE_USER:       "text-blue-400 bg-blue-500/10",
  DELETE_USER:       "text-red-400 bg-red-500/10",
  LOGIN_SUCCESS:     "text-cyan-400 bg-cyan-500/10",
  LOGIN_FAILED:      "text-amber-400 bg-amber-500/10",
  LOGOUT:            "text-gray-400 bg-gray-500/10",
  PASSWORD_CHANGE:   "text-orange-400 bg-orange-500/10",
};

/* ═══════════ JSON Diff Modal ═══════════════════════════════════════ */

function JsonDiffModal({ log, onClose }: { log: AuditLog; onClose: () => void }) {
  const fmt = (v: unknown) => JSON.stringify(v, null, 2);
  const hasDiff = log.payload_before !== null || log.payload_after !== null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4" onClick={onClose}>
      <div className="bg-[#1A1D21] border border-gray-700 rounded-2xl w-full max-w-4xl max-h-[85vh] overflow-hidden flex flex-col"
           onClick={e => e.stopPropagation()}>

        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b border-gray-800">
          <div className="flex items-center gap-3">
            <span className={`text-xs px-2 py-0.5 rounded-full font-bold ${ACTION_COLOR[log.action] || "text-gray-400 bg-gray-500/10"}`}>
              {log.action}
            </span>
            <span className="text-white text-sm font-medium">{log.entity_name || log.entity_id || "—"}</span>
            <span className={`text-[10px] px-1.5 py-0.5 rounded-full ${log.status === "success" ? "bg-emerald-500/15 text-emerald-400" : "bg-red-500/15 text-red-400"}`}>
              {log.status}
            </span>
          </div>
          <button onClick={onClose} className="text-gray-500 hover:text-white transition-colors">
            <X size={18} />
          </button>
        </div>

        {/* Meta row */}
        <div className="flex flex-wrap gap-4 px-4 py-2.5 border-b border-gray-800/50 text-[11px] text-gray-500">
          {log.user_email && <span>👤 {log.user_email} ({log.user_role})</span>}
          {log.ip_address && <span>🌐 {log.ip_address}</span>}
          {log.http_path  && <span>🔗 {log.http_method} {log.http_path}</span>}
          {log.error_message && <span className="text-red-400">⚠️ {log.error_message}</span>}
          <span className="ml-auto">{new Date(log.created_at).toLocaleString("vi-VN")}</span>
        </div>

        {/* Diff body */}
        <div className="flex-1 overflow-auto p-4">
          {hasDiff ? (
            <div className="grid grid-cols-2 gap-3">
              {/* Before */}
              <div>
                <p className="text-[10px] text-red-400/70 uppercase tracking-wider font-bold mb-1.5 flex items-center gap-1">
                  <span className="w-2 h-2 rounded-full bg-red-500 inline-block" /> Trước
                </p>
                <pre className="bg-[#111315] rounded-xl p-3 text-[11px] text-gray-400 overflow-auto max-h-96 leading-relaxed border border-red-500/10">
                  {log.payload_before !== null ? fmt(log.payload_before) : "null"}
                </pre>
              </div>
              {/* After */}
              <div>
                <p className="text-[10px] text-emerald-400/70 uppercase tracking-wider font-bold mb-1.5 flex items-center gap-1">
                  <span className="w-2 h-2 rounded-full bg-emerald-500 inline-block" /> Sau
                </p>
                <pre className="bg-[#111315] rounded-xl p-3 text-[11px] text-gray-400 overflow-auto max-h-96 leading-relaxed border border-emerald-500/10">
                  {log.payload_after !== null ? fmt(log.payload_after) : "null"}
                </pre>
              </div>
            </div>
          ) : (
            <div className="text-center py-12 text-gray-600">
              <FileText size={32} className="mx-auto mb-2 opacity-40" />
              <p className="text-sm">Không có payload data cho action này</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

/* ═══════════ Main Page ═════════════════════════════════════════════ */

export default function AuditLogsPage() {
  const [logs, setLogs]         = useState<AuditLog[]>([]);
  const [total, setTotal]       = useState(0);
  const [loading, setLoading]   = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [selected, setSelected] = useState<AuditLog | null>(null);

  // Filters
  const [search, setSearch]         = useState("");
  const [actionFilter, setAction]   = useState("");
  const [entityFilter, setEntity]   = useState("");
  const [statusFilter, setStatus]   = useState("");
  const [dateFrom, setDateFrom]     = useState("");
  const [dateTo, setDateTo]         = useState("");
  const [page, setPage]             = useState(1);
  const LIMIT = 50;

  // Role check
  const [role, setRole] = useState<string | null>(null);
  useEffect(() => {
    try {
      const u = JSON.parse(localStorage.getItem("user") || "{}");
      setRole(u.role || null);
    } catch { setRole(null); }
  }, []);

  const fetchLogs = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    const params = new URLSearchParams();
    if (search)       params.set("user_email", search);
    if (actionFilter) params.set("action", actionFilter);
    if (entityFilter) params.set("entity_type", entityFilter);
    if (statusFilter) params.set("status", statusFilter);
    if (dateFrom)     params.set("date_from", dateFrom);
    if (dateTo)       params.set("date_to", dateTo);
    params.set("page",  String(page));
    params.set("limit", String(LIMIT));

    const result = await apiFetch<ListResponse>(`${API}/api/v1/audit-logs?${params}`, {
      headers: { Authorization: `Bearer ${getToken()}` },
    });
    if (result.ok) {
      setLogs(result.data.items);
      setTotal(result.data.total);
    } else {
      setLoadError(result.error);
    }
    setLoading(false);
  }, [search, actionFilter, entityFilter, statusFilter, dateFrom, dateTo, page]);

  useEffect(() => { fetchLogs(); }, [fetchLogs]);

  const handleExport = async () => {
    const params = new URLSearchParams();
    if (search)       params.set("user_email", search);
    if (actionFilter) params.set("action", actionFilter);
    if (entityFilter) params.set("entity_type", entityFilter);
    if (dateFrom)     params.set("date_from", dateFrom);
    if (dateTo)       params.set("date_to", dateTo);
    const url = `${API}/api/v1/audit-logs/export?${params}`;
    const res = await fetch(url, { headers: { Authorization: `Bearer ${getToken()}` } });
    if (!res.ok) { alert("Export thất bại"); return; }
    const blob = await res.blob();
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `audit_logs_${new Date().toISOString().slice(0,10)}.csv`;
    a.click();
  };

  const resetFilters = () => {
    setSearch(""); setAction(""); setEntity("");
    setStatus(""); setDateFrom(""); setDateTo(""); setPage(1);
  };

  const totalPages = Math.ceil(total / LIMIT);
  const hasFilters = search || actionFilter || entityFilter || statusFilter || dateFrom || dateTo;

  if (role !== "admin" && role !== "superadmin") {
    return (
      <div className="min-h-screen bg-[#111315] flex items-center justify-center">
        <p className="text-gray-500">Bạn không có quyền truy cập trang này.</p>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-4 md:p-6">
      {selected && <JsonDiffModal log={selected} onClose={() => setSelected(null)} />}

      {/* Header */}
      <div className="flex items-start justify-between mb-6">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-violet-600 to-indigo-600 flex items-center justify-center shrink-0">
            <Shield size={20} className="text-white" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white">Audit Logs</h1>
            <p className="text-xs text-gray-500">
              {total.toLocaleString()} events · Ghi nhận mọi thay đổi quan trọng
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={fetchLogs} disabled={loading}
            className="p-2 rounded-lg bg-gray-800/50 hover:bg-gray-700/50 text-gray-400 hover:text-white transition-all disabled:opacity-40">
            <RefreshCw size={15} className={loading ? "animate-spin" : ""} />
          </button>
          {role === "superadmin" && (
            <button onClick={handleExport}
              className="flex items-center gap-1.5 px-3 py-2 rounded-lg bg-violet-500/10 text-violet-400 hover:bg-violet-500/20 text-xs font-medium transition-all border border-violet-500/20">
              <Download size={13} /> Export CSV
            </button>
          )}
        </div>
      </div>

      {/* Filter Bar */}
      <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl p-4 mb-4 space-y-3">
        <div className="flex flex-wrap gap-2 items-center">
          <Filter size={13} className="text-gray-600" />
          <span className="text-[11px] text-gray-500 font-semibold uppercase tracking-wider">Lọc</span>
          {hasFilters && (
            <button onClick={resetFilters}
              className="ml-auto text-[10px] text-gray-500 hover:text-red-400 flex items-center gap-1 transition-colors">
              <X size={11} /> Xóa bộ lọc
            </button>
          )}
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2">
          {/* Search user email */}
          <div className="relative col-span-2 sm:col-span-1 lg:col-span-2">
            <Search size={12} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-gray-500" />
            <input value={search} onChange={e => { setSearch(e.target.value); setPage(1); }}
              placeholder="Email người dùng..."
              className="w-full bg-[#111315] border border-gray-800 rounded-lg pl-8 pr-3 py-2 text-xs text-white focus:border-violet-500/50 focus:outline-none placeholder:text-gray-600" />
          </div>

          {/* Action dropdown */}
          <div className="relative">
            <select value={actionFilter} onChange={e => { setAction(e.target.value); setPage(1); }}
              className="w-full appearance-none bg-[#111315] border border-gray-800 rounded-lg px-3 py-2 pr-6 text-xs text-white focus:border-violet-500/50 focus:outline-none">
              <option value="">Tất cả Action</option>
              {ACTION_OPTIONS.map(a => <option key={a} value={a}>{a}</option>)}
            </select>
            <ChevronDown size={11} className="absolute right-2 top-1/2 -translate-y-1/2 text-gray-500 pointer-events-none" />
          </div>

          {/* Entity type dropdown */}
          <div className="relative">
            <select value={entityFilter} onChange={e => { setEntity(e.target.value); setPage(1); }}
              className="w-full appearance-none bg-[#111315] border border-gray-800 rounded-lg px-3 py-2 pr-6 text-xs text-white focus:border-violet-500/50 focus:outline-none">
              <option value="">Tất cả Entity</option>
              {ENTITY_OPTIONS.map(e => <option key={e} value={e}>{e}</option>)}
            </select>
            <ChevronDown size={11} className="absolute right-2 top-1/2 -translate-y-1/2 text-gray-500 pointer-events-none" />
          </div>

          {/* Status */}
          <div className="relative">
            <select value={statusFilter} onChange={e => { setStatus(e.target.value); setPage(1); }}
              className="w-full appearance-none bg-[#111315] border border-gray-800 rounded-lg px-3 py-2 pr-6 text-xs text-white focus:border-violet-500/50 focus:outline-none">
              <option value="">Tất cả Status</option>
              <option value="success">✅ success</option>
              <option value="failed">❌ failed</option>
            </select>
            <ChevronDown size={11} className="absolute right-2 top-1/2 -translate-y-1/2 text-gray-500 pointer-events-none" />
          </div>

          {/* Date from */}
          <input type="datetime-local" value={dateFrom}
            onChange={e => { setDateFrom(e.target.value); setPage(1); }}
            className="bg-[#111315] border border-gray-800 rounded-lg px-3 py-2 text-xs text-white focus:border-violet-500/50 focus:outline-none [color-scheme:dark]" />

          {/* Date to */}
          <input type="datetime-local" value={dateTo}
            onChange={e => { setDateTo(e.target.value); setPage(1); }}
            className="bg-[#111315] border border-gray-800 rounded-lg px-3 py-2 text-xs text-white focus:border-violet-500/50 focus:outline-none [color-scheme:dark]" />
        </div>
      </div>

      {/* Table */}
      <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-gray-800 bg-[#111315] text-gray-500">
                <th className="px-4 py-3 text-left font-semibold whitespace-nowrap">
                  <Clock size={11} className="inline mr-1" />Thời gian
                </th>
                <th className="px-4 py-3 text-left font-semibold">
                  <User size={11} className="inline mr-1" />User
                </th>
                <th className="px-4 py-3 text-left font-semibold">
                  <Zap size={11} className="inline mr-1" />Action
                </th>
                <th className="px-4 py-3 text-left font-semibold">
                  <FileText size={11} className="inline mr-1" />Entity
                </th>
                <th className="px-4 py-3 text-left font-semibold">Chi tiết</th>
                <th className="px-4 py-3 text-left font-semibold">IP</th>
                <th className="px-4 py-3 text-left font-semibold">Status</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={7} className="px-4 py-12 text-center text-gray-600">
                  <RefreshCw size={20} className="animate-spin mx-auto mb-2" />
                  Đang tải...
                </td></tr>
              ) : loadError ? (
                <tr><td colSpan={7} className="px-4 py-12 text-center text-gray-600">
                  <AlertTriangle size={24} className="mx-auto mb-2 text-red-400" />
                  <p className="text-red-400">Không thể tải audit logs — {loadError}</p>
                  <button onClick={fetchLogs}
                    className="mt-3 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-gray-800/50 hover:bg-gray-700/50 text-gray-300 text-xs font-medium transition-all">
                    <RefreshCw size={12} /> Thử lại
                  </button>
                </td></tr>
              ) : logs.length === 0 ? (
                <tr><td colSpan={7} className="px-4 py-12 text-center text-gray-600">
                  <Shield size={32} className="mx-auto mb-2 opacity-30" />
                  Không có audit log nào
                </td></tr>
              ) : logs.map(log => (
                <tr key={log.id}
                  onClick={() => setSelected(log)}
                  className="border-b border-gray-800/50 hover:bg-gray-800/30 cursor-pointer transition-colors group">

                  {/* Thời gian */}
                  <td className="px-4 py-3 whitespace-nowrap text-gray-500 font-mono">
                    {new Date(log.created_at).toLocaleString("vi-VN", {
                      month: "2-digit", day: "2-digit",
                      hour: "2-digit", minute: "2-digit", second: "2-digit",
                    })}
                  </td>

                  {/* User */}
                  <td className="px-4 py-3 max-w-[160px]">
                    <div className="truncate text-gray-300">{log.user_email || <span className="text-gray-600">—</span>}</div>
                    {log.user_role && (
                      <span className="text-[9px] text-gray-600">{log.user_role}</span>
                    )}
                  </td>

                  {/* Action */}
                  <td className="px-4 py-3 whitespace-nowrap">
                    <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${ACTION_COLOR[log.action] || "text-gray-400 bg-gray-500/10"}`}>
                      {log.action}
                    </span>
                  </td>

                  {/* Entity */}
                  <td className="px-4 py-3">
                    {log.entity_type ? (
                      <div>
                        <span className="text-gray-500 text-[10px]">{log.entity_type}</span>
                        {log.entity_name && (
                          <div className="text-gray-300 truncate max-w-[140px]">{log.entity_name}</div>
                        )}
                      </div>
                    ) : (
                      <span className="text-gray-700">—</span>
                    )}
                  </td>

                  {/* Chi tiết */}
                  <td className="px-4 py-3 text-gray-600 max-w-[200px]">
                    {log.http_path ? (
                      <span className="font-mono text-[10px] truncate block">
                        {log.http_method && <span className="text-blue-400/70">{log.http_method} </span>}
                        {log.http_path}
                        {log.status_code && <span className="ml-1 text-gray-700">{log.status_code}</span>}
                      </span>
                    ) : log.error_message ? (
                      <span className="text-red-400/70 text-[10px] truncate block">{log.error_message}</span>
                    ) : <span className="text-gray-700">—</span>}
                    {(log.payload_before !== null || log.payload_after !== null) && (
                      <span className="text-[9px] text-violet-400/60 ml-1">• diff</span>
                    )}
                  </td>

                  {/* IP */}
                  <td className="px-4 py-3 font-mono text-[10px] text-gray-600 whitespace-nowrap">
                    {log.ip_address || "—"}
                  </td>

                  {/* Status */}
                  <td className="px-4 py-3">
                    {log.status === "success" ? (
                      <CheckCircle size={14} className="text-emerald-500" />
                    ) : (
                      <XCircle size={14} className="text-red-500" />
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        {totalPages > 1 && (
          <div className="flex items-center justify-between gap-3 px-4 py-3 border-t border-gray-800 overflow-x-auto">
            <span className="text-[11px] text-gray-600 whitespace-nowrap shrink-0">
              Trang {page}/{totalPages} · {total.toLocaleString()} records
            </span>
            <div className="flex items-center gap-1 shrink-0">
              <button onClick={() => setPage(p => Math.max(1, p - 1))} disabled={page === 1}
                className="p-1.5 rounded-lg hover:bg-gray-800 text-gray-400 disabled:opacity-30 transition-all shrink-0">
                <ChevronLeft size={14} />
              </button>
              {Array.from({ length: Math.min(5, totalPages) }, (_, i) => {
                const pg = page <= 3 ? i + 1
                  : page >= totalPages - 2 ? totalPages - 4 + i
                  : page - 2 + i;
                if (pg < 1 || pg > totalPages) return null;
                return (
                  <button key={pg} onClick={() => setPage(pg)}
                    className={`w-7 h-7 rounded-lg text-[11px] font-medium transition-all shrink-0 ${pg === page ? "bg-violet-500/20 text-violet-400 border border-violet-500/30" : "text-gray-500 hover:text-white hover:bg-gray-800"}`}>
                    {pg}
                  </button>
                );
              })}
              <button onClick={() => setPage(p => Math.min(totalPages, p + 1))} disabled={page === totalPages}
                className="p-1.5 rounded-lg hover:bg-gray-800 text-gray-400 disabled:opacity-30 transition-all shrink-0">
                <ChevronRight size={14} />
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
