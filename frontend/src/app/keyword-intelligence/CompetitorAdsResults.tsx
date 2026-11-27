"use client";

import React, { useMemo, useState } from "react";
import {
  Globe,
  ArrowUp,
  ArrowDown,
  Crown,
  Download,
  Search,
  DollarSign,
  Sparkles,
  ChevronDown,
  ChevronUp,
  ChevronRight,
  Zap,
  Shield,
  Crosshair,
  Lightbulb,
  BarChart3,
  Target,
  FileText,
} from "lucide-react";

// ── Types ─────────────────────────────────────────────────────────────

interface AdsKeywordItem {
  keyword: string;
  ad_position: number;
  search_volume: number;
  cpc: number | null;
  etv: number;
  estimated_spend: number;
  url: string;
  keyword_difficulty: number | null;
  competition: number | null;
  competition_level: string | null;
  search_intent: string | null;
  ad_type: string;
  title: string;
  description: string;
  competitor_domain: string;
  monthly_searches?: { year: number; month: number; search_volume: number }[];
}

interface AdsDomainSummary {
  domain: string;
  total_ads_keywords: number;
  total_ads_traffic: number;
  total_estimated_spend: number;
  avg_cpc: number;
  avg_ad_position: number;
  top_3_count: number;
  top_landing_pages: { url: string; kw_count: number; total_spend: number }[];
  intent_distribution: Record<string, number>;
  keywords: AdsKeywordItem[];
}

interface AdsStrategyInsight {
  campaign_strategy: string;
  budget_estimation: string;
  keyword_focus: string;
  vulnerability_keywords: string[];
  recommended_actions: string[];
  overall_assessment: string;
}

interface CompetitorAdsResponse {
  success: boolean;
  competitors: AdsDomainSummary[];
  total_ads_keywords: number;
  total_estimated_spend: number;
  ai_insights: AdsStrategyInsight | null;
  exclusive_keywords: { keyword: string; domain: string }[];
  battleground_keywords: { keyword: string; domains: string[]; competition_count: number }[];
  scanned_at: string | null;
}

interface Props {
  data: CompetitorAdsResponse;
}

// ── Helpers ───────────────────────────────────────────────────────────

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

const posColor = (pos: number): string => {
  if (pos <= 3) return "text-emerald-400";
  if (pos <= 7) return "text-blue-400";
  return "text-gray-400";
};

// ── Infer intent from keyword heuristics (fix misclassification) ──────
function inferIntent(keyword: string, apiIntent: string | null): string {
  if (!keyword) return apiIntent || "informational";
  const kw = keyword.toLowerCase();
  const buyPhrases = ["mua", "đặt mua", "order", "thuê", "đăng ký", "mua ngay", "giá", "báo giá", "bao nhiêu"];
  const comparePhrases = ["tốt nhất", "so sánh", "review", "đánh giá", "top", "tư vấn"];
  if (buyPhrases.some(p => kw.includes(p))) return "transactional";
  if (comparePhrases.some(p => kw.includes(p))) return "commercial";
  return apiIntent || "informational";
}

// ── Main Component ─────────────────────────────────────────────────

export default function CompetitorAdsResults({ data }: Props) {
  const [domainFilter, setDomainFilter] = useState<string>("all");
  const [sort, setSort] = useState<{ col: string; dir: "asc" | "desc" }>({ col: "estimated_spend", dir: "desc" });
  const [showInsights, setShowInsights] = useState(true);
  const [showBattleground, setShowBattleground] = useState(false);
  const [searchText, setSearchText] = useState("");
  const [intentFilter, setIntentFilter] = useState("all");
  const [expandedRow, setExpandedRow] = useState<string | null>(null);

  // Flatten all keywords + fix intent
  const allKeywords: AdsKeywordItem[] = useMemo(() => {
    let kws: AdsKeywordItem[] = [];
    for (const comp of data.competitors) kws = kws.concat(comp.keywords);
    return kws.map(k => ({ ...k, search_intent: inferIntent(k.keyword, k.search_intent) }));
  }, [data]);

  // Intent distribution
  const intentDist = useMemo(() => {
    const dist: Record<string, number> = {};
    for (const kw of allKeywords) {
      if (kw.search_intent) dist[kw.search_intent] = (dist[kw.search_intent] || 0) + 1;
    }
    return dist;
  }, [allKeywords]);
  const intentTotal = Object.values(intentDist).reduce((a, b) => a + b, 0);

  const filtered = useMemo(() => {
    let list = domainFilter === "all" ? allKeywords : allKeywords.filter(k => k.competitor_domain === domainFilter);
    if (intentFilter !== "all") list = list.filter(k => k.search_intent === intentFilter);
    if (searchText.trim()) {
      const q = searchText.toLowerCase();
      list = list.filter(k => k.keyword.toLowerCase().includes(q) || k.title?.toLowerCase().includes(q));
    }
    return list;
  }, [allKeywords, domainFilter, intentFilter, searchText]);

  const sorted = useMemo(() => {
    const list = [...filtered];
    list.sort((a, b) => {
      const col = sort.col as keyof AdsKeywordItem;
      const aVal = (a[col] as any) ?? 0;
      const bVal = (b[col] as any) ?? 0;
      return sort.dir === "asc" ? (aVal > bVal ? 1 : -1) : (aVal < bVal ? 1 : -1);
    });
    return list;
  }, [filtered, sort]);

  const toggleSort = (col: string) => {
    setSort(sort.col === col ? { col, dir: sort.dir === "asc" ? "desc" : "asc" } : { col, dir: "desc" });
  };

  const handleExportCSV = () => {
    const rows = ["Keyword,Ad Pos,Volume,CPC,Est Spend,ETV,Intent,Landing URL,Domain,Ad Title,Ad Description"];
    sorted.forEach(k => {
      rows.push(`"${k.keyword}",${k.ad_position},${k.search_volume},${k.cpc || ""},${k.estimated_spend},"${k.etv}",${k.search_intent || ""},"${k.url}","${k.competitor_domain}","${k.title}","${k.description}"`);
    });
    const blob = new Blob([rows.join("\n")], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a"); a.href = url; a.download = `competitor_ads_${Date.now()}.csv`; a.click();
    URL.revokeObjectURL(url);
  };

  const totalSpend = data.total_estimated_spend;
  const totalKw = data.total_ads_keywords;
  const avgCPC = data.competitors.length > 0 ? data.competitors.reduce((s, c) => s + c.avg_cpc, 0) / data.competitors.length : 0;
  const totalTop3 = data.competitors.reduce((s, c) => s + c.top_3_count, 0);

  return (
    <div className="space-y-5">
      {/* ═══ SUMMARY CARDS ═══ */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
          <p className="text-gray-500 text-[10px] uppercase tracking-wider mb-1">Tổng Ads Keywords</p>
          <p className="text-2xl font-bold text-white">{totalKw.toLocaleString()}</p>
          <p className="text-[10px] text-gray-600 mt-1">{data.competitors.length} đối thủ</p>
        </div>
        <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
          <p className="text-gray-500 text-[10px] uppercase tracking-wider mb-1">Chi phí ước tính</p>
          <p className="text-2xl font-bold text-rose-400">${totalSpend.toLocaleString()}</p>
          <p className="text-[10px] text-gray-600 mt-1">USD/tháng</p>
        </div>
        <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
          <p className="text-gray-500 text-[10px] uppercase tracking-wider mb-1">CPC Trung bình</p>
          <p className="text-2xl font-bold text-amber-400">${avgCPC.toFixed(2)}</p>
          <p className="text-[10px] text-gray-600 mt-1">per click</p>
        </div>
        <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
          <p className="text-gray-500 text-[10px] uppercase tracking-wider mb-1">Top 3 Ads</p>
          <p className="text-2xl font-bold text-emerald-400">{totalTop3}</p>
          <p className="text-[10px] text-gray-600 mt-1">keywords top ads</p>
        </div>
      </div>

      {/* ═══ INTENT DISTRIBUTION BAR ═══ */}
      {intentTotal > 0 && (
        <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
          <div className="flex items-center gap-2 mb-3">
            <BarChart3 size={14} className="text-gray-400" />
            <span className="text-gray-400 text-xs font-medium">Phân phối Search Intent (Ads)</span>
          </div>
          <div className="flex h-2.5 rounded-full overflow-hidden gap-0.5">
            {Object.entries(intentDist).map(([intent, count]) => (
              <div key={intent} className={`${intentBgColors[intent] || "bg-gray-500"} transition-all`}
                style={{ width: `${(count / intentTotal) * 100}%` }} title={`${intent}: ${count}`} />
            ))}
          </div>
          <div className="flex flex-wrap gap-3 mt-2">
            {Object.entries(intentDist).map(([intent, count]) => (
              <button key={intent}
                onClick={() => setIntentFilter(intentFilter === intent ? "all" : intent)}
                className={`flex items-center gap-1.5 text-[10px] transition-all ${intentFilter === intent ? "opacity-100" : "opacity-60 hover:opacity-90"}`}>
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
        <div className="bg-gradient-to-br from-[#1A1D21] to-[#1E2127] border border-violet-500/20 rounded-xl overflow-hidden">
          <button onClick={() => setShowInsights(!showInsights)}
            className="w-full px-5 py-3 flex items-center justify-between text-left hover:bg-violet-500/5 transition-colors">
            <div className="flex items-center gap-2">
              <Sparkles size={16} className="text-violet-400" />
              <span className="text-white font-bold text-sm">AI Strategy Analysis</span>
              <span className="text-[10px] bg-violet-500/20 text-violet-400 px-2 py-0.5 rounded-full border border-violet-500/30">Gemini</span>
            </div>
            {showInsights ? <ChevronUp size={14} className="text-gray-400" /> : <ChevronDown size={14} className="text-gray-400" />}
          </button>
          {showInsights && (
            <div className="px-5 pb-5 space-y-3">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div className="bg-[#12141A] border border-gray-800 rounded-lg p-3">
                  <p className="text-[10px] text-gray-500 uppercase tracking-wider mb-1 flex items-center gap-1"><Target size={10} />Chiến lược</p>
                  <p className="text-white text-xs leading-relaxed">{data.ai_insights.campaign_strategy}</p>
                </div>
                <div className="bg-[#12141A] border border-gray-800 rounded-lg p-3">
                  <p className="text-[10px] text-gray-500 uppercase tracking-wider mb-1 flex items-center gap-1"><DollarSign size={10} />Ngân sách</p>
                  <p className="text-white text-xs leading-relaxed">{data.ai_insights.budget_estimation}</p>
                </div>
              </div>
              <div className="bg-[#12141A] border border-gray-800 rounded-lg p-3">
                <p className="text-[10px] text-gray-500 uppercase tracking-wider mb-1 flex items-center gap-1"><Crosshair size={10} />Trọng tâm Keywords</p>
                <p className="text-white text-xs leading-relaxed">{data.ai_insights.keyword_focus}</p>
              </div>
              {data.ai_insights.vulnerability_keywords.length > 0 && (
                <div className="bg-[#12141A] border border-emerald-500/20 rounded-lg p-3">
                  <p className="text-[10px] text-emerald-400 uppercase tracking-wider mb-2 flex items-center gap-1"><Zap size={10} />Keywords Cơ hội</p>
                  <div className="flex flex-wrap gap-1.5">
                    {data.ai_insights.vulnerability_keywords.map((kw, i) => (
                      <span key={i} className="text-[10px] bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 px-2 py-0.5 rounded-full">{kw}</span>
                    ))}
                  </div>
                </div>
              )}
              {data.ai_insights.recommended_actions.length > 0 && (
                <div className="bg-[#12141A] border border-amber-500/20 rounded-lg p-3">
                  <p className="text-[10px] text-amber-400 uppercase tracking-wider mb-2 flex items-center gap-1"><Lightbulb size={10} />Đề xuất hành động</p>
                  <ul className="space-y-1.5">
                    {data.ai_insights.recommended_actions.map((action, i) => (
                      <li key={i} className="text-white text-xs flex items-start gap-2">
                        <span className="text-amber-400 shrink-0 mt-0.5">→</span>{action}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              <div className="bg-[#12141A] border border-blue-500/20 rounded-lg p-3">
                <p className="text-[10px] text-blue-400 uppercase tracking-wider mb-1 flex items-center gap-1"><BarChart3 size={10} />Đánh giá tổng thể</p>
                <p className="text-white text-xs leading-relaxed">{data.ai_insights.overall_assessment}</p>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ═══ DOMAIN CARDS ═══ */}
      {data.competitors.length > 1 && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {data.competitors.map(comp => (
            <button key={comp.domain}
              onClick={() => setDomainFilter(domainFilter === comp.domain ? "all" : comp.domain)}
              className={`text-left bg-[#1A1D21] border rounded-xl p-4 transition-all hover:border-rose-500/40 ${domainFilter === comp.domain ? "border-rose-500/50 ring-1 ring-rose-500/20" : "border-gray-800"}`}>
              <div className="flex items-center gap-2 mb-2">
                <Globe size={14} className="text-rose-400" />
                <span className="text-white font-bold text-sm truncate">{comp.domain}</span>
              </div>
              <div className="grid grid-cols-4 gap-2 text-[10px]">
                <div><p className="text-gray-500">Keywords</p><p className="text-white font-bold">{comp.total_ads_keywords}</p></div>
                <div><p className="text-gray-500">Spend</p><p className="text-rose-400 font-bold">${Math.round(comp.total_estimated_spend).toLocaleString()}</p></div>
                <div><p className="text-gray-500">Avg CPC</p><p className="text-amber-400 font-bold">${comp.avg_cpc.toFixed(2)}</p></div>
                <div><p className="text-gray-500">Top 3</p><p className="text-emerald-400 font-bold">{comp.top_3_count}</p></div>
              </div>
              {/* Top landing pages */}
              {comp.top_landing_pages?.length > 0 && (
                <div className="mt-2 pt-2 border-t border-gray-800/50">
                  <p className="text-[9px] text-gray-600 mb-1">Top landing pages:</p>
                  {comp.top_landing_pages.slice(0, 2).map((lp, i) => (
                    <div key={i} className="flex items-center justify-between text-[9px]">
                      <span className="text-blue-400 truncate max-w-[140px]">{lp.url}</span>
                      <span className="text-gray-600 ml-1">{lp.kw_count} kw</span>
                    </div>
                  ))}
                </div>
              )}
            </button>
          ))}
        </div>
      )}

      {/* ═══ ADS INTELLIGENCE DASHBOARD ═══ */}
      {(data.battleground_keywords.length > 0 || data.exclusive_keywords.length > 0 || data.competitors.length > 1) && (
        <div className="bg-[#1A1D21] border border-orange-500/30 rounded-xl p-5 mb-5 relative overflow-hidden">
          <div className="absolute top-0 right-0 w-48 h-48 bg-orange-500/5 blur-3xl rounded-full pointer-events-none" />
          
          <button onClick={() => setShowBattleground(!showBattleground)} className="w-full flex items-center justify-between relative z-10">
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 rounded-lg bg-orange-500/10 border border-orange-500/20 flex items-center justify-center">
                <Target size={14} className="text-orange-400" />
              </div>
              <div className="text-left">
                <h3 className="text-white font-bold text-sm">Ads Intelligence Dashboard</h3>
                <p className="text-[10px] text-gray-500">Phân bổ ngân sách & Keyword chiến lược</p>
              </div>
            </div>
            {showBattleground ? <ChevronUp size={16} className="text-gray-400" /> : <ChevronDown size={16} className="text-gray-400" />}
          </button>
          
          {showBattleground && (
            <div className="mt-5 space-y-5 relative z-10">
              {/* Spending Market Share Chart */}
              {data.competitors.length > 0 && (
                <div>
                  <p className="text-[10px] text-gray-400 uppercase tracking-wider mb-2">💰 Thị phần ngân sách Ads (Estimated Spend Market Share)</p>
                  <div className="flex h-3 rounded-full overflow-hidden bg-gray-800">
                    {data.competitors.map((comp, idx) => {
                      const share = (comp.total_estimated_spend / Math.max(data.total_estimated_spend, 1)) * 100;
                      if (share === 0) return null;
                      const colors = ["bg-rose-500", "bg-blue-500", "bg-emerald-500", "bg-amber-500", "bg-purple-500", "bg-cyan-500"];
                      return (
                        <div key={comp.domain} style={{ width: `${share}%` }} 
                          className={`${colors[idx % colors.length]} transition-all hover:brightness-110 cursor-help`}
                          title={`${comp.domain}: $${Math.round(comp.total_estimated_spend).toLocaleString()} (${share.toFixed(1)}%)`}
                        />
                      );
                    })}
                  </div>
                  <div className="flex flex-wrap gap-3 mt-2">
                    {data.competitors.map((comp, idx) => {
                      const share = (comp.total_estimated_spend / Math.max(data.total_estimated_spend, 1)) * 100;
                      if (share === 0) return null;
                      const colors = ["bg-rose-500", "bg-blue-500", "bg-emerald-500", "bg-amber-500", "bg-purple-500", "bg-cyan-500"];
                      return (
                        <div key={comp.domain} className="flex items-center gap-1.5 text-[10px]">
                          <div className={`w-2 h-2 rounded-full ${colors[idx % colors.length]}`} />
                          <span className="text-gray-300 font-medium">{comp.domain}</span>
                          <span className="text-gray-500 border-l border-gray-700 pl-1.5">{share.toFixed(1)}%</span>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* Keyword Battleground & Exclusive */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {/* Battleground */}
                <div className="bg-[#12141A] border border-orange-500/20 rounded-lg p-3">
                  <div className="flex items-center gap-2 mb-3 pb-2 border-b border-gray-800/60">
                    <Shield size={12} className="text-orange-400" />
                    <p className="text-[10px] text-orange-400 font-bold uppercase tracking-wider">Battleground Keywords</p>
                    <span className="ml-auto text-[9px] text-gray-500 bg-gray-800/50 px-1.5 py-0.5 rounded">Tranh chấp cao</span>
                  </div>
                  <div className="space-y-1.5 max-h-56 overflow-y-auto pr-1 custom-scrollbar">
                    {data.battleground_keywords.length === 0 ? <p className="text-xs text-gray-600 italic">Không có tranh chấp chung</p> : 
                      data.battleground_keywords.map((bk, i) => (
                      <div key={i} className="flex items-center justify-between text-xs bg-[#1A1D21] p-1.5 rounded border border-gray-800/50 hover:border-gray-700">
                        <span className="text-gray-200 truncate pr-2">{bk.keyword}</span>
                        <div className="flex items-center gap-1.5 shrink-0">
                          <div className="flex -space-x-1">
                            {bk.domains.slice(0, 3).map((d, di) => (
                              <div key={di} className="w-4 h-4 rounded-full bg-gray-700 border border-gray-800 flex items-center justify-center text-[8px] font-bold text-white overflow-hidden" title={d}>
                                {d.charAt(0).toUpperCase()}
                              </div>
                            ))}
                            {bk.domains.length > 3 && (
                              <div className="w-4 h-4 rounded-full bg-orange-500/20 text-orange-400 border border-orange-500/30 flex items-center justify-center text-[8px] font-bold">
                                +{bk.domains.length - 3}
                              </div>
                            )}
                          </div>
                          <span className="text-orange-400 font-medium text-[10px] bg-orange-500/10 px-1 rounded">{bk.competition_count} bid</span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
                
                {/* Exclusive */}
                <div className="bg-[#12141A] border border-cyan-500/20 rounded-lg p-3">
                  <div className="flex items-center gap-2 mb-3 pb-2 border-b border-gray-800/60">
                    <Crosshair size={12} className="text-cyan-400" />
                    <p className="text-[10px] text-cyan-400 font-bold uppercase tracking-wider">Exclusive Keywords</p>
                    <span className="ml-auto text-[9px] text-gray-500 bg-gray-800/50 px-1.5 py-0.5 rounded">Độc quyền Ads</span>
                  </div>
                  <div className="space-y-1.5 max-h-56 overflow-y-auto pr-1 custom-scrollbar">
                    {data.exclusive_keywords.length === 0 ? <p className="text-xs text-gray-600 italic">Không có keyword độc quyền</p> :
                      data.exclusive_keywords.map((ek, i) => (
                      <div key={i} className="flex items-center justify-between text-xs bg-[#1A1D21] p-1.5 rounded border border-gray-800/50 hover:border-gray-700">
                        <span className="text-gray-200 truncate pr-2">{ek.keyword}</span>
                        <span className="text-cyan-400 font-medium text-[10px] bg-cyan-500/10 px-1.5 py-0.5 rounded border border-cyan-500/20 truncate max-w-[100px]">
                          {ek.domain}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ═══ FILTER BAR ═══ */}
      <div className="flex flex-wrap items-center gap-2">
        {/* Search */}
        <div className="relative flex-1 min-w-[200px]">
          <Search size={13} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" />
          <input type="text" placeholder="Tìm keyword hoặc ad title..."
            value={searchText} onChange={e => setSearchText(e.target.value)}
            className="w-full bg-[#1A1D21] border border-gray-800 text-white text-xs rounded-lg pl-8 pr-3 py-2 focus:border-rose-500/50 focus:outline-none placeholder-gray-600" />
        </div>

        {/* Intent quick filters */}
        <div className="flex gap-1 bg-[#1A1D21] p-1 rounded-lg border border-gray-800">
          {["all", "transactional", "commercial", "informational"].map(intent => (
            <button key={intent} onClick={() => setIntentFilter(intent)}
              className={`px-2.5 py-1.5 text-xs rounded-md font-medium transition-all capitalize ${intentFilter === intent ? "bg-rose-500/20 text-rose-400" : "text-gray-500 hover:text-white"}`}>
              {intent === "all" ? "Tất cả" : intent}
            </button>
          ))}
        </div>

        {/* Count + hint */}
        <div className="ml-auto flex items-center gap-2">
          <span className="text-gray-600 text-[10px] hidden md:block">Click hàng để xem Ad copy</span>
          <span className="text-gray-500 text-xs">{sorted.length} kw</span>
          <button onClick={handleExportCSV}
            className="bg-rose-500/10 text-rose-400 border border-rose-500/30 hover:bg-rose-500/20 font-medium py-1.5 px-3 rounded-lg transition-all flex items-center gap-1.5 text-xs">
            <Download size={12} />CSV
          </button>
        </div>
      </div>

      {/* ═══ KEYWORD TABLE ═══ */}
      <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-gray-800">
                {[
                  { key: "keyword", label: "Keyword", w: "min-w-[180px]" },
                  { key: "ad_position", label: "Ad Pos", w: "w-16" },
                  { key: "search_volume", label: "Volume", w: "w-20" },
                  { key: "cpc", label: "CPC", w: "w-16" },
                  { key: "estimated_spend", label: "Spend", w: "w-20" },
                  { key: "etv", label: "Clicks", w: "w-16" },
                  { key: "search_intent", label: "Intent", w: "w-24" },
                  { key: "_trend", label: "Trend", w: "w-24" },
                  { key: "url", label: "Landing Page", w: "min-w-[160px]" },
                  { key: "competitor_domain", label: "Domain", w: "w-28" },
                  { key: "_expand", label: "", w: "w-8" },
                ].map(col => (
                  <th key={col.key}
                    onClick={() => col.key !== "_expand" && col.key !== "_trend" && toggleSort(col.key)}
                    className={`px-3 py-3 text-left text-[10px] font-bold uppercase tracking-wider text-gray-500 transition-colors ${col.w} ${col.key !== "_expand" && col.key !== "_trend" ? "cursor-pointer hover:text-white" : ""}`}>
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
                const rowKey = `${kw.competitor_domain}-${kw.keyword}-${i}`;
                const isExpanded = expandedRow === rowKey;
                const correctedIntent = kw.search_intent;
                return (
                  <React.Fragment key={rowKey}>
                    <tr
                      onClick={() => setExpandedRow(isExpanded ? null : rowKey)}
                      className="border-b border-gray-800/50 hover:bg-gray-800/30 transition-colors cursor-pointer">
                      {/* Keyword */}
                      <td className="px-3 py-2.5">
                        <div>
                          <span className="text-white font-medium text-xs">{kw.keyword}</span>
                          {kw.title && (
                            <p className="text-[9px] text-gray-600 mt-0.5 truncate max-w-[200px]" title={kw.title}>
                              📢 {kw.title}
                            </p>
                          )}
                        </div>
                      </td>
                      {/* Ad Position */}
                      <td className="px-3 py-2.5">
                        <span className={`font-bold text-xs ${posColor(kw.ad_position)}`}>
                          {kw.ad_position <= 3 && <Crown size={10} className="inline mr-1" />}#{kw.ad_position}
                        </span>
                      </td>
                      {/* Volume */}
                      <td className="px-3 py-2.5 text-white text-xs font-medium">{kw.search_volume.toLocaleString()}</td>
                      {/* CPC */}
                      <td className="px-3 py-2.5 text-amber-400 text-xs font-medium">
                        {kw.cpc != null ? `$${kw.cpc.toFixed(2)}` : "—"}
                      </td>
                      {/* Spend */}
                      <td className="px-3 py-2.5 text-rose-400 text-xs font-bold">
                        {kw.estimated_spend > 0 ? `$${kw.estimated_spend.toFixed(2)}` : "—"}
                      </td>
                      {/* Clicks (ETV) */}
                      <td className="px-3 py-2.5 text-emerald-400 text-xs font-medium">{Math.round(kw.etv).toLocaleString()}</td>
                      {/* Intent */}
                      <td className="px-3 py-2.5">
                        {correctedIntent && (
                          <span className={`text-[9px] px-1.5 py-0.5 rounded border font-bold ${intentColors[correctedIntent] || "text-gray-400 bg-gray-500/10 border-gray-500/20"}`}>
                            {correctedIntent}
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
                                  className="w-1.5 bg-rose-500/60 rounded-t-[1px] hover:bg-rose-400 transition-all" 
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
                      {/* Landing Page */}
                      <td className="px-3 py-2.5 text-[10px] max-w-[180px]" title={kw.url} onClick={e => e.stopPropagation()}>
                        {kw.url ? (
                          <a href={kw.url.startsWith("http") ? kw.url : `https://${kw.competitor_domain}${kw.url}`}
                            target="_blank" rel="noopener noreferrer"
                            className="text-blue-400 hover:text-blue-300 hover:underline truncate block">{kw.url}</a>
                        ) : <span className="text-gray-600">—</span>}
                      </td>
                      {/* Domain */}
                      <td className="px-3 py-2.5 text-[10px] text-gray-400 font-medium">{kw.competitor_domain}</td>
                      {/* Expand icon */}
                      <td className="px-2 py-2.5 text-gray-600">
                        {isExpanded ? <ChevronUp size={12} /> : <ChevronRight size={12} />}
                      </td>
                    </tr>
                    {/* ═ AD COPY EXPAND PANEL ═ */}
                    {isExpanded && (
                      <tr className="border-b border-gray-800/50">
                        <td colSpan={10} className="px-0 py-0">
                          <div className="bg-gradient-to-r from-rose-500/5 to-transparent border-l-2 border-rose-500/40 mx-3 my-2 p-4 rounded-lg space-y-2">
                            <div className="flex items-center gap-2 mb-1">
                              <FileText size={12} className="text-rose-400" />
                              <span className="text-[10px] text-rose-400 font-bold uppercase tracking-wider">Ad Copy Preview</span>
                              <span className="text-[9px] text-gray-600">{kw.ad_type}</span>
                            </div>
                            {kw.title ? (
                              <>
                                <div>
                                  <p className="text-[9px] text-gray-600 mb-0.5">HEADLINE</p>
                                  <p className="text-blue-400 text-sm font-semibold hover:underline cursor-pointer">{kw.title}</p>
                                </div>
                                {kw.url && <p className="text-emerald-600 text-[10px]">{kw.url}</p>}
                                {kw.description && (
                                  <div>
                                    <p className="text-[9px] text-gray-600 mb-0.5">DESCRIPTION</p>
                                    <p className="text-gray-300 text-xs leading-relaxed">{kw.description}</p>
                                  </div>
                                )}
                              </>
                            ) : (
                              <p className="text-gray-600 text-xs italic">Không có ad copy — DataForSEO không trả về nội dung quảng cáo cho keyword này.</p>
                            )}
                          </div>
                        </td>
                      </tr>
                    )}
                  </React.Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
        {sorted.length === 0 && (
          <div className="text-center py-12 text-gray-500 text-sm">
            Không tìm thấy keyword ads nào. Đối thủ có thể không chạy Google Ads tại thị trường này.
          </div>
        )}
      </div>

      {/* ═══ SCAN INFO ═══ */}
      <div className="text-[10px] text-gray-600 px-1">
        Scanned: {data.scanned_at ? new Date(data.scanned_at).toLocaleString("vi-VN") : "N/A"}
      </div>
    </div>
  );
}
