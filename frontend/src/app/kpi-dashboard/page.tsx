"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
  Trophy, Zap, BarChart3,
  RefreshCw, ChevronDown, ChevronUp, Globe,
  Loader2, AlertCircle, Info, Clock, AlertTriangle,
} from "lucide-react";
import { toast } from "sonner";
import { MetricLegend } from "@/components/MetricLegend";
import { glossaryTitle } from "@/lib/metric-glossary";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

interface WorkspaceKPI {
  workspace_id: number;
  workspace_name: string;
  site_url: string;
  a_top3: number;
  b_top4_10: number;
  c_featured_snippets: number;
  d_ai_overview: number;
  visibility_score: number;
  total_tracked: number;
  total_ranked: number;
  schedule_active: boolean;
  schedule_frequency: string | null;
  last_rank_checked: string | null;
  data_age_hours: number | null;
  is_stale: boolean;
}

interface UserKPI {
  user_id: number;
  user_name: string;
  user_email: string;
  role: string;
  workspace_count: number;
  a_top3: number;
  b_top4_10: number;
  c_featured_snippets: number;
  d_ai_overview: number;
  visibility_score: number;
  workspaces: WorkspaceKPI[];
}

interface AllUsersKPI {
  users: UserKPI[];
  total_users: number;
  total_tracked_keywords: number;
  formula: string;
  data_sources: string[];
  calculated_at: string;
}

function ScoreBar({ score, max }: { score: number; max: number }) {
  const pct = max > 0 ? Math.min(100, (score / max) * 100) : 0;
  const color =
    pct >= 70 ? "bg-emerald-500" : pct >= 40 ? "bg-amber-500" : "bg-red-500";
  return (
    <div className="w-full bg-gray-700 rounded-full h-1.5 mt-1">
      <div className={`${color} h-1.5 rounded-full transition-all duration-500`} style={{ width: `${pct}%` }} />
    </div>
  );
}

function MetricPill({
  label, value, color, tooltip,
}: { label: string; value: number; color: string; tooltip: string }) {
  return (
    <div className={`flex flex-col items-center px-3 py-2 rounded-lg ${color} min-w-[60px]`} title={tooltip}>
      <span className="text-lg font-bold leading-none">{value}</span>
      <span className="text-[10px] opacity-75 mt-0.5">{label}</span>
    </div>
  );
}

async function triggerWorkspaceCheck(workspaceId: number, siteUrl: string) {
  if (!siteUrl) return;
  const toastId = `trigger-${workspaceId}`;
  toast.loading(`Đang check ${siteUrl}...`, { id: toastId });
  try {
    const res = await fetch(
      `${API}/api/v1/rank-tracker/schedules/trigger?workspace_id=${workspaceId}&site=${encodeURIComponent(siteUrl)}`,
      { method: "POST" }
    );
    const data = await res.json();
    toast.success(`${siteUrl}: ${data.checked ?? 0} keywords updated`, { id: toastId });
  } catch {
    toast.error(`Lỗi check ${siteUrl}`, { id: toastId });
  }
}

function FreshnessBadge({ ws }: { ws: WorkspaceKPI }) {
  if (!ws.last_rank_checked) {
    return (
      <span className="flex items-center gap-1 text-xs text-amber-400 bg-amber-900/30 px-2 py-0.5 rounded-full">
        <AlertTriangle className="w-3 h-3" />
        Chưa check
      </span>
    );
  }
  if (ws.is_stale) {
    return (
      <span className="flex items-center gap-1 text-xs text-red-400 bg-red-900/30 px-2 py-0.5 rounded-full">
        <AlertTriangle className="w-3 h-3" />
        Cũ {ws.data_age_hours}h
      </span>
    );
  }
  return (
    <span className="flex items-center gap-1 text-xs text-emerald-400 bg-emerald-900/30 px-2 py-0.5 rounded-full">
      <Clock className="w-3 h-3" />
      {ws.data_age_hours}h trước
    </span>
  );
}

function UserRow({ user, rank, maxScore }: { user: UserKPI; rank: number; maxScore: number }) {
  const [expanded, setExpanded] = useState(false);

  const rankColor =
    rank === 1 ? "text-yellow-400" : rank === 2 ? "text-gray-300" : rank === 3 ? "text-amber-600" : "text-gray-500";
  const rankIcon = rank <= 3 ? <Trophy className={`w-4 h-4 ${rankColor}`} /> : null;

  return (
    <>
      <tr
        className="border-b border-gray-700/50 hover:bg-gray-800/40 cursor-pointer transition-colors"
        onClick={() => setExpanded(!expanded)}
      >
        <td className="px-4 py-3">
          <div className="flex items-center gap-2">
            {rankIcon}
            <span className={`text-sm font-semibold ${rankColor}`}>#{rank}</span>
          </div>
        </td>
        <td className="px-4 py-3">
          <div>
            <p className="text-sm font-medium text-white">{user.user_name}</p>
            <p className="text-xs text-gray-400">{user.user_email}</p>
            {user.workspaces.some(w => w.is_stale || !w.last_rank_checked) && (
              <span className="inline-flex items-center gap-1 text-[10px] text-amber-400 mt-0.5">
                <AlertTriangle className="w-2.5 h-2.5" />
                Data cũ
              </span>
            )}
          </div>
        </td>
        <td className="px-4 py-3">
          <span className="text-xs bg-gray-700 text-gray-300 px-2 py-0.5 rounded-full">
            {user.workspace_count} site{user.workspace_count !== 1 ? "s" : ""}
          </span>
        </td>
        <td className="px-4 py-3">
          <div className="flex gap-2 flex-wrap">
            <MetricPill label="Pos 1-3" value={user.a_top3} color="bg-emerald-900/50 text-emerald-300" tooltip="A: Keywords position 1-3 (×3 điểm)" />
            <MetricPill label="Pos 4-10" value={user.b_top4_10} color="bg-blue-900/50 text-blue-300" tooltip="B: Keywords position 4-10 (×1 điểm)" />
            <MetricPill label="Snippet" value={user.c_featured_snippets} color="bg-purple-900/50 text-purple-300" tooltip="C: Featured Snippets owned (×5 điểm)" />
            <MetricPill label="AI OVW" value={user.d_ai_overview} color="bg-orange-900/50 text-orange-300" tooltip="D: AI Overview citations (×5 điểm)" />
          </div>
        </td>
        <td className="px-4 py-3">
          <div>
            <span className="text-xl font-bold text-white">{user.visibility_score.toFixed(0)}</span>
            <ScoreBar score={user.visibility_score} max={maxScore} />
          </div>
        </td>
        <td className="px-4 py-3 text-center">
          {expanded ? <ChevronUp className="w-4 h-4 text-gray-400 mx-auto" /> : <ChevronDown className="w-4 h-4 text-gray-400 mx-auto" />}
        </td>
      </tr>
      {expanded && (
        <tr className="bg-gray-800/30">
          <td colSpan={6} className="px-6 py-4">
            <p className="text-xs text-gray-400 mb-3 font-medium uppercase tracking-wide">Chi tiết theo workspace</p>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              {user.workspaces.map((ws) => (
                <div key={ws.workspace_id} className="bg-gray-700/40 rounded-lg p-3 border border-gray-600/30">
                  <div className="flex items-center gap-2 mb-2">
                    <Globe className="w-3.5 h-3.5 text-blue-400 shrink-0" />
                    <span className="text-sm font-medium text-white truncate">{ws.workspace_name}</span>
                  </div>
                  <p className="text-xs text-gray-500 mb-2 truncate">{ws.site_url}</p>
                  <div className="flex gap-1.5 flex-wrap">
                    <span className="text-xs bg-emerald-900/40 text-emerald-400 px-2 py-0.5 rounded">A:{ws.a_top3}</span>
                    <span className="text-xs bg-blue-900/40 text-blue-400 px-2 py-0.5 rounded">B:{ws.b_top4_10}</span>
                    <span className="text-xs bg-purple-900/40 text-purple-400 px-2 py-0.5 rounded">C:{ws.c_featured_snippets}</span>
                    <span className="text-xs bg-orange-900/40 text-orange-400 px-2 py-0.5 rounded">D:{ws.d_ai_overview}</span>
                  </div>
                  <div className="mt-2 flex items-center justify-between">
                    <FreshnessBadge ws={ws} />
                    <span className="text-sm font-bold text-white">{ws.visibility_score.toFixed(0)} pts</span>
                  </div>
                  <div className="mt-1.5 flex items-center justify-between">
                    <span className="text-xs text-gray-500">{ws.total_ranked}/{ws.total_tracked} ranked</span>
                    <button
                      onClick={() => triggerWorkspaceCheck(ws.workspace_id, ws.site_url)}
                      className="flex items-center gap-1 text-xs text-blue-400 hover:text-blue-300 transition-colors"
                      title="Check rank ngay"
                    >
                      <Zap className="w-3 h-3" />
                      Check ngay
                    </button>
                  </div>
                </div>
              ))}
              {user.workspaces.length === 0 && (
                <p className="text-sm text-gray-500 col-span-3">Chưa có workspace nào được gán.</p>
              )}
            </div>
          </td>
        </tr>
      )}
    </>
  );
}

export default function KPIDashboardPage() {
  const [data, setData] = useState<AllUsersKPI | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const fetchKPI = useCallback(async (showRefresh = false) => {
    if (showRefresh) setRefreshing(true);
    try {
      const res = await fetch(`${API}/api/v1/kpi/all-users`);
      if (!res.ok) throw new Error(await res.text());
      setData(await res.json());
    } catch (err) {
      toast.error("Không thể tải dữ liệu KPI");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    fetchKPI();
  }, [fetchKPI]);

  const maxScore = data ? Math.max(...data.users.map((u) => u.visibility_score), 1) : 1;
  const topUser = data?.users[0];

  return (
    <div className="min-h-screen bg-gray-900 text-gray-100 p-6">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-yellow-500/10 rounded-xl">
            <Trophy className="w-6 h-6 text-yellow-400" />
          </div>
          <div>
            <h1 className="text-xl font-bold">KPI Dashboard — Nhân Viên SEO</h1>
            <p className="text-sm text-gray-400">Visibility Score theo dữ liệu Rank Tracker + AI Visibility</p>
          </div>
        </div>
        <button
          onClick={() => fetchKPI(true)}
          disabled={refreshing}
          className="flex items-center gap-2 px-4 py-2 bg-gray-700 hover:bg-gray-600 rounded-lg text-sm transition-colors disabled:opacity-50"
        >
          {refreshing ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4" />}
          Làm mới
        </button>
      </div>

      {/* Formula banner */}
      <div className="bg-gray-800/60 border border-gray-700/50 rounded-xl p-4 mb-6">
        <div className="flex items-start gap-3">
          <Info className="w-4 h-4 text-blue-400 shrink-0 mt-0.5" />
          <div className="flex-1">
            <p className="text-sm font-semibold text-white mb-1">
              Visibility Score = <span className="text-emerald-400">(A × 3)</span> + <span className="text-blue-400">(B × 1)</span> + <span className="text-purple-400">(C × 5)</span> + <span className="text-orange-400">(D × 5)</span>
            </p>
            <div className="flex flex-wrap gap-x-6 gap-y-1 text-xs text-gray-400">
              <span><span className="text-emerald-400 font-medium">A</span> = Keywords position 1-3</span>
              <span><span className="text-blue-400 font-medium">B</span> = Keywords position 4-10</span>
              <span><span className="text-purple-400 font-medium">C</span> = Featured Snippets (domain owns)</span>
              <span><span className="text-orange-400 font-medium">D</span> = AI Overview citations</span>
            </div>
            {data && (
              <div className="mt-2 flex flex-wrap gap-2 text-xs text-gray-500">
                {data.data_sources.map((src, i) => (
                  <span key={i} className="bg-gray-700/50 px-2 py-0.5 rounded">📊 {src}</span>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {loading ? (
        <div className="flex items-center justify-center py-20">
          <Loader2 className="w-8 h-8 text-blue-400 animate-spin" />
        </div>
      ) : !data || data.users.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-20 text-gray-500">
          <AlertCircle className="w-10 h-10 mb-3" />
          <p className="font-medium">Chưa có dữ liệu KPI</p>
          <p className="text-sm mt-1">Cần có keywords trong Rank Tracker và tài khoản nhân viên.</p>
        </div>
      ) : (
        <>
          {/* Summary cards */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
            <div className="bg-gray-800/60 border border-gray-700/50 rounded-xl p-4">
              <p className="text-xs text-gray-400 mb-1">Nhân viên</p>
              <p className="text-2xl font-bold">{data.total_users}</p>
            </div>
            <div className="bg-gray-800/60 border border-gray-700/50 rounded-xl p-4">
              <p className="text-xs text-gray-400 mb-1">Keywords tracking</p>
              <p className="text-2xl font-bold">{data.total_tracked_keywords.toLocaleString()}</p>
            </div>
            <div className="bg-gray-800/60 border border-gray-700/50 rounded-xl p-4">
              <p className="text-xs text-gray-400 mb-1">Top score</p>
              <p className="text-2xl font-bold text-yellow-400">{topUser?.visibility_score.toFixed(0) ?? 0}</p>
              {topUser && <p className="text-xs text-gray-500 mt-0.5 truncate">{topUser.user_name}</p>}
            </div>
            <div className="bg-gray-800/60 border border-gray-700/50 rounded-xl p-4">
              <p className="text-xs text-gray-400 mb-1">Cập nhật</p>
              <p className="text-sm font-medium">
                {data.calculated_at
                  ? new Date(data.calculated_at).toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" })
                  : "—"}
              </p>
              <p className="text-xs text-gray-500">
                {data.calculated_at
                  ? new Date(data.calculated_at).toLocaleDateString("vi-VN")
                  : ""}
              </p>
            </div>
          </div>

          {/* Leaderboard table */}
          <div className="bg-gray-800/60 border border-gray-700/50 rounded-xl overflow-hidden">
            <div className="px-4 py-3 border-b border-gray-700/50 flex items-center gap-2">
              <BarChart3 className="w-4 h-4 text-blue-400" />
              <span className="text-sm font-semibold">Bảng xếp hạng</span>
            </div>
            <MetricLegend keys={["visibility_score", "kpi_abcd", "kpi_stale"]} />
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="text-xs text-gray-400 uppercase tracking-wide border-b border-gray-700/50">
                    <th className="px-4 py-3 text-left w-16">Hạng</th>
                    <th className="px-4 py-3 text-left">Nhân viên</th>
                    <th className="px-4 py-3 text-left">Websites</th>
                    <th className="px-4 py-3 text-left cursor-help decoration-dotted underline underline-offset-4 decoration-gray-600" title={glossaryTitle("kpi_abcd")}>Chỉ số (A / B / C / D)</th>
                    <th className="px-4 py-3 text-left cursor-help decoration-dotted underline underline-offset-4 decoration-gray-600" title={glossaryTitle("visibility_score")}>Visibility Score</th>
                    <th className="px-4 py-3 w-10" />
                  </tr>
                </thead>
                <tbody>
                  {data.users.map((user, i) => (
                    <UserRow key={user.user_id} user={user} rank={i + 1} maxScore={maxScore} />
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
