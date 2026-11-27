"use client";

import React, { useMemo, useState } from "react";
import {
  Globe,
  ArrowUp,
  ArrowDown,
  Crown,
  Download,
  Search,
  Sparkles,
  TrendingUp,
  Zap,
  Filter,
  BarChart3,
  ArrowRight,
} from "lucide-react";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "";

// ── Types ─────────────────────────────────────────────────────────────

interface CompetitorKeywordItem {
  keyword: string;
  position: number;
  search_volume: number;
  etv: number;
  url: string;
  keyword_difficulty: number | null;
  cpc: number | null;
  competition: number | null;
  competition_level: string | null;
  search_intent: string | null;
  serp_features: string[];
  is_new: boolean;
  position_change: number | null;
  competitor_domain: string;
  monthly_searches?: { year: number; month: number; search_volume: number }[];
}

interface OrganicStrategyInsight {
  seo_strategy: string;
  content_focus: string;
  weaknesses: string[];
  recommended_actions: string[];
  overall_assessment: string;
}

interface KeywordGapItem {
  keyword: string;
  search_volume: number;
  cpc: number | null;
  competition: number | null;
  search_intent: string | null;
  your_position: number | null;
  competitor_positions: Record<string, number>;
  gap_type: string;
}

interface KeywordGapReport {
  your_domain: string;
  missing: KeywordGapItem[];
  weak: KeywordGapItem[];
  strong: KeywordGapItem[];
}

interface CompetitorDomainSummary {
  domain: string;
  total_keywords: number;
  total_traffic: number;
  avg_position: number;
  top_10_count: number;
  top_3_count: number;
  top_landing_pages?: { url: string; kw_count: number; total_traffic: number }[];
  keywords: CompetitorKeywordItem[];
}

interface CompetitorKeywordsResponse {
  success: boolean;
  competitors: CompetitorDomainSummary[];
  total_unique_keywords: number;
  ai_insights?: OrganicStrategyInsight | null;
  keyword_gap?: KeywordGapReport | null;
  overlap_matrix?: Record<string, Record<string, number>>;
  scan_id: string | null;
  scanned_at: string | null;
  has_previous_scan: boolean;
}

interface Props {
  data: CompetitorKeywordsResponse;
  domainFilter: string;
  setDomainFilter: (v: string) => void;
  sort: { col: string; dir: "asc" | "desc" };
  setSort: (v: { col: string; dir: "asc" | "desc" }) => void;
  posFilter: string;
  setPosFilter: (v: string) => void;
}

// ── SERP Feature Icons ────────────────────────────────────────────────

const SERP_FEATURE_ICONS: Record<string, string> = {
  featured_snippet: "🔷",
  knowledge_panel: "📚",
  image_pack: "🖼️",
  video: "📹",
  video_carousel: "🎬",
  local_pack: "📍",
  shopping: "🛒",
  people_also_ask: "❓",
  reviews: "⭐",
  site_links: "🔗",
  news: "📰",
  twitter: "𝕏",
  jobs: "💼",
  recipes: "🍳",
};

// ── Helpers ──────────────────────────────────────────────────────────

const intentColors: Record<string, string> = {
  informational: "text-blue-400 bg-blue-500/10 border-blue-500/20",
  commercial: "text-amber-400 bg-amber-500/10 border-amber-500/20",
  transactional: "text-emerald-400 bg-emerald-500/10 border-emerald-500/20",
  navigational: "text-violet-400 bg-violet-500/10 border-violet-500/20",
};

const intentBgColors: Record<string, string> = {
  informational: "bg-blue-500",
  commercial: "bg-amber-500",
  transactional: "bg-emerald-500",
  navigational: "bg-violet-500",
};

const kdColor = (kd: number | null): string => {
  if (kd == null) return "text-gray-500";
  if (kd <= 30) return "text-emerald-400";
  if (kd <= 60) return "text-amber-400";
  return "text-red-400";
};

const posColor = (pos: number): string => {
  if (pos <= 3) return "text-emerald-400";
  if (pos <= 10) return "text-blue-400";
  if (pos <= 20) return "text-amber-400";
  return "text-gray-400";
};

// Opportunity Score (0–100): high volume × low KD × good position
function calcOpportunityScore(kw: CompetitorKeywordItem, maxVolume: number): number {
  if (!kw.search_volume || !kw.keyword_difficulty) return 0;
  const volScore = Math.min(kw.search_volume / Math.max(maxVolume, 1), 1);
  const kdScore = 1 - kw.keyword_difficulty / 100;
  const posBonus = kw.position >= 4 && kw.position <= 20 ? 1.2 : 1.0; // sweet spot
  return Math.round(volScore * kdScore * posBonus * 100);
}

const oppColor = (score: number) => {
  if (score >= 70) return "bg-emerald-500/20 text-emerald-400 border-emerald-500/30";
  if (score >= 40) return "bg-amber-500/20 text-amber-400 border-amber-500/30";
  return "bg-gray-500/10 text-gray-500 border-gray-700";
};

// ── Main Component ─────────────────────────────────────────────────

export default function CompetitorOrganicResults({
  data,
  domainFilter,
  setDomainFilter,
  sort,
  setSort,
  posFilter,
  setPosFilter,
}: Props) {
  const [searchText, setSearchText] = useState("");
  const [intentFilter, setIntentFilter] = useState("all");
  const [stealMode, setStealMode] = useState(false);

  // Flatten all keywords
  const allKeywords: CompetitorKeywordItem[] = useMemo(() => {
    let kws: CompetitorKeywordItem[] = [];
    for (const comp of data.competitors) kws = kws.concat(comp.keywords);
    return kws;
  }, [data]);

  const maxVolume = useMemo(
    () => Math.max(...allKeywords.map(k => k.search_volume), 1),
    [allKeywords]
  );

  // Filter
  const filtered = useMemo(() => {
    let list = domainFilter === "all"
      ? allKeywords
      : allKeywords.filter(k => k.competitor_domain === domainFilter);

    if (posFilter === "top3") list = list.filter(k => k.position <= 3);
    else if (posFilter === "top10") list = list.filter(k => k.position <= 10);
    else if (posFilter === "top20") list = list.filter(k => k.position <= 20);
    else if (posFilter === "top50") list = list.filter(k => k.position <= 50);

    if (intentFilter !== "all") list = list.filter(k => k.search_intent === intentFilter);

    if (stealMode) {
      list = list.filter(k =>
        k.position >= 4 && k.position <= 20 &&
        (k.keyword_difficulty == null || k.keyword_difficulty <= 50) &&
        k.search_volume >= 500
      );
    }

    if (searchText.trim()) {
      const q = searchText.toLowerCase();
      list = list.filter(k => k.keyword.toLowerCase().includes(q));
    }

    return list;
  }, [allKeywords, domainFilter, posFilter, intentFilter, stealMode, searchText]);

  // Sort
  const sorted = useMemo(() => {
    const list = [...filtered];
    list.sort((a, b) => {
      const col = sort.col as keyof CompetitorKeywordItem;
      const aVal = (a[col] as any) ?? 0;
      const bVal = (b[col] as any) ?? 0;
      return sort.dir === "asc" ? (aVal > bVal ? 1 : -1) : (aVal < bVal ? 1 : -1);
    });
    return list;
  }, [filtered, sort]);

  const toggleSort = (col: string) => {
    setSort(sort.col === col
      ? { col, dir: sort.dir === "asc" ? "desc" : "asc" }
      : { col, dir: "desc" }
    );
  };

  // Summary
  const totalTraffic = data.competitors.reduce((s, c) => s + c.total_traffic, 0);
  const totalKw = data.total_unique_keywords;
  const totalTop3 = data.competitors.reduce((s, c) => s + c.top_3_count, 0);
  const totalTop10 = data.competitors.reduce((s, c) => s + c.top_10_count, 0);

  // Intent distribution across all keywords
  const intentDist = useMemo(() => {
    const dist: Record<string, number> = {};
    for (const kw of allKeywords) {
      if (kw.search_intent) dist[kw.search_intent] = (dist[kw.search_intent] || 0) + 1;
    }
    return dist;
  }, [allKeywords]);

  const intentTotal = Object.values(intentDist).reduce((a, b) => a + b, 0);

  // Export CSV
  const handleExportCSV = () => {
    const rows = ["Keyword,Position,Volume,ETV,KD,CPC,Intent,SERP Features,Opp Score,URL,Domain,Is New,Position Change"];
    sorted.forEach(k => {
      const opp = calcOpportunityScore(k, maxVolume);
      const features = k.serp_features.join("|");
      rows.push(`"${k.keyword}",${k.position},${k.search_volume},${Math.round(k.etv)},${k.keyword_difficulty || ""},${k.cpc || ""},${k.search_intent || ""},"${features}",${opp},"${k.url}","${k.competitor_domain}",${k.is_new},${k.position_change || ""}`);
    });
    const blob = new Blob([rows.join("\n")], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a"); a.href = url; a.download = `competitor_organic_${Date.now()}.csv`; a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-5">
      {/* ═══ SUMMARY CARDS ═══ */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
          <p className="text-gray-500 text-[10px] uppercase tracking-wider mb-1">Tổng Keywords</p>
          <p className="text-2xl font-bold text-white">{totalKw.toLocaleString()}</p>
          <p className="text-[10px] text-gray-600 mt-1">{data.competitors.length} đối thủ</p>
        </div>
        <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
          <p className="text-gray-500 text-[10px] uppercase tracking-wider mb-1">ETV DataForSEO</p>
          <p className="text-2xl font-bold text-emerald-400">{Math.round(totalTraffic).toLocaleString()}</p>
          <p className="text-[10px] text-gray-600 mt-1">ETV/tháng</p>
        </div>
        <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
          <p className="text-gray-500 text-[10px] uppercase tracking-wider mb-1">Top 3 SERP</p>
          <p className="text-2xl font-bold text-amber-400">{totalTop3}</p>
          <p className="text-[10px] text-gray-600 mt-1">keywords ở top 3</p>
        </div>
        <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
          <p className="text-gray-500 text-[10px] uppercase tracking-wider mb-1">Top 10 SERP</p>
          <p className="text-2xl font-bold text-blue-400">{totalTop10}</p>
          <p className="text-[10px] text-gray-600 mt-1">keywords ở top 10</p>
        </div>
      </div>

      {/* ═══ INTENT DISTRIBUTION BAR ═══ */}
      {intentTotal > 0 && (
        <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
          <div className="flex items-center gap-2 mb-3">
            <BarChart3 size={14} className="text-gray-400" />
            <span className="text-gray-400 text-xs font-medium">Phân phối Search Intent</span>
          </div>
          <div className="flex h-2.5 rounded-full overflow-hidden gap-0.5">
            {Object.entries(intentDist).map(([intent, count]) => (
              <div
                key={intent}
                className={`${intentBgColors[intent] || "bg-gray-500"} transition-all`}
                style={{ width: `${(count / intentTotal) * 100}%` }}
                title={`${intent}: ${count}`}
              />
            ))}
          </div>
          <div className="flex flex-wrap gap-3 mt-2">
            {Object.entries(intentDist).map(([intent, count]) => (
              <button
                key={intent}
                onClick={() => setIntentFilter(intentFilter === intent ? "all" : intent)}
                className={`flex items-center gap-1.5 text-[10px] transition-all ${
                  intentFilter === intent ? "opacity-100" : "opacity-60 hover:opacity-90"
                }`}
              >
                <div className={`w-2 h-2 rounded-full ${intentBgColors[intent] || "bg-gray-500"}`} />
                <span className="text-gray-300">{intent}</span>
                <span className="text-gray-500">({count})</span>
                <span className="text-gray-600">{Math.round((count / intentTotal) * 100)}%</span>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* ═══ AI STRATEGY INSIGHTS ═══ */}
      {data.ai_insights && (
        <div className="bg-[#1A1D21] border border-amber-500/30 rounded-xl p-5 relative overflow-hidden">
          <div className="absolute top-0 right-0 w-32 h-32 bg-amber-500/5 blur-3xl rounded-full" />
          <div className="flex items-center gap-2 mb-4">
            <Sparkles size={16} className="text-amber-400" />
            <h3 className="text-amber-400 font-bold text-sm">AI Organic Strategy Analysis</h3>
          </div>
          
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 relative z-10">
            <div className="space-y-4">
              <div>
                <p className="text-gray-500 text-[10px] uppercase tracking-wider mb-1">Chiến lược tổng thể</p>
                <p className="text-white text-xs leading-relaxed">{data.ai_insights.seo_strategy}</p>
              </div>
              <div>
                <p className="text-gray-500 text-[10px] uppercase tracking-wider mb-1">Trọng tâm nội dung</p>
                <p className="text-white text-xs leading-relaxed">{data.ai_insights.content_focus}</p>
              </div>
              <div>
                <p className="text-gray-500 text-[10px] uppercase tracking-wider mb-1">Điểm yếu đối thủ</p>
                <ul className="list-disc pl-4 space-y-1">
                  {data.ai_insights.weaknesses.map((w, i) => (
                    <li key={i} className="text-rose-400 text-xs">{w}</li>
                  ))}
                </ul>
              </div>
            </div>
            
            <div className="space-y-4">
              <div className="bg-emerald-500/5 border border-emerald-500/20 rounded-lg p-3">
                <p className="text-emerald-400 text-[10px] font-bold uppercase tracking-wider cursor-default mb-2">Đề xuất hành động</p>
                <ul className="space-y-2">
                  {data.ai_insights.recommended_actions.map((act, i) => (
                    <li key={i} className="text-emerald-300 text-xs flex gap-2">
                      <span className="text-emerald-500">→</span> {act}
                    </li>
                  ))}
                </ul>
              </div>
              <div>
                <p className="text-gray-500 text-[10px] uppercase tracking-wider mb-1">Đánh giá chung</p>
                <p className="text-gray-300 text-xs leading-relaxed italic border-l-2 border-gray-700 pl-3">
                  "{data.ai_insights.overall_assessment}"
                </p>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ═══ KEYWORD GAP ANALYSIS ═══ */}
      {data.keyword_gap && data.keyword_gap.your_domain && (
        <div className="bg-[#1A1D21] border border-blue-500/30 rounded-xl p-5 mb-5">
          <div className="flex items-center gap-2 mb-4">
            <Zap size={16} className="text-blue-400" />
            <h3 className="text-blue-400 font-bold text-sm">Keyword Gap vs <span className="text-white">{data.keyword_gap.your_domain}</span></h3>
            <span className="text-gray-500 text-xs ml-2 border border-gray-800 bg-gray-900/50 px-2 py-0.5 rounded-full">
              Missing: {data.keyword_gap.missing.length} | Weak: {data.keyword_gap.weak.length} | Strong: {data.keyword_gap.strong.length}
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {/* Missing */}
            <div className="bg-[#111315] border border-rose-500/20 rounded-lg p-3">
              <p className="text-rose-400 text-[10px] font-bold uppercase tracking-wider mb-2 flex justify-between">
                <span>❌ Missing (Bạn không lọt Top 100)</span>
              </p>
              <div className="space-y-2 max-h-48 overflow-y-auto pr-1 custom-scrollbar">
                {data.keyword_gap.missing.length === 0 ? <p className="text-gray-600 text-xs italic">Không có dữ liệu</p> : data.keyword_gap.missing.map((kw, i) => (
                  <div key={i} className="flex items-center justify-between text-xs bg-gray-800/30 p-2 rounded">
                    <span className="text-white truncate max-w-[120px]">{kw.keyword}</span>
                    <div className="flex items-center gap-2">
                      <span className="text-gray-400">{kw.search_volume} Vol</span>
                      <span className="text-rose-400 font-bold bg-rose-500/10 px-1 rounded">Họ top {Math.min(...Object.values(kw.competitor_positions))}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Weak */}
            <div className="bg-[#111315] border border-amber-500/20 rounded-lg p-3">
              <p className="text-amber-400 text-[10px] font-bold uppercase tracking-wider mb-2 flex justify-between">
                <span>⚠️ Weak (Bạn rank thấp hơn)</span>
              </p>
              <div className="space-y-2 max-h-48 overflow-y-auto pr-1 custom-scrollbar">
                {data.keyword_gap.weak.length === 0 ? <p className="text-gray-600 text-xs italic">Không có dữ liệu</p> : data.keyword_gap.weak.map((kw, i) => (
                  <div key={i} className="flex items-center justify-between text-xs bg-gray-800/30 p-2 rounded">
                    <span className="text-white truncate max-w-[120px]">{kw.keyword}</span>
                    <div className="flex items-center gap-2">
                      <span className="text-white">#{kw.your_position}</span>
                      <ArrowRight size={10} className="text-gray-600" />
                      <span className="text-amber-400 font-bold bg-amber-500/10 px-1 rounded">Họ #{Math.min(...Object.values(kw.competitor_positions))}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Strong */}
            <div className="bg-[#111315] border border-emerald-500/20 rounded-lg p-3">
              <p className="text-emerald-400 text-[10px] font-bold uppercase tracking-wider mb-2 flex justify-between">
                <span>✅ Strong (Bạn dẫn đầu)</span>
              </p>
              <div className="space-y-2 max-h-48 overflow-y-auto pr-1 custom-scrollbar">
                {data.keyword_gap.strong.length === 0 ? <p className="text-gray-600 text-xs italic">Không có dữ liệu</p> : data.keyword_gap.strong.map((kw, i) => (
                  <div key={i} className="flex items-center justify-between text-xs bg-gray-800/30 p-2 rounded">
                    <span className="text-emerald-400 truncate max-w-[120px]">{kw.keyword}</span>
                    <div className="flex items-center gap-2">
                      <span className="text-emerald-400 font-bold bg-emerald-500/10 px-1 rounded">#{kw.your_position}</span>
                      <ArrowRight size={10} className="text-gray-600" />
                      <span className="text-gray-500">Họ #{Math.min(...Object.values(kw.competitor_positions))}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ═══ DOMAIN OVERLAP HEATMAP ═══ */}
      {data.overlap_matrix && Object.keys(data.overlap_matrix).length > 1 && (
        <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5 mb-5 overflow-x-auto">
          <div className="flex items-center gap-2 mb-4">
            <Globe size={16} className="text-purple-400" />
            <h3 className="text-white font-bold text-sm">Domain Overlap Heatmap</h3>
            <span className="text-gray-500 text-xs ml-2">Số lượng keyword chung giữa các đối thủ</span>
          </div>
          
          <div className="min-w-max">
            <table className="w-full border-collapse">
              <thead>
                <tr>
                  <th className="p-2 border border-gray-800 bg-[#111315]"></th>
                  {Object.keys(data.overlap_matrix).map(d => (
                    <th key={d} className="p-2 border border-gray-800 bg-[#111315] text-[10px] font-bold text-gray-300 w-24 truncate">
                      {d}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {Object.keys(data.overlap_matrix).map(d1 => (
                  <tr key={d1}>
                    <td className="p-2 border border-gray-800 bg-[#111315] text-[10px] font-bold text-gray-300 truncate max-w-[120px]">
                      {d1}
                    </td>
                    {Object.keys(data.overlap_matrix!).map(d2 => {
                      const count = data.overlap_matrix![d1][d2];
                      const maxOverlap = Math.max(...Object.values(data.overlap_matrix!).map(row => Math.max(...Object.entries(row).filter(([k]) => k !== d1).map(([,v]) => v))));
                      const intensity = d1 === d2 ? 100 : (count / (maxOverlap || 1)) * 100;
                      // Color mapping: Purple/Pink heatmap
                      const bg = d1 === d2 
                        ? `rgba(168, 85, 247, 0.4)` // Self overlap (total keywords)
                        : `rgba(168, 85, 247, ${Math.max(intensity / 100, 0.05)})`;
                      
                      return (
                        <td key={d2} className="p-2 border border-gray-800 text-center text-xs font-bold transition-all hover:brightness-125" style={{ backgroundColor: bg }}>
                          <span className={d1 === d2 ? "text-white" : intensity > 50 ? "text-white" : "text-gray-300"}>
                            {count}
                          </span>
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* ═══ DOMAIN CARDS ═══ */}
      {data.competitors.length > 1 && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {data.competitors.map(comp => (
            <button key={comp.domain} onClick={() => setDomainFilter(domainFilter === comp.domain ? "all" : comp.domain)}
              className={`text-left bg-[#1A1D21] border rounded-xl p-4 transition-all hover:border-emerald-500/40 ${
                domainFilter === comp.domain ? "border-emerald-500/50 ring-1 ring-emerald-500/20" : "border-gray-800"
              }`}>
              <div className="flex items-center gap-2 mb-2">
                <Globe size={14} className="text-emerald-400" />
                <span className="text-white font-bold text-sm truncate">{comp.domain}</span>
              </div>
              <div className="grid grid-cols-4 gap-2 text-[10px]">
                <div><p className="text-gray-500">Keywords</p><p className="text-white font-bold">{comp.total_keywords}</p></div>
                <div><p className="text-gray-500">Traffic</p><p className="text-emerald-400 font-bold">{Math.round(comp.total_traffic).toLocaleString()}</p></div>
                <div><p className="text-gray-500">Avg Pos</p><p className="text-amber-400 font-bold">{comp.avg_position}</p></div>
                <div><p className="text-gray-500">Top 3</p><p className="text-white font-bold">{comp.top_3_count}</p></div>
              </div>
              
              {/* Top landing pages */}
              {domainFilter === comp.domain && comp.top_landing_pages && comp.top_landing_pages.length > 0 && (
                <div className="mt-4 pt-3 border-t border-gray-800">
                  <p className="text-gray-500 text-[10px] uppercase tracking-wider mb-2">Top Landing Pages</p>
                  <div className="space-y-2">
                    {comp.top_landing_pages.map((lp, i) => (
                      <div key={i} className="flex items-center justify-between gap-3 text-xs">
                        <a href={lp.url.startsWith("http") ? lp.url : `https://${lp.url}`} 
                           target="_blank" rel="noopener noreferrer" 
                           onClick={e => e.stopPropagation()}
                           className="text-blue-400 hover:underline truncate flex-1 block">
                          {lp.url.replace(/^https?:\/\/(www\.)?/, "")}
                        </a>
                        <div className="flex gap-3 shrink-0">
                          <span className="text-gray-400">{lp.kw_count} kw</span>
                          <span className="text-emerald-400 font-medium w-16 text-right">{Math.round(lp.total_traffic)} ETV</span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </button>
          ))}
        </div>
      )}

      {/* ═══ FILTER BAR ═══ */}
      <div className="flex flex-wrap items-center gap-2">
        {/* Search */}
        <div className="relative flex-1 min-w-[200px]">
          <Search size={13} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" />
          <input
            type="text"
            placeholder="Tìm keyword..."
            value={searchText}
            onChange={e => setSearchText(e.target.value)}
            className="w-full bg-[#1A1D21] border border-gray-800 text-white text-xs rounded-lg pl-8 pr-3 py-2 focus:border-emerald-500/50 focus:outline-none placeholder-gray-600"
          />
        </div>

        {/* Position filter */}
        <div className="flex gap-1 bg-[#1A1D21] p-1 rounded-lg border border-gray-800">
          {[
            { id: "all", label: "Tất cả" },
            { id: "top3", label: "🏆 Top 3" },
            { id: "top10", label: "📊 Top 10" },
            { id: "top20", label: "Top 20" },
            { id: "top50", label: "Top 50" },
          ].map(f => (
            <button key={f.id} onClick={() => setPosFilter(f.id)}
              className={`px-2.5 py-1.5 text-xs rounded-md font-medium transition-all ${posFilter === f.id ? "bg-emerald-500/20 text-emerald-400" : "text-gray-500 hover:text-white"}`}>
              {f.label}
            </button>
          ))}
        </div>

        {/* Steal mode */}
        <button
          onClick={() => setStealMode(!stealMode)}
          className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold border transition-all ${
            stealMode
              ? "bg-orange-500/20 text-orange-400 border-orange-500/40 ring-1 ring-orange-500/20"
              : "bg-[#1A1D21] text-gray-400 border-gray-800 hover:border-orange-500/30 hover:text-orange-400"
          }`}
        >
          <Zap size={12} />
          🎯 Steal Mode
        </button>

        {/* Count + Export */}
        <div className="ml-auto flex items-center gap-2">
          <span className="text-gray-500 text-xs">{sorted.length} kw</span>
          <button onClick={handleExportCSV}
            className="bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 hover:bg-emerald-500/20 font-medium py-1.5 px-3 rounded-lg transition-all flex items-center gap-1.5 text-xs">
            <Download size={12} />CSV
          </button>
        </div>
      </div>

      {/* Steal mode explanation */}
      {stealMode && (
        <div className="bg-orange-500/5 border border-orange-500/20 rounded-lg px-4 py-2 text-xs text-orange-300 flex items-center gap-2">
          <Zap size={12} />
          Đang lọc: Đối thủ rank <strong>vị trí 4-20</strong>, KD ≤ 50, Volume ≥ 500 — đây là keywords dễ chiếm lấy nhất
        </div>
      )}

      {/* ═══ KEYWORD TABLE ═══ */}
      <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-gray-800">
                {[
                  { key: "keyword", label: "Keyword", w: "min-w-[200px]" },
                  { key: "position", label: "Pos", w: "w-14" },
                  { key: "search_volume", label: "Volume", w: "w-20" },
                  { key: "etv", label: "Traffic", w: "w-20" },
                  { key: "keyword_difficulty", label: "KD", w: "w-14" },
                  { key: "_opp", label: "Opp", w: "w-14" },
                  { key: "cpc", label: "CPC", w: "w-16" },
                  { key: "search_intent", label: "Intent", w: "w-24" },
                  { key: "_trend", label: "Trend", w: "w-24" },
                  { key: "_serp", label: "SERP", w: "w-24" },
                  { key: "url", label: "URL", w: "min-w-[160px]" },
                  { key: "competitor_domain", label: "Domain", w: "w-28" },
                ].map(col => (
                  <th key={col.key}
                    onClick={() => col.key !== "_opp" && col.key !== "_serp" && col.key !== "_trend" && toggleSort(col.key)}
                    className={`px-3 py-3 text-left text-[10px] font-bold uppercase tracking-wider text-gray-500 transition-colors ${col.w} ${col.key !== "_opp" && col.key !== "_serp" && col.key !== "_trend" ? "cursor-pointer hover:text-white" : ""}`}>
                    <span className="flex items-center gap-1">
                      {col.label}
                      {sort.col === col.key && (sort.dir === "asc" ? <ArrowUp size={10} /> : <ArrowDown size={10} />)}
                    </span>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {sorted.map((kw, i) => {
                const opp = calcOpportunityScore(kw, maxVolume);
                return (
                  <tr key={`${kw.competitor_domain}-${kw.keyword}-${i}`}
                    className={`border-b border-gray-800/50 hover:bg-gray-800/30 transition-colors ${kw.is_new ? "bg-emerald-500/5" : ""}`}>

                    {/* Keyword */}
                    <td className="px-3 py-2.5">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="text-white font-medium text-xs">{kw.keyword}</span>
                        {kw.is_new && (
                          <span className="text-[8px] bg-emerald-500/20 text-emerald-400 px-1.5 py-0.5 rounded font-bold border border-emerald-500/30">🆕</span>
                        )}
                        {kw.position_change !== null && kw.position_change > 0 && (
                          <span className="text-[8px] text-emerald-400 flex items-center gap-0.5"><ArrowUp size={8} />+{kw.position_change}</span>
                        )}
                        {kw.position_change !== null && kw.position_change < 0 && (
                          <span className="text-[8px] text-red-400 flex items-center gap-0.5"><ArrowDown size={8} />{kw.position_change}</span>
                        )}
                      </div>
                    </td>

                    {/* Position */}
                    <td className="px-3 py-2.5">
                      <span className={`font-bold text-xs ${posColor(kw.position)}`}>
                        {kw.position <= 3 && <Crown size={10} className="inline mr-1" />}#{kw.position}
                      </span>
                    </td>

                    {/* Volume */}
                    <td className="px-3 py-2.5 text-white text-xs font-medium">
                      {kw.search_volume.toLocaleString()}
                    </td>

                    {/* ETV */}
                    <td className="px-3 py-2.5 text-emerald-400 text-xs font-medium" title="ETV do DataForSEO; không phải traffic đo từ GA4">
                      {kw.etv == null ? "Chưa đo" : Math.round(kw.etv).toLocaleString()}
                    </td>

                    {/* KD */}
                    <td className="px-3 py-2.5">
                      <span className={`text-xs font-bold ${kdColor(kw.keyword_difficulty)}`}>
                        {kw.keyword_difficulty != null ? Math.round(kw.keyword_difficulty) : "—"}
                      </span>
                    </td>

                    {/* Opportunity Score */}
                    <td className="px-3 py-2.5">
                      {opp > 0 ? (
                        <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded border ${oppColor(opp)}`}>
                          {opp}
                        </span>
                      ) : <span className="text-gray-700 text-xs">—</span>}
                    </td>

                    {/* CPC */}
                    <td className="px-3 py-2.5 text-gray-400 text-xs">
                      {kw.cpc != null ? `$${kw.cpc.toFixed(2)}` : "—"}
                    </td>

                    {/* Intent */}
                    <td className="px-3 py-2.5">
                      {kw.search_intent && (
                        <span className={`text-[9px] px-1.5 py-0.5 rounded border font-bold ${intentColors[kw.search_intent] || "text-gray-400 bg-gray-500/10 border-gray-500/20"}`}>
                          {kw.search_intent}
                        </span>
                      )}
                    </td>

                    {/* Trend (Sparkline) */}
                    <td className="px-3 py-2.5">
                      {kw.monthly_searches && kw.monthly_searches.length > 0 ? (
                        <div className="flex items-end gap-[1px] h-5 w-fit" title="Search Volume (12 tháng)">
                          {(() => {
                            const sorted = [...kw.monthly_searches].sort((a,b) => a.year !== b.year ? a.year - b.year : a.month - b.month);
                            const last12 = sorted.slice(-12);
                            const maxV = Math.max(...last12.map(m => m.search_volume), 1);
                            return last12.map((m, idx) => (
                              <div key={idx} 
                                className="w-1.5 bg-blue-500/60 rounded-t-[1px] hover:bg-blue-400 transition-all" 
                                style={{ height: `${Math.max((m.search_volume / maxV) * 100, 15)}%` }}
                                title={`${m.month}/${m.year}: ${m.search_volume} searches`}
                              />
                            ));
                          })()}
                        </div>
                      ) : (
                        <span className="text-gray-700 text-xs">—</span>
                      )}
                    </td>

                    {/* SERP Features */}
                    <td className="px-3 py-2.5">
                      <div className="flex flex-wrap gap-0.5">
                        {(kw.serp_features || []).slice(0, 4).map(f => (
                          <span key={f} title={f} className="text-[11px] leading-none">
                            {SERP_FEATURE_ICONS[f] || "📌"}
                          </span>
                        ))}
                        {(kw.serp_features || []).length > 4 && (
                          <span className="text-gray-600 text-[9px]">+{kw.serp_features.length - 4}</span>
                        )}
                      </div>
                    </td>

                    {/* URL */}
                    <td className="px-3 py-2.5 text-[10px] max-w-[200px]" title={kw.url}>
                      {kw.url ? (
                        <a href={kw.url.startsWith("http") ? kw.url : `https://${kw.competitor_domain.replace(/^https?:\/\//, "").replace(/\/$/, "")}${kw.url}`}
                          target="_blank" rel="noopener noreferrer"
                          className="text-blue-400 hover:text-blue-300 hover:underline truncate block">
                          {kw.url}
                        </a>
                      ) : <span className="text-gray-600">—</span>}
                    </td>

                    {/* Domain */}
                    <td className="px-3 py-2.5 text-[10px] text-gray-400 font-medium">
                      {kw.competitor_domain}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        {sorted.length === 0 && (
          <div className="text-center py-12 text-gray-500 text-sm">
            {stealMode
              ? "Không tìm thấy keyword nào đủ điều kiện Steal (pos 4-20, KD≤50, Vol≥500)"
              : "Không tìm thấy keyword nào phù hợp bộ lọc."}
          </div>
        )}
      </div>

      {/* ═══ SCAN INFO ═══ */}
      <div className="flex items-center justify-between text-[10px] text-gray-600 px-1">
        <span>Scan ID: {data.scan_id} • {data.scanned_at ? new Date(data.scanned_at).toLocaleString("vi-VN") : ""}</span>
        {data.has_previous_scan && (
          <span className="text-emerald-400/60">✓ Có dữ liệu scan trước — badge 🆕/📈/📉 đang hoạt động</span>
        )}
      </div>
    </div>
  );
}
