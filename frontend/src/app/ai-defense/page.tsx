"use client";

import React, { useState, useEffect, useCallback, useMemo, useRef } from "react";
import {
 Shield, TrendingDown, Eye, AlertTriangle, Zap,
 CheckCircle, XCircle, Target, ArrowRight, BarChart3,
 Brain, Globe, Star, FileCode, RefreshCw, Search,
 ExternalLink, Award, Sparkles, Info, Users,
 Loader2, Plus, ChevronDown, ChevronRight, Copy, List, Columns,
} from "lucide-react";

import { useWorkspaceContextSync } from "@/hooks/useWorkspaceContextSync";
import { WorkspaceSwitcher } from "@/components/WorkspaceSwitcher";
import { AIPolicyBlock } from "@/components/knowledge/AIPolicyBlock";
import { MetricLegend } from "@/components/MetricLegend";
import { glossaryTitle } from "@/lib/metric-glossary";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

// Each load owns its completion state; cleanup blocks stale responses after refresh/unmount.
function useDefenseLoad(load: (signal: AbortSignal) => Promise<void>) {
 const [request, setRequest] = useState(0);
 const [completed, setCompleted] = useState(-1);
 const refresh = useCallback(() => setRequest(value => value + 1), []);
 useEffect(() => {
   const controller = new AbortController();
   void load(controller.signal).finally(() => {
     if (!controller.signal.aborted) setCompleted(request);
   });
   return () => controller.abort();
 }, [load, request]);
 return { loading: completed !== request, refresh };
}

type Tab = "impact" | "citation" | "zeroclick" | "entity" | "geo_attack" | "geo_score";
type Workspace = { id: number; name: string; site_url?: string };

type ImpactReference = { url?: string; domain?: string };
type CitationChecklist = { check: string; label: string; passed: boolean; weight: number; fix_action?: string | null };
type CitationResult = { id: number; url: string; keyword?: string | null; page_title?: string | null; citation_readiness_score?: number; has_direct_answer?: boolean; has_faq_schema?: boolean; has_definition_box?: boolean; has_authoritative_sources?: boolean; has_eeat_signals?: boolean; has_table_data?: boolean; has_list_format?: boolean; has_recent_update?: boolean; currently_cited?: boolean; cited_competitors?: string[] | null; auto_fix_applied?: boolean; checklist?: CitationChecklist[]; total_passed?: number; total_checks?: number; gemini_analysis?: string | null };
type ZeroClickKeyword = { id: number; keyword: string; search_volume?: number; intent_type?: string | null; has_ai_overview?: boolean; has_featured_snippet?: boolean; has_knowledge_panel?: boolean; has_paa?: boolean; data_source?: string; ai_estimated?: boolean; zero_click_risk?: string | null; estimated_ctr?: number; recommended_action?: string | null; pivot_suggestion?: string | null; opportunity_score?: number };
type ImpactResult = { id: number; keyword: string; url?: string | null; impressions?: number; clicks?: number; ctr_current?: number; ctr_previous?: number; ctr_drop_pct?: number; position?: number | null; has_ai_overview?: boolean; data_source?: string; is_brand_cited?: boolean; ai_overview_references?: ImpactReference[]; ai_overview_source_count?: number; traffic_lost_estimate?: number; severity?: string };


type OrganicConversions = { sessions?: number; conversions?: number; conversion_rate?: number; revenue: number };
type EntityRecord = { id: number; entity_name: string; authority_score: number };
type EntityCheck = { entity_id: number; error?: string; authority_score?: number; mentions?: Record<string, number>; signals?: Record<string, boolean>; recommendations?: { priority: string; action: string; impact: string }[] };
type CitationSignal = { domain: string; aio_score?: number; reason: string; key_signals: string[] };
type OptimizeResult = { keyword?: string; status?: string; error_message?: string; gap_checklist?: { topic?: string; has_it?: boolean; missing?: boolean; recommendation?: string; priority?: string }[]; missing_entities?: string[]; missing_h2_topics?: string[]; schema_suggestions?: string[]; faq_suggestions?: (string | { q?: string; a?: string })[]; improvement_plan?: string };
type GeoEngine = { engine: string; name: string; icon: string; status?: string; coverage_pct?: number | null; cited?: number | null; total: number; note?: string; checked?: boolean; state?: string; citation_position?: number | null; answer_snippet?: string; citation_url?: string };
type GeoSummary = { has_data?: boolean; geo_score?: number | null; geo_score_change?: number | null; visibility_score?: number | null; total_keywords?: number; scanned_at?: string | null; engines?: GeoEngine[] };
type GeoMatrix = { engines?: GeoEngine[]; rows?: { keyword: string; color?: string; cells?: Record<string, { state: string; url?: string; position?: number | null }> }[] };
type GeoKeywordDetail = { search_volume: number; engines: GeoEngine[] };

const tab_cfg: Record<Tab, { label: string; icon: React.ReactNode; color: string }> = {
 impact: { label: "AI Overview Impact", icon: <TrendingDown size={14} />, color: "red" },
 citation: { label: "Citation Optimizer", icon: <Sparkles size={14} />, color: "violet" },
 zeroclick: { label: "Zero-Click Strategy", icon: <Target size={14} />, color: "cyan" },
 entity: { label: "Entity Authority", icon: <Award size={14} />, color: "amber" },
 geo_attack: { label: "GEO Tấn Công 🚀", icon: <Brain size={14} />, color: "emerald" },
 geo_score: { label: "🌐 GEO Score", icon: <Globe size={14} />, color: "blue" },
};

export default function AIDefensePage() {
 const [activeTab, setActiveTab] = useState<Tab>("impact");
 const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
 const [selectedWs, setSelectedWs] = useState<number>(1);
 useWorkspaceContextSync(workspaces, selectedWs, setSelectedWs);

 useEffect(() => {
 fetch(`${API}/api/v1/workspaces`)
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
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-red-500 to-violet-600 flex items-center justify-center"><Shield size={20} className="text-white" /></div>
 AI Overview Defense
 <span className="text-xs bg-red-500/10 text-red-400 border border-red-500/30 px-2 py-0.5 rounded-full">Module 11</span>
 </h1>
 <p className="text-gray-500 mt-1 text-sm">Phát hiện &amp; phòng thủ traffic loss từ AI Overviews — Vấn đề mới nhất 2026</p>
 </div>

 {/* Workspace Selector */}
 <WorkspaceSwitcher value={selectedWs} onChange={setSelectedWs} />
 </div>

 {/* SEO Intelligence OS — active AI-search policies (adapter) */}
 <AIPolicyBlock />

 {/* Tabs */}
 <div className="flex gap-2 mb-5 overflow-x-auto pb-2 scrollbar-hide">
 {(Object.keys(tab_cfg) as Tab[]).map(key => {
 const t = tab_cfg[key];
 const active = activeTab === key;
 const colors: Record<string, string> = {
 red: active ? "bg-red-500/15 text-red-400 border-red-500/30 shadow-red-500/5" : "",
 violet: active ? "bg-violet-500/15 text-violet-400 border-violet-500/30 shadow-violet-500/5" : "",
 cyan: active ? "bg-cyan-500/15 text-cyan-400 border-cyan-500/30 shadow-cyan-500/5" : "",
 amber: active ? "bg-amber-500/15 text-amber-400 border-amber-500/30 shadow-amber-500/5" : "",
 emerald: active ? "bg-emerald-500/15 text-emerald-400 border-emerald-500/30 shadow-emerald-500/5" : "",
 blue: active ? "bg-blue-500/15 text-blue-400 border-blue-500/30 shadow-blue-500/5" : "",
 };
 return (
 <button key={key} onClick={() => setActiveTab(key)}
 className={`px-4 py-2.5 rounded-xl text-xs font-semibold flex items-center gap-2 whitespace-nowrap shrink-0 transition-all border ${active ? `${colors[t.color]} shadow-lg` : "bg-[#1A1D21] text-gray-500 border-gray-800 hover:border-gray-700"}`}>
 {t.icon}{t.label}
 </button>
 );
 })}
 </div>

 {activeTab === "impact" && <ImpactTab key={selectedWs} workspaceId={selectedWs} />}
 {activeTab === "citation" && <CitationTab key={selectedWs} workspaceId={selectedWs} />}
 {activeTab === "zeroclick" && <ZeroClickTab key={selectedWs} workspaceId={selectedWs} />}
 {activeTab === "entity" && <EntityTab key={selectedWs} workspaceId={selectedWs} />}
 {activeTab === "geo_attack" && <GeoAttackTab key={selectedWs} workspaceId={selectedWs} />}
 {activeTab === "geo_score" && <GeoScoreTab key={selectedWs} workspaceId={selectedWs} />}
 </div>
 );
}


/* ════════════════════════════════════════════════════════════
 Loading Skeleton
 ════════════════════════════════════════════════════════════ */

function Skeleton({ className = "" }: { className?: string }) {
 return <div className={`animate-pulse bg-gray-800 rounded-lg ${className}`} />;
}

function ScanButton({ onClick, loading, label }: { onClick: () => void; loading: boolean; label: string }) {
 return (
 <button onClick={onClick} disabled={loading}
 className="text-[10px] bg-red-500/10 text-red-400 border border-red-500/30 px-3 py-1.5 rounded-lg flex items-center gap-1 hover:bg-red-500/20 disabled:opacity-50 disabled:cursor-not-allowed transition-all">
 {loading ? <Loader2 size={9} className="animate-spin" /> : <RefreshCw size={9} />}
 {loading ? "Đang scan..." : label}
 </button>
 );
}


/* ════════════════════════════════════════════════════════════
 11A — AI Overview Impact Detector
 ════════════════════════════════════════════════════════════ */

function ImpactTab({ workspaceId }: { workspaceId: number }) {
 const [data, setData] = useState<ImpactResult[]>([]);
 const [scanning, setScanning] = useState(false);
 const [usingMock, setUsingMock] = useState(false);
 const [gscConnected, setGscConnected] = useState<boolean | null>(null);

 useEffect(() => {
   fetch(`${API}/api/v1/gsc-command/oauth/status?workspace_id=${workspaceId}`)
     .then(r => r.json())
     .then(d => setGscConnected(d.connected === true))
     .catch((err) => { console.error("GSC check failed:", err); setGscConnected(false); });
 }, [workspaceId]);

 const load = useCallback((signal: AbortSignal) => {
 return fetch(`${API}/api/v1/ai-defense/impact/results?workspace_id=${workspaceId}`, { signal })
 .then(r => r.json())
 .then(value => { if (!signal.aborted) setData(value); })
 .catch((err) => { if (signal.aborted) return; console.error("Defense data load failed:", err); setData([]); });
 }, [workspaceId]);

 const { loading, refresh: fetchResults } = useDefenseLoad(load);

 const handleScan = async () => {
 setScanning(true);
 try {
 const resp = await fetch(`${API}/api/v1/ai-defense/impact/analyze`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ workspace_id: workspaceId, date_range_days: 28, min_impressions: 50 }),
 });
 const result = await resp.json();
 setUsingMock(result.using_mock_data === true);
 if (result.error) alert(result.error);
 fetchResults();
 } catch (err) { console.error("AI Defense action failed:", err); }
 setScanning(false);
 };

 if (loading) return <div className="space-y-3">{[...Array(3)].map((_, i) => <Skeleton key={i} className="h-16 w-full" />)}</div>;

 const results = Array.isArray(data) ? data : [];
 const ai_count = results.filter((r) => r.has_ai_overview).length;
 const ctr_drop_count = results.filter((r) => (r.ctr_drop_pct || 0) < -2).length;
 const total_lost = results.reduce((s: number, r) => s + (r.traffic_lost_estimate || 0), 0);

 return (
 <div className="space-y-5">
 {/* Alert Banner */}
 {ai_count > 0 && (
 <div className="rounded-xl p-4 bg-red-500/5 border border-red-500/20">
 <div className="flex items-center gap-3">
 <AlertTriangle size={18} className="text-red-400" />
 <div>
 <p className="text-white font-bold text-sm">⚠️ Phát hiện {ai_count} keywords mất traffic do AI Overviews</p>
 <p className="text-[10px] text-gray-500 mt-0.5">Ước tính mất ~{total_lost.toLocaleString()} clicks/tháng • Chạy AI Defense Scan để cập nhật</p>
 </div>
 </div>
 </div>
 )}

 {/* Data Source Indicator */}
 <div className="flex items-center gap-4 bg-[#1A1D21] border border-gray-800 rounded-xl px-4 py-2 text-xs flex-wrap">
 <div className="flex items-center gap-2">
   <span className="text-gray-400">GSC:</span>
   {gscConnected === null ? (
     <span className="px-1.5 py-0.5 rounded bg-gray-500/10 text-gray-400 font-semibold border border-gray-500/20">Đang kiểm tra...</span>
   ) : gscConnected ? (
     <span className="px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-400 font-semibold border border-emerald-500/20">✓ Đã kết nối</span>
   ) : (
     <span className="px-1.5 py-0.5 rounded bg-red-500/10 text-red-400 font-semibold border border-red-500/20">✗ Chưa kết nối</span>
   )}
 </div>
 <div className="flex items-center gap-2">
   <span className="text-gray-400">Nguồn dữ liệu:</span>
   {results.some((r) => r.data_source === "dataforseo") ? (
     <span className="px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-400 font-semibold border border-emerald-500/20">DataForSEO (Real SERP)</span>
   ) : usingMock ? (
     <span className="px-1.5 py-0.5 rounded bg-blue-500/10 text-blue-400 font-semibold border border-blue-500/20">Demo Data</span>
   ) : results.length > 0 ? (
     <span className="px-1.5 py-0.5 rounded bg-amber-500/10 text-amber-400 font-semibold border border-amber-500/20">GSC + Gemini AI</span>
   ) : (
     <span className="px-1.5 py-0.5 rounded bg-gray-500/10 text-gray-500 font-semibold border border-gray-500/20">Chưa scan</span>
   )}
 </div>
 <div className="text-[10px] text-gray-600">
   {!gscConnected && "Kết nối GSC tại Settings → Workspaces. "}
   Cấu hình DataForSEO để xem brand domains được cite trong AI Overview.
 </div>
 </div>

 {/* Stats */}
 <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
 {[
 { label: "Keywords Analyzed", value: results.length.toString(), color: "white" },
 { label: "AI Overview Detected", value: ai_count.toString(), color: "red" },
 { label: "CTR Drop > 2%", value: ctr_drop_count.toString(), color: "amber" },
 { label: "Traffic Lost/mo", value: total_lost.toLocaleString(), color: "red" },
 { label: "Revenue Impact", value: `$${Math.round(total_lost * 0.5).toLocaleString()}`, color: "violet" },
 ].map((s, i) => (
 <div key={i} className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 text-center">
 <p className={`text-2xl font-bold ${s.color === "white" ? "text-white" : s.color === "red" ? "text-red-400" : s.color === "amber" ? "text-amber-400" : "text-violet-400"}`}>{s.value}</p>
 <p className="text-[10px] text-gray-500 mt-1">{s.label}</p>
 </div>
 ))}
 </div>

 {/* Table */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 <div className="flex items-center justify-between p-4 border-b border-gray-800">
 <h3 className="text-white font-bold text-sm flex items-center gap-2"><TrendingDown size={14} className="text-red-400" />Chi tiết Keywords bị ảnh hưởng</h3>
 <ScanButton onClick={handleScan} loading={scanning} label="Scan GSC + AI" />
 </div>
 {results.length === 0 ? (
 <div className="p-8 text-center text-gray-500 text-sm">
 <Shield size={32} className="mx-auto mb-3 text-gray-700" />
 <p>Chưa có dữ liệu. Nhấn <strong>&quot;Scan GSC + AI&quot;</strong> để phân tích.</p>
 </div>
 ) : (
 <>
 <MetricLegend
 keys={["gsc_impressions", "gsc_ctr", "aid_ctr_drop", "aid_has_ai", "aid_traffic_lost", "aid_severity"]}
 label="Bảy cột dưới đây nghĩa là gì? (Traffic Lost là ước tính)"
 />
 <div className="overflow-x-auto">
 <table className="w-full text-xs">
 <thead><tr className="text-gray-500 border-b border-gray-800">
 <th className="p-3 text-left whitespace-nowrap">Keyword</th>
 <th className="p-3 whitespace-nowrap cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("gsc_impressions")}>Impressions</th>
 <th className="p-3 whitespace-nowrap cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("gsc_ctr")}>CTR Before</th>
 <th className="p-3 whitespace-nowrap cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("gsc_ctr")}>CTR Now</th>
 <th className="p-3 whitespace-nowrap cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("aid_ctr_drop")}>CTR Drop</th>
 <th className="p-3 whitespace-nowrap cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("aid_has_ai")}>AI Overview?</th>
 <th className="p-3 whitespace-nowrap cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("aid_traffic_lost")}>Traffic Lost</th>
 <th className="p-3 whitespace-nowrap cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("aid_severity")}>Severity</th>
 </tr></thead>
 <tbody>{results.map((r, i: number) => (
 <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/20">
 <td className="p-3"><span className="text-white font-medium">{r.keyword}</span><br /><span className="text-[10px] text-gray-600">{r.url}</span></td>
 <td className="p-3 text-center text-gray-400">{(r.impressions || 0).toLocaleString()}</td>
 <td className="p-3 text-center text-gray-400">{r.ctr_previous || "-"}%</td>
 <td className="p-3 text-center text-white">{r.ctr_current}%</td>
 <td className="p-3 text-center"><span className={`font-bold ${(r.ctr_drop_pct || 0) <= -5 ? "text-red-400" : (r.ctr_drop_pct || 0) <= -2 ? "text-amber-400" : "text-gray-500"}`}>{r.ctr_drop_pct}%</span></td>
 <td className="p-3 text-center">
 {r.has_ai_overview ? (
 <div className="group relative inline-block">
 <span className={`text-[10px] px-1.5 py-0.5 rounded font-semibold ${r.data_source === 'dataforseo' ? 'bg-red-500/10 text-red-400 border border-red-500/20' : 'bg-amber-500/10 text-amber-400'}`}>
 🤖 Yes {r.data_source === 'dataforseo' && r.is_brand_cited && <span className="ml-1 text-emerald-400 font-bold" title="Brand của bạn đang được cite trong AI Overview này">✓</span>}
 </span>
 {r.data_source === 'dataforseo' && r.ai_overview_references && r.ai_overview_references.length > 0 && (
 <div className="absolute z-10 hidden group-hover:block w-64 bg-gray-800 text-left p-2 rounded-lg shadow-xl border border-gray-700 right-0 top-full mt-1">
 <p className="text-[10px] font-bold text-gray-300 mb-1">Các nguồn đang được AIO cite ({r.ai_overview_source_count}):</p>
 <ul className="text-[9px] text-gray-400 space-y-1 max-h-32 overflow-y-auto">
 {r.ai_overview_references.slice(0, 5).map((ref, idx: number) => (
 <li key={idx} className="truncate">
 <a href={ref.url} target="_blank" rel="noreferrer" className="hover:text-emerald-400 hover:underline">
 {ref.domain || ref.url}
 </a>
 </li>
 ))}
 {r.ai_overview_references.length > 5 && <li>...</li>}
 </ul>
 </div>
 )}
 </div>
 ) : <span className="text-gray-600 text-[10px]">No</span>}
 </td>
 <td className="p-3 text-center"><span className={`font-bold ${(r.traffic_lost_estimate || 0) > 200 ? "text-red-400" : (r.traffic_lost_estimate || 0) > 50 ? "text-amber-400" : "text-gray-500"}`}>-{r.traffic_lost_estimate}</span></td>
 <td className="p-3 text-center"><span className={`text-[9px] px-1.5 py-0.5 rounded font-semibold ${r.severity === "critical" ? "bg-red-500/10 text-red-400" : r.severity === "high" ? "bg-amber-500/10 text-amber-400" : "bg-gray-500/10 text-gray-400"}`}>{(r.severity || "low").toUpperCase()}</span></td>
 </tr>
 ))}</tbody>
 </table>
 </div>
 </>
 )}
 </div>
 </div>
 );
}


/* ════════════════════════════════════════════════════════════
 11B — AI Citation Optimizer
 ════════════════════════════════════════════════════════════ */

function CitationTab({ workspaceId }: { workspaceId: number }) {
 const [results, setResults] = useState<CitationResult[]>([]);
 const [analyzing, setAnalyzing] = useState(false);
 const [inputUrl, setInputUrl] = useState("");
 const [inputKw, setInputKw] = useState("");
 const [selectedResult, setActiveResult] = useState<CitationResult | null>(null);
 const activeResult = selectedResult ?? results[0] ?? null;

 const load = useCallback((signal: AbortSignal) => {
 return fetch(`${API}/api/v1/ai-defense/citation/results?workspace_id=${workspaceId}`, { signal })
 .then(r => r.json())
 .then(data => {
 if (signal.aborted) return;
 const list = Array.isArray(data) ? data : [];
 setResults(list);
 })
 .catch((err) => { if (signal.aborted) return; console.error("Defense scan failed:", err); setResults([]); });
 }, [workspaceId]);

 const { loading, refresh: fetchResults } = useDefenseLoad(load);

 const handleAnalyze = async () => {
 if (!inputUrl || !inputKw) return;
 setAnalyzing(true);
 try {
 const resp = await fetch(`${API}/api/v1/ai-defense/citation/analyze`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ workspace_id: workspaceId, url: inputUrl, keyword: inputKw }),
 });
 const result = await resp.json();
 setActiveResult(result);
 fetchResults();
 setInputUrl("");
 setInputKw("");
 } catch (err) { console.error("AI Defense action failed:", err); }
 setAnalyzing(false);
 };

 if (loading) return <div className="space-y-3">{[...Array(2)].map((_, i) => <Skeleton key={i} className="h-32 w-full" />)}</div>;

 const checklist = activeResult?.checklist || [];
 const score = activeResult?.citation_readiness_score || 0;
 const cited_competitors = activeResult?.cited_competitors || [];

 return (
 <div className="space-y-5">
 {/* URL Input */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
 <h3 className="text-white font-bold text-sm mb-3 flex items-center gap-2"><Search size={14} className="text-violet-400" />Phân tích URL mới</h3>
 <div className="flex gap-3">
 <input value={inputUrl} onChange={e => setInputUrl(e.target.value)} placeholder="https://matbao.net/blog/..." className="flex-1 bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-600 focus:border-violet-500 outline-none" />
 <input value={inputKw} onChange={e => setInputKw(e.target.value)} placeholder="Keyword mục tiêu" className="w-52 bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-600 focus:border-violet-500 outline-none" />
 <button onClick={handleAnalyze} disabled={analyzing || !inputUrl || !inputKw}
 className="bg-violet-500/20 text-violet-400 border border-violet-500/30 px-4 py-2 rounded-lg text-xs font-semibold flex items-center gap-1.5 hover:bg-violet-500/30 disabled:opacity-50 disabled:cursor-not-allowed transition-all">
 {analyzing ? <Loader2 size={12} className="animate-spin" /> : <Sparkles size={12} />}
 {analyzing ? "Đang phân tích..." : "Analyze"}
 </button>
 </div>
 </div>

 {/* Previous Results Selector */}
 {results.length > 1 && (
 <div className="flex gap-2 flex-wrap">
 {results.map((r, i: number) => (
 <button key={i} onClick={() => setActiveResult(r)}
 className={`text-[10px] px-3 py-1.5 rounded-lg border transition-all ${activeResult?.id === r.id ? "bg-violet-500/15 text-violet-400 border-violet-500/30" : "bg-[#1A1D21] text-gray-500 border-gray-800 hover:border-gray-700"}`}>
 {r.url?.replace(/https?:\/\//, "").substring(0, 40)}...
 </button>
 ))}
 </div>
 )}

 {activeResult ? (
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
 {/* Checklist */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <div className="flex items-center justify-between mb-4">
 <h3 className="text-white font-bold text-sm flex items-center gap-2"><Sparkles size={14} className="text-violet-400" />Citation Readiness Checklist</h3>
 <span className="text-[10px] text-gray-500 truncate max-w-[150px]">{activeResult.keyword}</span>
 </div>
 <div className="space-y-2">
 {checklist.map((c, i: number) => (
 <div key={i} className={`flex items-center justify-between p-2.5 rounded-lg ${c.passed ? "bg-emerald-500/5 border border-emerald-500/10" : "bg-red-500/5 border border-red-500/10"}`}>
 <div className="flex items-center gap-2">
 {c.passed ? <CheckCircle size={14} className="text-emerald-400" /> : <XCircle size={14} className="text-red-400" />}
 <span className="text-xs text-white">{c.label}</span>
 </div>
 <div className="flex items-center gap-2">
 <span className="text-[9px] text-gray-600">w:{c.weight}</span>
 {c.fix_action && <button className="text-[9px] bg-violet-500/10 text-violet-400 px-2 py-0.5 rounded hover:bg-violet-500/20">{c.fix_action.substring(0, 30)}...</button>}
 </div>
 </div>
 ))}
 </div>
 </div>

 {/* Score + AI Analysis */}
 <div className="space-y-5">
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <h3 className="text-white font-bold text-sm mb-4 flex items-center gap-2"><Eye size={14} className="text-cyan-400" />Citation Readiness Score</h3>
 <div className="flex items-center justify-between">
 <div className="relative w-24 h-24 mx-auto">
 <svg className="w-24 h-24 -rotate-90" viewBox="0 0 36 36">
 <path d="M18 2.0845a 15.9155 15.9155 0 0 1 0 31.831 15.9155 15.9155 0 0 1 0 -31.831" fill="none" stroke="#374151" strokeWidth="3" />
 <path d="M18 2.0845a 15.9155 15.9155 0 0 1 0 31.831 15.9155 15.9155 0 0 1 0 -31.831" fill="none" stroke={score >= 70 ? "#22c55e" : score >= 40 ? "#eab308" : "#ef4444"} strokeWidth="3" strokeDasharray={`${score}, 100`} strokeLinecap="round" />
 </svg>
 <span className="absolute inset-0 flex items-center justify-center text-xl md:text-2xl font-bold text-white">{score}</span>
 </div>
 <div className="text-right">
 <p className={`text-sm font-bold ${score >= 70 ? "text-emerald-400" : score >= 40 ? "text-amber-400" : "text-red-400"}`}>
 {score >= 70 ? "Tốt" : score >= 40 ? "Cần cải thiện" : "Yếu"}
 </p>
 <p className="text-[10px] text-gray-500 mt-1">{activeResult.total_passed}/{activeResult.total_checks} checks passed</p>
 </div>
 </div>
 {activeResult.gemini_analysis && (
 <div className="mt-4 p-3 bg-violet-500/5 border border-violet-500/10 rounded-lg">
 <p className="text-[10px] text-violet-300 font-bold mb-1 flex items-center gap-1"><Brain size={10} />AI Analysis</p>
 <p className="text-[11px] text-gray-400">{activeResult.gemini_analysis}</p>
 </div>
 )}
 </div>

 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <h3 className="text-white font-bold text-sm mb-3 flex items-center gap-2"><Users size={14} className="text-rose-400" />AI đang cite nguồn nào?</h3>
 <div className="space-y-2">
 {cited_competitors.length > 0 ? cited_competitors.map((c: string, i: number) => (
 <div key={i} className="flex items-center justify-between bg-[#111315] border border-gray-800/50 rounded-lg p-2.5">
 <span className="text-xs text-white flex items-center gap-2"><Globe size={11} className="text-gray-500" />{c}</span>
 <span className="text-[9px] text-emerald-400">Đang được cite</span>
 </div>
 )) : (
 <p className="text-[10px] text-gray-500 italic">Chạy phân tích để xem AI đang cite nguồn nào</p>
 )}
 </div>
 </div>
 </div>
 </div>
 ) : (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-8 text-center text-gray-500 text-sm">
 <Sparkles size={32} className="mx-auto mb-3 text-gray-700" />
 <p>Nhập URL và keyword ở trên để phân tích citation readiness.</p>
 </div>
 )}
 </div>
 );
}


/* ════════════════════════════════════════════════════════════
 11C — Zero-Click Strategy Builder
 ════════════════════════════════════════════════════════════ */

function ZeroClickTab({ workspaceId }: { workspaceId: number }) {
 const [data, setData] = useState<ZeroClickKeyword[] | null>(null);
 const [scanning, setScanning] = useState(false);
 const [ga4Data, setGa4Data] = useState<OrganicConversions | null>(null);
 const [ga4Period, setGa4Period] = useState("30daysAgo");
 const [gscConnected, setGscConnected] = useState<boolean | null>(null);

 useEffect(() => {
   fetch(`${API}/api/v1/gsc-command/oauth/status?workspace_id=${workspaceId}`)
     .then(r => r.json())
     .then(d => setGscConnected(d.connected === true))
     .catch((err) => { console.error("GSC check failed:", err); setGscConnected(false); });
 }, [workspaceId]);

 useEffect(() => {
   fetch(`${API}/api/v1/ga4/organic-conversions/${workspaceId}?start_date=${ga4Period}&end_date=today`)
     .then(r => r.json())
     .then(d => setGa4Data(d.success ? d : null))
     .catch((err) => { console.error("GA4 data load failed:", err); setGa4Data(null); });
 }, [workspaceId, ga4Period]);

 const load = useCallback((signal: AbortSignal) => {
 return fetch(`${API}/api/v1/ai-defense/zero-click/results?workspace_id=${workspaceId}`, { signal })
 .then(r => r.json())
 .then(value => { if (!signal.aborted) setData(value); })
 .catch((err) => { if (signal.aborted) return; console.error("Defense data load failed:", err); setData([]); });
 }, [workspaceId]);

 const { loading, refresh: fetchResults } = useDefenseLoad(load);

 const handleScan = async () => {
 setScanning(true);
 try {
 const resp = await fetch(`${API}/api/v1/ai-defense/zero-click/analyze`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ workspace_id: workspaceId, keywords: [] }),
 });
 const data = await resp.json();
 if (data.error) {
 alert(data.error);
 }
 fetchResults();
 } catch (err) { console.error("AI Defense action failed:", err); }
 setScanning(false);
 };

 if (loading) return <div className="space-y-3">{[...Array(3)].map((_, i) => <Skeleton key={i} className="h-16 w-full" />)}</div>;

 const keywords = Array.isArray(data) ? data : [];
 const risk_extreme = keywords.filter((k) => k.zero_click_risk === "extreme").length;
 const risk_high = keywords.filter((k) => k.zero_click_risk === "high").length;
 const risk_medium = keywords.filter((k) => k.zero_click_risk === "medium").length;
 const risk_low = keywords.filter((k) => k.zero_click_risk === "low").length;
 const avg_ctr = keywords.length > 0 ? (keywords.reduce((s: number, k: ZeroClickKeyword) => s + (k.estimated_ctr || 0), 0) / keywords.length).toFixed(1) : "0";

 const boost_kws = keywords.filter((k) => k.recommended_action === "boost");
 const pivot_kws = keywords.filter((k) => k.recommended_action === "pivot");
 const depri_kws = keywords.filter((k) => k.recommended_action === "deprioritize");

 return (
 <div className="space-y-5">
  {/* Risk Summary */}
 <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
 {[
 { label: "Extreme Risk", value: risk_extreme.toString(), color: "text-red-400", desc: "AI chiếm >90% click" },
 { label: "High Risk", value: risk_high.toString(), color: "text-amber-400", desc: "AI chiếm 50-90%" },
 { label: "Medium Risk", value: risk_medium.toString(), color: "text-yellow-400", desc: "AI có nhưng CTR OK" },
 { label: "Low Risk", value: risk_low.toString(), color: "text-emerald-400", desc: "Cơ hội click cao" },
 { label: "Avg est. CTR", value: `${avg_ctr}%`, color: "text-cyan-400", desc: "Trung bình ước tính" },
 ].map((s, i) => (
 <div key={i} className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3 text-center">
 <p className={`text-xl font-bold ${s.color}`}>{s.value}</p>
 <p className="text-[10px] text-gray-500 mt-0.5">{s.label}</p>
 <p className="text-[8px] text-gray-700 mt-0.5">{s.desc}</p>
 </div>
 ))}
 </div>

 {/* Data Source + GA4 Organic Conversion row */}
 <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
   {/* Data Source */}
   <div className="flex items-center gap-2 flex-wrap bg-[#1A1D21] border border-gray-800 rounded-xl px-4 py-2 text-xs">
     <span className="text-gray-400">GSC:</span>
     {gscConnected === null ? (
       <span className="px-1.5 py-0.5 rounded bg-gray-500/10 text-gray-400 font-semibold border border-gray-500/20">Đang kiểm tra...</span>
     ) : gscConnected ? (
       <span className="px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-400 font-semibold border border-emerald-500/20">✓ Đã kết nối</span>
     ) : (
       <span className="px-1.5 py-0.5 rounded bg-red-500/10 text-red-400 font-semibold border border-red-500/20">✗ Chưa kết nối</span>
     )}
     <span className="text-gray-600">|</span>
     <span className="text-gray-400">Phân tích:</span>
     {keywords.some((k) => k.data_source === "dataforseo") ? (
       <span className="px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-400 font-semibold border border-emerald-500/20">DataForSEO + Gemini</span>
     ) : keywords.length > 0 ? (
       <span className="px-1.5 py-0.5 rounded bg-amber-500/10 text-amber-400 font-semibold border border-amber-500/20">GSC + Gemini AI</span>
     ) : (
       <span className="px-1.5 py-0.5 rounded bg-gray-500/10 text-gray-500 font-semibold border border-gray-500/20">Chưa scan</span>
     )}
   </div>

   {/* GA4 Organic Conversion */}
   <div className="bg-[#1A1D21] border border-gray-800 rounded-xl px-4 py-2">
     <div className="flex items-center justify-between mb-1.5">
       <span className="text-[10px] text-gray-400 font-semibold flex items-center gap-1.5">
         <BarChart3 size={11} className="text-emerald-400" /> GA4 — Organic Search Conversion
       </span>
       <select
         value={ga4Period}
         onChange={e => setGa4Period(e.target.value)}
         className="text-[9px] bg-[#111315] border border-gray-700 rounded px-1.5 py-0.5 text-gray-400 focus:outline-none"
       >
         <option value="7daysAgo">7 ngày</option>
         <option value="30daysAgo">30 ngày</option>
         <option value="90daysAgo">90 ngày</option>
       </select>
     </div>
     {ga4Data ? (
       <div className="flex items-center gap-4 text-xs">
         <div><span className="text-white font-bold text-base">{ga4Data.sessions?.toLocaleString()}</span><span className="text-gray-600 text-[9px] ml-1">sessions</span></div>
         <div><span className="text-emerald-400 font-bold text-base">{ga4Data.conversions?.toLocaleString()}</span><span className="text-gray-600 text-[9px] ml-1">conversions</span></div>
         <div><span className="text-cyan-400 font-bold text-base">{ga4Data.conversion_rate}%</span><span className="text-gray-600 text-[9px] ml-1">conv. rate</span></div>
         {ga4Data.revenue > 0 && <div><span className="text-amber-400 font-bold text-base">${ga4Data.revenue?.toLocaleString()}</span><span className="text-gray-600 text-[9px] ml-1">revenue</span></div>}
       </div>
     ) : (
       <p className="text-[10px] text-gray-600 italic">
         Chưa kết nối GA4 — vào <span className="text-purple-400">Settings → Workspaces</span> để thêm GA4 Property ID + Service Account JSON.
       </p>
     )}
   </div>
 </div>

 {/* Strategy Table */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 <div className="flex items-center justify-between p-4 border-b border-gray-800">
 <h3 className="text-white font-bold text-sm flex items-center gap-2"><Target size={14} className="text-cyan-400" />Keyword Strategy Matrix</h3>
 <ScanButton onClick={handleScan} loading={scanning} label="Scan với AI" />
 </div>
 {keywords.length === 0 ? (
 <div className="p-8 text-center text-gray-500 text-sm">
 <Target size={32} className="mx-auto mb-3 text-gray-700" />
 <p>Nhấn <strong>&quot;Scan với AI&quot;</strong> để phân tích zero-click risk từ GSC keywords.</p>
 </div>
 ) : (
 <>
 <div className="overflow-x-auto">
 <table className="w-full text-xs">
 <thead><tr className="text-gray-500 border-b border-gray-800">
 <th className="p-3 text-left whitespace-nowrap">Keyword</th>
 <th className="p-3 whitespace-nowrap">Volume</th>
 <th className="p-3 whitespace-nowrap">Intent</th>
 <th className="p-3 whitespace-nowrap">Risk</th>
 <th className="p-3 whitespace-nowrap">Est. CTR</th>
 <th className="p-3 whitespace-nowrap">Opportunity</th>
 <th className="p-3 whitespace-nowrap">Action</th>
 </tr></thead>
 <tbody>{keywords.map((k, i: number) => {
 const riskColor = k.zero_click_risk === "extreme" ? "bg-red-500/10 text-red-400" : k.zero_click_risk === "high" ? "bg-amber-500/10 text-amber-400" : k.zero_click_risk === "medium" ? "bg-yellow-500/10 text-yellow-400" : "bg-emerald-500/10 text-emerald-400";
 const intentColor = k.intent_type === "transactional" ? "bg-emerald-500/10 text-emerald-400" : k.intent_type === "commercial" ? "bg-cyan-500/10 text-cyan-400" : "bg-gray-500/10 text-gray-400";
 const actionLabel = k.recommended_action === "boost" ? "BOOST 🚀" : k.recommended_action === "keep" ? "KEEP 📌" : k.recommended_action === "pivot" ? "PIVOT 🔄" : "DEPRI ⬇️";
 const actionColor = k.recommended_action === "boost" ? "bg-emerald-500/10 text-emerald-400" : k.recommended_action === "keep" ? "bg-cyan-500/10 text-cyan-400" : k.recommended_action === "pivot" ? "bg-amber-500/10 text-amber-400" : "bg-red-500/10 text-red-400";
 const ctrColor = k.estimated_ctr != null && k.estimated_ctr >= 10 ? "text-emerald-400" : k.estimated_ctr != null && k.estimated_ctr >= 5 ? "text-amber-400" : "text-red-400";
 // ai_estimated === false: Gemini lỗi nên Volume / Risk / Est. CTR / Opportunity /
 // Action của DÒNG NÀY là hằng số mặc định, không phải ước tính của AI. Làm mờ +
 // gắn dấu ~ như cột AI Quality ở Backlink Monitor để không lẫn với số AI thật.
 const notEstimated = k.ai_estimated === false;
 const fallbackNote = "Mặc định, AI lỗi — Volume, Risk, Est. CTR, Opportunity và Action của dòng này là giá trị mặc định cố định, KHÔNG phải ước tính của AI.";
 const fbCls = notEstimated ? "opacity-50" : "";
 const fbTitle = notEstimated ? fallbackNote : undefined;
 return (
 <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/20" title={k.pivot_suggestion || ""}>
 <td className="p-3 text-white font-medium">
 <div className="flex items-center gap-1.5">
 {k.keyword}
 {k.data_source === "dataforseo" && <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" title={notEstimated ? "SERP features (AI Overview / Featured Snippet / Knowledge Panel / PAA) đo từ SERP thực tế. Các số còn lại KHÔNG phải ước tính của AI — xem nhãn “mặc định, AI lỗi”." : "SERP features (AI Overview / Featured Snippet / Knowledge Panel / PAA) đo từ SERP thực tế. Volume, Risk, Est. CTR, Opportunity và Action là ước tính của AI."}></span>}
 {notEstimated && <span className="text-[9px] px-1.5 py-0.5 rounded bg-amber-500/10 text-amber-400 border border-amber-500/20 font-semibold whitespace-nowrap" title={fallbackNote}>mặc định, AI lỗi</span>}
 </div>
 </td>
 <td className={`p-3 text-center text-gray-400 ${fbCls}`} title={fbTitle}>{notEstimated && "~"}{(k.search_volume || 0).toLocaleString()}</td>
 <td className="p-3 text-center"><span className={`text-[9px] px-1.5 py-0.5 rounded ${intentColor}`}>{k.intent_type}</span></td>
 <td className={`p-3 text-center ${fbCls}`} title={fbTitle}><span className={`text-[9px] px-1.5 py-0.5 rounded font-bold ${riskColor}`}>{notEstimated && "~"}{(k.zero_click_risk || "").toUpperCase()}</span></td>
 <td className={`p-3 text-center ${fbCls}`} title={fbTitle}><span className={`${ctrColor} font-bold`}>{notEstimated && "~"}{k.estimated_ctr}%</span></td>
 <td className={`p-3 text-center ${fbCls}`} title={fbTitle}>
 <div className="w-full bg-gray-800 rounded-full h-1.5 inline-block" style={{ width: "60px" }}>
 <div className={`h-1.5 rounded-full ${k.recommended_action === "boost" ? "bg-emerald-500" : k.recommended_action === "keep" ? "bg-cyan-500" : k.recommended_action === "pivot" ? "bg-amber-500" : "bg-red-500"}`} style={{ width: `${k.opportunity_score || 0}%` }} />
 </div>
 <span className="text-[9px] text-gray-500 ml-1">{notEstimated && "~"}{k.opportunity_score}</span>
 </td>
 <td className={`p-3 text-center ${fbCls}`} title={fbTitle}><span className={`text-[9px] px-2 py-0.5 rounded font-bold ${actionColor}`}>{actionLabel}</span></td>
 </tr>
 );
 })}</tbody>
 </table>
 </div>
 {keywords.some((k) => k.data_source === "dataforseo") && (
 <p className="px-4 pb-3 text-[9px] text-gray-600 flex items-start gap-1.5">
 <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 mt-1 shrink-0"></span>
 <span>SERP features (AI Overview / Featured Snippet / Knowledge Panel / PAA) đo từ SERP thực tế. Volume, Risk, Est. CTR, Opportunity và Action là ước tính của AI.</span>
 </p>
 )}
 {keywords.some((k) => k.ai_estimated === false) && (
 <p className="px-4 pb-3 text-[9px] text-amber-400/80 flex items-start gap-1.5">
 <span className="shrink-0">~</span>
 <span>Dòng gắn <strong>“mặc định, AI lỗi”</strong>: AI không phân tích được keyword đó (lỗi hoặc hết lượt gọi), nên Volume, Risk, Est. CTR, Opportunity và Action đang là giá trị mặc định cố định — không phải ước tính. Hãy scan lại để có số thật.</span>
 </p>
 )}
 </>
 )}
 </div>

 {/* Cluster Recommendations */}
 {keywords.length > 0 && (
 <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
 {[
 { cluster: "🚀 BOOST — Transactional", color: "emerald", kws: boost_kws.map((k) => k.keyword), reason: "AI Overview hiếm khi xuất hiện" },
 { cluster: "🔄 PIVOT — Chuyển intent", color: "amber", kws: pivot_kws.map((k) => k.pivot_suggestion || k.keyword), reason: "Chuyển informational → commercial" },
 { cluster: "⬇️ DEPRIORITIZE — AI-Heavy", color: "red", kws: depri_kws.map((k) => k.keyword), reason: "AI chiếm >90% click" },
 ].map((c, i) => (
 <div key={i} className={`bg-[#1A1D21] border rounded-xl p-4 ${c.color === "emerald" ? "border-emerald-500/20" : c.color === "amber" ? "border-amber-500/20" : "border-red-500/20"}`}>
 <h4 className={`font-bold text-xs mb-2 ${c.color === "emerald" ? "text-emerald-400" : c.color === "amber" ? "text-amber-400" : "text-red-400"}`}>{c.cluster}</h4>
 <p className="text-[10px] text-gray-500 mb-3">{c.reason}</p>
 <div className="space-y-1">
 {c.kws.length > 0 ? c.kws.slice(0, 5).map((kw: string, j: number) => (
 <div key={j} className="text-[10px] text-gray-400 flex items-center gap-1">
 <ArrowRight size={8} className={c.color === "emerald" ? "text-emerald-400" : c.color === "amber" ? "text-amber-400" : "text-red-400"} />{kw}
 </div>
 )) : <p className="text-[10px] text-gray-600 italic">Không có keywords</p>}
 </div>
 </div>
 ))}
 </div>
 )}
 </div>
 );
}


/* ════════════════════════════════════════════════════════════
 11D — Entity & Brand Authority Builder
 ════════════════════════════════════════════════════════════ */

function EntityTab({ workspaceId }: { workspaceId: number }) {
 const [entities, setEntities] = useState<EntityRecord[]>([]);
 const [activeEntity, setActiveEntity] = useState<EntityCheck | null>(null);
 const [checking, setChecking] = useState(false);
 const [creating, setCreating] = useState(false);
 const [newName, setNewName] = useState("");
 const [newType, setNewType] = useState("Organization");

 const load = useCallback((signal: AbortSignal) => {
 return fetch(`${API}/api/v1/ai-defense/entity/list?workspace_id=${workspaceId}`, { signal })
 .then(r => r.json())
 .then(data => {
 if (signal.aborted) return;
 const list = Array.isArray(data) ? data : [];
 setEntities(list);
 })
 .catch(() => { if (!signal.aborted) setEntities([]); });
 }, [workspaceId]);

 const { loading, refresh: fetchEntities } = useDefenseLoad(load);

 const handleCreate = async () => {
 if (!newName) return;
 setCreating(true);
 try {
 await fetch(`${API}/api/v1/ai-defense/entity/create`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ workspace_id: workspaceId, entity_name: newName, entity_type: newType }),
 });
 setNewName("");
 fetchEntities();
 } catch (err) { console.error("AI Defense action failed:", err); }
 setCreating(false);
 };

 const handleCheck = async (entityId: number) => {
 setChecking(true);
 try {
 const resp = await fetch(`${API}/api/v1/ai-defense/entity/check`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ entity_id: entityId, platforms: ["gemini", "chatgpt", "perplexity", "ai_overview"] }),
 });
 const result = await resp.json();
 setActiveEntity(result);
 } catch (err) { console.error("AI Defense action failed:", err); }
 setChecking(false);
 };

 if (loading) return <div className="space-y-3">{[...Array(2)].map((_, i) => <Skeleton key={i} className="h-32 w-full" />)}</div>;

 const mentions = activeEntity?.mentions || {};
 const signals = activeEntity?.signals || {};
 const recs = activeEntity?.recommendations || [];
 const authScore = activeEntity?.authority_score || 0;

 return (
 <div className="space-y-5">
 {/* Create + Entity List */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
 <h3 className="text-white font-bold text-sm mb-3 flex items-center gap-2"><Plus size={14} className="text-amber-400" />Quản lý Entity</h3>
 <div className="flex gap-3 mb-4">
 <input value={newName} onChange={e => setNewName(e.target.value)} placeholder="Tên brand / entity" className="flex-1 bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-600 outline-none focus:border-amber-500" />
 <select value={newType} onChange={e => setNewType(e.target.value)} className="bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-white outline-none">
 <option value="Organization">Organization</option>
 <option value="Person">Person</option>
 <option value="Brand">Brand</option>
 </select>
 <button onClick={handleCreate} disabled={creating || !newName} className="bg-amber-500/20 text-amber-400 border border-amber-500/30 px-4 py-2 rounded-lg text-xs font-semibold flex items-center gap-1.5 hover:bg-amber-500/30 disabled:opacity-50 transition-all">
 {creating ? <Loader2 size={12} className="animate-spin" /> : <Plus size={12} />}Thêm
 </button>
 </div>

 {entities.length > 0 && (
 <div className="flex gap-2 flex-wrap">
 {entities.map((e) => (
 <button key={e.id} onClick={() => handleCheck(e.id)} disabled={checking}
 className={`text-xs px-3 py-2 rounded-lg border transition-all flex items-center gap-2 ${activeEntity?.entity_id === e.id ? "bg-amber-500/15 text-amber-400 border-amber-500/30" : "bg-[#111315] text-gray-400 border-gray-800 hover:border-gray-700"}`}>
 {checking && activeEntity?.entity_id !== e.id ? <Loader2 size={10} className="animate-spin" /> : <Award size={10} />}
 {e.entity_name}
 {e.authority_score > 0 && <span className="text-[9px] text-gray-600">({e.authority_score})</span>}
 </button>
 ))}
 </div>
 )}
 {entities.length === 0 && <p className="text-[10px] text-gray-500 italic">Thêm entity (brand/người) để bắt đầu scan authority trên AI platforms.</p>}
 </div>

 {activeEntity && !activeEntity.error && (
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
 {/* Mentions */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <h3 className="text-white font-bold text-sm mb-4 flex items-center gap-2"><Brain size={14} className="text-violet-400" />Brand Mentions in AI</h3>
 <div className="space-y-3">
 {[
 { platform: "Google Gemini", count: mentions.gemini || 0, icon: "🤖", color: "text-blue-400" },
 { platform: "ChatGPT", count: mentions.chatgpt || 0, icon: "💬", color: "text-emerald-400" },
 { platform: "Perplexity", count: mentions.perplexity || 0, icon: "🔎", color: "text-violet-400" },
 { platform: "AI Overviews", count: mentions.ai_overview || 0, icon: "🌐", color: "text-amber-400" },
 ].map((p, i) => (
 <div key={i} className="flex items-center justify-between bg-[#111315] border border-gray-800/50 rounded-lg p-3">
 <div className="flex items-center gap-2">
 <span className="text-lg">{p.icon}</span>
 <span className="text-white text-xs">{p.platform}</span>
 </div>
 <div className="flex items-center gap-2">
 <span className={`${p.color} font-bold text-sm`}>{p.count}</span>
 <span className="text-[9px] text-gray-600">mentions</span>
 </div>
 </div>
 ))}
 <div className="bg-[#111315] border border-gray-800/50 rounded-lg p-3 flex items-center justify-between">
 <span className="text-white text-xs font-bold">Total Mentions</span>
 <span className="text-white text-xl font-bold">{mentions.total || 0}</span>
 </div>
 </div>
 </div>

 {/* Authority Score + Recs */}
 <div className="space-y-5">
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <h3 className="text-white font-bold text-sm mb-4 flex items-center gap-2"><Award size={14} className="text-amber-400" />Entity Authority Score</h3>
 <div className="flex items-center gap-6">
 <div className="relative w-20 h-20">
 <svg className="w-20 h-20 -rotate-90" viewBox="0 0 36 36">
 <path d="M18 2.0845a 15.9155 15.9155 0 0 1 0 31.831 15.9155 15.9155 0 0 1 0 -31.831" fill="none" stroke="#374151" strokeWidth="3" />
 <path d="M18 2.0845a 15.9155 15.9155 0 0 1 0 31.831 15.9155 15.9155 0 0 1 0 -31.831" fill="none" stroke={authScore >= 60 ? "#22c55e" : authScore >= 30 ? "#eab308" : "#ef4444"} strokeWidth="3" strokeDasharray={`${authScore}, 100`} strokeLinecap="round" />
 </svg>
 <span className="absolute inset-0 flex items-center justify-center text-lg font-bold text-white">{authScore}</span>
 </div>
 <div className="space-y-1.5 flex-1">
 {[
 { signal: "About page", has: signals.about_page },
 { signal: "Author bios", has: signals.author_bios },
 { signal: "Organization schema", has: signals.org_schema },
 { signal: "Wikipedia entry", has: signals.wikipedia },
 { signal: "Knowledge Panel", has: signals.knowledge_panel },
 ].map((s, i) => (
 <div key={i} className="flex items-center justify-between">
 <span className="text-[10px] text-gray-400">{s.signal}</span>
 {s.has ? <CheckCircle size={12} className="text-emerald-400" /> : <XCircle size={12} className="text-red-400" />}
 </div>
 ))}
 </div>
 </div>
 </div>

 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <h3 className="text-white font-bold text-sm mb-3 flex items-center gap-2"><Zap size={14} className="text-cyan-400" />Hành động cải thiện</h3>
 <div className="space-y-2">
 {recs.length > 0 ? recs.map((r, i: number) => (
 <div key={i} className="flex items-center justify-between bg-[#111315] border border-gray-800/50 rounded-lg p-2.5">
 <div className="flex items-center gap-2">
 <span className={`text-[9px] px-1.5 py-0.5 rounded ${r.priority === "critical" ? "bg-red-500/10 text-red-400" : r.priority === "high" ? "bg-amber-500/10 text-amber-400" : "bg-gray-500/10 text-gray-400"}`}>{r.priority}</span>
 <span className="text-xs text-white">{r.action}</span>
 </div>
 <span className="text-[9px] text-emerald-400">{r.impact}</span>
 </div>
 )) : <p className="text-[10px] text-gray-500 italic">Không có recommendations</p>}
 </div>
 </div>
 </div>
 </div>
 )}
 </div>
 );
}


/* ════════════════════════════════════════════════════════════
 11E — GEO Tấn Công (AIO Intelligence)
 ════════════════════════════════════════════════════════════ */

type AnalysisStatus = "pending" | "running" | "completed" | "failed";

interface AIOAnalysis {
 id: number;
 keyword: string;
 status: AnalysisStatus;
 has_ai_overview: boolean;
 citation_count: number;
 ai_provider: string;
 created_at: string;
 completed_at: string | null;
}

interface AIODetail {
 id: number;
 keyword: string;
 status: AnalysisStatus;
 has_ai_overview: boolean;
 citation_count: number;
 aio_text?: string;
 serp_features: string[];
 citations: {
   id: number;
   position: number;
   domain: string;
   url: string;
   page_title: string;
   word_count: number;
   has_tables: boolean;
   has_lists: boolean;
   headings: { tag: string; text: string }[];
   scrape_status: string;
   content_text?: string;
 }[];
 analysis: {
   search_intent_analysis: string;
   common_entities: string[];
   content_structure: string;
   information_gap: string;
   actionable_advice: string[];
   ai_provider: string;
 };
 error_message: string | null;
 completed_at?: string | null;
}

const MARKET_PRESETS = [
 { label: "🇻🇳 Vietnam", location_code: 2704, language_code: "vi" },
 { label: "🇺🇸 US (EN)", location_code: 2840, language_code: "en" },
 { label: "🇬🇧 UK (EN)", location_code: 2826, language_code: "en" },
 { label: "🌏 Global",   location_code: 2702, language_code: "en" },
];

/* ---- AIOSourceMapping — AIO text → competitor source matching (Option C) ---- */
function AIOSourceMapping({ aioText, citations, keyword }: {
  aioText: string;
  citations: AIODetail["citations"];
  keyword?: string;
}) {
  const [showRaw, setShowRaw] = useState(false);

  // Shared helper: compute match stats for a query string against a citation
  function computeMatch(query: string, c: AIODetail["citations"][number]) {
    const words = query.toLowerCase().split(/\s+/).filter(w => w.length > 2);
    const headingText = (c.headings || []).map(h => h.text).join(" ").toLowerCase();
    const bodyText = (c.content_text || "").toLowerCase();
    const combined = headingText + " " + bodyText;

    const hits = words.filter(w => combined.includes(w));
    const pct = words.length > 0 ? Math.round((hits.length / words.length) * 100) : 0;

    const matchedHeading = (c.headings || [])
      .map(h => {
        const hWords = h.text.toLowerCase().split(/\s+/).filter(w => w.length > 2);
        const overlap = hWords.filter(w => words.includes(w)).length;
        return { h, overlap, ratio: hWords.length ? overlap / hWords.length : 0 };
      })
      .filter(x => x.overlap >= 1 && x.ratio >= 0.25)
      .sort((a, b) => b.overlap - a.overlap)[0]?.h ?? null;

    let excerpt = "";
    if (bodyText && pct >= 25) {
      const positions = words.map(w => bodyText.indexOf(w)).filter(i => i >= 0).sort((a, b) => a - b);
      if (positions.length > 0) {
        const center = positions[Math.floor(positions.length / 2)];
        const start = Math.max(0, center - 80);
        const raw = bodyText.slice(start, start + 240).replace(/\s+/g, " ").trim();
        excerpt = (start > 0 ? "…" : "") + raw + (start + 240 < bodyText.length ? "…" : "");
      }
    }
    return { c, pct, matchedHeading, excerpt };
  }

  // Block 0: keyword coverage (which competitor headings cover the target keyword)
  const keywordSources = useMemo(() => {
    if (!keyword || citations.length === 0) return [];
    return citations
      .map(c => computeMatch(keyword, c))
      .filter(s => s.pct >= 25 || s.matchedHeading)
      .sort((a, b) => b.pct - a.pct)
      .slice(0, 5);
  }, [keyword, citations]);

  // Match each AIO sentence → competitor (heading + excerpt + % match)
  const matches = useMemo(() => {
    if (!aioText) return [];
    const sentences = aioText.split(/[.!?\n]+/).map(s => s.trim()).filter(s => s.length > 15);
    return sentences.map(sentence => {
      const sources = citations
        .map(c => computeMatch(sentence, c))
        .filter(s => s.pct >= 30 || s.matchedHeading)
        .sort((a, b) => b.pct - a.pct);
      return { sentence, sources };
    }).filter(item => item.sources.length > 0);
  }, [aioText, citations]);

  if (!aioText) return (
    <div className="bg-amber-500/5 border border-amber-500/20 rounded-lg p-3">
      <p className="text-[11px] text-amber-400 font-semibold mb-1">Chưa có AIO text</p>
      <p className="text-[10px] text-gray-500">Keyword này chưa capture được nội dung Google AI Overview. Hãy xoá và phân tích lại để lấy AIO text mới nhất.</p>
    </div>
  );

  // Shared source row renderer
  function SourceRow({ c, pct, matchedHeading, excerpt }: { c: AIODetail["citations"][number]; pct: number; matchedHeading: { tag: string; text: string } | undefined; excerpt: string }) {
    const matchColor = pct >= 70 ? "text-emerald-400 bg-emerald-500/10 border-emerald-500/20"
      : pct >= 50 ? "text-amber-400 bg-amber-500/10 border-amber-500/20"
      : "text-gray-400 bg-gray-500/10 border-gray-500/20";
    return (
      <div className="px-3 py-2.5 bg-[#111315] hover:bg-gray-800/20 transition-all">
        <div className="flex items-center gap-2 mb-1.5">
          <span className="text-[8px] font-bold text-gray-600">#{c.position}</span>
          <a href={c.url} target="_blank" rel="noopener noreferrer"
            className="text-[10px] text-emerald-400 font-semibold hover:underline flex items-center gap-1">
            {c.domain.replace(/^www\./, "")} <ExternalLink size={8} />
          </a>
          <span className={`text-[8px] font-bold px-1.5 py-0.5 rounded border ${matchColor}`}>{pct}% match</span>
        </div>
        {matchedHeading && (
          <div className="flex items-start gap-1.5 mb-1.5 pl-4">
            <span className="text-[7px] font-bold text-violet-500 mt-0.5 shrink-0">{matchedHeading.tag.toUpperCase()}</span>
            <p className="text-[10px] text-violet-300 font-medium leading-snug">{matchedHeading.text}</p>
          </div>
        )}
        {excerpt && (
          <p className="text-[10px] text-gray-500 leading-relaxed pl-4 border-l border-gray-700/60 italic">{excerpt}</p>
        )}
        {!matchedHeading && !excerpt && (
          <p className="text-[9px] text-gray-700 pl-4 italic">Heading match only — nội dung chưa scrape được.</p>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {/* Raw AIO text */}
      <div className="bg-[#0d1117] border border-blue-500/15 rounded-lg p-3">
        <div className="flex items-center justify-between mb-1.5">
          <p className="text-[9px] text-blue-400 font-semibold uppercase tracking-wider">Google AI Overview — Nội dung thực tế</p>
          <button onClick={() => setShowRaw(v => !v)} className="text-[9px] text-gray-500 hover:text-blue-400 transition-all">
            {showRaw ? "Thu gọn ▲" : "Xem đầy đủ ▼"}
          </button>
        </div>
        <p className={`text-[11px] text-gray-300 leading-relaxed ${showRaw ? "" : "line-clamp-3"}`}>{aioText}</p>
      </div>

      {/* Block 0: Keyword coverage — which competitor explicitly covers the target keyword */}
      {keyword && keywordSources.length > 0 && (
        <div className="border border-emerald-500/25 rounded-lg overflow-hidden">
          <div className="bg-emerald-500/8 px-3 py-2 border-b border-emerald-500/15 flex items-center gap-2">
            <span className="text-[9px] font-bold text-emerald-400 uppercase tracking-wider">Từ khóa mục tiêu</span>
            <span className="text-[10px] text-white font-semibold">&quot;{keyword}&quot;</span>
            <span className="text-[8px] text-gray-500 ml-auto">Đối thủ cover keyword này như thế nào</span>
          </div>
          <div className="divide-y divide-gray-800/30">
            {keywordSources.map(({ c, pct, matchedHeading, excerpt }, j) => (
              <SourceRow key={j} c={c} pct={pct} matchedHeading={matchedHeading} excerpt={excerpt} />
            ))}
          </div>
        </div>
      )}

      {/* AIO Sentence → Source mapping */}
      {matches.length === 0 ? (
        <div className="text-[10px] text-gray-600 italic p-2">
          Chưa tìm được mapping — đối thủ cần được scrape nội dung đầy đủ. Kiểm tra cột &quot;Từ&quot; trong tab Đối Thủ AIO: site nào có &gt;0 từ mới có content để so sánh.
        </div>
      ) : (
        <div className="space-y-2">
          <p className="text-[9px] text-gray-600 font-medium">Mỗi câu AIO → nguồn đối thủ (heading + đoạn văn + % match):</p>
          {matches.map((m, i) => {
            // Citation type badge based on highest % match
            const topPct = m.sources[0]?.pct ?? 0;
            const citationType = topPct >= 55
              ? { label: "Trích dẫn trực tiếp", cls: "text-emerald-400 bg-emerald-500/10 border-emerald-500/20", tip: "Google lấy gần như nguyên văn từ bài viết đối thủ" }
              : topPct >= 35
              ? { label: "Hỗn hợp", cls: "text-amber-400 bg-amber-500/10 border-amber-500/20", tip: "Google kết hợp từ nhiều nguồn, có paraphrase" }
              : { label: "Tổng hợp AI", cls: "text-purple-400 bg-purple-500/10 border-purple-500/20", tip: "Google tự tổng hợp — không tìm thấy verbatim trong bài gốc. Cần tăng entity coverage." };
            return (
              <div key={i} className="border border-gray-800/60 rounded-lg overflow-hidden">
                {/* AIO sentence + citation type badge */}
                <div className="bg-blue-500/5 px-3 py-2 border-b border-gray-800/40 flex items-start gap-2">
                  <p className="text-[11px] text-blue-300 leading-relaxed italic flex-1">&quot;{m.sentence}&quot;</p>
                  <span title={citationType.tip}
                    className={`shrink-0 text-[7px] font-bold px-1.5 py-0.5 rounded border whitespace-nowrap mt-0.5 cursor-help ${citationType.cls}`}>
                    {citationType.label}
                  </span>
                </div>
                {/* Sources */}
                <div className="divide-y divide-gray-800/30">
                  {m.sources.slice(0, 3).map(({ c, pct, matchedHeading, excerpt }, j) => (
                    <SourceRow key={j} c={c} pct={pct} matchedHeading={matchedHeading} excerpt={excerpt} />
                  ))}
                </div>
              </div>
            );
          })}
          <p className="text-[9px] text-gray-700">
            % match = tỷ lệ từ trong câu AIO/keyword xuất hiện trong nội dung đối thủ. &nbsp;
            <span className="text-emerald-700">Trích dẫn trực tiếp ≥55%</span> · <span className="text-amber-700">Hỗn hợp 35–54%</span> · <span className="text-purple-700">Tổng hợp AI &lt;35%</span>
          </p>
        </div>
      )}
    </div>
  );
}

/* ---- CompetitorIntelView — merged Gap Matrix + Signal Matrix + Gemini ---- */
function CompetitorIntelView({ citations, aioText, analysisId }: {
  citations: AIODetail["citations"]; aioText: string; analysisId: number;
}) {
  const [signals, setSignals] = useState<CitationSignal[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [signalsError, setSignalsError] = useState("");

  // Signal Matrix (structural signals from scraped data)
  const autoSignals = useMemo(() => citations.map(c => {
    const h2s = (c.headings || []).filter(h => h.tag?.toUpperCase() === "H2").map(h => h.text.toLowerCase());
    return {
      domain: c.domain, position: c.position, word_count: c.word_count,
      has_tables: c.has_tables, has_lists: c.has_lists,
      has_faq: h2s.some(t => t.includes("faq") || t.includes("frequently") || t.includes("câu hỏi") || t.includes("question")),
      has_definition: h2s.some(t => t.includes("what is") || t.includes("là gì") || t.includes("definition") || t.includes("overview") || !!t.match(/^what /)),
      has_howto: h2s.some(t => t.includes("how to") || t.includes("cách") || t.includes("step") || t.includes("guide") || t.includes("hướng dẫn")),
      heading_count: (c.headings || []).length,
      is_longform: c.word_count > 1500,
    };
  }), [citations]);

  // Gap Matrix topics
  const { topics, domains } = useMemo(() => {
    const counts: Record<string, number> = {};
    citations.forEach(c => (c.headings || []).filter(h => h.tag?.toUpperCase() === "H2").forEach(h => {
      const txt = h.text.toLowerCase().trim();
      counts[txt] = (counts[txt] || 0) + 1;
    }));
    const sortedTopics = Object.entries(counts).sort((a, b) => b[1] - a[1]).slice(0, 15).map(e => e[0]);
    return { topics: sortedTopics, domains: citations.slice(0, 8).map(c => c.domain) };
  }, [citations]);

  const hasH2 = (c: AIODetail["citations"][0], topic: string) =>
    (c.headings || []).filter(h => h.tag?.toUpperCase() === "H2").some(h => h.text.toLowerCase().trim() === topic);

  // AIO Keyword Map
  const aioKeywords = useMemo(() => {
    if (!aioText) return [];
    const stop = new Set(["this","that","with","from","have","they","your","which","when","will","more","also","such","than","into","each","their","about","these","those","content","search","model","models","using","being","other","through"]);
    const words = aioText.toLowerCase().match(/\b[a-z]{5,}\b/g) || [];
    const freq: Record<string, number> = {};
    words.forEach(w => { if (!stop.has(w)) freq[w] = (freq[w] || 0) + 1; });
    return Object.entries(freq).sort((a, b) => b[1] - a[1]).slice(0, 20).map(e => e[0]);
  }, [aioText]);

  const loadSignals = async () => {
    setLoading(true); setSignalsError("");
    try {
      const r = await fetch(`${API}/api/v1/aio/citation-signals/${analysisId}`);
      const d = await r.json();
      if (d.error && (!d.signals || d.signals.length === 0)) { setSignalsError(d.error); setSignals([]); }
      else { setSignals(d.signals || []); if (!(d.signals?.length)) setSignalsError("Gemini không trả về kết quả. Thử lại."); }
    } catch { setSignalsError("Lỗi kết nối API."); }
    setLoading(false);
  };

  return (
    <div className="space-y-4">
      {/* Signal Matrix */}
      <div>
        <p className="text-[10px] font-semibold text-amber-400 uppercase tracking-wider mb-2 flex items-center gap-1.5">
          <Zap size={10} /> Signal Matrix — Cấu trúc từng đối thủ
        </p>
        {autoSignals.length === 0 ? (
          <p className="text-[10px] text-gray-600 italic">Chưa có dữ liệu scrape.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-[10px]">
              <thead>
                <tr className="border-b border-gray-800 text-gray-500">
                  <th className="text-left p-2 min-w-[110px]">Domain</th>
                  <th className="p-1.5 text-center">Từ</th>
                  <th className="p-1.5 text-center">Định nghĩa</th>
                  <th className="p-1.5 text-center">How-to</th>
                  <th className="p-1.5 text-center">FAQ</th>
                  <th className="p-1.5 text-center">Bảng</th>
                  <th className="p-1.5 text-center">List</th>
                  <th className="p-1.5 text-center">1500+từ</th>
                  <th className="p-1.5 text-center">H-tags</th>
                </tr>
              </thead>
              <tbody>
                {autoSignals.map((s, i) => (
                  <tr key={i} className={`border-b border-gray-800/30 ${i % 2 === 0 ? "bg-[#111315]" : ""}`}>
                    <td className="p-2">
                      <span className="text-[8px] text-gray-600 mr-1">#{s.position}</span>
                      <span className="text-emerald-400 font-medium">{s.domain.replace(/^www\./, "").slice(0, 16)}</span>
                    </td>
                    <td className="p-1.5 text-center text-gray-400">{s.word_count.toLocaleString()}</td>
                    {[s.has_definition, s.has_howto, s.has_faq, s.has_tables, s.has_lists, s.is_longform].map((v, j) => (
                      <td key={j} className="p-1.5 text-center">
                        {v ? <span className="text-emerald-400 font-bold">✓</span> : <span className="text-gray-700">✗</span>}
                      </td>
                    ))}
                    <td className="p-1.5 text-center text-gray-400">{s.heading_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Gap Matrix */}
      {topics.length > 0 && (
        <div>
          <p className="text-[10px] font-semibold text-violet-400 uppercase tracking-wider mb-2 flex items-center gap-1.5">
            <Columns size={10} /> Gap Matrix — H2 Topics đối thủ
          </p>
          <div className="overflow-x-auto">
            <table className="w-full text-[10px] border-collapse">
              <thead>
                <tr>
                  <th className="text-left p-2 text-gray-500 font-semibold sticky left-0 bg-[#1A1D21] min-w-[130px] border-b border-gray-800">Topic / H2</th>
                  {domains.map(d => (
                    <th key={d} className="p-2 text-center text-gray-400 font-medium border-b border-gray-800 min-w-[70px]">
                      <span className="truncate block max-w-[70px] mx-auto" title={d}>{d.replace(/^www\./, "").slice(0, 10)}{d.length > 10 ? "…" : ""}</span>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {topics.map((topic, ri) => {
                  const matchCount = citations.slice(0, 8).filter(c => hasH2(c, topic)).length;
                  return (
                    <tr key={ri} className={`${ri % 2 === 0 ? "bg-[#111315]" : "bg-[#1A1D21]"} hover:bg-gray-800/20`}>
                      <td className="p-2 sticky left-0 bg-inherit border-r border-gray-800/50">
                        <div className="flex items-center gap-2">
                          <span className={`text-[8px] px-1 py-0.5 rounded font-bold shrink-0 ${matchCount >= 3 ? "bg-emerald-500/20 text-emerald-400" : matchCount >= 2 ? "bg-amber-500/20 text-amber-400" : "bg-gray-700/50 text-gray-500"}`}>{matchCount}</span>
                          <span className="text-gray-300 capitalize leading-tight">{topic}</span>
                        </div>
                      </td>
                      {citations.slice(0, 8).map(c => (
                        <td key={c.id} className="p-2 text-center border-r border-gray-800/20">
                          {hasH2(c, topic) ? <span className="text-emerald-400 font-bold text-sm">✓</span> : <span className="text-gray-700 text-sm">✗</span>}
                        </td>
                      ))}
                    </tr>
                  );
                })}
              </tbody>
            </table>
            <p className="text-[9px] text-gray-600 mt-1 px-2">Topics theo tần suất. Số cao = section bắt buộc phải có.</p>
          </div>
        </div>
      )}

      {/* AIO Keyword Map */}
      {aioKeywords.length > 0 && (
        <div>
          <p className="text-[10px] font-semibold text-blue-400 uppercase tracking-wider mb-2 flex items-center gap-1.5">
            <Brain size={10} /> AIO Keyword Map — từ khóa Google dùng trong AI Overview
          </p>
          <div className="flex flex-wrap gap-1.5 mb-1">
            {aioKeywords.map((kw, i) => {
              const cnt = citations.filter(c => (c.headings || []).some(h => h.text.toLowerCase().includes(kw))).length;
              return (
                <span key={i} className={`text-[10px] px-2 py-0.5 rounded-full border font-medium ${cnt >= 3 ? "bg-emerald-500/15 text-emerald-400 border-emerald-500/30" : cnt >= 2 ? "bg-amber-500/15 text-amber-400 border-amber-500/30" : cnt >= 1 ? "bg-blue-500/10 text-blue-400 border-blue-500/20" : "bg-gray-800 text-gray-600 border-gray-700"}`}>
                  {kw} <span className="opacity-60 text-[8px]">{cnt}/{citations.length}</span>
                </span>
              );
            })}
          </div>
          <p className="text-[9px] text-gray-600">Xanh = keyword AIO trong ≥3 heading đối thủ → entity bắt buộc.</p>
        </div>
      )}

      {/* Gemini Citation Intelligence */}
      <div>
        <div className="flex items-center justify-between mb-2">
          <p className="text-[10px] font-semibold text-violet-400 uppercase tracking-wider flex items-center gap-1.5">
            <Sparkles size={10} /> Gemini — Lý do AIO chọn từng đối thủ
          </p>
          {!signals && (
            <button onClick={loadSignals} disabled={loading}
              className="text-[10px] bg-violet-500/10 text-violet-400 border border-violet-500/30 px-3 py-1.5 rounded-lg flex items-center gap-1.5 hover:bg-violet-500/20 disabled:opacity-50 transition-all">
              {loading ? <Loader2 size={10} className="animate-spin" /> : <Brain size={10} />}
              {loading ? "Đang phân tích..." : "Phân tích với Gemini"}
            </button>
          )}
        </div>
        {!signals && !loading && <p className="text-[10px] text-gray-600 italic">Nhấn để Gemini giải thích lý do từng đối thủ được AIO chọn.</p>}
        {signalsError && <div className="bg-red-500/5 border border-red-500/20 rounded-lg p-2 mb-2"><p className="text-[10px] text-red-400">{signalsError}</p></div>}
        {signals && signals.length > 0 && (
          <div className="space-y-2">
            {signals.map((s, i: number) => (
              <div key={i} className="bg-[#111315] border border-gray-800/50 rounded-lg p-3">
                <div className="flex items-center justify-between mb-1.5">
                  <span className="text-xs text-emerald-400 font-bold">{s.domain}</span>
                  {s.aio_score && <span className={`text-[9px] px-1.5 py-0.5 rounded font-bold ${s.aio_score >= 8 ? "bg-emerald-500/10 text-emerald-400" : s.aio_score >= 6 ? "bg-amber-500/10 text-amber-400" : "bg-gray-700 text-gray-400"}`}>AIO Score: {s.aio_score}/10</span>}
                </div>
                <p className="text-[11px] text-gray-300 leading-relaxed mb-2">{s.reason}</p>
                {s.key_signals?.length > 0 && (
                  <div className="flex flex-wrap gap-1">
                    {s.key_signals.map((sig: string, j: number) => (
                      <span key={j} className="text-[9px] px-1.5 py-0.5 rounded bg-violet-500/10 text-violet-400 border border-violet-500/20">{sig}</span>
                    ))}
                  </div>
                )}
              </div>
            ))}
            <button onClick={loadSignals} disabled={loading} className="text-[9px] text-gray-600 hover:text-violet-400 flex items-center gap-1 transition-all mt-1">
              <RefreshCw size={9} /> Phân tích lại
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

/* ---- HeadingTreeView ---- */
function HeadingTreeView({ citations }: { citations: AIODetail["citations"] }) {
 const [expanded, setExpanded] = useState<Set<number>>(new Set());

 const toggle = (id: number) => {
   setExpanded(prev => {
     const next = new Set(prev);
     if (next.has(id)) next.delete(id);
     else next.add(id);
     return next;
   });
 };

 const citationsWithHeadings = citations.filter(c => c.headings && c.headings.length > 0);

 if (citationsWithHeadings.length === 0) {
   return (
     <div className="p-6 text-center text-gray-600 text-xs">
       <List size={24} className="mx-auto mb-2 text-gray-700" />
       Không có dữ liệu headings. Cần scrape nội dung trang.
     </div>
   );
 }

 return (
   <div className="space-y-1.5">
     {citationsWithHeadings.map(c => {
       const isOpen = expanded.has(c.id);
       return (
         <div key={c.id} className="bg-[#111315] border border-gray-800/50 rounded-lg overflow-hidden">
           <button
             onClick={() => toggle(c.id)}
             className="w-full flex items-center gap-2 px-3 py-2.5 hover:bg-gray-800/30 transition-all text-left"
           >
             <span className="text-[10px] font-bold text-gray-600 w-5 shrink-0">#{c.position}</span>
             <Globe size={11} className="text-gray-600 shrink-0" />
             <span className="flex-1 text-xs text-emerald-400 font-medium truncate">{c.domain}</span>
             <span className="text-[9px] text-gray-600 shrink-0 mr-1">{c.headings.length} headings</span>
             {isOpen
               ? <ChevronDown size={13} className="text-gray-500 shrink-0" />
               : <ChevronRight size={13} className="text-gray-500 shrink-0" />
             }
           </button>
           {isOpen && (
             <div className="border-t border-gray-800/50 py-2">
               {c.headings.map((h, idx) => (
                 <div
                   key={idx}
                   className={`flex items-start gap-2 px-3 py-1 ${h.tag?.toUpperCase() === "H3" ? "pl-8" : "pl-4"}`}
                 >
                   <span className={`text-[8px] font-bold px-1 py-0.5 rounded shrink-0 mt-0.5 ${
                     h.tag?.toUpperCase() === "H2"
                       ? "bg-emerald-500/10 text-emerald-500"
                       : "bg-gray-700/50 text-gray-500"
                   }`}>{h.tag?.toUpperCase()}</span>
                   <span className={`text-[11px] leading-relaxed ${
                     h.tag?.toUpperCase() === "H2" ? "text-white" : "text-gray-400"
                   }`}>{h.text}</span>
                 </div>
               ))}
             </div>
           )}
         </div>
       );
     })}
   </div>
 );
}

/* ---- GapMatrixView ---- */
function GapMatrixView({ citations }: { citations: AIODetail["citations"] }) {
 const { topics, domains } = useMemo(() => {
   const counts: Record<string, number> = {};
   citations.forEach(c =>
     (c.headings || [])
       .filter(h => h.tag?.toUpperCase() === "H2")
       .forEach(h => {
         const txt = h.text.toLowerCase().trim();
         counts[txt] = (counts[txt] || 0) + 1;
       })
   );
   const sortedTopics = Object.entries(counts)
     .sort((a, b) => b[1] - a[1])
     .slice(0, 15)
     .map(e => e[0]);
   const domains = citations.slice(0, 8).map(c => c.domain);
   return { topics: sortedTopics, domains };
 }, [citations]);

 if (topics.length === 0) {
   return (
     <div className="p-6 text-center text-gray-600 text-xs">
       <Columns size={24} className="mx-auto mb-2 text-gray-700" />
       Không đủ dữ liệu H2 để tạo gap matrix. Cần ít nhất 2 đối thủ có headings.
     </div>
   );
 }

 const hasH2 = (citation: AIODetail["citations"][0], topic: string) =>
   (citation.headings || [])
     .filter(h => h.tag?.toUpperCase() === "H2")
     .some(h => h.text.toLowerCase().trim() === topic);

 return (
   <div className="overflow-x-auto">
     <table className="w-full text-[10px] border-collapse">
       <thead>
         <tr>
           <th className="text-left p-2 text-gray-500 font-semibold sticky left-0 bg-[#1A1D21] min-w-[140px] border-b border-gray-800">
             Topic / H2
           </th>
           {domains.map(d => (
             <th key={d} className="p-2 text-center text-gray-400 font-medium border-b border-gray-800 min-w-[80px]">
               <span className="truncate block max-w-[80px] mx-auto" title={d}>
                 {d.replace(/^www\./, "").slice(0, 12)}{d.length > 12 ? "…" : ""}
               </span>
             </th>
           ))}
         </tr>
       </thead>
       <tbody>
         {topics.map((topic, ri) => {
           const matchCount = citations.slice(0, 8).filter(c => hasH2(c, topic)).length;
           return (
             <tr key={ri} className={`${ri % 2 === 0 ? "bg-[#111315]" : "bg-[#1A1D21]"} hover:bg-gray-800/20`}>
               <td className="p-2 sticky left-0 bg-inherit border-r border-gray-800/50">
                 <div className="flex items-center gap-2">
                   <span className={`text-[8px] px-1 py-0.5 rounded font-bold shrink-0 ${
                     matchCount >= 3 ? "bg-emerald-500/20 text-emerald-400" :
                     matchCount >= 2 ? "bg-amber-500/20 text-amber-400" :
                     "bg-gray-700/50 text-gray-500"
                   }`}>{matchCount}</span>
                   <span className="text-gray-300 capitalize leading-tight">{topic}</span>
                 </div>
               </td>
               {citations.slice(0, 8).map(c => {
                 const has = hasH2(c, topic);
                 return (
                   <td key={c.id} className="p-2 text-center border-r border-gray-800/20">
                     {has
                       ? <span className="text-emerald-400 font-bold text-sm">✓</span>
                       : <span className="text-gray-700 text-sm">✗</span>
                     }
                   </td>
                 );
               })}
             </tr>
           );
         })}
       </tbody>
     </table>
     <p className="text-[9px] text-gray-600 mt-2 px-2">
       Topics sorted by frequency across all competitors. Rows with high count = must-have sections.
     </p>
   </div>
 );
}

/* ---- AIO Text Viewer ---- */
function AIOTextViewer({ text }: { text: string }) {
 const [copied, setCopied] = useState(false);

 const handleCopy = async () => {
   try {
     await navigator.clipboard.writeText(text);
     setCopied(true);
     setTimeout(() => setCopied(false), 2000);
   } catch (err) { console.error("AI Defense action failed:", err); }
 };

 return (
   <div className="bg-[#111315] border border-emerald-500/20 rounded-xl overflow-hidden">
     <div className="flex items-center justify-between px-3 py-2 border-b border-emerald-500/10 bg-emerald-500/5">
       <p className="text-[10px] text-emerald-400 font-semibold flex items-center gap-1.5">
         📋 Google AI Overview Text
       </p>
       <button
         onClick={handleCopy}
         className="flex items-center gap-1 text-[9px] text-gray-400 hover:text-emerald-400 transition-colors px-2 py-1 rounded hover:bg-emerald-500/10"
         title="Copy to clipboard"
       >
         {copied ? <CheckCircle size={11} className="text-emerald-400" /> : <Copy size={11} />}
         {copied ? "Đã copy!" : "Copy"}
       </button>
     </div>
     <div className="max-h-32 overflow-y-auto p-3">
       <p className="text-[11px] text-gray-300 italic leading-relaxed">{text}</p>
     </div>
   </div>
 );
}

/* ---- OptimizeResultPanel ---- */
function OptimizeResultPanel({ result }: { result: OptimizeResult | null }) {
 if (!result) return null;

 const keyword = result.keyword || "";
 const status = result.status || "completed";
 // Gemini returns gap_checklist with {topic, missing, priority, covered_by} — normalise to {topic, has_it, recommendation}
 const gapChecklist: { topic: string; has_it: boolean; recommendation: string }[] = (result.gap_checklist || []).map((item) => ({
   topic: item.topic || "",
   has_it: item.has_it !== undefined ? item.has_it : item.missing === false,
   recommendation: item.recommendation || item.priority || "",
 }));
 const missingEntities: string[] = result.missing_entities || [];
 const missingH2Topics: string[] = result.missing_h2_topics || [];
 const schemaSuggestions: string[] = result.schema_suggestions || [];
 // Gemini returns faq_suggestions as [{q, a}] objects — normalise to strings
 const faqSuggestions: string[] = (result.faq_suggestions || []).map((f) =>
   typeof f === "string" ? f : f?.q ? `${f.q}${f.a ? ` — ${f.a}` : ""}` : String(f)
 );
 const improvementPlan: string = result.improvement_plan || "";

 return (
   <div className="space-y-3">
     {/* Header */}
     <div className="bg-[#1A1D21] border border-emerald-500/20 rounded-xl p-3 flex items-center justify-between">
       <div>
         <p className="text-xs text-gray-500 mb-0.5">Kết quả phân tích gap</p>
         <p className="text-white font-bold text-sm">{keyword}</p>
       </div>
       <span className={`text-[10px] px-2 py-1 rounded-full font-semibold border ${
         status === "completed" ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20" :
         status === "failed" ? "bg-red-500/10 text-red-400 border-red-500/20" :
         "bg-amber-500/10 text-amber-400 border-amber-500/20"
       }`}>
         {status === "completed" ? "Hoàn thành" : status === "failed" ? "Lỗi" : status}
       </span>
     </div>

     {/* Error */}
     {status === "failed" && result.error_message && (
       <div className="bg-red-500/5 border border-red-500/20 rounded-xl p-3">
         <p className="text-xs text-red-400">{result.error_message}</p>
       </div>
     )}

     {/* Gap Checklist */}
     {gapChecklist.length > 0 && (
       <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3">
         <p className="text-[10px] text-amber-400 uppercase tracking-wider mb-2 font-semibold flex items-center gap-1.5">
           <Target size={10} /> Gap Checklist
         </p>
         <div className="space-y-2">
           {gapChecklist.map((item, i) => (
             <div key={i} className={`flex items-start gap-2.5 p-2.5 rounded-lg ${
               item.has_it ? "bg-emerald-500/5 border border-emerald-500/10" : "bg-red-500/5 border border-red-500/10"
             }`}>
               {item.has_it
                 ? <CheckCircle size={13} className="text-emerald-400 shrink-0 mt-0.5" />
                 : <XCircle size={13} className="text-red-400 shrink-0 mt-0.5" />
               }
               <div className="flex-1 min-w-0">
                 <p className="text-xs text-white font-medium">{item.topic}</p>
                 {!item.has_it && item.recommendation && (
                   <p className="text-[10px] text-gray-500 mt-0.5">{item.recommendation}</p>
                 )}
               </div>
             </div>
           ))}
         </div>
       </div>
     )}

     {/* Missing Entities */}
     {missingEntities.length > 0 && (
       <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3">
         <p className="text-[10px] text-blue-400 uppercase tracking-wider mb-2 font-semibold flex items-center gap-1.5">
           <Star size={10} /> Missing Entities
         </p>
         <div className="flex flex-wrap gap-1.5">
           {missingEntities.map((e, i) => (
             <span key={i} className="text-[10px] px-2 py-0.5 rounded-full bg-blue-500/10 text-blue-300 border border-blue-500/20">
               + {e}
             </span>
           ))}
         </div>
       </div>
     )}

     {/* Missing H2 Topics */}
     {missingH2Topics.length > 0 && (
       <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3">
         <p className="text-[10px] text-violet-400 uppercase tracking-wider mb-2 font-semibold flex items-center gap-1.5">
           <FileCode size={10} /> Missing H2 Topics
         </p>
         <div className="flex flex-wrap gap-1.5">
           {missingH2Topics.map((t, i) => (
             <span key={i} className="text-[10px] px-2 py-0.5 rounded-full bg-violet-500/10 text-violet-300 border border-violet-500/20">
               {t}
             </span>
           ))}
         </div>
       </div>
     )}

     {/* Schema Suggestions */}
     {schemaSuggestions.length > 0 && (
       <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3">
         <p className="text-[10px] text-cyan-400 uppercase tracking-wider mb-2 font-semibold flex items-center gap-1.5">
           <FileCode size={10} /> Schema Suggestions
         </p>
         <ul className="space-y-1">
           {schemaSuggestions.map((s, i) => (
             <li key={i} className="flex items-start gap-2 text-xs text-gray-300">
               <span className="text-cyan-500 mt-0.5 shrink-0">•</span>
               {s}
             </li>
           ))}
         </ul>
       </div>
     )}

     {/* FAQ Suggestions */}
     {faqSuggestions.length > 0 && (
       <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3">
         <p className="text-[10px] text-emerald-400 uppercase tracking-wider mb-2 font-semibold flex items-center gap-1.5">
           <Info size={10} /> FAQ Suggestions
         </p>
         <ol className="space-y-1.5">
           {faqSuggestions.map((q, i) => (
             <li key={i} className="flex items-start gap-2 text-xs text-gray-300">
               <span className="text-[9px] font-bold text-emerald-500 bg-emerald-500/10 rounded-full w-4 h-4 flex items-center justify-center shrink-0 mt-0.5">{i + 1}</span>
               {q}
             </li>
           ))}
         </ol>
       </div>
     )}

     {/* Improvement Plan */}
     {improvementPlan && (
       <div className="bg-[#1A1D21] border border-emerald-500/15 rounded-xl p-3">
         <p className="text-[10px] text-emerald-400 uppercase tracking-wider mb-1.5 font-semibold flex items-center gap-1.5">
           <Zap size={10} /> Improvement Plan
         </p>
         <p className="text-xs text-gray-300 leading-relaxed">{improvementPlan}</p>
       </div>
     )}
   </div>
 );
}

/* ---- CitationSignalsView ---- */
function CitationSignalsView({ citations, aioText, analysisId }: { citations: AIODetail["citations"]; aioText: string; analysisId: number }) {
  const [signals, setSignals] = useState<CitationSignal[] | null>(null);
  const [loading, setLoading] = useState(false);

  // Auto-computed structural signals from scraped data
  const autoSignals = useMemo(() => citations.map(c => {
    const h2s = (c.headings || [])
      .filter(h => h.tag?.toUpperCase() === "H2")
      .map(h => h.text.toLowerCase());
    return {
      domain: c.domain,
      position: c.position,
      word_count: c.word_count,
      has_tables: c.has_tables,
      has_lists: c.has_lists,
      has_faq: h2s.some(t => t.includes("faq") || t.includes("frequently") || t.includes("câu hỏi") || t.includes("question")),
      has_definition: h2s.some(t => t.includes("what is") || t.includes("là gì") || t.includes("definition") || t.includes("overview") || t.match(/^what /)),
      has_howto: h2s.some(t => t.includes("how to") || t.includes("cách") || t.includes("step") || t.includes("guide") || t.includes("hướng dẫn")),
      heading_count: (c.headings || []).length,
      is_longform: c.word_count > 1500,
    };
  }), [citations]);

  // Extract key phrases from AIO text (words 5+ chars, filter stopwords)
  const aioKeywords = useMemo(() => {
    if (!aioText) return [];
    const stopwords = new Set(["this", "that", "with", "from", "have", "they", "your", "which", "when", "will", "more", "also", "such", "than", "into", "each", "their", "about", "these", "those", "content", "search", "model", "models", "using", "being", "other", "through"]);
    const words = aioText.toLowerCase().match(/\b[a-z]{5,}\b/g) || [];
    const freq: Record<string, number> = {};
    words.forEach(w => { if (!stopwords.has(w)) freq[w] = (freq[w] || 0) + 1; });
    return Object.entries(freq).sort((a, b) => b[1] - a[1]).slice(0, 20).map(e => e[0]);
  }, [aioText]);

  const [signalsError, setSignalsError] = useState<string>("");

  const loadSignals = async () => {
    setLoading(true);
    setSignalsError("");
    try {
      const r = await fetch(`${API}/api/v1/aio/citation-signals/${analysisId}`);
      const d = await r.json();
      if (d.error && (!d.signals || d.signals.length === 0)) {
        setSignalsError(d.error);
        setSignals([]);
      } else {
        setSignals(d.signals || []);
        if ((d.signals || []).length === 0) {
          setSignalsError("Gemini không trả về kết quả. Thử lại hoặc kiểm tra Gemini API key.");
        }
      }
    } catch {
      setSignalsError("Lỗi kết nối API. Kiểm tra backend logs.");
    }
    setLoading(false);
  };

  return (
    <div className="space-y-4">
      {/* Signal Matrix */}
      <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3">
        <p className="text-[10px] font-semibold text-amber-400 uppercase tracking-wider mb-3 flex items-center gap-1.5">
          <Zap size={10} /> Signal Matrix — Tín hiệu cấu trúc từng đối thủ
        </p>
        {autoSignals.length === 0 ? (
          <p className="text-[10px] text-gray-600 italic">Chưa có dữ liệu scrape.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-[10px]">
              <thead>
                <tr className="border-b border-gray-800 text-gray-500">
                  <th className="text-left p-2 min-w-[120px]">Domain</th>
                  <th className="p-1.5 text-center">Từ</th>
                  <th className="p-1.5 text-center">Định nghĩa</th>
                  <th className="p-1.5 text-center">How-to</th>
                  <th className="p-1.5 text-center">FAQ</th>
                  <th className="p-1.5 text-center">Bảng</th>
                  <th className="p-1.5 text-center">List</th>
                  <th className="p-1.5 text-center">1500+ từ</th>
                  <th className="p-1.5 text-center">H-tags</th>
                </tr>
              </thead>
              <tbody>
                {autoSignals.map((s, i) => (
                  <tr key={i} className={`border-b border-gray-800/30 ${i % 2 === 0 ? "bg-[#111315]" : ""}`}>
                    <td className="p-2">
                      <span className="text-[8px] text-gray-600 mr-1">#{s.position}</span>
                      <span className="text-emerald-400 font-medium">{s.domain.replace(/^www\./, "").slice(0, 18)}</span>
                    </td>
                    <td className="p-1.5 text-center text-gray-400">{s.word_count.toLocaleString()}</td>
                    {[s.has_definition, s.has_howto, s.has_faq, s.has_tables, s.has_lists, s.is_longform].map((v, j) => (
                      <td key={j} className="p-1.5 text-center">
                        {v ? <span className="text-emerald-400 font-bold">✓</span> : <span className="text-gray-700">✗</span>}
                      </td>
                    ))}
                    <td className="p-1.5 text-center text-gray-400">{s.heading_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* AIO Keyword Map */}
      {aioKeywords.length > 0 && (
        <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3">
          <p className="text-[10px] font-semibold text-blue-400 uppercase tracking-wider mb-2 flex items-center gap-1.5">
            <Brain size={10} /> AIO Keyword Map — từ khóa trong AI Overview xuất hiện ở heading đối thủ
          </p>
          <div className="flex flex-wrap gap-1.5 mb-2">
            {aioKeywords.map((kw, i) => {
              const matchCount = citations.filter(c =>
                (c.headings || []).some(h => h.text.toLowerCase().includes(kw))
              ).length;
              return (
                <span key={i} className={`text-[10px] px-2 py-0.5 rounded-full border font-medium ${
                  matchCount >= 3 ? "bg-emerald-500/15 text-emerald-400 border-emerald-500/30" :
                  matchCount >= 2 ? "bg-amber-500/15 text-amber-400 border-amber-500/30" :
                  matchCount >= 1 ? "bg-blue-500/10 text-blue-400 border-blue-500/20" :
                  "bg-gray-800 text-gray-600 border-gray-700"
                }`}>
                  {kw} <span className="opacity-60 text-[8px]">{matchCount}/{citations.length}</span>
                </span>
              );
            })}
          </div>
          <p className="text-[9px] text-gray-600">Xanh lá = keyword AIO xuất hiện trong ≥3 heading đối thủ → entity bắt buộc phải có trong bài của bạn.</p>
        </div>
      )}

      {/* Gemini Citation Intelligence */}
      <div className="bg-[#1A1D21] border border-violet-500/20 rounded-xl p-3">
        <div className="flex items-center justify-between mb-3">
          <p className="text-[10px] font-semibold text-violet-400 uppercase tracking-wider flex items-center gap-1.5">
            <Sparkles size={10} /> Gemini — Lý do AIO chọn từng đối thủ
          </p>
          {!signals && (
            <button onClick={loadSignals} disabled={loading}
              className="text-[10px] bg-violet-500/10 text-violet-400 border border-violet-500/30 px-3 py-1.5 rounded-lg flex items-center gap-1.5 hover:bg-violet-500/20 disabled:opacity-50 transition-all">
              {loading ? <Loader2 size={10} className="animate-spin" /> : <Brain size={10} />}
              {loading ? "Đang phân tích..." : "Phân tích với Gemini AI"}
            </button>
          )}
        </div>

        {!signals && !loading && (
          <p className="text-[10px] text-gray-600 italic">Nhấn để hiểu sâu lý do từng đối thủ được AIO chọn — Gemini phân tích dựa trên heading, format, entity của từng bài.</p>
        )}

        {signalsError && (
          <div className="bg-red-500/5 border border-red-500/20 rounded-lg p-3 mb-2">
            <p className="text-[10px] text-red-400">{signalsError}</p>
          </div>
        )}

        {signals && signals.length > 0 && (
          <div className="space-y-3">
            {signals.map((s, i: number) => (
              <div key={i} className="bg-[#111315] border border-gray-800/50 rounded-lg p-3">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs text-emerald-400 font-bold">{s.domain}</span>
                  {s.aio_score && (
                    <span className={`text-[9px] px-1.5 py-0.5 rounded font-bold ${
                      s.aio_score >= 8 ? "bg-emerald-500/10 text-emerald-400" :
                      s.aio_score >= 6 ? "bg-amber-500/10 text-amber-400" :
                      "bg-gray-700 text-gray-400"
                    }`}>AIO Score: {s.aio_score}/10</span>
                  )}
                </div>
                <p className="text-[11px] text-gray-300 leading-relaxed mb-2">{s.reason}</p>
                {s.key_signals?.length > 0 && (
                  <div className="flex flex-wrap gap-1">
                    {s.key_signals.map((sig: string, j: number) => (
                      <span key={j} className="text-[9px] px-1.5 py-0.5 rounded bg-violet-500/10 text-violet-400 border border-violet-500/20">{sig}</span>
                    ))}
                  </div>
                )}
              </div>
            ))}
            <button onClick={loadSignals} disabled={loading}
              className="text-[9px] text-gray-600 hover:text-violet-400 flex items-center gap-1 transition-all mt-1">
              <RefreshCw size={9} /> Phân tích lại
            </button>
          </div>
        )}
      </div>

    </div>
  );
}

/* ---- Main GeoAttackTab ---- */
function GeoAttackTab({ workspaceId }: { workspaceId: number }) {
 const [analyses, setAnalyses] = useState<AIOAnalysis[]>([]);
 const [selected, setSelected] = useState<AIODetail | null>(null);
 const [analyzing, setAnalyzing] = useState(false);
 const [keyword, setKeyword] = useState("");
 const [batchText, setBatchText] = useState("");
 const [mode, setMode] = useState<"single" | "batch" | "optimize">("single");
 const [toastMsg, setToastMsg] = useState("");
 const [pushingId, setPushingId] = useState<number | null>(null);
 const [locationCode, setLocationCode] = useState(2704);
 const [languageCode, setLanguageCode] = useState("vi");
 const [detailTab, setDetailTab] = useState<"analysis" | "competitors">("analysis");

 // Optimize mode state
 const [optimizeAnalysisId, setOptimizeAnalysisId] = useState<number | null>(null);
 const [optimizeTargetMode, setOptimizeTargetMode] = useState<"url" | "article">("url");
 const [optimizeUrl, setOptimizeUrl] = useState("");
 const [optimizeArticleId, setOptimizeArticleId] = useState<string>("");
 const [articles, setArticles] = useState<{ id: string; title: string }[]>([]);
 const [optimizeResult, setOptimizeResult] = useState<OptimizeResult | null>(null);
 const [optimizing, setOptimizing] = useState(false);
 const [optimizeResultId, setOptimizeResultId] = useState<number | null>(null);

 const toast = (msg: string) => { setToastMsg(msg); setTimeout(() => setToastMsg(""), 3500); };

 const load = useCallback((signal: AbortSignal) => {
     return fetch(`${API}/api/v1/aio/results?workspace_id=${workspaceId}&limit=50`, { signal })
     .then(r => r.json())
     .then(d => { if (!signal.aborted) setAnalyses(d.items || []); })
     .catch(() => {});
 }, [workspaceId]);

 const { loading, refresh: fetchList } = useDefenseLoad(load);

 // Poll running analyses every 3s
 useEffect(() => {
   const hasRunning = analyses.some(a => a.status === "running");
   if (!hasRunning) return;
   const timer = setTimeout(() => fetchList(), 3000);
   return () => clearTimeout(timer);
 }, [analyses, fetchList]);


 // Fetch articles when mode = "optimize"
 useEffect(() => {
   if (mode !== "optimize") return;
   fetch(`${API}/api/v1/articles/items?workspace_id=${workspaceId}&per_page=100`)
     .then(r => r.json())
     .then(d => setArticles(d.articles || d.items || d || []))
     .catch(() => setArticles([]));
 }, [mode, workspaceId]);

 // Poll optimize result
 useEffect(() => {
   if (!optimizeResultId) return;
   let cancelled = false;
   const poll = async () => {
     if (cancelled) return;
     try {
       const r = await fetch(`${API}/api/v1/aio/optimize/${optimizeResultId}`);
       const d = await r.json();
       if (d.status === "completed" || d.status === "failed") {
         setOptimizeResult(d);
         setOptimizing(false);
         setOptimizeResultId(null);
       } else if (!cancelled) {
         setTimeout(poll, 3000);
       }
     } catch {
       if (!cancelled) setTimeout(poll, 3000);
     }
   };
   poll();
   return () => { cancelled = true; };
 }, [optimizeResultId]);

 const detailRequest = useRef<AbortController | null>(null);
 useEffect(() => () => detailRequest.current?.abort(), []);
 const fetchDetail = async (id: number) => {
   detailRequest.current?.abort();
   const controller = new AbortController();
   detailRequest.current = controller;
   try {
     const resp = await fetch(`${API}/api/v1/aio/results/${id}`, { signal: controller.signal });
     const data = await resp.json();
     if (controller.signal.aborted) return;
     if (selected?.id !== data.id) setDetailTab("analysis");
     setSelected(data);
   } catch (error) {
     if (!controller.signal.aborted) console.error("AIO detail load failed:", error);
   }
 };

 const handleAnalyze = async () => {
   if (!keyword.trim()) return;
   setAnalyzing(true);
   try {
     const resp = await fetch(`${API}/api/v1/aio/analyze`, {
       method: "POST",
       headers: { "Content-Type": "application/json" },
       body: JSON.stringify({
         workspace_id: workspaceId,
         keyword: keyword.trim(),
         location_code: locationCode,
         language_code: languageCode,
       }),
     });
     if (!resp.ok) throw new Error("API error");
     const market = MARKET_PRESETS.find(m => m.location_code === locationCode)?.label || locationCode;
     toast(`Đã bắt đầu phân tích "${keyword.trim()}" [${market}] — tự động cập nhật...`);
     setKeyword("");
     fetchList();
   } catch { toast("Lỗi: không thể bắt đầu phân tích"); }
   setAnalyzing(false);
 };

 const handleBatch = async () => {
   const keywords = batchText.split("\n").map(k => k.trim()).filter(Boolean);
   if (!keywords.length) return;
   setAnalyzing(true);
   try {
     const resp = await fetch(`${API}/api/v1/aio/batch`, {
       method: "POST",
       headers: { "Content-Type": "application/json" },
       body: JSON.stringify({
         workspace_id: workspaceId,
         keywords,
         location_code: locationCode,
         language_code: languageCode,
       }),
     });
     if (!resp.ok) throw new Error("API error");
     toast(`Đã phân tích ${keywords.length} keywords!`);
     setBatchText("");
     fetchList();
   } catch { toast("Lỗi batch analysis"); }
   setAnalyzing(false);
 };

 const handleOptimize = async () => {
   if (!optimizeAnalysisId) return;
   const kw = analyses.find(a => a.id === optimizeAnalysisId)?.keyword;
   if (!kw) return;
   setOptimizing(true);
   setOptimizeResult(null);
   try {
     const body: Record<string, unknown> = {
       workspace_id: workspaceId,
       keyword: kw,
       analysis_id: optimizeAnalysisId,
       location_code: locationCode,
       language_code: languageCode,
     };
     if (optimizeUrl) body.target_url = optimizeUrl;
     if (optimizeArticleId) body.article_id = optimizeArticleId;
     const resp = await fetch(`${API}/api/v1/aio/optimize`, {
       method: "POST",
       headers: { "Content-Type": "application/json" },
       body: JSON.stringify(body),
     });
     if (!resp.ok) throw new Error("API error");
     const data = await resp.json();
     if (data.optimize_id) {
       setOptimizeResultId(data.optimize_id);
       toast("Đang phân tích gap... tự động cập nhật khi hoàn thành.");
     } else {
       toast("Lỗi: không nhận được optimize_id");
       setOptimizing(false);
     }
   } catch {
     toast("Lỗi khi gọi optimize API");
     setOptimizing(false);
   }
 };

 const handleDelete = async (id: number, e: React.MouseEvent) => {
   e.stopPropagation();
   await fetch(`${API}/api/v1/aio/results/${id}`, { method: "DELETE" });
   if (selected?.id === id) setSelected(null);
   fetchList();
 };

 const handlePushToContent = async (id: number) => {
   setPushingId(id);
   try {
     const resp = await fetch(`${API}/api/v1/aio/to-content-engine/${id}`, {
       method: "POST",
       headers: { "Content-Type": "application/json" },
       body: JSON.stringify({ workspace_id: workspaceId }),
     });
     const data = await resp.json();
     if (data.article_id) {
       toast(`✅ Đã tạo Article Draft trong Content Engine! Vào Content Engine để viết bài.`);
     } else {
       toast(`❌ Lỗi: ${data.detail || "Không tạo được bài viết"}`);
     }
   } catch {
     toast(`❌ Lỗi kết nối API`);
   }
   setPushingId(null);
 };

 const handleExport = () => {
   window.open(`${API}/api/v1/aio/export/excel?workspace_id=${workspaceId}`, "_blank");
 };

 const handleExportBrief = () => {
   if (!selected) return;
   const citations = selected.citations || [];
   const aioText = selected.aio_text || "";

   // AIO source mapping
   const sentences = aioText.split(/[.!?\n]+/).map(s => s.trim()).filter(s => s.length > 20);
   const mappingLines: string[] = sentences.map(sentence => {
     const words = sentence.toLowerCase().split(/\s+/).filter(w => w.length > 4);
     const matched = citations.filter(c => {
       const content = (c.content_text || "").toLowerCase() + " " +
         ((c.headings || []).map((h) => h.text).join(" ")).toLowerCase();
       const hits = words.filter(w => content.includes(w));
       return hits.length >= Math.max(2, Math.floor(words.length * 0.35));
     });
     return matched.length > 0
       ? `- "${sentence}"\n  → Nguồn: ${matched.map(c => c.domain).join(", ")}`
       : "";
   }).filter(Boolean);

   // Gap topics
   const topicCounts: Record<string, number> = {};
   citations.forEach(c => (c.headings || []).filter((h) => h.tag?.toUpperCase() === "H2").forEach((h) => {
     const t = h.text.toLowerCase().trim();
     topicCounts[t] = (topicCounts[t] || 0) + 1;
   }));
   const gapTopics = Object.entries(topicCounts).sort((a, b) => b[1] - a[1]).slice(0, 10);

   const lines = [
     `# GEO Brief — ${selected.keyword}`,
     `Ngày: ${new Date().toLocaleDateString("vi-VN")}`,
     "",
     "## Google AI Overview Text",
     aioText || "(không có AIO text)",
     "",
     "## AIO Source Mapping — AIO lấy nội dung từ đâu",
     ...(mappingLines.length ? mappingLines : ["(Không đủ dữ liệu scrape để phân tích)"]),
     "",
     "## Gap Matrix — H2 Topics cần bổ sung (đối thủ có nhiều nhất)",
     ...gapTopics.map(([t, c]) => `- ${t.charAt(0).toUpperCase() + t.slice(1)} (${c}/${citations.length} đối thủ)`),
     "",
     "## Search Intent",
     selected.analysis?.search_intent_analysis || "",
     "",
     "## Common Entities (phải đề cập trong bài)",
     (selected.analysis?.common_entities || []).join(", "),
     "",
     "## Information Gap",
     selected.analysis?.information_gap || "",
     "",
     "## Action Plan",
     ...(selected.analysis?.actionable_advice || []).map((a: string, i: number) => `${i + 1}. ${a}`),
   ];

   const blob = new Blob([lines.join("\n")], { type: "text/plain;charset=utf-8" });
   const url = URL.createObjectURL(blob);
   const a = document.createElement("a");
   a.href = url;
   a.download = `geo-brief-${selected.keyword.replace(/\s+/g, "-")}.txt`;
   a.click();
   URL.revokeObjectURL(url);
 };

 const statusColor = (s: AnalysisStatus) => ({
   pending: "text-gray-400",
   running: "text-amber-400",
   completed: "text-emerald-400",
   failed: "text-red-400",
 }[s] || "text-gray-400");

 const statusLabel = (s: AnalysisStatus) => ({
   pending: "Chờ",
   running: "Đang chạy...",
   completed: "Hoàn thành",
   failed: "Lỗi",
 }[s] || s);

 const completedAnalyses = analyses.filter(a => a.status === "completed");

 return (
   <div className="space-y-5">
     {toastMsg && (
       <div className="fixed top-4 right-4 z-50 bg-emerald-500/90 text-white px-4 py-2.5 rounded-xl text-sm shadow-xl">
         {toastMsg}
       </div>
     )}

     {/* Header Banner */}
     <div className="rounded-xl p-4 bg-gradient-to-r from-emerald-500/10 to-cyan-500/10 border border-emerald-500/20">
       <div className="flex items-center gap-3">
         <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-emerald-500 to-cyan-600 flex items-center justify-center shrink-0">
           <Brain size={20} className="text-white" />
         </div>
         <div>
           <p className="text-white font-bold text-sm">GEO Tấn Công — AIO Intelligence</p>
           <p className="text-[10px] text-gray-400 mt-0.5">
             Reverse-engineer đối thủ đang được Google AI Overviews trích dẫn → phân tích Gemini → tạo bài vượt trội
           </p>
         </div>
         <div className="ml-auto flex gap-2">
           <button onClick={handleExport}
             className="text-[10px] bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 px-3 py-1.5 rounded-lg flex items-center gap-1 hover:bg-emerald-500/20 transition-all">
             <FileCode size={10} /> Excel
           </button>
           <button onClick={fetchList}
             className="text-[10px] bg-gray-500/10 text-gray-400 border border-gray-700 px-3 py-1.5 rounded-lg flex items-center gap-1 hover:bg-gray-800 transition-all">
             <RefreshCw size={10} /> Refresh
           </button>
         </div>
       </div>
     </div>

     {/* Input Panel */}
     <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 space-y-3">
       {/* Market selector */}
       <div className="flex items-center gap-2 flex-wrap">
         <span className="text-[10px] text-gray-500 font-medium shrink-0">Market:</span>
         {MARKET_PRESETS.map(m => (
           <button key={m.location_code}
             onClick={() => { setLocationCode(m.location_code); setLanguageCode(m.language_code); }}
             className={`px-2.5 py-1 rounded-lg text-[10px] font-medium transition-all whitespace-nowrap ${
               locationCode === m.location_code
                 ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30"
                 : "bg-gray-800 text-gray-500 border border-gray-700 hover:bg-gray-700"
             }`}>
             {m.label}
           </button>
         ))}
       </div>

       {/* Mode buttons */}
       <div className="flex gap-2 flex-wrap">
         <button onClick={() => setMode("single")}
           className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${mode === "single" ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30" : "bg-gray-800 text-gray-500 border border-gray-700"}`}>
           Từ khóa đơn
         </button>
         <button onClick={() => setMode("batch")}
           className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${mode === "batch" ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30" : "bg-gray-800 text-gray-500 border border-gray-700"}`}>
           Batch (tối đa 50)
         </button>
         <button onClick={() => setMode("optimize")}
           className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all flex items-center gap-1.5 ${mode === "optimize" ? "bg-violet-500/15 text-violet-400 border border-violet-500/30" : "bg-gray-800 text-gray-500 border border-gray-700"}`}>
           <Sparkles size={11} /> Tối Ưu
         </button>
       </div>

       {mode === "single" ? (
         <div className="flex gap-2">
           <input
             value={keyword}
             onChange={e => setKeyword(e.target.value)}
             onKeyDown={e => e.key === "Enter" && handleAnalyze()}
             placeholder="Nhập từ khóa cần phân tích AIO... (Enter để gửi)"
             className="flex-1 bg-[#111315] border border-gray-700 rounded-xl px-4 py-2.5 text-sm text-white placeholder-gray-600 focus:outline-none focus:border-emerald-500/50"
           />
           <button onClick={handleAnalyze} disabled={analyzing || !keyword.trim()}
             className="px-5 py-2.5 bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 disabled:cursor-not-allowed text-black font-bold text-sm rounded-xl flex items-center gap-2 transition-all">
             {analyzing ? <Loader2 size={14} className="animate-spin" /> : <Search size={14} />}
             {analyzing ? "Đang chạy..." : "Phân Tích"}
           </button>
         </div>
       ) : mode === "batch" ? (
         <div className="space-y-2">
           <textarea
             value={batchText}
             onChange={e => setBatchText(e.target.value)}
             placeholder={"Nhập mỗi từ khóa một dòng:\nhosting giá rẻ\ntên miền .vn\nssl certificate"}
             rows={5}
             className="w-full bg-[#111315] border border-gray-700 rounded-xl px-4 py-3 text-sm text-white placeholder-gray-600 focus:outline-none focus:border-emerald-500/50 resize-none"
           />
           <div className="flex items-center justify-between">
             <span className="text-[10px] text-gray-500">
               {batchText.split("\n").filter(k => k.trim()).length} keywords
             </span>
             <button onClick={handleBatch} disabled={analyzing || !batchText.trim()}
               className="px-5 py-2 bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-black font-bold text-sm rounded-xl flex items-center gap-2 transition-all">
               {analyzing ? <Loader2 size={14} className="animate-spin" /> : <Zap size={14} />}
               {analyzing ? "Đang phân tích..." : "Batch Analyze"}
             </button>
           </div>
         </div>
       ) : (
         /* Optimize mode form */
         <div className="space-y-3">
           {/* Select analysis */}
           <div>
             <label className="text-[10px] text-gray-500 font-medium mb-1 block">Chọn phân tích AIO có sẵn</label>
             <select
               value={optimizeAnalysisId ?? ""}
               onChange={e => setOptimizeAnalysisId(e.target.value ? Number(e.target.value) : null)}
               className="w-full bg-[#111315] border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-white focus:outline-none focus:border-violet-500/50"
             >
               <option value="">-- Chọn từ khóa đã phân tích --</option>
               {completedAnalyses.map(a => (
                 <option key={a.id} value={a.id}>{a.keyword}</option>
               ))}
             </select>
             {completedAnalyses.length === 0 && (
               <p className="text-[10px] text-gray-600 mt-1 italic">Chưa có phân tích hoàn thành. Hãy chạy phân tích từ khóa trước.</p>
             )}
           </div>

           {/* Target input */}
           <div>
             <label className="text-[10px] text-gray-500 font-medium mb-1.5 block">Nguồn bài cần tối ưu</label>
             <div className="flex gap-2 mb-2">
               <button
                 onClick={() => setOptimizeTargetMode("url")}
                 className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${optimizeTargetMode === "url" ? "bg-violet-500/15 text-violet-400 border border-violet-500/30" : "bg-gray-800 text-gray-500 border border-gray-700"}`}>
                 Nhập URL
               </button>
               <button
                 onClick={() => setOptimizeTargetMode("article")}
                 className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${optimizeTargetMode === "article" ? "bg-violet-500/15 text-violet-400 border border-violet-500/30" : "bg-gray-800 text-gray-500 border border-gray-700"}`}>
                 Từ danh sách bài
               </button>
             </div>
             {optimizeTargetMode === "url" ? (
               <input
                 value={optimizeUrl}
                 onChange={e => setOptimizeUrl(e.target.value)}
                 placeholder="https://example.com/bai-viet-can-toi-uu"
                 className="w-full bg-[#111315] border border-gray-700 rounded-xl px-4 py-2.5 text-sm text-white placeholder-gray-600 focus:outline-none focus:border-violet-500/50"
               />
             ) : (
               <select
                 value={optimizeArticleId}
                 onChange={e => setOptimizeArticleId(e.target.value)}
                 className="w-full bg-[#111315] border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-white focus:outline-none focus:border-violet-500/50"
               >
                 <option value="">-- Chọn bài viết --</option>
                 {articles.map(a => (
                   <option key={a.id} value={a.id}>{a.title}</option>
                 ))}
               </select>
             )}
           </div>

           {/* Submit */}
           <div className="flex justify-end">
             <button
               onClick={handleOptimize}
               disabled={optimizing || !optimizeAnalysisId || (optimizeTargetMode === "url" && !optimizeUrl) || (optimizeTargetMode === "article" && !optimizeArticleId)}
               className="px-5 py-2.5 bg-violet-500 hover:bg-violet-400 disabled:opacity-50 disabled:cursor-not-allowed text-white font-bold text-sm rounded-xl flex items-center gap-2 transition-all">
               {optimizing ? <Loader2 size={14} className="animate-spin" /> : <Sparkles size={14} />}
               {optimizing ? "Đang phân tích gap..." : "Phân Tích Gap"}
             </button>
           </div>
         </div>
       )}
     </div>

     {/* Optimize Result */}
     {mode === "optimize" && optimizeResult && (
       <OptimizeResultPanel result={optimizeResult} />
     )}

     {/* Results Grid (shown in single/batch mode, or always visible) */}
     {mode !== "optimize" && (
       <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
         {/* Left: List */}
         <div className="space-y-2">
           <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2 flex items-center gap-2">
             <BarChart3 size={12} /> Lịch sử phân tích ({analyses.length})
           </h3>

           {loading && !analyses.length ? (
             <div className="space-y-2">{[...Array(4)].map((_, i) => <Skeleton key={i} className="h-14 w-full" />)}</div>
           ) : analyses.length === 0 ? (
             <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-6 text-center">
               <Brain size={28} className="text-gray-600 mx-auto mb-2" />
               <p className="text-sm text-gray-500">Chưa có phân tích nào</p>
               <p className="text-[10px] text-gray-600 mt-1">Nhập từ khóa và nhấn Phân Tích</p>
             </div>
           ) : (
             analyses.map(a => (
               <div key={a.id}
                 onClick={() => { if (a.status === "completed") fetchDetail(a.id); }}
                 className={`bg-[#1A1D21] border rounded-xl p-3 flex items-center gap-3 transition-all ${a.status === "completed" ? "border-gray-800 cursor-pointer hover:border-emerald-500/30 hover:bg-emerald-500/5" : "border-gray-800/50 cursor-default opacity-70"} ${selected?.id === a.id ? "border-emerald-500/40 bg-emerald-500/5" : ""}`}>
                 <div className="flex-1 min-w-0">
                   <div className="flex items-center gap-2">
                     <p className="text-sm text-white font-medium truncate">{a.keyword}</p>
                     {a.has_ai_overview ? (
                       <span className="text-[9px] px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 shrink-0">AIO ✓</span>
                     ) : a.citation_count > 0 ? (
                       <span className="text-[9px] px-1.5 py-0.5 rounded bg-amber-500/10 text-amber-400 border border-amber-500/20 shrink-0">Organic</span>
                     ) : null}
                   </div>
                   <div className="flex items-center gap-3 mt-1">
                     <span className={`text-[10px] font-semibold flex items-center gap-1 ${statusColor(a.status)}`}>
                       {a.status === "running" && <Loader2 size={9} className="animate-spin" />}
                       {statusLabel(a.status)}
                     </span>
                     {a.citation_count > 0 && <span className="text-[10px] text-gray-500">{a.citation_count} đối thủ</span>}
                     <span className="text-[10px] text-gray-600">{a.ai_provider}</span>
                   </div>
                 </div>
                 <button onClick={(e) => handleDelete(a.id, e)}
                   className="p-1 rounded-lg text-gray-600 hover:text-red-400 hover:bg-red-500/10 transition-all shrink-0">
                   <XCircle size={14} />
                 </button>
               </div>
             ))
           )}
         </div>

         {/* Right: Detail */}
         <div>
           {!selected ? (
             <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-8 text-center h-full flex flex-col items-center justify-center">
               <Eye size={32} className="text-gray-700 mb-3" />
               <p className="text-sm text-gray-500">Chọn một phân tích để xem chi tiết</p>
             </div>
           ) : (
             <div className="space-y-3">
               {/* Keyword header */}
               <div className="bg-[#1A1D21] border border-emerald-500/20 rounded-xl p-4">
                 <div className="flex items-start justify-between gap-3">
                   <div>
                     <p className="text-xs text-gray-500 mb-1">Từ khóa</p>
                     <p className="text-white font-bold">{selected.keyword}</p>
                     <div className="flex items-center gap-2 mt-2 flex-wrap">
                       {selected.has_ai_overview ? (
                         <span className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">Có AI Overview</span>
                       ) : selected.citation_count > 0 ? (
                         <span className="text-[10px] px-2 py-0.5 rounded-full bg-amber-500/10 text-amber-400 border border-amber-500/20">Organic Top 10</span>
                       ) : (
                         <span className="text-[10px] px-2 py-0.5 rounded-full bg-gray-500/10 text-gray-400 border border-gray-500/20">Chưa có AIO</span>
                       )}
                       <span className="text-[10px] px-2 py-0.5 rounded-full bg-blue-500/10 text-blue-400 border border-blue-500/20">
                         {selected.citation_count} {selected.has_ai_overview ? "citations" : "results"}
                       </span>
                     </div>
                   </div>
                   <button onClick={() => handlePushToContent(selected.id)} disabled={pushingId === selected.id}
                     className="shrink-0 px-3 py-2 bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 rounded-xl text-xs font-semibold flex items-center gap-1.5 hover:bg-emerald-500/20 disabled:opacity-50 transition-all whitespace-nowrap">
                     {pushingId === selected.id ? <Loader2 size={12} className="animate-spin" /> : <ArrowRight size={12} />}
                     Tạo bài viết
                   </button>
                 </div>
               </div>

               {/* AIO Text Viewer */}
               {selected.aio_text && selected.aio_text.trim() && (
                 <AIOTextViewer text={selected.aio_text} />
               )}

               {/* Citations — always visible */}
               {selected.citations.length > 0 && (
                 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3">
                   <p className="text-[10px] text-gray-500 uppercase tracking-wider mb-2 font-semibold flex items-center gap-1.5">
                     <Globe size={10} /> {selected.has_ai_overview ? "Đối thủ được AIO trích dẫn" : "Top organic results được phân tích"}
                   </p>
                   <div className="space-y-2">
                     {selected.citations.map(c => (
                       <div key={c.id} className="flex items-center gap-2 bg-[#111315] rounded-lg p-2">
                         <span className="text-[10px] font-bold text-gray-500 w-5 shrink-0">#{c.position}</span>
                         <div className="flex-1 min-w-0">
                           <div className="flex items-center gap-2">
                             <p className="text-xs text-emerald-400 font-medium truncate">{c.domain}</p>
                             {c.has_tables && <span className="text-[8px] px-1 py-0.5 rounded bg-blue-500/10 text-blue-400">TABLE</span>}
                             {c.has_lists && <span className="text-[8px] px-1 py-0.5 rounded bg-violet-500/10 text-violet-400">LIST</span>}
                           </div>
                           <p className="text-[10px] text-gray-500 truncate">{c.page_title || c.url}</p>
                         </div>
                         <span className="text-[9px] text-gray-600 shrink-0">{c.word_count.toLocaleString()} từ</span>
                         <a href={c.url} target="_blank" rel="noopener noreferrer" onClick={e => e.stopPropagation()}
                           className="text-gray-600 hover:text-emerald-400 shrink-0">
                           <ExternalLink size={11} />
                         </a>
                       </div>
                     ))}
                   </div>
                 </div>
               )}

               {/* Sub-tabs */}
               {selected.analysis && (
                 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
                   {/* Tab headers — 2 tabs only */}
                   <div className="flex border-b border-gray-800">
                     <button onClick={() => setDetailTab("analysis")}
                       className={`flex-1 flex items-center justify-center gap-1.5 px-3 py-2.5 text-[11px] font-semibold transition-all ${detailTab === "analysis" ? "bg-emerald-500/10 text-emerald-400 border-b-2 border-emerald-500" : "text-gray-500 hover:text-gray-300 hover:bg-gray-800/30"}`}>
                       <Brain size={11} /> Phân Tích
                     </button>
                     <button onClick={() => setDetailTab("competitors")}
                       className={`flex-1 flex items-center justify-center gap-1.5 px-3 py-2.5 text-[11px] font-semibold transition-all ${detailTab === "competitors" ? "bg-violet-500/10 text-violet-400 border-b-2 border-violet-500" : "text-gray-500 hover:text-gray-300 hover:bg-gray-800/30"}`}>
                       <Sparkles size={11} /> Đối Thủ AIO
                     </button>
                   </div>

                   {/* Tab content */}
                   <div className="p-3">
                     {detailTab === "analysis" && (
                       <div className="space-y-3">
                         {/* AIO Source Mapping — always visible */}
                         <div className="bg-[#111315] border border-blue-500/20 rounded-xl p-3">
                           <p className="text-[10px] text-blue-400 uppercase tracking-wider mb-2 font-semibold flex items-center gap-1.5">
                             <Brain size={10}/> AIO Source Mapping — Google lấy nội dung từ đối thủ nào
                           </p>
                           <AIOSourceMapping aioText={selected.aio_text || ""} citations={selected.citations} keyword={selected.keyword} />
                         </div>

                         <div className="bg-[#111315] border border-gray-800/50 rounded-xl p-3">
                           <p className="text-[10px] text-amber-400 uppercase tracking-wider mb-1.5 font-semibold flex items-center gap-1.5"><Target size={10}/> Search Intent</p>
                           <p className="text-xs text-gray-300 leading-relaxed">{selected.analysis.search_intent_analysis}</p>
                         </div>

                         {selected.analysis.common_entities.length > 0 && (
                           <div className="bg-[#111315] border border-gray-800/50 rounded-xl p-3">
                             <p className="text-[10px] text-blue-400 uppercase tracking-wider mb-2 font-semibold flex items-center gap-1.5"><Star size={10}/> Common Entities</p>
                             <div className="flex flex-wrap gap-1.5">
                               {selected.analysis.common_entities.map((e, i) => (
                                 <span key={i} className="text-[10px] px-2 py-0.5 rounded-full bg-blue-500/10 text-blue-300 border border-blue-500/20">{e}</span>
                               ))}
                             </div>
                           </div>
                         )}

                         <div className="bg-[#111315] border border-gray-800/50 rounded-xl p-3">
                           <p className="text-[10px] text-violet-400 uppercase tracking-wider mb-1.5 font-semibold flex items-center gap-1.5"><FileCode size={10}/> Content Structure</p>
                           <p className="text-xs text-gray-300 leading-relaxed">{selected.analysis.content_structure}</p>
                         </div>

                         <div className="bg-[#111315] border border-red-500/15 rounded-xl p-3">
                           <p className="text-[10px] text-red-400 uppercase tracking-wider mb-1.5 font-semibold flex items-center gap-1.5"><AlertTriangle size={10}/> Information Gap</p>
                           <p className="text-xs text-gray-300 leading-relaxed">{selected.analysis.information_gap}</p>
                         </div>

                         {selected.analysis.actionable_advice.length > 0 && (
                           <div className="bg-[#111315] border border-emerald-500/15 rounded-xl p-3">
                             <p className="text-[10px] text-emerald-400 uppercase tracking-wider mb-2 font-semibold flex items-center gap-1.5"><Zap size={10}/> Action Plan</p>
                             <div className="space-y-2">
                               {selected.analysis.actionable_advice.map((step, i) => (
                                 <div key={i} className="flex items-start gap-2">
                                   <span className="text-[10px] font-bold text-emerald-500 bg-emerald-500/10 rounded-full w-5 h-5 flex items-center justify-center shrink-0 mt-0.5">{i + 1}</span>
                                   <p className="text-xs text-gray-300 leading-relaxed">{step}</p>
                                 </div>
                               ))}
                             </div>
                             <div className="flex gap-2 mt-3">
                               <button onClick={() => handlePushToContent(selected.id)} disabled={pushingId === selected.id}
                                 className="flex-1 py-2 bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-black font-bold text-xs rounded-xl flex items-center justify-center gap-2 transition-all">
                                 {pushingId === selected.id ? <Loader2 size={12} className="animate-spin" /> : <ArrowRight size={12} />}
                                 Tạo Bài Viết
                               </button>
                               <button onClick={handleExportBrief}
                                 className="px-4 py-2 bg-gray-700/50 hover:bg-gray-700 text-gray-300 font-bold text-xs rounded-xl flex items-center gap-1.5 transition-all border border-gray-700">
                                 <FileCode size={12} /> Export Brief
                               </button>
                             </div>
                           </div>
                         )}

                         <p className="text-[9px] text-gray-600 text-right">
                           Phân tích bởi {selected.analysis.ai_provider} • {selected.completed_at ? new Date(selected.completed_at).toLocaleString("vi-VN") : ""}
                         </p>
                       </div>
                     )}

                     {detailTab === "competitors" && (
                       <CompetitorIntelView
                         citations={selected.citations}
                         aioText={selected.aio_text || ""}
                         analysisId={selected.id}
                       />
                     )}
                   </div>
                 </div>
               )}

               {selected.error_message && (
                 <div className="bg-red-500/5 border border-red-500/20 rounded-xl p-3">
                   <p className="text-xs text-red-400">{selected.error_message}</p>
                 </div>
               )}
             </div>
           )}
         </div>
       </div>
     )}
   </div>
 );
}


/* ════════════════════════════════════════════════════════════
   GEO Score — Visibility across AI engines
 ════════════════════════════════════════════════════════════ */

function CheckNowBtn({ checking, onCheck, className = "" }: { checking: boolean; onCheck: () => void; className?: string }) {
  return (
    <button
      onClick={onCheck}
      disabled={checking}
      className={`flex items-center gap-1.5 bg-blue-500/10 text-blue-400 border border-blue-500/30 px-3 py-1.5 rounded-lg text-xs font-semibold hover:bg-blue-500/20 disabled:opacity-50 disabled:cursor-not-allowed transition-all ${className}`}
    >
      {checking ? <Loader2 size={11} className="animate-spin" /> : <RefreshCw size={11} />}
      {checking ? "Đang quét..." : "🔄 Check ngay"}
    </button>
  );
}

function GeoScoreTab({ workspaceId }: { workspaceId: number }) {
  const [summary, setSummary] = useState<GeoSummary | null>(null);
  const [matrix, setMatrix] = useState<GeoMatrix | null>(null);
   const [error, setError] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);
  const [checkMsg, setCheckMsg] = useState<string | null>(null);
  const [expandedKeyword, setExpandedKeyword] = useState<string | null>(null);
  const [keywordDetails, setKeywordDetails] = useState<Record<string, GeoKeywordDetail | null>>({});
  const [loadingDetail, setLoadingDetail] = useState<string | null>(null);

  const load = useCallback((signal: AbortSignal) => {
    return Promise.all([
      fetch(`${API}/api/v1/geo/score/summary?workspace_id=${workspaceId}`, { signal }).then(r => r.json()),
      fetch(`${API}/api/v1/geo/score/compare-engines?workspace_id=${workspaceId}`, { signal }).then(r => r.json()),
    ])
      .then(([s, m]) => {
        if (signal.aborted) return;
        setError(null);
        setSummary(s);
        setMatrix(m);
      })
      .catch(() => { if (!signal.aborted) setError("Không thể tải dữ liệu GEO Score. Thử lại sau."); });
  }, [workspaceId]);

  const { loading, refresh: fetchData } = useDefenseLoad(load);

  const handleCheckNow = async () => {
    setChecking(true);
    setCheckMsg(null);
    try {
      const resp = await fetch(`${API}/api/v1/geo/score/check-now?workspace_id=${workspaceId}`, {
        method: "POST",
      });
      const data = await resp.json();
      if (data.queued) {
        setCheckMsg("Đang quét... (kết quả sau vài phút)");
      } else {
        setCheckMsg(data.message || data.reason || "Đã gửi yêu cầu quét.");
      }
      setTimeout(() => fetchData(), 3000);
    } catch {
      setCheckMsg("Lỗi khi gửi yêu cầu. Thử lại sau.");
    }
    setChecking(false);
  };

  const handleKeywordClick = async (keyword: string) => {
    if (expandedKeyword === keyword) {
      setExpandedKeyword(null);
      return;
    }
    setExpandedKeyword(keyword);
    if (keywordDetails[keyword] !== undefined) return;
    setLoadingDetail(keyword);
    try {
      const resp = await fetch(
        `${API}/api/v1/geo/score/keyword-detail?workspace_id=${workspaceId}&keyword=${encodeURIComponent(keyword)}`
      );
      const data = await resp.json();
      setKeywordDetails(prev => ({ ...prev, [keyword]: data }));
    } catch {
      setKeywordDetails(prev => ({ ...prev, [keyword]: null }));
    }
    setLoadingDetail(null);
  };

  if (loading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-32 w-full" />
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          {[...Array(4)].map((_, i) => <Skeleton key={i} className="h-28" />)}
        </div>
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-red-500/5 border border-red-500/20 rounded-xl p-6 text-center">
        <AlertTriangle size={24} className="mx-auto mb-3 text-red-400" />
        <p className="text-sm text-red-400">{error}</p>
        <button onClick={fetchData} className="mt-3 text-xs bg-red-500/10 text-red-400 border border-red-500/30 px-3 py-1.5 rounded-lg hover:bg-red-500/20 transition-all">
          Thử lại
        </button>
      </div>
    );
  }

  const hasData = summary?.has_data === true;
  const geoScore: number | null = summary?.geo_score ?? null;
  const geoChange = summary?.geo_score_change ?? null;
  const visibilityScore: number | null = summary?.visibility_score ?? null;
  const totalKeywords: number = summary?.total_keywords ?? 0;
  const scannedAt: string | null = summary?.scanned_at ?? null;
  const engines: GeoEngine[] = summary?.engines ?? [];
  const matrixEngines: GeoEngine[] = matrix?.engines ?? [];
  const matrixRows: NonNullable<GeoMatrix["rows"]> = matrix?.rows ?? [];



  // Empty state
  if (!hasData) {
    return (
      <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-10 text-center space-y-4">
        <Globe size={40} className="mx-auto text-gray-700" />
        <div>
          <p className="text-white font-semibold text-sm mb-1">Chưa có dữ liệu GEO Score</p>
          <p className="text-gray-500 text-xs leading-relaxed max-w-md mx-auto">
            Bấm &quot;Check ngay&quot; — hệ thống tự tạo prompt gợi ý + quét Google AI Overview, Gemini, Perplexity (ChatGPT cần OpenAI key riêng). Hoặc tự chọn prompt ở <strong className="text-gray-300">GEO Monitor</strong>.
          </p>
        </div>
        <CheckNowBtn checking={checking} onCheck={handleCheckNow} />
        {checkMsg && <p className="text-xs text-blue-400 mt-1">{checkMsg}</p>}
      </div>
    );
  }

  return (
    <div className="space-y-5">

      {/* ── Header Score Card ── */}
      <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex items-baseline gap-3">
              <span className="text-5xl font-black text-white">{geoScore ?? "—"}</span>
              <span className="text-xl text-gray-500 font-semibold">/100</span>
              {geoChange !== null && geoChange !== 0 && (
                <span className={`text-xs font-bold px-2 py-0.5 rounded-full border ${geoChange >= 0 ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/30" : "bg-red-500/10 text-red-400 border-red-500/30"}`}>
                  {geoChange >= 0 ? `📈 +${geoChange}` : `📉 ${geoChange}`} vs lần trước
                </span>
              )}
            </div>
            <p className="text-gray-400 text-sm">
              Domain xuất hiện trong <strong className="text-white">{visibilityScore ?? "—"}%</strong> câu trả lời AI
            </p>
            <p className="text-gray-600 text-xs">
              {totalKeywords} keyword
              {scannedAt ? ` · cập nhật ${new Date(scannedAt).toLocaleString("vi-VN")}` : ""}
            </p>
          </div>
          <div className="flex flex-col items-start md:items-end gap-2">
            <CheckNowBtn checking={checking} onCheck={handleCheckNow} />
            {checkMsg && <p className="text-[11px] text-blue-400">{checkMsg}</p>}
          </div>
        </div>
      </div>

      {/* ── Engine Cards ── */}
      {engines.length > 0 && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          {engines.map((eng) => {
            const isOff = eng.status === "off";
            const isNotChecked = eng.status === "not_checked";
            const coveragePct = eng.coverage_pct != null ? `${eng.coverage_pct}%` : "N/A";
            return (
              <div
                key={eng.engine}
                className={`bg-[#1A1D21] border rounded-xl p-4 space-y-2 ${isOff ? "border-gray-800/50 opacity-60" : "border-gray-800"}`}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="text-lg">{eng.icon}</span>
                    <span className={`text-xs font-semibold ${isOff ? "text-gray-600" : "text-gray-300"}`}>{eng.name}</span>
                  </div>
                  {eng.status === "on" && (
                    <span className="text-[9px] px-1.5 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 font-semibold">✅ ON</span>
                  )}
                  {isNotChecked && (
                    <span className="text-[9px] px-1.5 py-0.5 rounded-full bg-gray-500/10 text-gray-500 border border-gray-700 font-semibold">⏸ Chưa quét</span>
                  )}
                  {isOff && (
                    <span title={eng.note || "Engine chưa được bật"} className="text-[9px] px-1.5 py-0.5 rounded-full bg-gray-700/30 text-gray-600 border border-gray-700/50 font-semibold cursor-help">⚙️ OFF</span>
                  )}
                </div>
                <div>
                  <p className={`text-2xl font-black ${isOff || isNotChecked ? "text-gray-600" : "text-white"}`}>{coveragePct}</p>
                  <p className="text-[10px] text-gray-600">
                    {eng.cited != null ? `${eng.cited}/${eng.total} keyword` : `${eng.total} keyword`}
                  </p>
                </div>
                {isOff && eng.note && (
                  <p className="text-[9px] text-gray-600 leading-tight">{eng.note}</p>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* ── Keyword Matrix Table ── */}
      {matrixRows.length > 0 && (
        <div className="space-y-2">
          {/* Info banner */}
          <div className="flex items-start gap-2.5 bg-blue-500/5 border border-blue-500/20 rounded-xl px-4 py-3">
            <Info size={14} className="text-blue-400 mt-0.5 shrink-0" />
            <p className="text-[11px] text-blue-300/80 leading-relaxed">
              <span className="font-semibold text-blue-300">💡 Mỗi keyword là một câu hỏi khách hàng có thể hỏi AI</span> — tự sinh từ prompt + ngành nghề bạn nhập, hoặc bạn tự cấu hình ở tab <span className="text-white font-medium">AI Visibility (GEO Monitor)</span>. Bấm vào một dòng để xem từng AI trả lời thế nào và trích dẫn URL nào của bạn.
            </p>
          </div>

          <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
            <div className="flex items-center justify-between p-4 border-b border-gray-800">
              <h3 className="text-white font-bold text-sm flex items-center gap-2">
                <Globe size={14} className="text-blue-400" />
                So sánh Keyword theo Engine
              </h3>
              <span className="text-[10px] text-gray-600">{matrixRows.length} keyword · {matrixEngines.length} engine</span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b border-gray-800 text-gray-500">
                    <th className="p-3 text-left whitespace-nowrap">Keyword</th>
                    {matrixEngines.map((e) => (
                      <th key={e.engine} className="p-3 text-center whitespace-nowrap">
                        <span className="mr-1">{e.icon}</span>{e.name}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {matrixRows.map((row, i: number) => {
                    const isExpanded = expandedKeyword === row.keyword;
                    const rowBg =
                      row.color === "green" ? "bg-emerald-500/5" :
                      row.color === "yellow" ? "bg-amber-500/5" :
                      row.color === "red" ? "bg-red-500/5" : "";
                    const detail = keywordDetails[row.keyword];
                    const isLoadingThisRow = loadingDetail === row.keyword;
                    return (
                      <React.Fragment key={i}>
                        <tr
                          onClick={() => handleKeywordClick(row.keyword)}
                          className={`border-b border-gray-800/50 cursor-pointer transition-colors ${isExpanded ? "bg-blue-500/10 border-blue-500/20" : `${rowBg} hover:bg-gray-800/30`}`}
                        >
                          <td className="p-3">
                            <span className="flex items-center gap-1.5">
                              <span className={`text-[10px] transition-transform inline-block ${isExpanded ? "text-blue-400" : "text-gray-600"}`}>
                                {isExpanded ? "▾" : "▸"}
                              </span>
                              <span className={`font-medium ${isExpanded ? "text-blue-300" : "text-white"}`}>{row.keyword}</span>
                            </span>
                          </td>
                          {matrixEngines.map((e) => {
                            const cell = row.cells?.[e.engine];
                            if (!cell || cell.state === "na") {
                              return <td key={e.engine} className="p-3 text-center text-gray-600">–</td>;
                            }
                            if (cell.state === "cited") {
                              return (
                                <td key={e.engine} className="p-3 text-center">
                                  {cell.url ? (
                                    <a href={cell.url} target="_blank" rel="noreferrer" onClick={ev => ev.stopPropagation()} className="inline-flex items-center gap-0.5 text-emerald-400 hover:text-emerald-300 transition-colors" title={cell.url}>
                                      ✅{cell.position != null && <span className="text-[9px] text-emerald-600 ml-0.5">#{cell.position}</span>}
                                    </a>
                                  ) : (
                                    <span className="text-emerald-400">✅</span>
                                  )}
                                </td>
                              );
                            }
                            if (cell.state === "mentioned") {
                              return <td key={e.engine} className="p-3 text-center text-amber-400">⚠️</td>;
                            }
                            return <td key={e.engine} className="p-3 text-center text-gray-600">❌</td>;
                          })}
                        </tr>
                        {isExpanded && (
                          <tr className="border-b border-blue-500/20 bg-[#12151A]">
                            <td colSpan={matrixEngines.length + 1} className="p-0">
                              <div className="px-4 py-4">
                                {isLoadingThisRow && (
                                  <div className="flex items-center gap-2 text-xs text-gray-500 py-2">
                                    <Loader2 size={13} className="animate-spin text-blue-400" />
                                    <span>Đang tải chi tiết...</span>
                                  </div>
                                )}
                                {!isLoadingThisRow && detail === null && (
                                  <p className="text-xs text-red-400/70 py-1">Không thể tải chi tiết keyword này. Thử lại sau.</p>
                                )}
                                {!isLoadingThisRow && detail && (
                                  <div className="space-y-3">
                                    {/* Search volume */}
                                    {detail.search_volume > 0 && (
                                      <p className="text-[11px] text-gray-500">
                                        <span className="text-gray-400 font-medium">~{detail.search_volume.toLocaleString()}</span> lượt tìm/tháng (ước tính)
                                      </p>
                                    )}
                                    {/* Engine cards grid */}
                                    {detail.engines?.length > 0 ? (
                                      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                                        {detail.engines.map((eng) => {
                                          const isNa = !eng.checked || eng.state === "na";
                                          const stateBadge =
                                            eng.state === "cited"
                                              ? { label: `✅ Được trích dẫn${eng.citation_position != null ? ` #${eng.citation_position}` : ""}`, cls: "bg-emerald-500/10 text-emerald-400 border-emerald-500/25" }
                                              : eng.state === "mentioned"
                                              ? { label: "⚠️ Có nhắc tên", cls: "bg-amber-500/10 text-amber-400 border-amber-500/25" }
                                              : eng.state === "none"
                                              ? { label: "❌ Không xuất hiện", cls: "bg-red-500/10 text-red-400 border-red-500/25" }
                                              : { label: "⏸ Chưa quét engine này", cls: "bg-gray-700/40 text-gray-500 border-gray-700/60" };
                                          return (
                                            <div
                                              key={eng.engine}
                                              className={`rounded-xl border p-3 space-y-2 ${isNa ? "border-gray-800/60 opacity-70" : "border-gray-700/60 bg-[#1A1D21]"}`}
                                            >
                                              {/* Engine header */}
                                              <div className="flex items-center justify-between gap-2 flex-wrap">
                                                <div className="flex items-center gap-1.5">
                                                  <span className="text-base">{eng.icon}</span>
                                                  <span className="text-xs font-semibold text-gray-300">{eng.name}</span>
                                                </div>
                                                <span className={`text-[10px] px-2 py-0.5 rounded-full border font-semibold whitespace-nowrap ${stateBadge.cls}`}>
                                                  {stateBadge.label}
                                                </span>
                                              </div>
                                              {/* Answer snippet */}
                                              {!isNa && eng.answer_snippet && (
                                                <div className="border-l-2 border-gray-700 pl-2.5">
                                                  <p className="text-[10px] text-gray-500 mb-0.5 font-medium">AI trả lời:</p>
                                                  <p className="text-[11px] text-gray-400 italic leading-relaxed line-clamp-4">&ldquo;{eng.answer_snippet}&rdquo;</p>
                                                </div>
                                              )}
                                              {/* Citation URL */}
                                              {!isNa && eng.citation_url && (
                                                <div className="flex items-start gap-1.5">
                                                  <span className="text-[10px] text-gray-500 font-medium shrink-0 mt-0.5">🔗 Nguồn AI trích dẫn:</span>
                                                  <a
                                                    href={eng.citation_url}
                                                    target="_blank"
                                                    rel="noreferrer"
                                                    onClick={ev => ev.stopPropagation()}
                                                    className="text-[10px] text-blue-400 hover:text-blue-300 underline underline-offset-2 break-all line-clamp-2 transition-colors"
                                                    title={eng.citation_url}
                                                  >
                                                    {eng.citation_url}
                                                  </a>
                                                </div>
                                              )}
                                              {/* Gap hint */}
                                              {!isNa && (eng.state === "none" || eng.state === "mentioned") && (
                                                <p className="text-[10px] text-gray-600 border-t border-gray-800/60 pt-1.5 mt-1">
                                                  → Cơ hội: tối ưu bài viết để engine này trích dẫn bạn.
                                                </p>
                                              )}
                                            </div>
                                          );
                                        })}
                                      </div>
                                    ) : (
                                      <p className="text-xs text-gray-600">Chưa có dữ liệu chi tiết cho keyword này.</p>
                                    )}
                                  </div>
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
            <div className="p-3 border-t border-gray-800/50 flex items-center gap-4 text-[10px] text-gray-600">
              <span><span className="text-emerald-400">✅</span> Cited — domain được trích dẫn</span>
              <span><span className="text-amber-400">⚠️</span> Mentioned — đề cập không link</span>
              <span><span className="text-gray-600">❌</span> None — không xuất hiện</span>
              <span>– N/A</span>
            </div>
          </div>
        </div>
      )}

      {/* No matrix data but has summary */}
      {matrixRows.length === 0 && hasData && (
        <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-6 text-center">
          <BarChart3 size={28} className="mx-auto mb-3 text-gray-700" />
          <p className="text-gray-500 text-xs">Chưa có dữ liệu so sánh keyword. Bấm <strong className="text-gray-300">Check ngay</strong> để quét.</p>
        </div>
      )}

    </div>
  );
}
