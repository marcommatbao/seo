"use client";
import React, { useState, useCallback, useMemo } from "react";
import {
  TrendingUp, TrendingDown, Minus, Star, BarChart3,
  RefreshCw, Loader2, Globe, ChevronDown, ChevronUp,
  Plus, Check, Search,
} from "lucide-react";
import { toast } from "sonner";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

// ── Bucket config ─────────────────────────────────────────────────
const BUCKET_CONFIG = [
  { key: "top3",      label: "Top 3",    color: "bg-emerald-500", text: "text-emerald-400", range: "1-3"    },
  { key: "top4_10",   label: "4-10",     color: "bg-blue-500",    text: "text-blue-400",    range: "4-10"   },
  { key: "top11_20",  label: "11-20",    color: "bg-violet-500",  text: "text-violet-400",  range: "11-20"  },
  { key: "top21_50",  label: "21-50",    color: "bg-amber-500",   text: "text-amber-400",   range: "21-50"  },
  { key: "top51_100", label: "51-100",   color: "bg-orange-600",  text: "text-orange-400",  range: "51-100" },
  { key: "unranked",  label: "Unranked", color: "bg-gray-600",    text: "text-gray-400",    range: ">100"   },
];

// ── Distribution bar ──────────────────────────────────────────────
function DistributionBar({ dist, total }: { dist: Record<string, number>; total: number }) {
  if (!total) return <div className="h-4 bg-gray-700 rounded-full" />;
  return (
    <div className="flex h-4 rounded-full overflow-hidden gap-px">
      {BUCKET_CONFIG.map(b => {
        const n = dist[b.key] ?? 0;
        const pct = (n / total) * 100;
        if (!pct) return null;
        return <div key={b.key} className={`${b.color}`} style={{ width: `${pct}%` }}
          title={`${b.label}: ${n.toLocaleString()} (${pct.toFixed(1)}%)`} />;
      })}
    </div>
  );
}

// ── Distribution table ────────────────────────────────────────────
function DistributionTable({ dist, total }: { dist: Record<string, number>; total: number }) {
  return (
    <div className="grid grid-cols-3 sm:grid-cols-6 gap-2">
      {BUCKET_CONFIG.map(b => {
        const n = dist[b.key] ?? 0;
        const pct = total ? ((n / total) * 100).toFixed(1) : "0";
        return (
          <div key={b.key} className="bg-gray-800/60 border border-gray-700/40 rounded-lg p-2.5 text-center">
            <div className={`text-xl font-bold ${b.text}`}>{n.toLocaleString()}</div>
            <div className="text-xs text-gray-400 mt-0.5">{b.label}</div>
            <div className="text-[10px] text-gray-600">{b.range}</div>
            <div className="text-[10px] text-gray-500">{pct}%</div>
          </div>
        );
      })}
    </div>
  );
}

// ── Weekly Trend ──────────────────────────────────────────────────
function WeeklyTrendChart({ trend }: { trend: any[] }) {
  if (!trend?.length) {
    return <div className="flex items-center justify-center h-20 text-gray-600 text-sm">Chưa đủ lịch sử — cần ít nhất 2 lần check rank</div>;
  }
  const maxTotal = Math.max(...trend.map(w => w.total), 1);
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap gap-3 text-xs text-gray-400">
        {BUCKET_CONFIG.filter(b => b.key !== "unranked").map(b => (
          <span key={b.key} className="flex items-center gap-1"><span className={`w-2 h-2 rounded-sm ${b.color}`} />{b.label}</span>
        ))}
      </div>
      <div className="flex items-end gap-1.5 h-28">
        {trend.map(w => {
          const tot = w.total || 1;
          return (
            <div key={w.week} className="flex-1 flex flex-col items-center gap-1 min-w-0">
              <div className="w-full flex flex-col-reverse rounded-sm overflow-hidden"
                style={{ height: `${Math.max((tot / maxTotal) * 96, 3)}px` }}>
                {BUCKET_CONFIG.filter(b => b.key !== "unranked").map(b => {
                  const h = ((w[b.key] ?? 0) / tot) * 100;
                  return h ? <div key={b.key} className={`${b.color} w-full`} style={{ height: `${h}%` }} /> : null;
                })}
              </div>
              <span className="text-[9px] text-gray-600 truncate w-full text-center">W{w.week.split("-W")[1] ?? w.week}</span>
            </div>
          );
        })}
      </div>
      {trend.length >= 2 && (() => {
        const cur = trend[trend.length - 1], prev = trend[trend.length - 2];
        const d = (cur.top3 + cur.top4_10) - (prev.top3 + prev.top4_10);
        const Icon = d > 0 ? TrendingUp : d < 0 ? TrendingDown : Minus;
        const col = d > 0 ? "text-emerald-400" : d < 0 ? "text-red-400" : "text-gray-400";
        return <div className={`flex items-center gap-1.5 text-xs ${col}`}><Icon className="w-3.5 h-3.5" />Top 10 so tuần trước: {d > 0 ? "+" : ""}{d} keywords</div>;
      })()}
    </div>
  );
}

// ── GSC Organic Overview (Phase 4 — Bridge to Rank Tracker) ──────
function GscOverviewSection({
  workspaceId,
  alreadyTracked,
  onKeywordsAdded,
}: {
  workspaceId: number;
  alreadyTracked: Set<string>;
  onKeywordsAdded: (kws: string[]) => void;
}) {
  const [data, setData]           = useState<any>(null);
  const [loading, setLoading]     = useState(false);
  const [showTable, setShowTable] = useState(false);
  const [selected, setSelected]   = useState<Set<string>>(new Set());
  const [tracked, setTracked]     = useState<Set<string>>(new Set()); // newly tracked this session
  const [tracking, setTracking]   = useState(false);
  const [filter, setFilter]       = useState("");
  const [posFilter, setPosFilter] = useState<string>("all");

  const fetchGsc = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API}/api/v1/rank-tracker/gsc-overview/${workspaceId}?days=28`);
      if (!res.ok) throw new Error(await res.text());
      setData(await res.json());
    } catch (e: any) {
      toast.error("GSC: " + (e.message || "Không thể tải"));
    } finally {
      setLoading(false);
    }
  }, [workspaceId]);

  const addToTracker = useCallback(async (keywords: string[]) => {
    setTracking(true);
    try {
      const res = await fetch(`${API}/api/v1/rank-tracker/keywords`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ workspace_id: workspaceId, keywords }),
      });
      if (!res.ok) throw new Error(await res.text());
      const data = await res.json();
      const addedCount = data.total_added ?? keywords.length;
      setTracked(prev => { const s = new Set(prev); keywords.forEach(k => s.add(k)); return s; });
      setSelected(new Set());
      onKeywordsAdded(keywords);
      toast.success(`✅ Đã thêm ${addedCount} keyword vào Rank Tracker`);
    } catch (e: any) {
      toast.error("Lỗi thêm keyword: " + e.message);
    } finally {
      setTracking(false);
    }
  }, [workspaceId, onKeywordsAdded]);

  const kws: any[] = useMemo(() => {
    const all = data?.keywords ?? [];
    return all.filter((kw: any) => {
      if (filter && !kw.keyword.toLowerCase().includes(filter.toLowerCase())) return false;
      const p = kw.position;
      if (posFilter === "top3" && p > 3) return false;
      if (posFilter === "4-10" && (p < 4 || p > 10)) return false;
      if (posFilter === "11-20" && (p < 11 || p > 20)) return false;
      if (posFilter === "21-50" && (p < 21 || p > 50)) return false;
      if (posFilter === "51-100" && (p < 51 || p > 100)) return false;
      return true;
    });
  }, [data, filter, posFilter]);

  const toggleSelect = (kw: string) => {
    setSelected(prev => {
      const s = new Set(prev);
      s.has(kw) ? s.delete(kw) : s.add(kw);
      return s;
    });
  };

  const toggleAll = () => {
    const untracked = kws.slice(0, 200).filter(k => !alreadyTracked.has(k.keyword) && !tracked.has(k.keyword));
    if (selected.size === untracked.length) {
      setSelected(new Set());
    } else {
      setSelected(new Set(untracked.map(k => k.keyword)));
    }
  };

  // ── Initial state ──────────────────────────────────────────────
  if (!data && !loading) {
    return (
      <div className="bg-gray-800/50 border border-gray-700/50 rounded-xl p-4">
        <div className="flex items-center gap-2 text-sm font-semibold text-white mb-2">
          <Globe className="w-4 h-4 text-blue-400" />
          GSC Organic Overview
          <span className="text-[10px] bg-gray-700/60 text-gray-400 px-1.5 py-0.5 rounded font-normal">Miễn phí</span>
        </div>
        <p className="text-xs text-gray-400 mb-3">
          Kéo toàn bộ keywords đang rank từ Google Search Console. Xem phân phối + chọn keyword để thêm vào Rank Tracker.
        </p>
        <button onClick={fetchGsc}
          className="flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white text-sm rounded-lg transition-colors">
          <Globe className="w-4 h-4" />Tải dữ liệu GSC
        </button>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="bg-gray-800/50 border border-gray-700/50 rounded-xl p-6 flex items-center justify-center gap-3 text-gray-400">
        <Loader2 className="w-5 h-5 animate-spin text-blue-400" />
        <span className="text-sm">Đang kéo keywords từ Google Search Console...</span>
      </div>
    );
  }

  if (data?.error) {
    return (
      <div className="bg-gray-800/50 border border-red-500/30 rounded-xl p-4 text-sm text-red-400">
        GSC chưa kết nối. Vào Settings → GSC để kết nối.
      </div>
    );
  }

  const dist  = data.distribution ?? {};
  const total = data.total_keywords ?? 0;
  const displayKws = kws.slice(0, 200);
  const untrackedVisible = displayKws.filter(k => !alreadyTracked.has(k.keyword) && !tracked.has(k.keyword));

  return (
    <div className="bg-gray-800/50 border border-gray-700/50 rounded-xl p-4 space-y-4">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2 text-sm font-semibold text-white">
          <Globe className="w-4 h-4 text-blue-400" />GSC Organic Overview
          <span className="text-xs text-gray-500 font-normal">28 ngày</span>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs text-gray-500">{data.fetched_at ? new Date(data.fetched_at).toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" }) : ""}</span>
          <button onClick={fetchGsc} className="p-1.5 hover:bg-gray-700 rounded" title="Refresh"><RefreshCw className="w-3.5 h-3.5 text-gray-400" /></button>
        </div>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-3 gap-3">
        {[
          { v: total.toLocaleString(), l: "Total keywords", c: "text-white" },
          { v: (data.totals?.clicks ?? 0).toLocaleString(), l: "Clicks", c: "text-emerald-400" },
          { v: (data.totals?.impressions ?? 0).toLocaleString(), l: "Impressions", c: "text-blue-400" },
        ].map(s => (
          <div key={s.l} className="bg-gray-700/40 rounded-lg p-3 text-center">
            <div className={`text-xl font-bold ${s.c}`}>{s.v}</div>
            <div className="text-xs text-gray-400">{s.l}</div>
          </div>
        ))}
      </div>

      <DistributionBar dist={dist} total={total} />
      <DistributionTable dist={dist} total={total} />

      {/* Keywords table */}
      {(data.keywords ?? []).length > 0 && (
        <div>
          <button className="flex items-center gap-2 text-xs text-gray-400 hover:text-white py-1"
            onClick={() => setShowTable(v => !v)}>
            {showTable ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
            {showTable ? "Ẩn" : "Xem"} top {Math.min((data.keywords ?? []).length, 500)} keywords
            {tracked.size > 0 && <span className="text-emerald-400">· {tracked.size} vừa thêm</span>}
          </button>

          {showTable && (
            <div className="mt-2 space-y-2">
              {/* Toolbar */}
              <div className="flex flex-wrap items-center gap-2">
                {/* Search */}
                <div className="relative flex-1 min-w-[160px]">
                  <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-gray-500" />
                  <input
                    value={filter} onChange={e => setFilter(e.target.value)}
                    placeholder="Lọc keyword..."
                    className="w-full pl-8 pr-3 py-1.5 bg-gray-700/60 border border-gray-600/50 rounded-lg text-xs text-white placeholder-gray-500 focus:outline-none focus:border-blue-500/50"
                  />
                </div>
                {/* Position filter */}
                <select value={posFilter} onChange={e => setPosFilter(e.target.value)}
                  className="px-2 py-1.5 bg-gray-700/60 border border-gray-600/50 rounded-lg text-xs text-gray-300 focus:outline-none">
                  <option value="all">All positions</option>
                  <option value="top3">Top 3</option>
                  <option value="4-10">4-10</option>
                  <option value="11-20">11-20</option>
                  <option value="21-50">21-50</option>
                  <option value="51-100">51-100</option>
                </select>
                {/* Bulk track */}
                {selected.size > 0 && (
                  <button
                    onClick={() => addToTracker(Array.from(selected))}
                    disabled={tracking}
                    className="flex items-center gap-1.5 px-3 py-1.5 bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white text-xs rounded-lg transition-colors font-medium"
                  >
                    {tracking ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Plus className="w-3.5 h-3.5" />}
                    Track {selected.size} keywords
                  </button>
                )}
              </div>

              {/* Table */}
              <div className="max-h-72 overflow-y-auto rounded-lg border border-gray-700/50">
                <table className="w-full text-xs">
                  <thead className="sticky top-0 bg-gray-900 z-10">
                    <tr className="text-gray-500 uppercase tracking-wide border-b border-gray-700/50">
                      <th className="px-2 py-2 w-8">
                        <input type="checkbox"
                          checked={selected.size > 0 && selected.size === untrackedVisible.length}
                          onChange={toggleAll}
                          className="accent-emerald-500 cursor-pointer"
                        />
                      </th>
                      <th className="px-2 py-2 text-left">Keyword</th>
                      <th className="px-2 py-2 text-right w-14">Pos</th>
                      <th className="px-2 py-2 text-right w-16">Clicks</th>
                      <th className="px-2 py-2 text-right w-16 hidden sm:table-cell">Impr</th>
                      <th className="px-2 py-2 text-right w-12 hidden sm:table-cell">CTR</th>
                      <th className="px-2 py-2 w-16"></th>
                    </tr>
                  </thead>
                  <tbody>
                    {displayKws.map((kw, i) => {
                      const p = kw.position;
                      const posColor = p <= 3 ? "text-emerald-400" : p <= 10 ? "text-blue-400" : p <= 20 ? "text-violet-400" : "text-gray-400";
                      const isTracked = alreadyTracked.has(kw.keyword) || tracked.has(kw.keyword);
                      const isSelected = selected.has(kw.keyword);
                      return (
                        <tr key={i}
                          className={`border-b border-gray-800/40 transition-colors ${isSelected ? "bg-emerald-900/10" : "hover:bg-gray-800/30"}`}>
                          <td className="px-2 py-1.5 text-center">
                            {isTracked ? (
                              <Check className="w-3.5 h-3.5 text-emerald-500 mx-auto" />
                            ) : (
                              <input type="checkbox" checked={isSelected} onChange={() => toggleSelect(kw.keyword)}
                                className="accent-emerald-500 cursor-pointer" />
                            )}
                          </td>
                          <td className="px-2 py-1.5 text-gray-200 max-w-[180px]">
                            <span className="truncate block">{kw.keyword}</span>
                            {alreadyTracked.has(kw.keyword) && (
                              <span className="text-[10px] text-emerald-600">đang theo dõi</span>
                            )}
                            {tracked.has(kw.keyword) && !alreadyTracked.has(kw.keyword) && (
                              <span className="text-[10px] text-emerald-500">vừa thêm ✓</span>
                            )}
                          </td>
                          <td className={`px-2 py-1.5 text-right font-mono font-semibold ${posColor}`}>{p.toFixed(1)}</td>
                          <td className="px-2 py-1.5 text-right text-gray-300">{kw.clicks.toLocaleString()}</td>
                          <td className="px-2 py-1.5 text-right text-gray-400 hidden sm:table-cell">{kw.impressions.toLocaleString()}</td>
                          <td className="px-2 py-1.5 text-right text-gray-400 hidden sm:table-cell">{kw.ctr}%</td>
                          <td className="px-2 py-1.5 text-right">
                            {!isTracked ? (
                              <button
                                onClick={() => addToTracker([kw.keyword])}
                                disabled={tracking}
                                className="flex items-center gap-1 px-2 py-1 bg-blue-600/30 hover:bg-blue-600/60 text-blue-400 rounded text-[10px] font-medium transition-colors whitespace-nowrap disabled:opacity-50"
                              >
                                <Plus className="w-3 h-3" />Track
                              </button>
                            ) : (
                              <span className="flex items-center gap-1 text-[10px] text-emerald-600">
                                <Check className="w-3 h-3" />Done
                              </span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              <p className="text-[10px] text-gray-600">
                Hiển thị {displayKws.length} / {(data.keywords ?? []).length} keywords (top theo impressions). Sau khi track → scheduler tự check vị trí lúc 2:00 AM.
              </p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// ── SERP Features summary ─────────────────────────────────────────
function SerpFeaturesSummary({ summary }: { summary: any }) {
  if (!summary) return null;
  return (
    <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
      {[
        { l: "AI Overview",      v: summary.ai_overview_count,    i: "🤖", hi: summary.ai_overview_count > 0 },
        { l: "Featured Snippet", v: summary.owned_featured_count, i: "⭐", hi: summary.owned_featured_count > 0 },
        { l: "People Also Ask",  v: summary.paa_count,            i: "❓", hi: false },
        { l: "Local Pack",       v: summary.local_pack_count,     i: "📍", hi: false },
      ].map(item => (
        <div key={item.l} className={`rounded-xl p-3 border ${item.hi ? "bg-violet-900/20 border-violet-500/30" : "bg-gray-800/40 border-gray-700/40"}`}>
          <div className="flex items-center gap-2 mb-1"><span>{item.i}</span><span className="text-xs text-gray-400">{item.l}</span></div>
          <div className={`text-xl font-bold ${item.hi ? "text-violet-300" : "text-gray-300"}`}>{item.v}</div>
          <div className="text-[10px] text-gray-600">keywords</div>
        </div>
      ))}
    </div>
  );
}

// ── Main export ───────────────────────────────────────────────────
export function OverviewTab({
  dashboard,
  workspaceId,
  onRefreshDashboard,
}: {
  dashboard: any;
  workspaceId: number;
  onRefreshDashboard?: () => void;
}) {
  if (!dashboard) return null;

  // Set of currently tracked keyword strings (for dedup)
  const trackedSet = useMemo<Set<string>>(
    () => new Set((dashboard.keywords ?? []).map((k: any) => k.keyword as string)),
    [dashboard.keywords]
  );

  const dist: Record<string, number> = dashboard.distribution ?? {
    top3:      dashboard.top_3_count ?? 0,
    top4_10:   (dashboard.top_10_count ?? 0) - (dashboard.top_3_count ?? 0),
    top11_20:  (dashboard.top_20_count ?? 0) - (dashboard.top_10_count ?? 0),
    top21_50:  0, top51_100: 0,
    unranked:  (dashboard.total_tracked ?? 0) - (dashboard.total_ranked ?? dashboard.top_20_count ?? 0),
  };

  const total  = dashboard.total_tracked ?? 0;
  const ranked = dashboard.total_ranked ?? Object.values(dist).slice(0, 5).reduce((a: number, b) => a + (b as number), 0);

  return (
    <div className="space-y-5">

      {/* ── Tracked Keywords ── */}
      <div className="space-y-1">
        <p className="text-xs text-gray-500 uppercase tracking-wide font-medium px-0.5">Tracked Keywords ({total})</p>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          {[
            { l: "Tổng tracked",  v: total,                               c: "text-white",       s: "keywords theo dõi" },
            { l: "Đang rank",     v: ranked,                              c: "text-emerald-400", s: "trong top 100"     },
            { l: "Avg. Position", v: dashboard.avg_position ?? "—",      c: "text-white",       s: "trung bình"        },
            { l: "Share of Voice",v: `${dashboard.sov_percentage ?? 0}%`,c: "text-blue-400",    s: "ước tính"          },
          ].map(s => (
            <div key={s.l} className="bg-gray-800/60 border border-gray-700/50 rounded-xl p-3.5">
              <p className="text-xs text-gray-400 mb-1">{s.l}</p>
              <p className={`text-2xl font-bold ${s.c}`}>{s.v}</p>
              <p className="text-xs text-gray-600 mt-0.5">{s.s}</p>
            </div>
          ))}
        </div>

        <div className="bg-gray-800/50 border border-gray-700/50 rounded-xl p-4 space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <BarChart3 className="w-4 h-4 text-blue-400" />Position Distribution — Tracked Keywords
          </div>
          <DistributionBar dist={dist} total={total} />
          <DistributionTable dist={dist} total={total} />
        </div>

        <div className="bg-gray-800/50 border border-gray-700/50 rounded-xl p-4 space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <TrendingUp className="w-4 h-4 text-emerald-400" />Xu hướng theo tuần
          </div>
          <WeeklyTrendChart trend={dashboard.weekly_trend ?? []} />
        </div>

        <div className="bg-gray-800/50 border border-gray-700/50 rounded-xl p-4 space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <Star className="w-4 h-4 text-amber-400" />SERP Features (tracked keywords)
          </div>
          <SerpFeaturesSummary summary={dashboard.serp_feature_summary} />
        </div>
      </div>

      {/* ── GSC Organic Overview + Bridge ── */}
      <div className="space-y-1">
        <p className="text-xs text-gray-500 uppercase tracking-wide font-medium px-0.5">
          GSC Organic Overview — Tất cả keywords đang rank
        </p>
        <GscOverviewSection
          workspaceId={workspaceId}
          alreadyTracked={trackedSet}
          onKeywordsAdded={() => onRefreshDashboard?.()}
        />
      </div>

    </div>
  );
}
