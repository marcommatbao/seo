"use client";

import { EvaluationReports } from "@/components/geo-evaluations/EvaluationReports";
import { PromptSetLibrary } from "@/components/geo-prompt-sets/PromptSetLibrary";
import { wording as promptSetWording } from "@/components/geo-prompt-sets/wording";
import { parsePrompts, validScanPrompts } from "@/components/geo-prompt-sets/contracts";
import { useRouter } from "next/navigation";
import React, { useState, useEffect, useCallback, useRef } from "react";
import {
  Globe, TrendingUp, TrendingDown, Map, ChevronDown, ChevronUp,
  Send, Loader2, AlertCircle, Target, Search, BarChart3,
  Eye, ExternalLink, Sparkles, Award, Brain, Hash,
  PieChart as PieChartIcon, Smile, Wand2, X, CheckCircle2, DollarSign, Megaphone, Calendar
} from "lucide-react";
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Area, AreaChart,
  PieChart, Pie, Cell
} from "recharts";

import { useWorkspaceContextSync } from "@/hooks/useWorkspaceContextSync";
import { WorkspaceSwitcher } from "@/components/WorkspaceSwitcher";
import { AIPolicyBlock } from "@/components/knowledge/AIPolicyBlock";

import { aioCounts, aioText, featureEligible, observationNote, signal, type GeoAioKeyword } from "@/lib/aio-observation";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "";
type GeoTopic = { topic_name: string; topic_name_vi?: string; visibility_score: number; your_mentions: number; competitor_mentions: number; ai_volume?: number; prompts_count?: number; topic_prompts?: string[]; intent_distribution?: Record<string, number> };
type GeoOverview = { visibility_score?: number | null; scores_available?: boolean; measurement_complete?: boolean; measurement_coverage?: { valid_count: number; missing_count: number; error_count: number; feature_valid_count: number; citation_valid_count: number; mention_valid_count: number }; total_mentions?: number; total_citations?: number; cited_pages_count?: number; distribution_by_llm?: Array<{ platform: string; mentions: number }>; topics?: GeoTopic[]; results?: GeoResult[]; total_prompts_scanned?: number; mentions_change_pct?: number; citations_change_pct?: number; ai_overview_citations?: number; sentiment_overall?: string; sentiment_score?: number; brand_attributes?: string[]; share_of_voice?: number; brand_name?: string; competitors_detected?: Array<{ name: string; mentions: number }>; enrichment_carried_forward?: boolean; enrichment_measured_at?: string | null; cited_pages_detail?: Array<{ url: string; count: number }>; error?: string };
type GeoHistory = { mentions?: number; citations?: number; cited_pages?: number; date?: string; visibility_score?: number | null; total_mentions?: number; total_citations?: number; platforms?: Record<string, number> };

type GeoResult = import("@/lib/aio-observation").Observation & {
  platform: string; prompt: string; citation_position?: number | null;
  citation_url?: string; snippet?: string; response_snippet?: string;
  model?: string | null; checked_at?: string | null;
  location_code?: number | null; language_code?: string | null;
};
type Contacts = { emails: string[]; phones: string[]; social_links: Record<string, string>; pages_checked?: number; error?: string };
type AdKeyword = { keyword: string; competitor_domain: string; ad_position: number; search_volume?: number; cpc?: number; search_intent?: string; title?: string; description?: string; landing_url?: string };
type AdsData = { total_ad_keywords: number; avg_cpc: number; total_estimated_spend: number; scan_timeline?: Array<{ date: string; keyword_count: number }>; keywords: AdKeyword[] };
const errorMessage = (error: unknown, fallback: string) => error instanceof Error ? error.message : fallback;
const formatHistory = (rows: GeoHistory[]) => rows.map(item => ({
  ...item, shortDate: item.date ? item.date.substring(5) : "",
  openai: item.platforms?.openai || 0, gemini: item.platforms?.gemini || 0,
  ai_overview: item.platforms?.ai_overview || 0, perplexity: item.platforms?.perplexity || 0,
}));


type Tab = "evaluations" | "visibility" | "topics" | "analysis" | "ads";
type Workspace = { id: number; name: string; site_url?: string };

const tab_cfg: Record<Tab, { label: string; icon: React.ReactNode; color: string }> = {
  evaluations: { label: "Báo cáo đánh giá", icon: <Eye size={14} />, color: "purple" },
  visibility: { label: "Visibility Overview", icon: <Eye size={14} />, color: "purple" },
  topics: { label: "Topics & Sources", icon: <Hash size={14} />, color: "cyan" },
  analysis: { label: "GEO Analysis", icon: <Brain size={14} />, color: "pink" },
  ads: { label: "Ads Intelligence", icon: <Megaphone size={14} />, color: "amber" },
};

// ══════════════════════════════════════════════════════════════════════
//  MAIN PAGE
// ══════════════════════════════════════════════════════════════════════

export default function GEOMonitorPage() {
  const [activeTab, setActiveTab] = useState<Tab>("visibility");
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [selectedWs, setSelectedWs] = useState<number>(1);
  useWorkspaceContextSync(workspaces, selectedWs, setSelectedWs);
  const [scanKey, setScanKey] = useState(0);  // incremented after each scan to re-sync tabs

  useEffect(() => {
    fetch(`${API_BASE}/api/v1/workspaces`)
      .then(r => r.json())
      .then(data => {
        const list = data.workspaces || data || [];
        setWorkspaces(list);
        if (list.length > 0) setSelectedWs(list[0].id);
      })
      .catch(() => {});
  }, []);

  return (
    <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-3 md:p-6">
      {/* Header */}
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl md:text-2xl font-bold text-white flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-purple-500 to-pink-500 flex items-center justify-center"><Globe className="text-white" size={20} /></div>
            GEO Monitor
            <span className="text-xs bg-purple-500/10 text-purple-400 border border-purple-500/30 px-2 py-0.5 rounded-full">AI Visibility</span>
          </h1>
          <p className="text-gray-500 mt-1 text-sm">Theo dõi mức độ hiển thị thương hiệu trong AI-generated results (ChatGPT, Gemini, AI Overviews, Perplexity)</p>
        </div>

        {/* Workspace Selector */}
        <WorkspaceSwitcher value={selectedWs} onChange={setSelectedWs} />
      </div>

      {/* SEO Intelligence OS — active AI-search policies (adapter) */}
      <AIPolicyBlock modules={["geo_monitor", "ai_defense", "aio_intelligence"]} title="Active GEO Policies" />

      {/* Tabs */}
      <div className="flex gap-2 mb-5 overflow-x-auto pb-2">
        {(Object.keys(tab_cfg) as Tab[]).map(key => {
          const t = tab_cfg[key];
          const active = activeTab === key;
          const colors: Record<string, string> = {
            purple: active ? "bg-purple-500/15 text-purple-400 border-purple-500/30" : "",
            cyan: active ? "bg-cyan-500/15 text-cyan-400 border-cyan-500/30" : "",
            pink: active ? "bg-pink-500/15 text-pink-400 border-pink-500/30" : "",
            amber: active ? "bg-amber-500/15 text-amber-400 border-amber-500/30" : "",
          };
          return (
            <button key={key} onClick={() => setActiveTab(key)}
              className={`px-4 py-2.5 rounded-xl text-xs font-semibold flex items-center gap-2 whitespace-nowrap shrink-0 transition-all border ${active ? `${colors[t.color]} shadow-lg` : "bg-[#1A1D21] text-gray-500 border-gray-800 hover:border-gray-700"}`}>
              {t.icon}{t.label}
            </button>
          );
        })}
      </div>

      {activeTab === "evaluations" && <EvaluationReports key={selectedWs} workspaceId={selectedWs} />}
      <div className={activeTab === "visibility" ? "" : "hidden"}><VisibilityTab key={selectedWs} workspaceId={selectedWs} onScanComplete={() => setScanKey(k => k + 1)} /></div>
      <div className={activeTab === "topics" ? "" : "hidden"}><TopicsTab key={`${selectedWs}:${scanKey}`} workspaceId={selectedWs} /></div>
      <div className={activeTab === "analysis" ? "" : "hidden"}><AnalysisTab key={selectedWs} workspaceId={selectedWs} /></div>
      <div className={activeTab === "ads" ? "" : "hidden"}><AdsIntelligenceTab key={selectedWs} workspaceId={selectedWs} /></div>
    </div>
  );
}


// ══════════════════════════════════════════════════════════════════════
//  TAB 1: VISIBILITY OVERVIEW
// ══════════════════════════════════════════════════════════════════════

function VisibilityTab({ workspaceId, onScanComplete }: { workspaceId: number; onScanComplete?: () => void }) {
  const [data, setData] = useState<GeoOverview | null>(null);
  const [history, setHistory] = useState<ReturnType<typeof formatHistory>>([]);
  const [aioKeywords, setAioKeywords] = useState<GeoAioKeyword[]>([]);
  const [loading, setLoading] = useState(false);
  const [scanning, setScanning] = useState(false);
  const [scanForm, setScanForm] = useState({ brand_name: "", domain: "", industry: "", prompts: "", competitors: "" });
  const [fullScan, setFullScan] = useState(false);  // cheap by default (AIO+Gemini); tick = also ChatGPT+Perplexity
  const [chartMode, setChartMode] = useState<"main" | "llm">("main");
  const [suggestingPrompts, setSuggestingPrompts] = useState(false);
  const [suggestedPromptsModal, setSuggestedPromptsModal] = useState<string[] | null>(null);
  const [tabError, setTabError] = useState("");

  const lifetime = useRef<AbortController | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    lifetime.current = controller;
    return () => controller.abort();
  }, []);

  const handleSuggestPrompts = async () => {
    if (!scanForm.brand_name || !scanForm.industry) return;
    setSuggestingPrompts(true);
    try {
      const res = await fetch(`${API_BASE}/api/v1/geo/visibility/suggest-prompts?brand=${encodeURIComponent(scanForm.brand_name)}&industry=${encodeURIComponent(scanForm.industry)}`);
      const payload = await res.json();
      if (!res.ok) throw new Error(payload.detail || `HTTP ${res.status}`);
      if (payload.prompts) setSuggestedPromptsModal(payload.prompts);
    } catch (e: unknown) { setTabError(`Không gợi ý được prompt: ${errorMessage(e, "Lỗi kết nối đến server")}`); }
    setSuggestingPrompts(false);
  };

  // Refresh history after a scan without overwriting its overview or AIO results.
  const fetchHistory = useCallback(() => {
    fetch(`${API_BASE}/api/v1/geo/visibility/history?workspace_id=${workspaceId}&days=30`)
      .then(r => r.json())
      .then(d => {
        setHistory(formatHistory(Array.isArray(d) ? d : []));
      })
      .catch(() => setHistory([]));
  }, [workspaceId]);

  // This instance is scoped to one workspace; abort reads when it unmounts.
  useEffect(() => {
    const controller = new AbortController();
    const read = (path: string) => fetch(`${API_BASE}/api/v1/geo/visibility/${path}`, { signal: controller.signal }).then(r => r.json());
    Promise.allSettled([
      read(`overview?workspace_id=${workspaceId}`),
      read(`history?workspace_id=${workspaceId}&days=30`),
      read(`aio-keywords?workspace_id=${workspaceId}`),
    ]).then(([overview, rows, keywords]) => {
      if (controller.signal.aborted) return;
      if (overview.status === "fulfilled" && !overview.value.error) setData(overview.value);
      setHistory(formatHistory(rows.status === "fulfilled" && Array.isArray(rows.value) ? rows.value : []));
      setAioKeywords(keywords.status === "fulfilled" && Array.isArray(keywords.value) ? keywords.value : []);
      if ([overview, rows, keywords].some(result => result.status === "rejected")) {
        setTabError("Lỗi kết nối đến server");
      }
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [workspaceId]);

  const [scanError, setScanError] = useState<string | null>(null);

  const handleScan = async () => {
    if (!scanForm.brand_name.trim()) return;
    if (!validScanPrompts(parsePrompts(scanForm.prompts))) {
      setScanError(promptSetWording.scanInvalid);
      return;
    }
    const signal = lifetime.current?.signal;
    if (!signal || signal.aborted) return;
    setScanning(true);
    setScanError(null);
    try {
      const resp = await fetch(`${API_BASE}/api/v1/geo/visibility/scan`, {
        method: "POST",
        signal,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          workspace_id: workspaceId,
          brand_name: scanForm.brand_name.trim(),
          domain: scanForm.domain.trim() || null,
          industry: scanForm.industry.trim() || null,
          prompts: parsePrompts(scanForm.prompts),
          competitors: scanForm.competitors.split(",").map(s => s.trim()).filter(Boolean),
          auto_generate_prompts: parsePrompts(scanForm.prompts).length === 0,
          full_scan: fullScan,
        }),
      });
      const result = await resp.json();
      if (signal.aborted) return;
      if (!resp.ok) {
        throw new Error(result.error || result.detail || "Có lỗi xảy ra khi scan.");
      }
      setData(result);
      if (result.aio_keywords) setAioKeywords(result.aio_keywords);
      fetchHistory();
      onScanComplete?.();  // Notify parent → re-sync TopicsTab
    } catch (e: unknown) {
      if (!signal.aborted) setScanError(errorMessage(e, "Lỗi kết nối đến server"));
    }
    if (!signal.aborted) setScanning(false);
  };

  if (loading) return <div className="space-y-3">{[...Array(3)].map((_, i) => <div key={i} className="animate-pulse bg-gray-800 rounded-lg h-16 w-full" />)}</div>;

  const scoreKnown = data?.scores_available !== false && typeof data?.visibility_score === "number";
  const score = data?.visibility_score ?? 0;
  const mentions = data?.total_mentions || 0;
  const citations = data?.total_citations || 0;
  const cited_pages = data?.cited_pages_count || 0;
  const distribution = data?.distribution_by_llm || [];
  const results = data?.results || [];
  const aioCoverage = aioCounts(aioKeywords);

  const scoreColor = !scoreKnown ? "text-gray-400" : score >= 70 ? "text-emerald-400" : score >= 40 ? "text-amber-400" : "text-red-400";
  const scoreBg = !scoreKnown ? "stroke-gray-500" : score >= 70 ? "stroke-emerald-500" : score >= 40 ? "stroke-amber-500" : "stroke-red-500";

  // LLM colors
  const llmColors: Record<string, { bg: string; text: string; label: string }> = {
    openai: { bg: "bg-emerald-500", text: "text-emerald-400", label: "ChatGPT/OpenAI" },
    gemini: { bg: "bg-blue-500", text: "text-blue-400", label: "Gemini" },
    ai_overview: { bg: "bg-red-500", text: "text-red-400", label: "AI Overview" },
    perplexity: { bg: "bg-purple-500", text: "text-purple-400", label: "Perplexity" },
  };

  return (
    <div className="space-y-5">
      {tabError && (
        <div className="flex items-center justify-between gap-3 rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-2.5 text-xs text-red-300">
          <span>⚠️ {tabError}</span>
          <button onClick={() => setTabError("")} className="shrink-0 rounded-md border border-red-500/40 px-2.5 py-1 text-[11px] font-semibold text-red-200 hover:bg-red-500/20 transition-colors">Đóng</button>
        </div>
      )}

      {/* Scan Form */}
      <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
        <h3 className="text-white font-bold text-sm flex items-center gap-2 mb-4"><Search size={14} className="text-purple-400" />Cấu hình AI Visibility Scan</h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 mb-3">
          <div>
            <label className="text-[10px] text-gray-500 uppercase mb-1 block">Tên thương hiệu *</label>
            <input value={scanForm.brand_name} onChange={e => setScanForm({ ...scanForm, brand_name: e.target.value })}
              placeholder="VD: Mắt Bão" className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-sm text-white placeholder:text-gray-600 focus:border-purple-500/50 focus:outline-none" />
          </div>
          <div>
            <label className="text-[10px] text-gray-500 uppercase mb-1 block">Domain</label>
            <input value={scanForm.domain} onChange={e => setScanForm({ ...scanForm, domain: e.target.value })}
              placeholder="matbao.net" className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-sm text-white placeholder:text-gray-600 focus:border-purple-500/50 focus:outline-none" />
          </div>
          <div>
            <label className="text-[10px] text-gray-500 uppercase mb-1 block">Ngành nghề</label>
            <input value={scanForm.industry} onChange={e => setScanForm({ ...scanForm, industry: e.target.value })}
              placeholder="Domain, Hosting, Web" className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-sm text-white placeholder:text-gray-600 focus:border-purple-500/50 focus:outline-none" />
          </div>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mb-4">
          <div>
            <div className="flex justify-between items-center mb-1">
              <label className="text-[10px] text-gray-500 uppercase">Prompts (phẩy cách)</label>
              <button 
                type="button" 
                onClick={handleSuggestPrompts} 
                disabled={suggestingPrompts || !scanForm.industry.trim() || !scanForm.brand_name.trim()} 
                className="text-[10px] text-purple-400 hover:text-purple-300 disabled:text-gray-600 disabled:hover:text-gray-600 flex items-center gap-1 transition-colors"
                title="Yêu cầu cần nhập Tên thương hiệu và Ngành nghề trước"
              >
                {suggestingPrompts ? <Loader2 size={10} className="animate-spin" /> : <Wand2 size={10} />} Gợi ý AI
              </button>
            </div>
            <input value={scanForm.prompts} onChange={e => setScanForm({ ...scanForm, prompts: e.target.value })}
              placeholder="dịch vụ hosting tốt nhất, mua tên miền ở đâu..." className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-sm text-white placeholder:text-gray-600 focus:border-purple-500/50 focus:outline-none" />
          </div>
          <div className="space-y-3">
            <PromptSetLibrary key={workspaceId} workspaceId={workspaceId} prompts={scanForm.prompts} onLoad={prompts => setScanForm(current => ({ ...current, prompts }))} />
            <label className="text-[10px] text-gray-500 uppercase mb-1 block">Đối thủ (phẩy cách)</label>
            <input value={scanForm.competitors} onChange={e => setScanForm({ ...scanForm, competitors: e.target.value })}
              placeholder="Tenten, BKNS, Hostinger" className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-sm text-white placeholder:text-gray-600 focus:border-purple-500/50 focus:outline-none" />
          </div>
        </div>
        
        {scanError && (
          <div className="bg-red-500/10 border border-red-500/20 text-red-400 p-3 rounded-lg text-sm mb-4 flex items-start gap-2">
            <AlertCircle size={16} className="mt-0.5 shrink-0" />
            <p>{scanError}</p>
          </div>
        )}

        {/* Cost control: cheap by default (AIO + Gemini); opt into ChatGPT + Perplexity */}
        <label className="flex items-start gap-2 mb-3 cursor-pointer select-none">
          <input type="checkbox" checked={fullScan} onChange={e => setFullScan(e.target.checked)} className="mt-0.5" />
          <span className="text-[12px] text-gray-300">
            Quét đủ 4 engine (thêm ChatGPT + Perplexity)
            <span className="block text-[10px] text-amber-400/80 mt-0.5">
              Mặc định chỉ quét AI Overview + Gemini (rẻ). Tick ô này tốn ~2× chi phí API.
            </span>
          </span>
        </label>

        <button onClick={handleScan} disabled={scanning || !scanForm.brand_name.trim()}
          className="bg-purple-500 hover:bg-purple-400 disabled:bg-gray-700 disabled:text-gray-500 text-white font-bold py-2.5 px-6 rounded-lg transition-all flex items-center gap-2 shadow-[0_0_15px_rgba(168,85,247,0.2)]">
          {scanning ? <><Loader2 size={16} className="animate-spin" />Đang scan (60-120s)...</> : <><Send size={16} />{fullScan ? "Scan đủ 4 engine" : "Scan AI Visibility (rẻ)"}</>}
        </button>
      </div>

      {/* Main Dashboard UI: Gauge + Tabbed Charts */}
      {data && !data.error && (
        <div className="grid grid-cols-1 lg:grid-cols-[300px_1fr] gap-5">
          {/* Section 1: Visibility Gauge */}
          <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-6 flex flex-col relative overflow-hidden">
            <h3 className="text-white font-bold text-base flex items-center gap-2 mb-6">
              AI Visibility <span className="w-4 h-4 rounded-full bg-gray-800 text-gray-400 inline-flex items-center justify-center text-[10px] cursor-help" title="Score measures brand presence across AI platforms">i</span>
            </h3>
            
            {/* Gauge Graphic */}
            <div className="flex-1 flex flex-col items-center justify-center -mt-4">
              <div className="relative w-48 h-28">
                {/* Background Arc */}
                <svg className="w-48 h-48 absolute -top-4 -left-0" viewBox="0 0 100 100">
                  <path d="M 10 50 A 40 40 0 0 1 90 50" fill="none" stroke="#2d3748" strokeWidth="12" strokeLinecap="round" />
                  {/* Foreground Arc */}
                  <path d="M 10 50 A 40 40 0 0 1 90 50" fill="none" className={scoreBg} strokeWidth="12" strokeLinecap="round"
                    strokeDasharray={`${(score / 100) * 125.6} 125.6`} />
                </svg>
                {/* Score Text */}
                <div className="absolute top-16 w-full text-center flex flex-col items-center">
                  <div className="flex items-baseline gap-1">
                    <span className="text-3xl font-bold text-white">{scoreKnown ? Math.round(score) : "—"}</span>
                    <span className="text-[10px] text-gray-500">/100</span>
                  </div>
                  <span className={`text-xl font-bold ${scoreColor} mt-0.5`}>{!scoreKnown ? "—" : score >= 70 ? "High" : score >= 40 ? "Medium" : "Low"}</span>
                </div>
              </div>
            </div>

            {/* Note box */}
            {scoreKnown && score < 40 && (
              <div className="bg-amber-500/10 border border-amber-500/20 text-amber-500/80 rounded-lg p-3 text-xs mt-4 leading-relaxed">
                Rarely mentioned in LLM outputs compared to competitors.
              </div>
            )}
            {scoreKnown && score >= 40 && (
              <div className="bg-emerald-500/10 border border-emerald-500/20 text-emerald-500/80 rounded-lg p-3 text-xs mt-4 leading-relaxed">
                Good presence across LLM outputs.
              </div>
            )}
          </div>

          {/* Section 2: Tabbed Line Charts */}
          <div className="bg-[#1A1D21] border border-gray-800 rounded-xl flex flex-col">
            {/* Tabs Header */}
            <div className="flex border-b border-gray-800">
              <button onClick={() => setChartMode("main")} className={`px-5 py-3.5 text-xs font-semibold transition-all ${chartMode === "main" ? "text-white border-b-2 border-purple-500 bg-purple-500/5" : "text-gray-500 hover:text-gray-300 hover:bg-gray-800/50"}`}>
                Main Metrics
              </button>
              <button onClick={() => setChartMode("llm")} className={`px-5 py-3.5 text-xs font-semibold transition-all ${chartMode === "llm" ? "text-white border-b-2 border-purple-500 bg-purple-500/5" : "text-gray-500 hover:text-gray-300 hover:bg-gray-800/50"}`}>
                AI Visibility by Platform
              </button>
            </div>

            {/* Chart Area */}
            <div className="flex-1 p-5 min-h-[300px] flex flex-col">
              {/* Header Stats based on mode */}
              <div className="flex flex-wrap gap-6 mb-6">
                {chartMode === "main" ? (
                  <>
                    <div>
                      <div className="flex items-center gap-1.5 text-[10px] text-gray-400 mb-1">
                        <span className="w-2 h-2 rounded-full bg-blue-500" /> Mentions
                      </div>
                      <div className="flex items-center gap-3">
                        <span className="text-2xl font-bold text-blue-400">{mentions}</span>
                        {typeof data?.mentions_change_pct === "number" && data.mentions_change_pct !== 0 && (
                          <div className={`flex items-center gap-1 text-[10px] font-bold px-1.5 py-0.5 rounded ${data.mentions_change_pct > 0 ? 'bg-emerald-500/10 text-emerald-400' : 'bg-red-500/10 text-red-400'}`}>
                            {data.mentions_change_pct > 0 ? <TrendingUp size={10} /> : <TrendingDown size={10} />}
                            {data.mentions_change_pct > 0 ? '+' : ''}{data.mentions_change_pct}%
                          </div>
                        )}
                      </div>
                    </div>
                    <div>
                      <div className="flex items-center gap-1.5 text-[10px] text-gray-400 mb-1">
                        <span className="w-2 h-2 rounded-full bg-emerald-500" /> Citations
                      </div>
                      <div className="flex items-center gap-3">
                        <span className="text-2xl font-bold text-emerald-400">{citations}</span>
                        {typeof data?.citations_change_pct === "number" && data.citations_change_pct !== 0 && (
                          <div className={`flex items-center gap-1 text-[10px] font-bold px-1.5 py-0.5 rounded ${data.citations_change_pct > 0 ? 'bg-emerald-500/10 text-emerald-400' : 'bg-red-500/10 text-red-400'}`}>
                            {data.citations_change_pct > 0 ? <TrendingUp size={10} /> : <TrendingDown size={10} />}
                            {data.citations_change_pct > 0 ? '+' : ''}{data.citations_change_pct}%
                          </div>
                        )}
                      </div>
                    </div>
                    <div>
                      <div className="flex items-center gap-1.5 text-[10px] text-gray-400 mb-1">
                        <span className="w-2 h-2 rounded-full bg-red-500" /> Cited Pages
                      </div>
                      <div className="flex items-end gap-2">
                        <span className="text-2xl font-bold text-red-400">{cited_pages}</span>
                      </div>
                    </div>
                    <div>
                      <div className="flex items-center gap-1.5 text-[10px] text-gray-400 mb-1">
                        <span className="w-2 h-2 rounded-full bg-amber-500" /> AIO Citations
                      </div>
                      <div className="flex items-end gap-2">
                        <span className="text-2xl font-bold text-amber-400">{data?.ai_overview_citations ?? 0}</span>
                      </div>
                    </div>
                  </>
                ) : (
                  <>
                    <div>
                      <div className="flex items-center gap-1.5 text-[10px] text-gray-400 mb-1">
                        <span className="w-2 h-2 rounded-full bg-purple-500" /> Total Visibility
                      </div>
                      <div className="text-2xl font-bold text-purple-400">{scoreKnown ? score.toFixed(1) : "—"}</div>
                    </div>
                    {distribution.map((d) => {
                      const cfg = llmColors[d.platform] || { bg: "bg-gray-500", text: "text-gray-400", label: d.platform };
                      return (
                        <div key={d.platform}>
                          <div className="flex items-center gap-1.5 text-[10px] text-gray-400 mb-1">
                            <span className={`w-2 h-2 rounded-full ${cfg.bg}`} /> {cfg.label}
                          </div>
                          <div className={`text-2xl font-bold ${cfg.text}`}>{d.mentions}</div>
                        </div>
                      )
                    })}
                  </>
                )}
              </div>

              {/* The LineChart */}
              <div className="flex-1 min-h-[220px] w-full">
                {history.length >= 2 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={history} margin={{ top: 5, right: 10, left: -20, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#2d3748" vertical={false} />
                      <XAxis dataKey="shortDate" stroke="#718096" fontSize={10} tickLine={false} axisLine={false} />
                      <YAxis stroke="#718096" fontSize={10} tickLine={false} axisLine={false} />
                      <Tooltip
                        contentStyle={{ backgroundColor: '#1A1D21', borderColor: '#374151', borderRadius: '8px', fontSize: '12px' }}
                        itemStyle={{ color: '#E2E8F0' }}
                      />
                      {chartMode === "main" ? (
                        <>
                          <Line type="monotone" dataKey="mentions" name="Mentions" stroke="#3b82f6" strokeWidth={2} dot={{ r: 5, fill: "#3b82f6", strokeWidth: 0 }} activeDot={{ r: 7 }} />
                          <Line type="monotone" dataKey="citations" name="Citations" stroke="#10b981" strokeWidth={2} dot={{ r: 5, fill: "#10b981", strokeWidth: 0 }} activeDot={{ r: 7 }} />
                          <Line type="monotone" dataKey="cited_pages" name="Cited Pages" stroke="#ef4444" strokeWidth={2} dot={{ r: 5, fill: "#ef4444", strokeWidth: 0 }} activeDot={{ r: 7 }} />
                          <Line type="monotone" dataKey="ai_overview" name="AIO Mentions" stroke="#f59e0b" strokeWidth={2} strokeDasharray="5 3" dot={{ r: 4, fill: "#f59e0b", strokeWidth: 0 }} activeDot={{ r: 6 }} />
                        </>
                      ) : (
                        <>
                          <Line type="monotone" dataKey="visibility_score" name="Total Score" stroke="#a855f7" strokeWidth={2} dot={{ r: 5, fill: "#a855f7", strokeWidth: 0 }} activeDot={{ r: 7 }} />
                          <Line type="monotone" dataKey="openai" name="ChatGPT" stroke="#10b981" strokeWidth={2} dot={{ r: 4, fill: "#10b981", strokeWidth: 0 }} activeDot={{ r: 6 }} />
                          <Line type="monotone" dataKey="gemini" name="Gemini" stroke="#3b82f6" strokeWidth={2} dot={{ r: 4, fill: "#3b82f6", strokeWidth: 0 }} activeDot={{ r: 6 }} />
                          <Line type="monotone" dataKey="ai_overview" name="AI Overview" stroke="#ef4444" strokeWidth={2} dot={{ r: 4, fill: "#ef4444", strokeWidth: 0 }} activeDot={{ r: 6 }} />
                          <Line type="monotone" dataKey="perplexity" name="Perplexity" stroke="#a855f7" strokeWidth={2} dot={{ r: 4, fill: "#a855f7", strokeWidth: 0 }} activeDot={{ r: 6 }} />
                        </>
                      )}
                    </LineChart>
                  </ResponsiveContainer>
                ) : history.length === 1 ? (
                  /* Single scan — show snapshot bar cards instead of blank line chart */
                  <div className="h-full flex flex-col justify-center gap-3 py-4">
                    <p className="text-[10px] text-gray-600 text-center mb-1">Snapshot lần scan đầu tiên — chạy thêm scan để thấy trend</p>
                    {chartMode === "main" ? (
                      <div className="grid grid-cols-3 gap-3">
                        {[
                          { label: "Mentions", value: history[0].mentions, color: "bg-blue-500", text: "text-blue-400", bar: "from-blue-500/30" },
                          { label: "Citations", value: history[0].citations, color: "bg-emerald-500", text: "text-emerald-400", bar: "from-emerald-500/30" },
                          { label: "Cited Pages", value: history[0].cited_pages, color: "bg-red-500", text: "text-red-400", bar: "from-red-500/30" },
                        ].map((m, i) => (
                          <div key={i} className={`bg-gradient-to-b ${m.bar} to-transparent rounded-xl p-4 border border-gray-800/60 flex flex-col items-center`}>
                            <span className={`text-3xl font-bold ${m.text}`}>{m.value}</span>
                            <span className="text-[10px] text-gray-500 mt-1">{m.label}</span>
                            <span className="text-[9px] text-gray-600 mt-0.5">{history[0].date}</span>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="grid grid-cols-5 gap-3">
                        {[
                          { label: "Total Score", value: history[0].visibility_score?.toFixed(1), color: "text-purple-400", bar: "from-purple-500/20" },
                          { label: "ChatGPT", value: history[0].openai, color: "text-emerald-400", bar: "from-emerald-500/20" },
                          { label: "Gemini", value: history[0].gemini, color: "text-blue-400", bar: "from-blue-500/20" },
                          { label: "AI Overview", value: history[0].ai_overview, color: "text-red-400", bar: "from-red-500/20" },
                          { label: "Perplexity", value: history[0].perplexity, color: "text-violet-400", bar: "from-violet-500/20" },
                        ].map((m, i) => (
                          <div key={i} className={`bg-gradient-to-b ${m.bar} to-transparent rounded-xl p-4 border border-gray-800/60 flex flex-col items-center`}>
                            <span className={`text-3xl font-bold ${m.color}`}>{m.value}</span>
                            <span className="text-[10px] text-gray-500 mt-1">{m.label}</span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="h-full flex items-center justify-center text-sm text-gray-500">Chưa có dữ liệu lịch sử.</div>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* 3 New Phase 1 Widgets */}
      {data && !data.error && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
          {/* 1. Brand Perception */}
          <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5 flex flex-col">
            <h3 className="text-white font-bold text-sm flex items-center gap-2 mb-4"><Smile size={14} className="text-pink-400" /> Brand Perception</h3>
            <div className="flex items-center gap-4 mb-4">
              <div className={`p-3 rounded-full ${data.sentiment_overall === 'positive' ? 'bg-emerald-500/10 text-emerald-400' : data.sentiment_overall === 'negative' ? 'bg-red-500/10 text-red-400' : 'bg-gray-500/10 text-gray-400'}`}>
                <Smile size={24} />
              </div>
              <div className="flex-1">
                <div className={`text-xl font-bold capitalize ${data.sentiment_overall === 'positive' ? 'text-emerald-400' : data.sentiment_overall === 'negative' ? 'text-red-400' : 'text-gray-400'}`}>{data.sentiment_overall || "Chưa đo"}</div>
                <div className="text-xs text-gray-500">{data.sentiment_score == null ? "Chưa có câu trả lời AI nhắc tới thương hiệu để phân tích" : `Điểm: ${Number(data.sentiment_score).toFixed(2)} (Gemini phân tích câu trả lời)`}</div>
              </div>
            </div>
            <div className="flex-1">
              <p className="text-[10px] text-gray-500 uppercase mb-2">Key Attributes AI Used</p>
              <div className="flex flex-wrap gap-1.5">
                {(data.brand_attributes || []).slice(0, 8).map((attr: string, i: number) => (
                  <span key={i} className="px-2 py-0.5 bg-pink-500/10 text-pink-400 rounded text-xs">{attr}</span>
                ))}
                {(!data.brand_attributes || data.brand_attributes.length === 0) && <span className="text-xs text-gray-600 italic">No specific attributes detected</span>}
              </div>
            </div>
          </div>

          {/* 2. Share of Voice */}
          <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5 flex flex-col">
            <h3 className="text-white font-bold text-sm flex items-center gap-2 mb-2"><PieChartIcon size={14} className="text-cyan-400" /> Share of Voice</h3>
            {/* `?? 100` used to render "100%" whenever share_of_voice was absent —
                a brand with no data at all looked like it owned the whole market. */}
            {data.share_of_voice == null ? (
              <div className="flex-1 flex items-center justify-center text-xs text-gray-500 py-6">
                Chưa có dữ liệu — chạy một lần quét đầy đủ để đo Share of Voice.
              </div>
            ) : (
            <div className="flex-1 flex items-center">
              <div className="w-[120px] h-[120px] shrink-0">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={[
                      { name: data.brand_name, value: data.share_of_voice },
                      { name: "Competitors", value: Math.max(0, 100 - data.share_of_voice) }
                    ]} cx="50%" cy="50%" innerRadius={35} outerRadius={50} paddingAngle={2} dataKey="value" stroke="none">
                      <Cell fill="#06b6d4" />
                      <Cell fill="#374151" />
                    </Pie>
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="flex-1 pl-2">
                <div className="text-2xl font-bold text-cyan-400 mb-2">{data.share_of_voice}%</div>
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between text-xs">
                    <span className="flex items-center gap-1.5 text-gray-300"><span className="w-2 h-2 rounded-full bg-cyan-500" /> {data.brand_name}</span>
                  </div>
                  {(data.competitors_detected || []).slice(0, 3).map((comp, i) => (
                    <div key={i} className="flex items-center justify-between text-xs pl-3.5">
                      <span className="text-gray-500 truncate max-w-[80px]" title={comp.name}>{comp.name}</span>
                      <span className="text-gray-400">{comp.mentions}</span>
                    </div>
                  ))}
                </div>
                {data.enrichment_carried_forward && (
                  <p className="mt-2 text-[10px] leading-snug text-amber-400/80">
                    Số liệu đối thủ &amp; Share of Voice lấy từ lần quét đầy đủ gần nhất
                    {data.enrichment_measured_at
                      ? ` (${new Date(data.enrichment_measured_at).toLocaleString("vi-VN")})`
                      : ""}, không phải của lần quét nhanh này.
                  </p>
                )}
              </div>
            </div>
            )}
          </div>

          {/* 3. Top Cited Pages */}
          <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5 flex flex-col">
            <h3 className="text-white font-bold text-sm flex items-center gap-2 mb-4"><ExternalLink size={14} className="text-amber-400" /> Top Cited Pages</h3>
            <div className="flex-1 overflow-y-auto pr-1 space-y-2">
              {(data.cited_pages_detail && data.cited_pages_detail.length > 0) ? (
                data.cited_pages_detail.map((cp, i) => (
                  <div key={i} className="flex items-center justify-between bg-[#111315] p-2 rounded border border-gray-800/60">
                    <span className="text-xs text-gray-300 truncate mr-3" title={cp.url}>{cp.url}</span>
                    <span className="text-xs font-bold text-amber-400 bg-amber-500/10 px-1.5 py-0.5 rounded">{cp.count}</span>
                  </div>
                ))
              ) : (
                <div className="h-full flex flex-col items-center justify-center text-center">
                  <div className="text-xs text-gray-500 mb-1">Chưa có trang nào được cite</div>
                  <div className="text-[9px] text-amber-500/80">Tips: Optimize FAQ Schema to get cited.</div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* AIO Keyword Opportunities */}
      {aioKeywords.length > 0 && (
        <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
          <div className="flex items-start justify-between p-4 border-b border-gray-800 gap-4">
            <div>
              <h3 className="text-white font-bold text-sm flex items-center gap-2 mb-1">
                <Target size={14} className="text-amber-400" />
                AIO Keyword Opportunities
              </h3>
              <p className="text-[10px] text-gray-500 leading-relaxed max-w-xl">
                Kiểm tra từng prompt qua Google SERP để phát hiện AI Overview.
                {aioKeywords.every(k => k.search_volume === 0) && <span className="text-gray-600"> Vol N/A: cần DataForSEO Keywords Data API.</span>}
              </p>
            </div>
            <div className="text-right shrink-0">
              <div className="text-lg font-bold text-amber-400">{aioCoverage.measured ? `${aioCoverage.present}/${aioCoverage.measured}` : aioText.unavailable}</div>
              <div className="text-[10px] text-gray-500">có AIO / đã đo · {aioCoverage.unknown} chưa xác minh · {aioCoverage.error} lỗi</div>
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-gray-500 border-b border-gray-800 text-[10px] uppercase tracking-wider">
                  <th className="p-3 text-left">Keyword / Prompt</th>
                  <th className="p-3 text-center">Vol / Tháng</th>
                  <th className="p-3 text-center">AIO?</th>
                  <th className="p-3 text-center">Cited?</th>
                  <th className="p-3 text-center">Position</th>
                  <th className="p-3 text-left">Đối thủ trong AIO</th>
                  <th className="p-3 text-center">Priority</th>
                </tr>
              </thead>
              <tbody>
                {aioKeywords.map((kw: GeoAioKeyword, i: number) => {
                  const isGap = featureEligible(kw) && kw.has_ai_overview === true && kw.is_cited === false;
                  const isWin = featureEligible(kw) && kw.has_ai_overview === true && kw.is_cited === true;
                  const compDomains: string[] = kw.competitor_aio_domains || [];
                  return (
                    <tr key={i} className={`border-b border-gray-800/50 hover:bg-gray-800/20 ${isGap ? "bg-amber-500/5" : ""}`}>
                      <td className="p-3 text-white font-medium max-w-[240px]" title={kw.keyword}>{kw.keyword}<div className="text-[10px] text-gray-500">{observationNote(kw)}</div></td>
                      <td className="p-3 text-center">
                        {(kw.search_volume ?? 0) > 0
                          ? <span className="text-cyan-400 font-bold">{kw.search_volume?.toLocaleString()}</span>
                          : <span className="text-gray-600 text-[10px]">N/A</span>}
                      </td>
                      <td className="p-3 text-center">
                        {signal(kw, kw.has_ai_overview)}
                      </td>
                      <td className="p-3 text-center">{signal(kw, kw.is_cited)}</td>
                      <td className="p-3 text-center">
                        {kw.citation_position
                          ? <span className="text-white font-bold">#{kw.citation_position}</span>
                          : <span className="text-gray-600">—</span>}
                      </td>
                      <td className="p-3">
                        {compDomains.length > 0 ? (
                          <div className="flex flex-wrap gap-1">
                            {compDomains.map((d: string, j: number) => (
                              <span key={j} className="text-[9px] bg-red-500/10 text-red-400 border border-red-500/30 px-1.5 py-0.5 rounded-full truncate max-w-[90px]" title={d}>{d}</span>
                            ))}
                          </div>
                        ) : (
                          <span className="text-gray-700 text-[10px]">—</span>
                        )}
                      </td>
                      <td className="p-3 text-center">
                        {isGap ? (
                          <span className="inline-flex items-center gap-1 text-[10px] bg-amber-500/15 text-amber-400 border border-amber-500/40 px-2 py-0.5 rounded-full font-semibold">
                            <Sparkles size={9} /> GAP ⚡
                          </span>
                        ) : isWin ? (
                          <span className="inline-flex items-center gap-1 text-[10px] bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 px-2 py-0.5 rounded-full">
                            <Award size={9} /> WIN
                          </span>
                        ) : (
                          <span className="text-gray-600 text-[10px]">{kw.priority_score == null ? aioText.unknown : kw.priority_score}</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <div className="p-3 border-t border-gray-800/50 bg-[#141618] flex flex-wrap items-center gap-x-5 gap-y-1.5 text-[10px] text-gray-500">
            <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-amber-500/50" /> <strong className="text-amber-400">GAP ⚡</strong> = đã quan sát AIO và xác nhận domain không được trích dẫn</span>
            <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-emerald-500/50" /> <strong className="text-emerald-400">WIN</strong> = đang được cite trong AIO</span>
            <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-red-500/50" /> <strong className="text-red-400">Đối thủ trong AIO</strong> = đối thủ có trong nguồn trích dẫn đã ghi nhận</span>
          </div>
        </div>
      )}

      {/* Detailed Results Table */}
      {data && !data.error && (
        <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
          <div className="flex items-center justify-between p-4 border-b border-gray-800">
            <h3 className="text-white font-bold text-sm flex items-center gap-2"><Eye size={14} className="text-purple-400" />Chi tiết kết quả ({results.length} lượt check)</h3>
          </div>
          {results.length === 0 ? (
            <div className="p-8 text-center text-gray-500 text-sm">
              <Eye size={32} className="mx-auto mb-3 text-gray-700" />
              <p>Nhấn &quot;Scan AI Visibility&quot; để bắt đầu.</p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead><tr className="text-gray-500 border-b border-gray-800">
                  <th className="p-3 text-left">Prompt</th>
                  <th className="p-3 text-center">Platform</th>
                  <th className="p-3 text-center">Mentioned?</th>
                  <th className="p-3 text-center">Cited?</th>
                  <th className="p-3 text-center">Position</th>
                  <th className="p-3 text-left">Snippet</th>
                </tr></thead>
                <tbody>{results.slice(0, 50).map((r, i) => {
                  const cfg = llmColors[r.platform] || { bg: "bg-gray-500", text: "text-gray-400", label: r.platform };
                  return (
                    <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/20">
                      <td className="p-3 text-white font-medium max-w-[200px] truncate">{r.prompt}</td>
                      <td className="p-3 text-center">
                        <span className={`text-[9px] px-1.5 py-0.5 rounded ${r.platform === "openai" ? "bg-emerald-500/10 text-emerald-400" : r.platform === "gemini" ? "bg-blue-500/10 text-blue-400" : r.platform === "ai_overview" ? "bg-red-500/10 text-red-400" : "bg-purple-500/10 text-purple-400"}`}>
                          {cfg.label}
                        </span><div className="text-[10px] text-gray-500">{observationNote(r)}</div>
                      </td>
                      <td className="p-3 text-center">{signal(r, r.is_mentioned)}</td>
                      <td className="p-3 text-center">{signal(r, r.is_cited)}</td>
                      <td className="p-3 text-center">{r.citation_position ? <span className="text-white font-bold">#{r.citation_position}</span> : <span className="text-gray-600">—</span>}</td>
                      <td className="p-3 text-gray-500 max-w-[250px] truncate text-[10px]">
                        <div>{r.snippet || r.response_snippet || "—"}</div>
                        <div className="text-[9px] text-gray-600 mt-1">
                          model: {r.model || "không rõ"} · thời điểm đo: {r.checked_at ? new Date(r.checked_at).toLocaleString("vi-VN") : "không rõ"}
                        </div>
                      </td>
                    </tr>
                  );
                })}</tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Empty state when no data at all */}
      {(!data || data.error) && !loading && (
        <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-12 text-center">
          <Globe size={48} className="mx-auto mb-4 text-gray-700" />
          <h3 className="text-white font-bold mb-2">Chưa có dữ liệu AI Visibility</h3>
          <p className="text-sm text-gray-500 mb-1">Điền thông tin thương hiệu phía trên và nhấn &quot;Scan AI Visibility&quot; để bắt đầu theo dõi.</p>
          <p className="text-[10px] text-gray-600">Hệ thống sẽ gửi prompts đến OpenAI, Gemini, Perplexity và Google AI Overview để kiểm tra mức độ hiển thị.</p>
        </div>
      )}

      {/* Prompts Suggestion Modal */}
      {suggestedPromptsModal && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-50 p-4">
          <div className="bg-[#1A1D21] border border-gray-700 rounded-2xl w-full max-w-lg shadow-2xl overflow-hidden animate-fade-in">
            <div className="flex items-center justify-between p-4 border-b border-gray-800">
              <h3 className="text-white font-bold flex items-center gap-2"><Sparkles className="text-purple-400" size={16} /> Gợi ý Prompts AI</h3>
              <button onClick={() => setSuggestedPromptsModal(null)} className="text-gray-500 hover:text-white p-1 rounded-md transition-colors"><X size={18} /></button>
            </div>
            <div className="p-4 max-h-[60vh] overflow-y-auto space-y-2">
              <p className="text-xs text-gray-400 mb-4">Các prompts tiếng Việt người dùng hay hỏi liên quan đến &quot;{scanForm.industry}&quot; và &quot;{scanForm.brand_name}&quot;:</p>
              {suggestedPromptsModal.map((p, i) => {
                const isSelected = scanForm.prompts.includes(p);
                return (
                  <label key={i} className={`flex items-start gap-3 p-3 rounded-xl border cursor-pointer transition-all ${isSelected ? "bg-purple-500/10 border-purple-500/40" : "bg-[#111315] border-gray-800 hover:border-gray-700"}`}>
                    <input type="checkbox" checked={isSelected} className="mt-0.5 w-4 h-4 rounded-sm border-gray-600 bg-[#1A1D21] checked:bg-purple-500 focus:ring-0 focus:ring-offset-0 text-purple-500"
                      onChange={(e) => {
                        let arr = parsePrompts(scanForm.prompts);
                        if (e.target.checked) { if (!arr.includes(p)) arr.push(p); }
                        else { arr = arr.filter(x => x !== p); }
                        setScanForm({ ...scanForm, prompts: arr.join(", ") });
                      }} />
                    <div className="flex-1 text-sm text-gray-300">{p}</div>
                  </label>
                )
              })}
            </div>
            <div className="p-4 border-t border-gray-800 bg-[#141618] flex justify-end">
              <button onClick={() => setSuggestedPromptsModal(null)} className="bg-purple-500 hover:bg-purple-400 text-white font-bold py-2 px-6 rounded-lg transition-all text-sm">Xong</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}


// ══════════════════════════════════════════════════════════════════════
//  TAB 2: TOPICS & SOURCES  (Expandable Drill-down — Semrush style)
// ══════════════════════════════════════════════════════════════════════

const llmIcons: Record<string, { icon: string; label: string }> = {
  openai: { icon: "✦", label: "ChatGPT" },
  gemini: { icon: "🇬", label: "Gemini" },
  ai_overview: { icon: "🇬", label: "AI Overview" },
  perplexity: { icon: "⚡", label: "Perplexity" },
};

function TopicsTab({ workspaceId }: { workspaceId: number }) {
  const [topics, setTopics] = useState<GeoTopic[]>([]);
  const [results, setResults] = useState<GeoResult[]>([]);
  const [loading, setLoading] = useState(true);
  const [expandedTopic, setExpandedTopic] = useState<string | null>(null);
  const [expandedPrompts, setExpandedPrompts] = useState<Set<number>>(new Set());
  const [overview, setOverview] = useState<GeoOverview | null>(null);

  // ── Phase 3: Action states ──
  const [monitoredPrompts, setMonitoredPrompts] = useState<Set<string>>(new Set());
  const [monitorLoading, setMonitorLoading] = useState<string | null>(null);
  const [briefModal, setBriefModal] = useState<{ prompt: string; brief: string; loading: boolean } | null>(null);
  const [contactsModal, setContactsModal] = useState<{ domain: string; data: Contacts | null; loading: boolean } | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal };
    Promise.all([
      fetch(`${API_BASE}/api/v1/geo/visibility/topics?workspace_id=${workspaceId}`, options).then(r => r.json()),
      fetch(`${API_BASE}/api/v1/geo/visibility/overview?workspace_id=${workspaceId}`, options).then(r => r.json()),
      fetch(`${API_BASE}/api/v1/geo/visibility/monitored-prompts?workspace_id=${workspaceId}`, options).then(r => r.json()),
    ])
      .then(([topicsData, overviewData, monitoredData]) => {
        if (controller.signal.aborted) return;
        setTopics(Array.isArray(topicsData) ? topicsData : []);
        setOverview(overviewData);
        setResults(Array.isArray(overviewData?.results) ? overviewData.results : []);
        const monSet = new Set<string>((Array.isArray(monitoredData) ? monitoredData : []).map((m: { prompt: string }) => m.prompt));
        setMonitoredPrompts(monSet);
      })
      .catch(() => { if (!controller.signal.aborted) { setTopics([]); setResults([]); } })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [workspaceId]);

  // ── Action Handlers ──
  const handleToggleMonitor = async (prompt: string) => {
    setMonitorLoading(prompt);
    try {
      const resp = await fetch(`${API_BASE}/api/v1/geo/visibility/toggle-monitor?workspace_id=${workspaceId}&prompt=${encodeURIComponent(prompt)}`, { method: "POST" });
      const data = await resp.json();
      setMonitoredPrompts(prev => {
        const next = new Set(prev);
        if (data.is_monitored) next.add(prompt);
        else next.delete(prompt);
        return next;
      });
    } catch { /* silent */ }
    setMonitorLoading(null);
  };

  const handleCreateContent = async (prompt: string) => {
    setBriefModal({ prompt, brief: "", loading: true });
    try {
      const resp = await fetch(`${API_BASE}/api/v1/geo/visibility/generate-brief?workspace_id=${workspaceId}&prompt=${encodeURIComponent(prompt)}`, { method: "POST" });
      const data = await resp.json();
      setBriefModal({ prompt, brief: data.brief || "Không thể tạo Brief.", loading: false });
    } catch {
      setBriefModal(prev => prev ? { ...prev, brief: "Lỗi kết nối. Vui lòng thử lại.", loading: false } : null);
    }
  };

  const handleFindContacts = async (prompt: string, details: GeoResult[]) => {
    // Extract cited URLs from prompt details
    const citedUrls = details.flatMap(d => d.citation_url ? [d.citation_url] : []);
    const snippetUrls = details.flatMap(d => {
      const matches = (d.snippet || d.response_snippet || "").match(/https?:\/\/[^\s)\]"'<>]+/g) || [];
      return matches;
    });
    const allUrls = [...new Set([...citedUrls, ...snippetUrls])];
    if (allUrls.length === 0) {
      setContactsModal({ domain: "N/A", data: { emails: [], phones: [], social_links: {}, error: "Không tìm thấy URL nào được trích dẫn trong kết quả AI." }, loading: false });
      return;
    }
    // Extract domain from first URL
    const firstDomain = allUrls[0].replace(/https?:\/\//, "").split("/")[0];
    setContactsModal({ domain: firstDomain, data: null, loading: true });
    try {
      const resp = await fetch(`${API_BASE}/api/v1/geo/visibility/find-contacts?domain=${encodeURIComponent(firstDomain)}`);
      const data = await resp.json();
      setContactsModal({ domain: firstDomain, data, loading: false });
    } catch {
      setContactsModal(prev => prev ? { ...prev, data: { emails: [], phones: [], social_links: {}, error: "Lỗi kết nối." }, loading: false } : null);
    }
  };

  // Group results by prompt (aggregate across platforms)
  const getPromptsByTopic = (topic: GeoTopic) => {
    const uniquePrompts = [...new Set(results.map(r => r.prompt))];

    let matchedPrompts: string[];
    if (topic.topic_prompts && topic.topic_prompts.length > 0) {
      // Exact match using saved prompt list from backend
      const savedPrompts = topic.topic_prompts;
      matchedPrompts = uniquePrompts.filter(p => savedPrompts.includes(p));
    } else if (topic.topic_name === "General Topics") {
      // Fallback: If it's the default topic and no specific prompts saved, match all
      matchedPrompts = uniquePrompts;
    } else {
      // Fallback: keyword matching for older data without topic_prompts
      const topicWords = topic.topic_name.toLowerCase().split(/[\s,&]+/).filter((w: string) => w.length > 2);
      matchedPrompts = uniquePrompts.filter(prompt => {
        const pLower = prompt.toLowerCase();
        return topicWords.some((word: string) => pLower.includes(word));
      });
    }

    if (matchedPrompts.length === 0) return [];

    // For each matched prompt, get all platform results
    return matchedPrompts.map(prompt => {
      const promptResults = results.filter(r => r.prompt === prompt);
      const platforms = promptResults.map(r => r.platform);
      const isMentioned = promptResults.some(r => r.is_mentioned);
      const isCited = promptResults.some(r => r.is_cited);
      const bestSnippet = promptResults.find(r => r.snippet || r.response_snippet);
      const brandCount = promptResults.some(r => typeof r.is_mentioned === "boolean") ? promptResults.filter(r => r.is_mentioned === true).length : aioText.unknown;
      const sourceCount = promptResults.some(r => typeof r.is_cited === "boolean") ? promptResults.filter(r => r.is_cited === true).length : aioText.unknown;

      return {
        prompt,
        platforms,
        isMentioned,
        isCited,
        brandCount,
        sourceCount,
        snippet: bestSnippet?.snippet || bestSnippet?.response_snippet || "",
        details: promptResults,
      };
    });
  };

  const togglePromptExpand = (idx: number) => {
    setExpandedPrompts(prev => {
      const n = new Set(prev);
      if (n.has(idx)) n.delete(idx);
      else n.add(idx);
      return n;
    });
  };

  if (loading) return <div className="space-y-3">{[...Array(5)].map((_, i) => <div key={i} className="animate-pulse bg-gray-800 rounded-lg h-16 w-full" />)}</div>;

  if (topics.length === 0) {
    return (
      <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-12 text-center">
        <Hash size={48} className="mx-auto mb-4 text-gray-700" />
        <h3 className="text-white font-bold mb-2">Chưa có Topics</h3>
        <p className="text-sm text-gray-500">Chạy &quot;Scan AI Visibility&quot; ở tab đầu tiên để tạo dữ liệu Topics.</p>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {/* Topic Stats */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {[
          { label: "Your Performing Topics", value: topics.filter(t => t.your_mentions > 0).length, color: "text-purple-400" },
          { label: "Total Topics", value: topics.length, color: "text-cyan-400" },
          { label: "Tổng lượt tìm (DataForSEO)", value: topics.some(t => t.ai_volume != null) ? `${(topics.reduce((s, t) => s + (t.ai_volume || 0), 0) / 1000).toFixed(1)}K` : "Chưa đo", color: "text-blue-400" },
          { label: "Avg Visibility", value: `${(topics.reduce((s, t) => s + (t.visibility_score || 0), 0) / Math.max(topics.length, 1)).toFixed(1)}`, color: "text-emerald-400" },
        ].map((s, i) => (
          <div key={i} className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 text-center">
            <p className={`text-2xl font-bold ${s.color}`}>{s.value}</p>
            <p className="text-[10px] text-gray-500 mt-1">{s.label}</p>
          </div>
        ))}
      </div>

      {/* Domain Overlap Heatmap */}
      <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5 overflow-hidden">
        <div className="flex justify-between items-center mb-4">
          <h3 className="text-white font-bold text-sm flex items-center gap-2"><Map size={14} className="text-cyan-400" /> Domain Overlap Heatmap</h3>
          <span className="text-[10px] text-gray-500 bg-gray-800/50 px-2 py-1 rounded">Quét lượng Coverage của Brand vs Top Competitors theo Topic</span>
        </div>
        <div className="overflow-x-auto pb-2">
          {topics.length > 0 && (overview?.results?.length ?? 0) > 0 ? (() => {
             const comps = (overview?.competitors_detected || []).slice(0, 5).map((c) => c.name);
             const topTopics = topics.slice(0, 8);
             if (comps.length === 0) return <div className="text-sm text-gray-500 text-center py-4">Chưa phát hiện ra đối thủ chung nào.</div>
             return (
               <table className="w-full text-xs">
                 <thead>
                   <tr className="text-gray-500 border-b border-gray-800">
                     <th className="p-3 text-left w-[220px] font-semibold text-[10px] uppercase tracking-wider">Top 8 Topics</th>
                     <th className="p-3 text-center border-r border-gray-800/50 font-semibold text-[10px] uppercase text-emerald-400 tracking-wider">Your Brand</th>
                     {comps.map((c: string) => <th key={c} className="p-3 text-center font-semibold text-[10px] uppercase max-w-[80px] truncate tracking-wider text-gray-300" title={c}>{c}</th>)}
                   </tr>
                 </thead>
                 <tbody>
                   {topTopics.map((t, i) => {
                     return (
                       <tr key={i} className="border-b border-gray-800/30 hover:bg-gray-800/10">
                         <td className="p-3 text-white truncate w-[220px] border-r border-gray-800/50 font-medium" title={t.topic_name}>{t.topic_name}</td>
                         <td className="p-3 text-center border-r border-gray-800/50">
                           {t.your_mentions > 0 ? (
                             <span className="inline-block w-full text-center p-1.5 rounded font-bold bg-emerald-500/20 text-emerald-400">{t.your_mentions}</span>
                           ) : <span className="text-gray-600">—</span>}
                         </td>
                         {comps.map((c: string, j: number) => {
                           let compCount = 0;
                           const tPrompts = getPromptsByTopic(t);
                           tPrompts.forEach((p) => {
                             p.details.forEach((r) => {
                               const text = (r.snippet || r.response_snippet || "").toLowerCase();
                               if (text.includes(c.toLowerCase())) compCount++;
                             });
                           });
                           const intensity = compCount > 2 ? 'bg-red-500/40 text-red-200 shadow-[inset_0_0_8px_rgba(239,68,68,0.3)]' : compCount > 0 ? 'bg-red-500/10 text-red-400' : 'text-gray-600';
                           return (
                             <td key={j} className="p-2 text-center">
                               {compCount > 0 ? (
                                 <div className={`w-full h-8 flex items-center justify-center rounded transition-all ${intensity} font-bold text-[10px] ring-1 ring-red-500/20`}>{compCount}</div>
                               ) : <div className="h-8 flex items-center justify-center text-gray-700 font-normal">—</div>}
                             </td>
                           )
                         })}
                       </tr>
                     );
                   })}
                 </tbody>
               </table>
             );
          })() : <div className="text-sm text-gray-500 text-center py-6">Đang tải dữ liệu Heatmap...</div>}
        </div>
      </div>

      {/* Topics Accordion Table */}
      <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
       <div className="overflow-x-auto">
        <div className="min-w-[880px]">
        {/* Table Header */}
        <div className="grid grid-cols-12 gap-2 p-3 border-b border-gray-800 text-[10px] text-gray-500 uppercase tracking-wider font-semibold">
          <div className="col-span-3">Topic</div>
          <div className="col-span-1 text-center">Visibility</div>
          <div className="col-span-2 text-center">Brand vs Comp</div>
          <div className="col-span-1 text-center">AI Volume</div>
          <div className="col-span-2 text-center">Intent</div>
          <div className="col-span-3 text-right">Status</div>
        </div>

        {/* Topic Rows (Accordion) */}
        {topics.map((t, i) => {
          const intentDist = t.intent_distribution || {};
          const isExpanded = expandedTopic === t.topic_name;
          const topicPrompts = isExpanded ? getPromptsByTopic(t) : [];
          
          const isGap = t.competitor_mentions > 0 && t.your_mentions === 0;

          return (
            <div key={i} className={`border-b border-gray-800/50 ${isGap ? 'bg-red-500/5' : ''}`}>
              {/* Topic Header Row */}
              <div
                onClick={() => setExpandedTopic(isExpanded ? null : t.topic_name)}
                className={`grid grid-cols-12 gap-2 p-3 items-center cursor-pointer transition-all ${isExpanded ? "bg-gray-800/30" : "hover:bg-gray-800/15"}`}
              >
                <div className="col-span-3 flex items-center gap-2">
                  <ChevronDown size={14} className={`text-gray-500 shrink-0 transition-transform ${isExpanded ? "rotate-180" : ""}`} />
                  <div className="min-w-0">
                    <span className="text-white font-semibold text-sm truncate block">{t.topic_name}</span>
                    <span className="text-[10px] text-gray-600 block truncate">{t.topic_name_vi ? t.topic_name_vi + " • " : ""}{t.prompts_count} prompts</span>
                  </div>
                </div>
                <div className="col-span-1 text-center">
                  <span className={`font-bold text-sm ${t.visibility_score > 50 ? "text-emerald-400" : t.visibility_score > 20 ? "text-amber-400" : "text-red-400"}`}>
                    {t.visibility_score?.toFixed(1) || "0"}
                  </span>
                </div>
                <div className="col-span-2 flex items-center justify-center gap-3 text-xs">
                  <span className={`font-bold flex items-center gap-1 ${t.your_mentions > 0 ? "text-emerald-400" : "text-gray-600"}`} title="Thương hiệu của bạn">
                    <span className={`w-1.5 h-1.5 rounded-full ${t.your_mentions > 0 ? "bg-emerald-500" : "bg-gray-600"}`}></span> {t.your_mentions}
                  </span>
                  <span className="text-gray-600 text-[10px]">vs</span>
                  <span className={`font-bold flex items-center gap-1 ${t.competitor_mentions > 0 ? "text-red-400" : "text-gray-600"}`} title="Đối thủ">
                    <span className={`w-1.5 h-1.5 rounded-full ${t.competitor_mentions > 0 ? "bg-red-500" : "bg-gray-600"}`}></span> {t.competitor_mentions}
                  </span>
                </div>
                <div className="col-span-1 text-center text-sm text-gray-400" title="Tổng lượt tìm thật (DataForSEO) của các prompt trong chủ đề">{t.ai_volume == null ? <span className="text-gray-600 text-xs">Chưa đo</span> : t.ai_volume.toLocaleString("vi-VN")}</div>
                <div className="col-span-2 flex items-center justify-center gap-0.5 flex-wrap">
                  {Object.entries(intentDist).map(([intent, pct], j) => {
                    const iColor = intent === "transactional" ? "bg-emerald-500" : intent === "commercial" ? "bg-cyan-500" : intent === "navigational" ? "bg-amber-500" : "bg-blue-500";
                    return <div key={j} className={`h-2.5 rounded-sm ${iColor}`} style={{ width: `${Math.max(pct * 50, 5)}px` }} title={`${intent}: ${(pct * 100).toFixed(0)}%`} />;
                  })}
                </div>
                <div className="col-span-3 text-right flex justify-end gap-2 items-center">
                  {isGap ? (
                    <>
                      <span className="inline-flex items-center gap-1 text-[10px] bg-red-500/20 text-red-400 border border-red-500/50 px-2 py-1 rounded shadow-[0_0_10px_rgba(239,68,68,0.2)]">
                        <Target size={10} /> Competitor Gap
                      </span>
                      {isExpanded && <button onClick={(e) => { e.stopPropagation(); handleCreateContent(topicPrompts.length > 0 ? topicPrompts[0].prompt : t.topic_name); }} className="text-[10px] bg-red-500 hover:bg-red-600 text-white px-2 py-1 rounded transition-colors flex items-center gap-1"><Sparkles size={10} /> Viết Content</button>}
                    </>
                  ) : (t.your_mentions > 0) ? (
                    <span className="inline-flex items-center gap-1 text-[10px] bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 px-2 py-1 rounded" title="Thương hiệu có xuất hiện">
                      <Award size={10} /> Winning
                    </span>
                  ) : (
                    <span className="text-[10px] text-gray-500 px-2 py-1">Chưa có ai xuất hiện</span>
                  )}
                </div>
              </div>

              {/* Expanded Prompt Details */}
              {isExpanded && (
                <div className="bg-[#13161A]">
                  {/* Prompt sub-header */}
                  <div className="grid grid-cols-12 gap-2 px-4 py-2 text-[9px] text-gray-600 uppercase tracking-wider border-b border-gray-800/50">
                    <div className="col-span-3 pl-6">Prompt</div>
                    <div className="col-span-3">AI Response</div>
                    <div className="col-span-1 text-center">Your Brand</div>
                    <div className="col-span-1 text-center">Brands</div>
                    <div className="col-span-1 text-center">Sources</div>
                    <div className="col-span-3 text-right">Actions</div>
                  </div>

                  {topicPrompts.length === 0 ? (
                    <div className="p-6 text-center text-xs text-gray-600">
                      Không có prompts phù hợp với topic này.
                    </div>
                  ) : (
                    topicPrompts.map((p, pi) => (
                      <div key={pi} className="border-b border-gray-800/30 hover:bg-gray-800/10 transition-all">
                        <div className="grid grid-cols-12 gap-2 px-4 py-3 items-start">
                          {/* Prompt */}
                          <div className="col-span-3 pl-6">
                            <p className="text-white text-xs font-medium leading-snug">{p.prompt}</p>
                          </div>
                          {/* AI Response */}
                          <div className="col-span-3">
                            <div className="flex items-start gap-2">
                              <div className="flex gap-0.5 mt-0.5 shrink-0">
                                {p.platforms.map((plat: string, pi2: number) => {
                                  const icon = llmIcons[plat];
                                  const plColor = plat === "openai" ? "text-emerald-400" : plat === "gemini" ? "text-blue-400" : plat === "ai_overview" ? "text-red-400" : "text-purple-400";
                                  return <span key={pi2} className={`text-[10px] ${plColor}`} title={icon?.label || plat}>{icon?.icon || "●"}</span>;
                                })}
                              </div>
                              <p className="text-[11px] text-gray-400 leading-snug line-clamp-3">{p.snippet || "—"}</p>
                            </div>
                            {p.snippet && (
                              <button
                                onClick={() => togglePromptExpand(pi)}
                                className="text-[9px] text-purple-400 hover:text-purple-300 mt-1 inline-flex items-center gap-1"
                              >
                                {expandedPrompts.has(pi) ? "Thu gọn" : "Xem toàn bộ response"}
                                {expandedPrompts.has(pi) ? <ChevronUp size={8} /> : <ChevronDown size={8} />}
                              </button>
                            )}
                          </div>
                          {/* Your Brand */}
                          <div className="col-span-1 text-center">
                            {p.isCited ? (
                              <div>
                                <span className="text-[9px] text-gray-400">{p.isMentioned ? "Có nhắc tên" : aioText.unknown}</span>
                                <span className="block text-[8px] text-cyan-400 mt-0.5">Cited</span>
                              </div>
                            ) : p.isMentioned ? (
                              <span className="text-[9px] bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 px-1.5 py-0.5 rounded">Mentioned</span>
                            ) : (
                              <span className="text-[9px] text-gray-600">{aioText.unknown}</span>
                            )}
                          </div>
                          {/* Brands count */}
                          <div className="col-span-1 text-center">
                            <span className="text-white text-sm font-bold">{p.brandCount}</span>
                          </div>
                          {/* Sources count */}
                          <div className="col-span-1 text-center">
                            <span className="text-white text-sm font-bold">{p.sourceCount}</span>
                          </div>
                          {/* Actions */}
                          <div className="col-span-3 flex items-center justify-end gap-1.5">
                            <button onClick={(e) => { e.stopPropagation(); handleCreateContent(p.prompt); }} className="text-[9px] text-gray-400 border border-gray-700 px-2 py-1 rounded-md hover:bg-purple-900/40 hover:text-purple-300 hover:border-purple-500/40 transition-all flex items-center gap-1">
                              <Sparkles size={9} />Create Content
                            </button>
                            <button onClick={(e) => { e.stopPropagation(); handleFindContacts(p.prompt, p.details); }} className="text-[9px] text-gray-400 border border-gray-700 px-2 py-1 rounded-md hover:bg-cyan-900/40 hover:text-cyan-300 hover:border-cyan-500/40 transition-all flex items-center gap-1">
                              <Search size={9} />Find Contacts
                            </button>
                            <button
                              onClick={(e) => { e.stopPropagation(); handleToggleMonitor(p.prompt); }}
                              disabled={monitorLoading === p.prompt}
                              className={`text-[9px] px-2 py-1 rounded-md transition-all flex items-center gap-1 border ${
                                monitoredPrompts.has(p.prompt)
                                  ? "bg-emerald-500/15 text-emerald-400 border-emerald-500/40"
                                  : "text-gray-400 border-gray-700 hover:bg-emerald-900/30 hover:text-emerald-300 hover:border-emerald-500/40"
                              }`}
                            >
                              {monitorLoading === p.prompt ? (
                                <span className="animate-spin">⏳</span>
                              ) : monitoredPrompts.has(p.prompt) ? (
                                <><Eye size={9} />Monitoring 🟢</>
                              ) : (
                                <><Eye size={9} />Monitor</>
                              )}
                            </button>
                          </div>
                        </div>

                        {/* Expanded Full Response */}
                        {expandedPrompts.has(pi) && (
                          <div className="mx-4 mb-3 ml-10 bg-[#1A1D21] border border-gray-800 rounded-lg p-3">
                            <p className="text-[10px] text-gray-500 mb-2 font-semibold">Chi tiết theo từng Platform:</p>
                            {p.details.map((d, di) => {
                              const plColor = d.platform === "openai" ? "text-emerald-400 bg-emerald-500/10" : d.platform === "gemini" ? "text-blue-400 bg-blue-500/10" : d.platform === "ai_overview" ? "text-red-400 bg-red-500/10" : "text-purple-400 bg-purple-500/10";
                              return (
                                <div key={di} className="flex gap-3 items-start mb-2 last:mb-0">
                                  <span className={`text-[9px] px-1.5 py-0.5 rounded shrink-0 ${plColor}`}>{llmIcons[d.platform]?.label || d.platform}</span>
                                  <div className="flex-1">
                                    <p className="text-[10px] text-gray-400 leading-relaxed">{d.snippet || d.response_snippet || "Không có dữ liệu"}</p>
                                    <div className="flex gap-3 mt-1 text-[9px]">
                                      <span>{signal(d, d.is_mentioned)}</span>
                                      <span>{signal(d, d.is_cited)}</span>
                                      {d.citation_position && <span className="text-amber-400">Position #{d.citation_position}</span>}
                                    </div>
                                  </div>
                                </div>
                              );
                            })}
                          </div>
                        )}
                      </div>
                    ))
                  )}
                </div>
              )}
            </div>
          );
        })}
        </div>
       </div>
      </div>

      {/* ═══ Content Brief Modal ═══ */}
      {briefModal && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-50 p-4">
          <div className="bg-[#1A1D21] border border-gray-700 rounded-2xl w-full max-w-2xl shadow-2xl overflow-hidden animate-fade-in">
            <div className="flex items-center justify-between p-4 border-b border-gray-800">
              <h3 className="text-white font-bold flex items-center gap-2"><Sparkles className="text-purple-400" size={16} /> Content Brief (GEO-Optimized)</h3>
              <button onClick={() => setBriefModal(null)} className="text-gray-500 hover:text-white p-1 rounded-md transition-colors"><X size={18} /></button>
            </div>
            <div className="p-4 max-h-[70vh] overflow-y-auto">
              {briefModal.loading ? (
                <div className="flex flex-col items-center justify-center py-12 gap-3">
                  <div className="animate-spin rounded-full h-8 w-8 border-t-2 border-purple-500 border-r-2 border-transparent" />
                  <p className="text-sm text-gray-400">Đang tạo Content Brief bằng Gemini AI...</p>
                  <p className="text-xs text-gray-600">Keyword: &quot;{briefModal.prompt}&quot;</p>
                </div>
              ) : (
                <div className="prose prose-invert prose-sm max-w-none">
                  <div className="bg-purple-500/5 border border-purple-500/20 rounded-lg p-3 mb-4">
                    <p className="text-[10px] text-purple-400 font-semibold mb-1">🎯 Target Keyword</p>
                    <p className="text-white text-sm font-medium">{briefModal.prompt}</p>
                  </div>
                  <div className="text-gray-300 text-sm leading-relaxed whitespace-pre-wrap">{briefModal.brief}</div>
                </div>
              )}
            </div>
            {!briefModal.loading && (
              <div className="p-3 border-t border-gray-800 bg-[#141618] flex justify-between items-center">
                <button onClick={() => { navigator.clipboard.writeText(briefModal.brief); }} className="text-xs text-gray-400 hover:text-white border border-gray-700 px-3 py-1.5 rounded-lg transition-all flex items-center gap-1">📋 Copy Brief</button>
                <button onClick={() => setBriefModal(null)} className="bg-purple-500 hover:bg-purple-400 text-white font-bold py-2 px-6 rounded-lg transition-all text-sm">Đóng</button>
              </div>
            )}
          </div>
        </div>
      )}

      {/* ═══ Find Contacts Modal ═══ */}
      {contactsModal && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-50 p-4">
          <div className="bg-[#1A1D21] border border-gray-700 rounded-2xl w-full max-w-lg shadow-2xl overflow-hidden animate-fade-in">
            <div className="flex items-center justify-between p-4 border-b border-gray-800">
              <h3 className="text-white font-bold flex items-center gap-2"><Search className="text-cyan-400" size={16} /> Contact Info — {contactsModal.domain}</h3>
              <button onClick={() => setContactsModal(null)} className="text-gray-500 hover:text-white p-1 rounded-md transition-colors"><X size={18} /></button>
            </div>
            <div className="p-4">
              {contactsModal.loading ? (
                <div className="flex flex-col items-center justify-center py-12 gap-3">
                  <div className="animate-spin rounded-full h-8 w-8 border-t-2 border-cyan-500 border-r-2 border-transparent" />
                  <p className="text-sm text-gray-400">Đang quét website {contactsModal.domain}...</p>
                  <p className="text-xs text-gray-600">Kiểm tra trang chủ, liên hệ, giới thiệu...</p>
                </div>
              ) : contactsModal.data?.error ? (
                <div className="text-center py-8">
                  <p className="text-amber-400 text-sm">{contactsModal.data.error}</p>
                </div>
              ) : (
                <div className="space-y-4">
                  {/* Emails */}
                  <div>
                    <h4 className="text-xs text-gray-500 uppercase tracking-wider font-semibold mb-2 flex items-center gap-1.5">📧 Email ({contactsModal.data?.emails?.length || 0})</h4>
                    {((contactsModal.data?.emails?.length ?? 0) > 0) ? (
                      <div className="space-y-1.5">
                        {contactsModal.data?.emails.map((email: string, i: number) => (
                          <div key={i} className="flex items-center justify-between bg-[#111315] border border-gray-800 rounded-lg px-3 py-2">
                            <span className="text-sm text-cyan-400 font-mono">{email}</span>
                            <button onClick={() => navigator.clipboard.writeText(email)} className="text-[9px] text-gray-500 hover:text-white border border-gray-700 px-2 py-0.5 rounded">Copy</button>
                          </div>
                        ))}
                      </div>
                    ) : <p className="text-xs text-gray-600 pl-1">Không tìm thấy email.</p>}
                  </div>
                  {/* Phones */}
                  <div>
                    <h4 className="text-xs text-gray-500 uppercase tracking-wider font-semibold mb-2 flex items-center gap-1.5">📞 Điện thoại ({contactsModal.data?.phones?.length || 0})</h4>
                    {((contactsModal.data?.phones?.length ?? 0) > 0) ? (
                      <div className="space-y-1.5">
                        {contactsModal.data?.phones.map((phone: string, i: number) => (
                          <div key={i} className="flex items-center justify-between bg-[#111315] border border-gray-800 rounded-lg px-3 py-2">
                            <span className="text-sm text-emerald-400 font-mono">{phone}</span>
                            <button onClick={() => navigator.clipboard.writeText(phone)} className="text-[9px] text-gray-500 hover:text-white border border-gray-700 px-2 py-0.5 rounded">Copy</button>
                          </div>
                        ))}
                      </div>
                    ) : <p className="text-xs text-gray-600 pl-1">Không tìm thấy số điện thoại.</p>}
                  </div>
                  {/* Social Links */}
                  <div>
                    <h4 className="text-xs text-gray-500 uppercase tracking-wider font-semibold mb-2 flex items-center gap-1.5">🌐 Social ({Object.keys(contactsModal.data?.social_links || {}).length})</h4>
                    {Object.keys(contactsModal.data?.social_links || {}).length > 0 ? (
                      <div className="space-y-1.5">
                        {Object.entries(contactsModal.data?.social_links || {}).map(([platform, url]) => (
                          <a key={platform} href={url} target="_blank" rel="noopener noreferrer" className="flex items-center gap-2 bg-[#111315] border border-gray-800 rounded-lg px-3 py-2 hover:border-gray-600 transition-all">
                            <span className="text-xs text-gray-400 uppercase font-semibold w-16">{platform}</span>
                            <span className="text-xs text-blue-400 truncate">{url}</span>
                            <ExternalLink size={10} className="text-gray-600 shrink-0 ml-auto" />
                          </a>
                        ))}
                      </div>
                    ) : <p className="text-xs text-gray-600 pl-1">Không tìm thấy social links.</p>}
                  </div>
                  <p className="text-[10px] text-gray-600 text-center pt-2">Đã quét {contactsModal.data?.pages_checked || 0} trang trên {contactsModal.domain}</p>
                </div>
              )}
            </div>
            <div className="p-3 border-t border-gray-800 bg-[#141618] flex justify-end">
              <button onClick={() => setContactsModal(null)} className="bg-cyan-500 hover:bg-cyan-400 text-white font-bold py-2 px-6 rounded-lg transition-all text-sm">Đóng</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// ══════════════════════════════════════════════════════════════════════
//  TAB 3: GEO URL AUDIT (Phase 2)
// ══════════════════════════════════════════════════════════════════════

interface GEOAuditResponse {
  status: "available" | "partial" | "unavailable";
  source_status: "observed" | "unavailable";
  advice_status: "available" | "unavailable";
  readiness_score: number | null;
  url_details: { url: string; title: string; h1_count: number; schema_count: number; };
  checklist: { criteria: string; status: string; score: number; feedback: string; }[];
  action_plan: string[];
  error?: string;
}

function AnalysisTab({ workspaceId = 1 }: { workspaceId?: number }) {
  const router = useRouter();
  const [url, setUrl] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<GEOAuditResponse | null>(null);
  const [isFixing, setIsFixing] = useState(false);

  const handleAudit = async () => {
    if (!url.trim()) return;
    setLoading(true); setError(null); setResult(null);
    try {
      const res = await fetch(`${API_BASE}/api/v1/geo/audit-readiness`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: url.trim() }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "URL Audit thất bại");
      setResult(data);
    } catch (e: unknown) { setError(e instanceof Error ? e.message : "Đã xảy ra lỗi hệ thống"); }
    finally { setLoading(false); }
  };

  const handleAutoFix = async () => {
    if (!result?.url_details?.url || result.advice_status !== "available" || !result.action_plan?.length) return;
    setIsFixing(true);
    try {
      const res = await fetch(`${API_BASE}/api/v1/geo/audit-to-content`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          workspace_id: workspaceId,
          url: result.url_details.url,
          action_plan: result.action_plan,
          title: `[GEO AutoFix] ${result.url_details.title || "Untitled"}`
        })
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Chuyển tiếp thất bại");
      router.push(`/content-engine?id=${data.article_id}`);
    } catch (e) {
      alert(`Lỗi: ${errorMessage(e, "Lỗi kết nối đến server")}`);
    } finally {
      setIsFixing(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Search Bar */}
      <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-6">
        <h3 className="text-white font-bold text-sm flex items-center gap-2 mb-4"><Search size={14} className="text-pink-400" /> Nhập URL để phân tích mức độ tối ưu AI (GEO)</h3>
        <div className="flex flex-col md:flex-row items-center gap-3">
          <input value={url} onChange={e => setUrl(e.target.value)} placeholder="https://example.com/bai-viet-blog-cua-toi"
            className="flex-1 w-full bg-[#111315] border border-gray-700 rounded-lg px-4 py-3 text-white text-sm placeholder:text-gray-600 focus:border-pink-500/50 focus:outline-none" />
          <button onClick={handleAudit} disabled={loading || !url.trim()}
            className="w-full md:w-auto shrink-0 bg-pink-500 hover:bg-pink-400 disabled:bg-gray-700 disabled:text-gray-500 text-white font-bold py-3 px-6 rounded-lg transition-all flex items-center justify-center gap-2">
            {loading ? <><Loader2 size={16} className="animate-spin" />Đang quét...</> : <><Brain size={16} />Audit Readiness</>}
          </button>
        </div>
        <p className="text-[10px] text-gray-500 mt-3">Hệ thống sẽ fetch nội dung URL và dùng Gemini để chấm điểm 5 tiêu chí: Featured Snippets, Headings, E-E-A-T, Freshness & Schema.</p>
      </div>

      {error && (
        <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-4 flex items-start gap-3">
          <AlertCircle className="text-red-400 shrink-0" size={18} /><p className="text-red-400 text-sm">{error}</p>
        </div>
      )}

      {loading && (
        <div className="flex flex-col items-center py-20 gap-4">
          <div className="relative"><div className="w-16 h-16 border-4 border-gray-700 rounded-full" />
            <div className="absolute inset-0 w-16 h-16 border-4 border-pink-500 border-t-transparent rounded-full animate-spin" /></div>
          <p className="text-gray-400 text-sm">Đang fetch HTML và phân tích bằng Gemini AI...</p>
        </div>
      )}

      {result && !loading && (result.status !== "available" || result.advice_status !== "available" || result.readiness_score === null || result.error) && (
        <div role="status" className="bg-red-500/10 border border-red-500/30 rounded-xl p-4 text-red-400 text-sm">
          {result.source_status === "unavailable"
            ? "Không thể thu thập trang. Chưa có điểm hoặc checklist tư vấn."
            : "Đã thu thập trang nhưng tư vấn AI chưa khả dụng. Chưa có điểm hoặc checklist tư vấn."}
        </div>
      )}

      {result && !loading && result.status === "available" && result.advice_status === "available" && !result.error && result.readiness_score !== null && (
        <div className="animate-fade-in grid grid-cols-1 lg:grid-cols-[300px_1fr] gap-6">
          {/* Overview Score Sidebar */}
          <div className="space-y-5">
            <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-6 flex flex-col items-center">
              <div className="relative w-32 h-32 mb-4">
                <svg className="w-full h-full -rotate-90" viewBox="0 0 128 128">
                  <circle cx="64" cy="64" r="56" fill="none" stroke="#2d3748" strokeWidth="8" />
                  <circle cx="64" cy="64" r="56" fill="none" strokeWidth="8" strokeLinecap="round" 
                    strokeDasharray={`${(result.readiness_score / 100) * 351.8} 351.8`} 
                    className={`stroke-current ${result.readiness_score >= 80 ? "text-emerald-500" : result.readiness_score >= 50 ? "text-amber-500" : "text-red-500"}`} />
                </svg>
                <div className="absolute inset-0 flex flex-col items-center justify-center">
                  <span className={`text-4xl font-bold ${result.readiness_score >= 80 ? "text-emerald-400" : result.readiness_score >= 50 ? "text-amber-400" : "text-red-400"}`}>{result.readiness_score}</span>
                </div>
              </div>
              <h3 className="text-white font-bold text-center text-lg mb-1">GEO Readiness</h3>
              <p className="text-xs text-gray-400 text-center">Score / 100</p>
            </div>

            <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
              <h3 className="text-white font-bold text-sm mb-3">Page Insights</h3>
              <div className="space-y-2 text-xs">
                <div className="flex justify-between items-center"><span className="text-gray-500">H1 Detected</span><span className="text-white font-bold">{result.url_details?.h1_count}</span></div>
                <div className="flex justify-between items-center"><span className="text-gray-500">Schemas</span><span className="text-white font-bold">{result.url_details?.schema_count}</span></div>
                <div className="flex justify-between items-center"><span className="text-gray-500">Title Length</span><span className="text-white font-bold">{result.url_details?.title.length} chars</span></div>
              </div>
            </div>
          </div>

          {/* Checklist & Action Plan */}
          <div className="space-y-6">
            <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
              <div className="px-5 py-4 border-b border-gray-800 flex justify-between items-center">
                <h3 className="text-white font-bold flex items-center gap-2"><CheckCircle2 className="text-pink-400" size={16} /> Technical Checklist</h3>
              </div>
              <div className="divide-y divide-gray-800/50">
                {(result.checklist || []).map((c, i) => (
                  <div key={i} className="p-5 flex gap-4 items-start hover:bg-gray-800/10 transition-colors">
                    <div className="shrink-0 mt-0.5">
                      {c.status === "passed" ? <CheckCircle2 className="text-emerald-400" size={20} /> : 
                       c.status === "warning" ? <AlertCircle className="text-amber-400" size={20} /> : 
                       <X className="text-red-400 bg-red-400/10 rounded-full p-1" size={20} />}
                    </div>
                    <div className="flex-1">
                      <div className="flex justify-between items-start mb-1">
                        <span className="text-white font-semibold text-sm">{c.criteria}</span>
                        <span className={`text-xs font-bold ${c.score >= 80 ? 'text-emerald-400' : c.score >= 50 ? 'text-amber-400' : 'text-red-400'}`}>{c.score}/100</span>
                      </div>
                      <p className="text-sm text-gray-400 leading-relaxed">{c.feedback}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {result.action_plan && result.action_plan.length > 0 && (
              <div className="bg-pink-500/5 border border-pink-500/20 rounded-xl p-5">
                <h3 className="text-pink-400 font-bold flex items-center gap-2 mb-3"><Target size={16} /> Khuyến nghị Hành động</h3>
                <ul className="space-y-2 mb-4">
                  {result.action_plan.map((action, i) => (
                    <li key={i} className="text-sm text-gray-300 flex gap-2 items-start"><span className="text-pink-500">→</span><span>{action}</span></li>
                  ))}
                </ul>
                <button 
                  onClick={handleAutoFix}
                  disabled={isFixing}
                  className="w-full bg-pink-500 hover:bg-pink-400 disabled:bg-gray-700 text-white font-bold py-2.5 rounded-lg flex items-center justify-center gap-2 transition-all shadow-[0_0_15px_rgba(236,72,153,0.3)]"
                >
                  {isFixing ? <><Loader2 size={16} className="animate-spin" /> Đang chuẩn bị bài viết...</> : <><Wand2 size={16} /> Auto-Fix with Content AI</>}
                </button>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

// ══════════════════════════════════════════════════════════════════════
//  TAB 4: ADS INTELLIGENCE DASHBOARD
// ══════════════════════════════════════════════════════════════════════

function AdsIntelligenceTab({ workspaceId }: { workspaceId: number }) {
  const [data, setData] = useState<AdsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [expandedAd, setExpandedAd] = useState<number | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetch(`${API_BASE}/api/v1/geo/visibility/ads-intelligence?workspace_id=${workspaceId}`, { signal: controller.signal })
      .then(r => r.json())
      .then(d => { if (!controller.signal.aborted) setData(d); })
      .catch(() => { if (!controller.signal.aborted) setData(null); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [workspaceId]);

  if (loading) return <div className="space-y-3">{[...Array(4)].map((_, i) => <div key={i} className="animate-pulse bg-gray-800 rounded-lg h-20 w-full" />)}</div>;

  if (!data || data.total_ad_keywords === 0) {
    return (
      <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-12 text-center">
        <Megaphone size={48} className="mx-auto mb-4 text-gray-700" />
        <h3 className="text-white font-bold mb-2">Chưa có dữ liệu Ads</h3>
        <p className="text-sm text-gray-500">Chạy quét đối thủ từ module Keyword Intelligence để thu thập dữ liệu quảng cáo.</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Overview Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {[
          { label: "Total Ad Keywords", value: data.total_ad_keywords.toLocaleString(), icon: <Hash size={16} />, color: "text-amber-400", bg: "bg-amber-500/10" },
          { label: "Avg CPC", value: `$${data.avg_cpc}`, icon: <DollarSign size={16} />, color: "text-emerald-400", bg: "bg-emerald-500/10" },
          { label: "Est. Total Spend", value: `$${data.total_estimated_spend.toLocaleString()}`, icon: <TrendingUp size={16} />, color: "text-purple-400", bg: "bg-purple-500/10" },
          { label: "Scan Sessions", value: data.scan_timeline?.length || 0, icon: <Calendar size={16} />, color: "text-cyan-400", bg: "bg-cyan-500/10" },
        ].map((s, i) => (
          <div key={i} className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
            <div className="flex items-center gap-2 mb-2">
              <div className={`w-8 h-8 rounded-lg ${s.bg} flex items-center justify-center ${s.color}`}>{s.icon}</div>
            </div>
            <p className={`text-2xl font-bold ${s.color}`}>{s.value}</p>
            <p className="text-[10px] text-gray-500 mt-1">{s.label}</p>
          </div>
        ))}
      </div>

      {/* Spend Timeline Chart */}
      {data.scan_timeline && data.scan_timeline.length > 0 && (
        <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
          <h3 className="text-white font-bold text-sm flex items-center gap-2 mb-4">
            <BarChart3 size={14} className="text-amber-400" /> Lịch sử Quét Ads theo Session
          </h3>
          <ResponsiveContainer width="100%" height={200}>
            <AreaChart data={data.scan_timeline}>
              <CartesianGrid strokeDasharray="3 3" stroke="#2d3748" />
              <XAxis dataKey="date" tick={{ fill: "#6b7280", fontSize: 10 }} tickFormatter={(v: string) => v ? new Date(v).toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit" }) : ""} />
              <YAxis tick={{ fill: "#6b7280", fontSize: 10 }} />
              <Tooltip contentStyle={{ backgroundColor: "#1A1D21", border: "1px solid #374151", borderRadius: 12, fontSize: 12 }} />
              <Area type="monotone" dataKey="keyword_count" stroke="#f59e0b" fill="#f59e0b" fillOpacity={0.15} strokeWidth={2} name="Keywords" />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Ad Keywords Table */}
      <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
        <div className="flex items-center justify-between p-4 border-b border-gray-800">
          <h3 className="text-white font-bold text-sm flex items-center gap-2"><Megaphone size={14} className="text-amber-400" /> Chi tiết Keyword Ads ({data.keywords.length})</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-gray-500 border-b border-gray-800 text-[10px] uppercase tracking-wider">
                <th className="p-3 text-left">Keyword</th>
                <th className="p-3 text-left">Competitor</th>
                <th className="p-3 text-center">Position</th>
                <th className="p-3 text-center">Volume</th>
                <th className="p-3 text-center">CPC</th>
                <th className="p-3 text-center">Intent</th>
                <th className="p-3 text-right">Ad Copy</th>
              </tr>
            </thead>
            <tbody>
              {data.keywords.map((kw, i) => (
                <React.Fragment key={i}>
                  <tr className="border-b border-gray-800/50 hover:bg-gray-800/20 cursor-pointer" onClick={() => setExpandedAd(expandedAd === i ? null : i)}>
                    <td className="p-3 text-white font-medium max-w-[200px] truncate" title={kw.keyword}>{kw.keyword}</td>
                    <td className="p-3 text-gray-400 text-[10px] max-w-[120px] truncate" title={kw.competitor_domain}>{kw.competitor_domain}</td>
                    <td className="p-3 text-center">
                      <span className={`font-bold ${kw.ad_position <= 3 ? "text-amber-400" : "text-gray-400"}`}>#{kw.ad_position}</span>
                    </td>
                    <td className="p-3 text-center">
                      {(kw.search_volume ?? 0) > 0
                        ? <span className="text-cyan-400 font-bold">{kw.search_volume?.toLocaleString()}</span>
                        : <span className="text-gray-600">N/A</span>}
                    </td>
                    <td className="p-3 text-center">
                      {kw.cpc
                        ? <span className="text-emerald-400 font-bold">${kw.cpc.toFixed(2)}</span>
                        : <span className="text-gray-600">—</span>}
                    </td>
                    <td className="p-3 text-center">
                      {kw.search_intent ? (
                        <span className={`text-[9px] px-1.5 py-0.5 rounded ${
                          kw.search_intent === "commercial" ? "bg-cyan-500/10 text-cyan-400" :
                          kw.search_intent === "transactional" ? "bg-emerald-500/10 text-emerald-400" :
                          kw.search_intent === "navigational" ? "bg-amber-500/10 text-amber-400" :
                          "bg-blue-500/10 text-blue-400"
                        }`}>{kw.search_intent}</span>
                      ) : <span className="text-gray-600">—</span>}
                    </td>
                    <td className="p-3 text-right">
                      {kw.title ? (
                        <button className="text-[9px] text-amber-400 border border-amber-500/30 px-2 py-0.5 rounded hover:bg-amber-500/10 transition-all flex items-center gap-1 ml-auto">
                          <Eye size={9} /> {expandedAd === i ? "Ẩn" : "Xem"}
                        </button>
                      ) : <span className="text-gray-600 text-[10px]">—</span>}
                    </td>
                  </tr>
                  {/* Expanded Ad Copy */}
                  {expandedAd === i && kw.title && (
                    <tr>
                      <td colSpan={7} className="p-0">
                        <div className="mx-4 mb-3 bg-amber-500/5 border border-amber-500/20 rounded-lg p-4">
                          <p className="text-[10px] text-amber-400 font-semibold mb-2 flex items-center gap-1"><Megaphone size={10} /> Ad Copy Preview</p>
                          <p className="text-white font-bold text-sm mb-1">{kw.title}</p>
                          <p className="text-gray-400 text-xs leading-relaxed mb-2">{kw.description || "Không có mô tả"}</p>
                          {kw.landing_url && (
                            <a href={kw.landing_url} target="_blank" rel="noopener noreferrer" className="text-[10px] text-emerald-400 flex items-center gap-1 hover:underline">
                              <ExternalLink size={9} /> {kw.landing_url}
                            </a>
                          )}
                        </div>
                      </td>
                    </tr>
                  )}
                </React.Fragment>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
