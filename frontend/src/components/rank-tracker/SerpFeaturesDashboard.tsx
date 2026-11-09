"use client";

import React, { useState, useEffect, useCallback } from "react";
import { Zap, Star, AlertTriangle, Target, RefreshCw, Loader2, TrendingUp, TrendingDown } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

interface WeekTrend {
  week: string;
  ai_overview: number;
  featured_snippet: number;
  owns_featured: number;
  paa: number;
  local_pack: number;
  sitelinks: number;
}

interface CurrentSummary {
  ai_overview: number;
  featured_snippet: number;
  owns_featured: number;
  paa: number;
  local_pack: number;
  sitelinks: number;
}

interface SerpEvent {
  keyword: string;
  date: string;
  gained: string[];
  lost: string[];
  position: number | null;
}

interface FSOpportunity {
  keyword: string;
  position: number | null;
  search_volume: number | null;
  featured_snippet_owner: string | null;
}

interface FeatureData {
  days: number;
  events: SerpEvent[];
  ai_risk_keywords: string[];
  fs_opportunities: FSOpportunity[];
  total_events: number;
  weekly_trend: WeekTrend[];
  current_summary: CurrentSummary;
}

interface SummaryData {
  featured_snippet_count: number;
  ai_overview_count: number;
  paa_count: number;
  local_pack_count: number;
  owned_featured_count: number;
}

// ── Feature line config ───────────────────────────────────────────
const FEATURE_LINES = [
  { key: "ai_overview",      label: "AI Overview",      color: "#f97316", bg: "bg-orange-500"   },
  { key: "owns_featured",    label: "Featured Snippet", color: "#10b981", bg: "bg-emerald-500"  },
  { key: "paa",              label: "PAA",              color: "#60a5fa", bg: "bg-blue-400"     },
  { key: "local_pack",       label: "Local Pack",       color: "#a78bfa", bg: "bg-violet-400"   },
];

function eventBadge(feature: string) {
  const f = feature.toLowerCase();
  if (f.includes("featured") || f.includes("owns")) return { label: feature, bg: "#052e16", border: "#10b981", color: "#6ee7b7" };
  if (f.includes("ai_overview") || f.includes("ai overview")) return { label: "AI Overview", bg: "#1c1107", border: "#f59e0b", color: "#fcd34d" };
  if (f.includes("paa") || f.includes("people")) return { label: "PAA", bg: "#0f172a", border: "#60a5fa", color: "#93c5fd" };
  if (f.includes("local")) return { label: "Local Pack", bg: "#1a0a2e", border: "#a78bfa", color: "#c4b5fd" };
  return { label: feature, bg: "#111", border: "#444", color: "#aaa" };
}

function EventBadge({ feature }: { feature: string }) {
  const s = eventBadge(feature);
  return (
    <span style={{ fontSize: "10px", padding: "1px 7px", borderRadius: "10px", background: s.bg, border: `1px solid ${s.border}`, color: s.color, display: "inline-block", marginRight: "3px" }}>
      {s.label.replace(/_/g, " ")}
    </span>
  );
}

// ── Weekly Trend Chart (CSS-based, no lib) ───────────────────────
function WeeklyTrendChart({ trend }: { trend: WeekTrend[] }) {
  const [active, setActive] = useState<string | null>(null);

  if (!trend || trend.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center h-32 text-gray-600 gap-2">
        <TrendingUp size={28} className="opacity-30" />
        <p className="text-sm">Chưa đủ dữ liệu lịch sử.</p>
        <p className="text-xs">Cần ít nhất 2 lần check rank để thấy xu hướng.</p>
      </div>
    );
  }

  const maxVal = Math.max(...trend.flatMap(w => FEATURE_LINES.map(f => (w as any)[f.key] as number)), 1);

  return (
    <div className="space-y-4">
      {/* Legend */}
      <div className="flex flex-wrap gap-4">
        {FEATURE_LINES.map(f => {
          const last = trend[trend.length - 1];
          const prev = trend.length >= 2 ? trend[trend.length - 2] : null;
          const cur  = (last as any)[f.key] as number;
          const pre  = prev ? (prev as any)[f.key] as number : cur;
          const delta = cur - pre;
          const isActive = active === null || active === f.key;
          return (
            <button key={f.key} onClick={() => setActive(active === f.key ? null : f.key)}
              className={`flex items-center gap-2 px-3 py-1.5 rounded-lg border transition-all text-xs ${isActive ? "border-gray-600 bg-gray-800/60" : "border-gray-800 bg-gray-900/40 opacity-40"}`}>
              <span className={`w-2.5 h-2.5 rounded-full ${f.bg}`} />
              <span className="text-gray-300">{f.label}</span>
              <span className="font-bold" style={{ color: f.color }}>{cur}</span>
              {delta !== 0 && (
                <span className={delta > 0 ? "text-emerald-400" : "text-red-400"}>
                  {delta > 0 ? <TrendingUp size={10} /> : <TrendingDown size={10} />}
                  {delta > 0 ? "+" : ""}{delta}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* Bar chart — one group per week */}
      <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
        <div className="flex items-end gap-3 h-40 overflow-x-auto pb-1">
          {trend.map((w, wi) => (
            <div key={w.week} className="flex flex-col items-center gap-1 min-w-[52px] flex-shrink-0">
              {/* Stacked bars per feature */}
              <div className="flex items-end gap-0.5 h-32">
                {FEATURE_LINES.map(f => {
                  if (active && active !== f.key) return null;
                  const val = (w as any)[f.key] as number;
                  const h = maxVal > 0 ? Math.max((val / maxVal) * 112, val > 0 ? 4 : 0) : 0;
                  return (
                    <div key={f.key} className="flex flex-col items-center justify-end" style={{ height: 112 }}>
                      <div
                        className={`w-4 rounded-sm transition-all ${f.bg}`}
                        style={{ height: h, opacity: 0.85 }}
                        title={`${f.label}: ${val}`}
                      />
                    </div>
                  );
                })}
              </div>
              <span className="text-[9px] text-gray-600 whitespace-nowrap">
                W{w.week.split("-W")[1] ?? w.week}
              </span>
            </div>
          ))}
        </div>
        <p className="text-[10px] text-gray-600 mt-2">Click legend để focus từng feature. Hover bar để xem số.</p>
      </div>

      {/* Summary table */}
      {trend.length >= 2 && (() => {
        const cur  = trend[trend.length - 1];
        const prev = trend[trend.length - 2];
        return (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {FEATURE_LINES.map(f => {
              const c = (cur as any)[f.key]  as number;
              const p = (prev as any)[f.key] as number;
              const d = c - p;
              return (
                <div key={f.key} className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3">
                  <div className="flex items-center gap-1.5 mb-1">
                    <span className={`w-2 h-2 rounded-full ${f.bg}`} />
                    <span className="text-[10px] text-gray-500">{f.label}</span>
                  </div>
                  <div className="text-2xl font-bold" style={{ color: f.color }}>{c}</div>
                  <div className={`text-[10px] flex items-center gap-1 mt-0.5 ${d > 0 ? "text-emerald-400" : d < 0 ? "text-red-400" : "text-gray-600"}`}>
                    {d > 0 ? <TrendingUp size={10} /> : d < 0 ? <TrendingDown size={10} /> : null}
                    {d > 0 ? "+" : ""}{d} so tuần trước
                  </div>
                </div>
              );
            })}
          </div>
        );
      })()}
    </div>
  );
}

// ── Main component ────────────────────────────────────────────────
export function SerpFeaturesDashboard({ workspaceId, summary }: { workspaceId: number; summary?: SummaryData }) {
  const [data, setData]       = useState<FeatureData | null>(null);
  const [loading, setLoading] = useState(false);
  const [days, setDays]       = useState(60);
  const [activeTab, setActiveTab] = useState<"trend" | "events" | "ai-risk" | "opportunities">("trend");

  const fetchData = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API}/api/v1/rank-tracker/serp-feature-history/${workspaceId}?days=${days}`);
      if (res.ok) setData(await res.json());
    } catch (e) { console.error(e); }
    finally { setLoading(false); }
  }, [workspaceId, days]);

  useEffect(() => { fetchData(); }, [fetchData]);

  // Current summary: prefer live data from API, fall back to props
  const cur = data?.current_summary;
  const cards = [
    { label: "AI Overview",      value: cur?.ai_overview    ?? summary?.ai_overview_count    ?? 0, icon: "🤖", color: "#f97316" },
    { label: "Featured Snippet", value: cur?.featured_snippet?? summary?.featured_snippet_count??0, icon: "⭐", color: "#facc15" },
    { label: "Owned by You",     value: cur?.owns_featured  ?? summary?.owned_featured_count ?? 0, icon: "🏆", color: "#10b981" },
    { label: "PAA",              value: cur?.paa            ?? summary?.paa_count            ?? 0, icon: "❓", color: "#60a5fa" },
    { label: "Sitelinks",        value: (cur as any)?.sitelinks  ?? (summary as any)?.sitelinks_count  ?? 0, icon: "🔗", color: "#22d3ee" },
    { label: "Image Pack",       value: (cur as any)?.image_pack ?? (summary as any)?.image_pack_count ?? 0, icon: "🖼️", color: "#f472b6" },
    { label: "Video Carousel",   value: (cur as any)?.video      ?? (summary as any)?.video_count      ?? 0, icon: "🎬", color: "#ef4444" },
    { label: "FS Opportunities", value: data?.fs_opportunities.length ?? 0,                        icon: "🎯", color: "#a78bfa" },
  ];

  return (
    <div className="space-y-4">

      {/* Overview cards */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        {cards.map((s, i) => (
          <div key={i} className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3 text-center">
            <p className="text-2xl mb-1">{s.icon}</p>
            <p className="text-xl font-bold" style={{ color: s.color }}>{s.value}</p>
            <p className="text-gray-500 text-[10px] mt-0.5">{s.label}</p>
          </div>
        ))}
      </div>

      {/* Tab controls */}
      <div className="flex flex-wrap items-center gap-2">
        {[
          { key: "trend",        label: "📈 Xu hướng theo tuần" },
          { key: "events",       label: `🔔 Thay đổi (${data?.total_events ?? 0})` },
          { key: "ai-risk",      label: `🤖 AI Risk (${data?.ai_risk_keywords.length ?? 0})` },
          { key: "opportunities",label: `🎯 FS Cơ hội (${data?.fs_opportunities.length ?? 0})` },
        ].map(t => (
          <button key={t.key} onClick={() => setActiveTab(t.key as any)}
            className={`text-xs px-3 py-1.5 rounded-lg transition-all ${
              activeTab === t.key
                ? "bg-violet-500/20 text-violet-400 border border-violet-500/30"
                : "bg-[#1A1D21] text-gray-500 border border-gray-800"
            }`}>
            {t.label}
          </button>
        ))}
        <div className="ml-auto flex items-center gap-2">
          <select value={days} onChange={e => setDays(Number(e.target.value))}
            className="bg-[#111315] border border-gray-700 text-gray-400 text-xs rounded-lg px-2 py-1.5 focus:outline-none">
            <option value={30}>30 ngày</option>
            <option value={60}>60 ngày</option>
            <option value={90}>90 ngày</option>
          </select>
          <button onClick={fetchData} disabled={loading}
            className="bg-violet-500/10 text-violet-400 border border-violet-500/30 px-3 py-1.5 rounded-lg text-xs flex items-center gap-1 hover:bg-violet-500/20 disabled:opacity-40">
            {loading ? <Loader2 size={12} className="animate-spin" /> : <RefreshCw size={12} />}
            Refresh
          </button>
        </div>
      </div>

      {loading && !data && (
        <div className="flex items-center justify-center py-12 text-gray-600">
          <Loader2 size={24} className="animate-spin mr-2" />
          <span className="text-sm">Đang tải dữ liệu SERP Features...</span>
        </div>
      )}

      {/* ── Tab: Xu hướng theo tuần ── */}
      {activeTab === "trend" && (
        <WeeklyTrendChart trend={data?.weekly_trend ?? []} />
      )}

      {/* ── Tab: Thay đổi ── */}
      {activeTab === "events" && data && (
        <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
          {data.events.length === 0 ? (
            <div className="p-8 text-center text-gray-600">
              <Zap size={28} className="mx-auto mb-2 opacity-30" />
              <p className="text-sm">Chưa có thay đổi SERP Features trong {days} ngày qua.</p>
              <p className="text-xs mt-1">Chạy rank check để thu thập dữ liệu.</p>
            </div>
          ) : (
            <table className="w-full text-xs">
              <thead>
                <tr className="text-gray-500 border-b border-gray-800 text-left">
                  <th className="px-4 py-3">Ngày</th>
                  <th className="px-4 py-3">Keyword</th>
                  <th className="px-4 py-3">Vị trí</th>
                  <th className="px-4 py-3">Đạt được</th>
                  <th className="px-4 py-3">Mất đi</th>
                </tr>
              </thead>
              <tbody>
                {data.events.map((ev, i) => (
                  <tr key={i} className="border-b border-gray-800/50 hover:bg-white/[0.02]">
                    <td className="px-4 py-2.5 text-gray-500 whitespace-nowrap">{ev.date}</td>
                    <td className="px-4 py-2.5 text-gray-200 max-w-[200px] truncate font-medium">{ev.keyword}</td>
                    <td className="px-4 py-2.5 text-gray-400">{ev.position ?? "—"}</td>
                    <td className="px-4 py-2.5">{ev.gained.map((f, j) => <EventBadge key={j} feature={f} />)}</td>
                    <td className="px-4 py-2.5">
                      {ev.lost.map((f, j) => (
                        <span key={j} style={{ fontSize: "10px", padding: "1px 7px", borderRadius: "10px", background: "#1c0a0a", border: "1px solid #ef4444", color: "#fca5a5", display: "inline-block", marginRight: "3px" }}>
                          {f.replace(/_/g, " ")}
                        </span>
                      ))}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {/* ── Tab: AI Overview Risk ── */}
      {activeTab === "ai-risk" && data && (
        <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
          {data.ai_risk_keywords.length === 0 ? (
            <div className="p-8 text-center text-gray-600">
              <AlertTriangle size={28} className="mx-auto mb-2 opacity-30" />
              <p className="text-sm">Không có keyword nào bị AI Overview chiếm traffic.</p>
            </div>
          ) : (
            <>
              <div className="px-4 py-3 border-b border-gray-800 flex items-center gap-2">
                <AlertTriangle size={14} className="text-orange-400" />
                <span className="text-orange-400 text-xs font-semibold">
                  {data.ai_risk_keywords.length} keywords có AI Overview xuất hiện ≥60% lần check trong {days} ngày
                </span>
              </div>
              <div className="divide-y divide-gray-800/50">
                {data.ai_risk_keywords.map((kw, i) => (
                  <div key={i} className="px-4 py-3 flex items-start gap-3">
                    <span className="text-orange-400 mt-0.5">🤖</span>
                    <div className="flex-1 min-w-0">
                      <p className="text-gray-200 text-xs font-medium truncate">{kw}</p>
                      <p className="text-gray-500 text-[10px] mt-1">💡 Thêm FAQ schema + viết câu trả lời ngắn gọn để cạnh tranh với AI Overview</p>
                    </div>
                    <span style={{ fontSize: "9px", padding: "2px 8px", borderRadius: "10px", background: "#1c1107", border: "1px solid #f59e0b", color: "#fcd34d", whiteSpace: "nowrap" }}>
                      AI Risk
                    </span>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      )}

      {/* ── Tab: FS Opportunities ── */}
      {activeTab === "opportunities" && data && (
        <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
          {data.fs_opportunities.length === 0 ? (
            <div className="p-8 text-center text-gray-600">
              <Target size={28} className="mx-auto mb-2 opacity-30" />
              <p className="text-sm">Không tìm thấy cơ hội Featured Snippet ngay lúc này.</p>
              <p className="text-xs mt-1">Keywords ở vị trí 2–10 có Featured Snippet nhưng bạn chưa sở hữu sẽ xuất hiện ở đây.</p>
            </div>
          ) : (
            <>
              <div className="px-4 py-3 border-b border-gray-800 flex items-center gap-2">
                <Star size={14} className="text-yellow-400" />
                <span className="text-yellow-400 text-xs font-semibold">
                  {data.fs_opportunities.length} cơ hội Featured Snippet — bạn đang top 10 nhưng chưa sở hữu
                </span>
              </div>
              <table className="w-full text-xs">
                <thead>
                  <tr className="text-gray-500 border-b border-gray-800 text-left">
                    <th className="px-4 py-3">Keyword</th>
                    <th className="px-4 py-3">Vị trí</th>
                    <th className="px-4 py-3">Volume</th>
                    <th className="px-4 py-3">Đối thủ đang có FS</th>
                  </tr>
                </thead>
                <tbody>
                  {data.fs_opportunities.map((op, i) => (
                    <tr key={i} className="border-b border-gray-800/50 hover:bg-white/[0.02]">
                      <td className="px-4 py-2.5 text-gray-200 font-medium max-w-[200px] truncate">{op.keyword}</td>
                      <td className="px-4 py-2.5"><span className="text-blue-400 font-bold">#{op.position ?? "—"}</span></td>
                      <td className="px-4 py-2.5 text-gray-400">{op.search_volume ? op.search_volume.toLocaleString() : "—"}</td>
                      <td className="px-4 py-2.5 text-gray-500 max-w-[160px] truncate">{op.featured_snippet_owner || "Không rõ"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
        </div>
      )}

    </div>
  );
}
