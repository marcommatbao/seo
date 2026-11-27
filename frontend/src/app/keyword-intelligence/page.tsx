"use client";

import React, { useState, useCallback, useEffect, useRef } from "react";
import { useRouter } from "next/navigation";
import {
 Target,
 Loader2,
 AlertCircle,
 Sparkles,
 Layers,
 BarChart3,
 ArrowRight,
 FileText,
 Link2,
 Crown,
 ChevronDown,
 ChevronUp,
 Search,
 TrendingUp,
 Globe,
 Clipboard,
 CheckCircle,
 Zap,
 Bell,
 BellRing,
 Eye,
 CheckCheck,
 RefreshCw,
 ArrowDown,
 ArrowUp,
 AlertTriangle,
 Info,
 X,
 Download,
 FileSpreadsheet,
 Upload,
 Filter,
 Building2,
 Waves,
 Star,
 CalendarDays,
 Clock,
 CalendarCheck,
 Link,
 MessageCircleQuestion,
 Lightbulb,
 Network,
 List,
  DollarSign,
} from "lucide-react";
import CompetitorOrganicResults from "./CompetitorOrganicResults";
import CompetitorAdsResults from "./CompetitorAdsResults";
import KeywordAdsLookup from "./KeywordAdsLookup";
import ResearchHistory from "./ResearchHistory";
import { WorkspaceSwitcher } from "@/components/WorkspaceSwitcher";
import TopicalMapVisualization from "./TopicalMapVisualization";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "";

// ── Types ────────────────────────────────────────────────────────────

interface KeywordItem {
 keyword: string;
 search_volume: number | null;
 keyword_difficulty: number | null;
 search_intent: string | null;
 is_pillar: boolean;
 cpc: number | null;
 competition: number | null;
 competition_level: string | null;
 data_source: string | null;
 organic_ctr?: number;
 business_value?: number;
 seasonality?: number[];
 kd_reason?: string;
 kd_breakdown?: {
  competition: string;
  content_quality: string;
  authority: string;
 };
}

interface SupportingContent {
 keyword: string;
 content_type: string;
 word_count_estimate: number;
 search_intent: string;
 status: string;
}

interface TopicCluster {
 cluster_id: number;
 cluster_name: string;
 pillar_keyword: string;
 pillar_content_type: string;
 pillar_word_count: number;
 pillar_search_volume: number | null;
 pillar_status: string;
 keywords: KeywordItem[];
 supporting_content: SupportingContent[];
 total_search_volume: number | null;
 cluster_difficulty: string | null;
}

interface ClusterResponse {
 success: boolean;
 total_keywords: number;
 total_clusters: number;
 total_pillar_articles: number;
 total_supporting_articles: number;
 clusters: TopicCluster[];
 content_types_breakdown: Record<string, number>;
 total_estimated_words: number;
}

interface ContentGapItem {
 keyword: string;
 gap_type: string;
 search_volume: number | null;
 competitor_position: number | null;
 competitor_domain: string;
 our_position: number | null;
 traffic_opportunity: number | null;
 suggested_action: string;
 suggested_content_type: string;
 priority: string;
 organic_ctr?: number;
 business_value?: number;
 seasonality?: number[];
 our_url?: string | null;
}

interface ContentGapResponse {
 success: boolean;
 domain: string;
 competitors_analyzed: string[];
 total_gaps: number;
 content_gaps: ContentGapItem[];
 optimization_gaps: ContentGapItem[];
}

// ── Alert Types ──────────────────────────────────────────────────────

interface KeywordAlertItem {
 id: number;
 workspace_id: number;
 keyword: string;
 alert_type: string;
 severity: string;
 old_value: number | null;
 new_value: number | null;
 change_value: number | null;
 change_pct: number | null;
 message: string;
 is_read: boolean;
 created_at: string;
}

interface AlertSummary {
 total: number;
 unread: number;
 by_severity: Record<string, number>;
 recent_7d: number;
 recent_critical: number;
 recent_warning: number;
 recent_gains: number;
}

// ── Main Page ────────────────────────────────────────────────────────

type InputMode = "keywords" | "domain";
type ActiveTab = "clusters" | "content-gap" | "trends" | "competitor-organic" | "competitor-ads" | "keyword-ads-lookup" | "topical-map";

interface TrendItem {
 trend_data: number[];
 dates: string[];
 avg_index: number;
 peak_index: number;
 trend_direction: string;
 error?: string;
}

interface TrendingItem {
 keyword: string;
 rank: number;
}

export default function KeywordIntelligencePage() {
 const [inputMode, setInputMode] = useState<InputMode>("keywords");
 const [keywordsText, setKeywordsText] = useState("");
 const [domain, setDomain] = useState("");
 const [competitors, setCompetitors] = useState("");
 const [language, setLanguage] = useState("vi");

 const [loading, setLoading] = useState(false);
 const [error, setError] = useState<string | null>(null);
 const [clusterResult, setClusterResult] = useState<ClusterResponse | null>(null);

 const [gapLoading, setGapLoading] = useState(false);
 const [gapResult, setGapResult] = useState<ContentGapResponse | null>(null);

 const [activeTab, setActiveTab] = useState<ActiveTab>("clusters");

 // ── Export & Filter State ─────────────────────────────────────────
 const [kwFilter, setKwFilter] = useState<string>("all");
 const [showPDFModal, setShowPDFModal] = useState(false);
 const [pdfType, setPdfType] = useState<"internal" | "client">("internal");
 const [clientName, setClientName] = useState("");
 const [clientLogo, setClientLogo] = useState<string | null>(null);
 const [pdfLoading, setPdfLoading] = useState(false);
 const [seasonalResult, setSeasonalResult] = useState<any[]>([]);
 const [seasonalLoading, setSeasonalLoading] = useState(false);
 const [showSeasonal, setShowSeasonal] = useState(false);

 // ── Router for navigation ─────────────────────────────────────────
 const router = useRouter();

 // ── Trends State ─────────────────────────────────────────────────
 const [trendsLoading, setTrendsLoading] = useState(false);
 const [trendsResult, setTrendsResult] = useState<Record<string, TrendItem> | null>(null);
 const [trendingNow, setTrendingNow] = useState<TrendingItem[]>([]);
 const [trendingLoading, setTrendingLoading] = useState(false);

 // ── Cluster Plan Modal State ──────────────────────────────────────
 const [clusterPlanModal, setClusterPlanModal] = useState(false);
 const [clusterPlanCluster, setClusterPlanCluster] = useState<TopicCluster | null>(null);
 const [clusterPlanDate, setClusterPlanDate] = useState("");
 const [clusterPlanTime, setClusterPlanTime] = useState("08:00");
 const [clusterPlanResult, setClusterPlanResult] = useState<any>(null);
 const [clusterPlanLoading, setClusterPlanLoading] = useState(false);
 const [clusterPlanConfirming, setClusterPlanConfirming] = useState(false);
 const [clusterPlanDone, setClusterPlanDone] = useState(false);

  // ── Competitor Organic State ────────────────────────────────────
  const [compOrgLoading, setCompOrgLoading] = useState(false);
  const [compOrgResult, setCompOrgResult] = useState<any>(null);
  const [compOrgDomainFilter, setCompOrgDomainFilter] = useState<string>("all");
  const [compOrgSort, setCompOrgSort] = useState<{col: string; dir: "asc"|"desc"}>({col: "search_volume", dir: "desc"});
  const [compOrgPosFilter, setCompOrgPosFilter] = useState<string>("all");
  const [compOrgLimit, setCompOrgLimit] = useState<number>(50);

  // ── Competitor Ads State ────────────────────────────────────
  const [compAdsLoading, setCompAdsLoading] = useState(false);
  const [compAdsResult, setCompAdsResult] = useState<any>(null);

// ── SERP Overview State ─────────────────────────────────────────
 const [serpKeyword, setSerpKeyword] = useState<string | null>(null);
 const [serpData, setSerpData] = useState<any>(null);
 const [serpLoading, setSerpLoading] = useState(false);

 const handleSerpOverview = useCallback(async (keyword: string) => {
 setSerpKeyword(keyword);
 setSerpLoading(true);
 setSerpData(null);
 try {
 const res = await fetch(`${API_BASE}/api/v1/keyword/serp-overview?keyword=${encodeURIComponent(keyword)}&language=${language}`, {
 method: "POST",
 });
 if (res.ok) {
 const data = await res.json();
 setSerpData(data);
 }
 } catch (e) { console.error("SERP overview error", e); }
 finally { setSerpLoading(false); }
 }, [language]);

 // ── KD Enhancement State ─────────────────────────────────────────
 const [enhancingKD, setEnhancingKD] = useState<string | null>(null);

 const handleEnhanceKD = async (keywordObj: KeywordItem) => {
  try {
   setEnhancingKD(keywordObj.keyword);
   const res = await fetch(`${API_BASE}/api/v1/keyword/enhance-kd`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
     keyword: keywordObj.keyword,
     base_kd: keywordObj.keyword_difficulty,
     language: language,
    }),
   });
   const data = await res.json();
   if (data.success && data.enhanced_kd != null) {
    setClusterResult(prev => {
     if (!prev) return prev;
     return {
      ...prev,
      clusters: prev.clusters.map(cluster => ({
       ...cluster,
       keywords: cluster.keywords.map(kw =>
        kw.keyword === keywordObj.keyword
         ? {
           ...kw,
           keyword_difficulty: data.enhanced_kd,
           kd_reason: data.reason,
           kd_breakdown: data.breakdown,
          }
         : kw
       ),
      })),
     };
    });
   }
  } catch (err) {
   console.error("Lỗi enhance KD:", err);
  } finally {
   setEnhancingKD(null);
  }
 };

 // ── Keyword Sources State ───────────────────────────────────────
 const [suggestLoading, setSuggestLoading] = useState(false);
 const [suggestResult, setSuggestResult] = useState<{ total: number; keywords: any[] } | null>(null);
 const [paaLoading, setPaaLoading] = useState(false);
 const [paaResult, setPaaResult] = useState<any>(null);
 const [autoCompLoading, setAutoCompLoading] = useState(false);

 // ── Toast & Textarea Ref ──────────────────────────────────────
 const textareaRef = useRef<HTMLTextAreaElement>(null);
 const [toast, setToast] = useState<{ message: string; type: "success" | "info" | "error" } | null>(null);
 const toastTimeout = useRef<NodeJS.Timeout | null>(null);

 const showToast = useCallback((message: string, type: "success" | "info" | "error" = "success") => {
 if (toastTimeout.current) clearTimeout(toastTimeout.current);
 setToast({ message, type });
 toastTimeout.current = setTimeout(() => setToast(null), 5000);
 }, []);

 const scrollTextareaToBottom = useCallback(() => {
 setTimeout(() => {
 if (textareaRef.current) {
 textareaRef.current.scrollTop = textareaRef.current.scrollHeight;
 textareaRef.current.style.borderColor = '#a78bfa';
 setTimeout(() => {
 if (textareaRef.current) textareaRef.current.style.borderColor = '';
 }, 1500);
 }
 }, 100);
 }, []);

 // ── Alert State ───────────────────────────────────────────────────
 const [alertWorkspaceId, setAlertWorkspaceId] = useState(0);
 // Tăng lên sau mỗi lượt chạy để bảng Lịch sử tự tải lại.
 const [historyKey, setHistoryKey] = useState(0);
 // Dựng lại kết quả một lượt cũ vào đúng ô state của nó. Trả về false khi
 // loại đó chưa dựng lại được, để bảng Lịch sử nói thật thay vì im lặng.
 const restoreRun = (action: string, result: unknown): boolean => {
   switch (action) {
     case "cluster":            setClusterResult(result as ClusterResponse); setActiveTab("clusters"); return true;
     case "content_gap":        setGapResult(result as ContentGapResponse); setActiveTab("content-gap"); return true;
     case "competitor_organic": setCompOrgResult(result); setActiveTab("competitor-organic"); return true;
     case "competitor_ads":     setCompAdsResult(result); setActiveTab("competitor-ads"); return true;
     default: return false;
   }
 };
 const [workspaces, setWorkspaces] = useState<any[]>([]);
 const [alerts, setAlerts] = useState<KeywordAlertItem[]>([]);
 const [alertSummary, setAlertSummary] = useState<AlertSummary | null>(null);
 const [alertsExpanded, setAlertsExpanded] = useState(false);
 const [alertFilter, setAlertFilter] = useState<string>("all");
 const [alertsLoading, setAlertsLoading] = useState(false);
 const [checkLoading, setCheckLoading] = useState(false);

 // Fetch workspaces
 useEffect(() => {
 fetch(`${API_BASE}/api/v1/workspaces/`)
 .then(r => r.json())
 .then(d => {
 const wsList = d.workspaces || [];
 setWorkspaces(wsList);
 if (wsList.length > 0 && alertWorkspaceId === 0) setAlertWorkspaceId(wsList[0].id);
 })
 .catch(() => {});
 }, []);

 // Fetch alerts when workspace changes
 useEffect(() => {
 if (!alertWorkspaceId) return;
 const fetchAlerts = async () => {
 setAlertsLoading(true);
 try {
 const [alertsRes, summaryRes] = await Promise.all([
 fetch(`${API_BASE}/api/v1/keyword-alerts/${alertWorkspaceId}?limit=50`),
 fetch(`${API_BASE}/api/v1/keyword-alerts/${alertWorkspaceId}/summary`),
 ]);
 const alertsData = await alertsRes.json();
 const summaryData = await summaryRes.json();
 setAlerts(alertsData.alerts || []);
 setAlertSummary(summaryData);
 } catch (e) {
 // Use console.warn instead of console.error to prevent Next.js 15 throwing a red overlay for caught network errors (e.g., when the server is restarting)
 console.warn("Mất kết nối backend khi tải alerts", e); 
 }
 finally { setAlertsLoading(false); }
 };
 fetchAlerts();
 }, [alertWorkspaceId]);

 const handleMarkRead = async (ids: number[]) => {
 await fetch(`${API_BASE}/api/v1/keyword-alerts/mark-read`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ alert_ids: ids }),
 });
 setAlerts(prev => prev.map(a => ids.includes(a.id) ? { ...a, is_read: true } : a));
 setAlertSummary(prev => prev ? { ...prev, unread: Math.max(0, prev.unread - ids.length) } : prev);
 };

 const handleMarkAllRead = async () => {
 await fetch(`${API_BASE}/api/v1/keyword-alerts/mark-all-read/${alertWorkspaceId}`, { method: "POST" });
 setAlerts(prev => prev.map(a => ({ ...a, is_read: true })));
 setAlertSummary(prev => prev ? { ...prev, unread: 0 } : prev);
 };

 const handleRunCheck = async () => {
 if (!alertWorkspaceId) return;
 setCheckLoading(true);
 try {
 const res = await fetch(`${API_BASE}/api/v1/keyword-alerts/run-check/${alertWorkspaceId}`, { method: "POST" });
 const data = await res.json();
 // Refresh alerts list
 const alertsRes = await fetch(`${API_BASE}/api/v1/keyword-alerts/${alertWorkspaceId}?limit=50`);
 const alertsData = await alertsRes.json();
 setAlerts(alertsData.alerts || []);
 const summaryRes = await fetch(`${API_BASE}/api/v1/keyword-alerts/${alertWorkspaceId}/summary`);
 const summaryData = await summaryRes.json();
 setAlertSummary(summaryData);
 } catch (e) { console.error("Run check failed", e); }
 finally { setCheckLoading(false); }
 };

 const filteredAlerts = alertFilter === "all"
 ? alerts
 : alertFilter === "unread"
 ? alerts.filter(a => !a.is_read)
 : alerts.filter(a => a.severity === alertFilter);

 // ── Cluster Keywords ─────────────────────────────────────────────

 const handleCluster = useCallback(async () => {
 setLoading(true); setError(null); setClusterResult(null);
 try {
 const keywords = inputMode === "keywords"
 ? keywordsText.split("\n").map(k => k.trim()).filter(Boolean)
 : [];
 const domainVal = inputMode === "domain" ? domain.trim() : undefined;

 if (!keywords.length && !domainVal) {
 setError("Cần nhập danh sách keywords hoặc domain để phân tích.");
 return;
 }

 const competitorDomains = competitors.split("\n").map(c => c.trim()).filter(Boolean);

 const res = await fetch(`${API_BASE}/api/v1/keyword/cluster`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 keywords,
 domain: domainVal || null,
 competitor_domains: competitorDomains,
 language,
 workspace_id: alertWorkspaceId || null,
 }),
 });
 const data = await res.json();
 if (!res.ok) throw new Error(data.detail || "Lỗi clustering");
 setClusterResult(data);
 setHistoryKey((k) => k + 1);
 setActiveTab("clusters");
 } catch (e: unknown) {
 if (e instanceof Error) {
 setError(e.message);
 } else {
 setError(typeof e === "string" ? e : JSON.stringify(e));
 }
 } finally { setLoading(false); }
 }, [inputMode, keywordsText, domain, competitors, language]);

 // ── Content Gap ──────────────────────────────────────────────────

 const handleContentGap = useCallback(async () => {
 const keywords = keywordsText.split("\n").map(k => k.trim()).filter(Boolean);
 const domainVal = domain.trim();
 const competitorDomains = competitors.split("\n").map(c => c.trim()).filter(Boolean);

 if (!domainVal && !keywords.length) {
 setError("Cần nhập domain hoặc keywords để phân tích Content Gap.");
 return;
 }

 setGapLoading(true); setError(null); setGapResult(null);
 try {
 const res = await fetch(`${API_BASE}/api/v1/keyword/content-gap`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 keywords: keywords.length > 0 ? keywords : undefined,
 domain: domainVal || null,
 competitor_domains: competitorDomains,
 language,
 }),
 });
 const data = await res.json();
 if (!res.ok) {
 // Handle FastAPI validation errors (array of objects)
 const detail = data.detail;
 let msg: string;
 if (Array.isArray(detail)) {
 msg = detail.map((d: any) => d.msg || d.message || JSON.stringify(d)).join("; ");
 } else if (typeof detail === "string") {
 msg = detail;
 } else {
 msg = JSON.stringify(detail) || "Lỗi content gap";
 }
 throw new Error(msg);
 }
 setGapResult(data);
 setHistoryKey((k) => k + 1);
 setActiveTab("content-gap");
 } catch (e: unknown) {
 if (e instanceof Error) {
 setError(e.message);
 } else {
 setError(typeof e === "string" ? e : JSON.stringify(e));
 }
 } finally { setGapLoading(false); }
 }, [keywordsText, domain, competitors, language]);

 // ── Google Trends ─────────────────────────────────────────────────

 const handleTrends = useCallback(async () => {
 const keywords = keywordsText.split("\n").map(k => k.trim()).filter(Boolean);
 if (!keywords.length) { setError("Cần nhập keywords để xem Trends."); return; }
 setTrendsLoading(true); setError(null); setTrendsResult(null);
 try {
 const res = await fetch(`${API_BASE}/api/v1/trends/keyword-trends`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ keywords: keywords.slice(0, 25), timeframe: "today 3-m", geo: "VN" }),
 });
 const data = await res.json();
 if (!res.ok) throw new Error(data.detail || "Lỗi Trends");
 setTrendsResult(data.trends || {});
 setActiveTab("trends");
 } catch (e: unknown) {
 setError(e instanceof Error ? e.message : "Lỗi không xác định");
 } finally { setTrendsLoading(false); }
 }, [keywordsText]);

 const handleTrendingNow = useCallback(async () => {
 setTrendingLoading(true);
 try {
 const res = await fetch(`${API_BASE}/api/v1/trends/trending-now?geo=VN`);
 const data = await res.json();
 setTrendingNow(data.trending || []);
 setActiveTab("trends");
 } catch (e) { console.error("Trending error", e); }
 finally { setTrendingLoading(false); }
 }, []);

  // ── Competitor Organic Keywords ──────────────────────────────────
  const handleCompetitorOrganic = useCallback(async () => {
  const compDomains = competitors.split("\n").map(c => c.trim()).filter(Boolean);
  if (!compDomains.length) { setError("Cần nhập domain đối thủ để scan."); return; }
  const specificKeywords = keywordsText.split("\n").map(k => k.trim()).filter(Boolean);
  setCompOrgLoading(true); setError(null); setCompOrgResult(null);
  try {
  const res = await fetch(`${API_BASE}/api/v1/keyword/competitor-keywords`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
  competitor_domains: compDomains,
  keywords: specificKeywords.length > 0 ? specificKeywords : null,
  your_domain: domain.trim() || null,
  workspace_id: alertWorkspaceId || null,
  language_code: language,
  limit: compOrgLimit,
  }),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Lỗi scan competitor keywords");
  setCompOrgResult(data);
  setHistoryKey((k) => k + 1);
  setActiveTab("competitor-organic");
  setCompOrgDomainFilter("all");
  } catch (e: unknown) {
  setError(e instanceof Error ? e.message : "Lỗi không xác định");
  } finally { setCompOrgLoading(false); }
  }, [competitors, keywordsText, domain, alertWorkspaceId, language, compOrgLimit]);

  // ── Competitor Ads Keywords ──────────────────────────────────
  const handleCompetitorAds = useCallback(async () => {
    const compDomains = competitors.split("\n").map(c => c.trim()).filter(Boolean);
    if (!compDomains.length) { setError("C\u1ea7n nh\u1eadp domain \u0111\u1ed1i th\u1ee7 \u0111\u1ec3 scan ads."); return; }
    setCompAdsLoading(true); setError(null); setCompAdsResult(null);
    try {
      const res = await fetch(`${API_BASE}/api/v1/keyword/competitor-ads-keywords`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          competitor_domains: compDomains,
          workspace_id: alertWorkspaceId || null,
          language_code: language,
          limit: compOrgLimit,
          include_ai_analysis: true,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "L\u1ed7i scan competitor ads");
      setCompAdsResult(data);
      setHistoryKey((k) => k + 1);
      setActiveTab("competitor-ads");
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "L\u1ed7i kh\u00f4ng x\u00e1c \u0111\u1ecbnh");
    } finally { setCompAdsLoading(false); }
  }, [competitors, alertWorkspaceId, language, compOrgLimit]);

// ── Create Article (navigate to Content Engine) ─────────────────
 const handleCreateArticle = useCallback((spec: {
 keyword: string;
 role: "pillar" | "supporting";
 word_count: number;
 content_type: string;
 search_intent?: string;
 volume?: number | null;
 kd?: number | null;
 cpc?: number | null;
 cluster_id: number;
 cluster_name: string;
 pillar_keyword: string;
 cluster_difficulty?: string | null;
 }) => {
 // Map content_type labels to engine values
 const typeMap: Record<string, string> = {
 thuong_mai: "commercial", thong_tin: "informational",
 guide_101: "guide", danh_gia: "review", tai_nguyen: "resource",
 };
 // Map search intent
 const intentMap: Record<string, string> = {
 transactional: "transactional", commercial: "commercial",
 informational: "informational", navigational: "navigational",
 };
 // Map content_type to tone
 const toneMap: Record<string, string> = {
 thuong_mai: "professional", thong_tin: "friendly",
 guide_101: "technical", danh_gia: "conversational", tai_nguyen: "professional",
 };
 // Map word count to length preset
 const lengthPreset = spec.word_count >= 3500 ? "pillar" :
 spec.word_count >= 2000 ? "long" :
 spec.word_count >= 1200 ? "medium" : "short";

 const prefill = {
 primary_keyword: spec.keyword,
 search_intent: intentMap[spec.search_intent || ""] || "informational",
 target_length: lengthPreset,
 content_type: typeMap[spec.content_type] || spec.content_type,
 tone: toneMap[spec.content_type] || "professional",
 cluster_id: spec.cluster_id,
 cluster_name: spec.cluster_name,
 article_role: spec.role,
 volume: spec.volume,
 kd: spec.kd,
 cpc: spec.cpc,
 pillar_keyword: spec.pillar_keyword,
 workspace_id: alertWorkspaceId,
 source: "keyword_intel",
 cluster_priority: spec.cluster_difficulty === "easy" ? "LOW" :
 spec.cluster_difficulty === "hard" ? "HIGH" : "MEDIUM",
 yeu_cau_bo_sung: [
 `Bài ${spec.role} cho cluster "${spec.cluster_name}".`,
 spec.role === "supporting" ? `Internal link về pillar: "${spec.pillar_keyword}".` : "",
 spec.kd ? `KD: ${spec.kd}` : "",
 spec.cpc ? `CPC: $${spec.cpc}` : "",
 spec.volume ? `Volume: ${spec.volume}` : "",
 ].filter(Boolean).join(" "),
 };

 sessionStorage.setItem("content_engine_prefill", JSON.stringify(prefill));
 router.push("/content-engine?source=keyword_intel");
 }, [alertWorkspaceId, router]);

 // ── Google Suggest (Autocomplete) ──────────────────────────────
 const handleGoogleSuggest = useCallback(async () => {
 const firstKw = keywordsText.trim().split("\n")[0]?.trim();
 if (!firstKw) return;
 setSuggestLoading(true);
 setSuggestResult(null);
 try {
 const res = await fetch(`${API_BASE}/api/v1/keyword-sources/autocomplete`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ seed_keyword: firstKw, lang: language, country: "vn" }),
 });
 const data = await res.json();
 if (data.success) {
 setSuggestResult({ total: data.total, keywords: data.keywords });
 // Append unique suggestions - compare against current textarea only
 const existing = new Set(keywordsText.split("\n").map((k: string) => k.trim().toLowerCase()).filter(Boolean));
 const newKws = (data.keywords as any[])
 .map((k: any) => k.keyword)
 .filter((k: string) => !existing.has(k.toLowerCase()))

 if (newKws.length > 0) {
 setKeywordsText(prev => prev.trim() + "\n" + newKws.join("\n"));
 scrollTextareaToBottom();
 showToast(`✅ Đã thêm ${newKws.length} keywords từ Google Suggest (tổng: ${data.total} gợi ý cho "${firstKw}")`, "success");
 } else {
 // All suggestions already in list — force-show count so user knows API worked
 showToast(`ℹ️ Google Suggest: ${data.total} gợi ý đã được lấy (tất cả đã có trong danh sách). Xoá bớt để thêm mới.`, "info");
 }
 } else {
 showToast("❌ Google Suggest: Không lấy được dữ liệu", "error");
 }
 } catch (e) {
 console.error("Suggest error", e);
 showToast("❌ Google Suggest: Lỗi kết nối API", "error");
 }
 finally { setSuggestLoading(false); }
 }, [keywordsText, language, scrollTextareaToBottom, showToast]);

 // ── People Also Ask (Serper) ─────────────────────────────────
 const handlePAA = useCallback(async () => {
 const firstKw = keywordsText.trim().split("\n")[0]?.trim();
 if (!firstKw) return;
 setPaaLoading(true);
 setPaaResult(null);
 try {
 const res = await fetch(`${API_BASE}/api/v1/keyword-sources/paa`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ seed_keyword: firstKw, lang: language }),
 });
 const data = await res.json();
 if (data.success) {
 setPaaResult(data);
 // Append PAA questions + related searches, skipping only exact duplicates
 const existing = new Set(keywordsText.split("\n").map((k: string) => k.trim().toLowerCase()).filter(Boolean));
 const allKws = [...(data.people_also_ask || []), ...(data.related_searches || [])] as string[];
 const newKws = allKws.filter((k: string) => !existing.has(k.toLowerCase()));
 if (newKws.length > 0) {
 setKeywordsText(prev => prev.trim() + "\n" + newKws.join("\n"));
 scrollTextareaToBottom();
 showToast(`✅ Đã thêm ${newKws.length} keywords từ PAA (${data.total_paa} câu hỏi + ${data.total_related} liên quan)`, "success");
 } else {
 // Tell user results were fetched but all already in list
 showToast(`ℹ️ PAA: Lấy được ${data.total_paa} câu hỏi + ${data.total_related} liên quan (tất cả đã có trong danh sách)`, "info");
 }
 } else {
 showToast("❌ PAA: Không lấy được dữ liệu", "error");
 }
 } catch (e) {
 console.error("PAA error", e);
 showToast("❌ PAA: Lỗi kết nối API", "error");
 }
 finally { setPaaLoading(false); }
 }, [keywordsText, language, scrollTextareaToBottom, showToast]);

 // ── Auto-Discover Competitors ──────────────────────────────────
 const handleAutoCompetitors = useCallback(async () => {
 if (!alertWorkspaceId) { showToast("Chưa chọn workspace", "error"); return; }
 setAutoCompLoading(true);
 try {
 const res = await fetch(`${API_BASE}/api/v1/keyword/auto-competitors?workspace_id=${alertWorkspaceId}`, { method: "POST" });
 const data = await res.json();
 if (data.success && data.competitors?.length > 0) {
 setCompetitors(data.competitors.join("\n"));
 showToast(`✅ Đã tìm thấy ${data.competitors.length} đối thủ cạnh tranh`, "success");
 } else {
 showToast("ℹ️ Không tìm thấy đối thủ. Hãy thử nhập thủ công.", "info");
 }
 } catch (e) {
 console.error("Auto-comp error", e);
 showToast("❌ Lỗi khi tìm đối thủ tự động", "error");
 }
 finally { setAutoCompLoading(false); }
 }, [alertWorkspaceId, showToast]);

 // ── Cluster Plan Handlers ───────────────────────────────────────────
 const handleOpenClusterPlan = useCallback((cluster: TopicCluster) => {
 setClusterPlanCluster(cluster);
 // Default to tomorrow
 const tomorrow = new Date();
 tomorrow.setDate(tomorrow.getDate() + 1);
 setClusterPlanDate(tomorrow.toISOString().split("T")[0]);
 setClusterPlanTime("08:00");
 setClusterPlanResult(null);
 setClusterPlanDone(false);
 setClusterPlanModal(true);

 // Auto-generate schedule
 setTimeout(async () => {
 setClusterPlanLoading(true);
 try {
 const res = await fetch(`${API_BASE}/api/v1/cluster-plan/generate`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 cluster_name: cluster.cluster_name,
 cluster_id: cluster.cluster_id,
 pillar_keyword: cluster.pillar_keyword,
 pillar_word_count: cluster.pillar_word_count,
 pillar_content_type: cluster.pillar_content_type,
 supporting_articles: cluster.supporting_content.map(sc => ({
 keyword: sc.keyword,
 content_type: sc.content_type,
 word_count_estimate: sc.word_count_estimate,
 search_intent: sc.search_intent,
 })),
 pillar_publish_date: tomorrow.toISOString().split("T")[0],
 publish_time: "08:00",
 skip_weekends: true,
 }),
 });
 const data = await res.json();
 if (data.success) setClusterPlanResult(data);
 } catch (e) { console.error("Cluster plan error", e); }
 finally { setClusterPlanLoading(false); }
 }, 100);
 }, []);

 const handleRegeneratePlan = useCallback(async () => {
 if (!clusterPlanCluster || !clusterPlanDate) return;
 setClusterPlanLoading(true);
 try {
 const res = await fetch(`${API_BASE}/api/v1/cluster-plan/generate`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 cluster_name: clusterPlanCluster.cluster_name,
 cluster_id: clusterPlanCluster.cluster_id,
 pillar_keyword: clusterPlanCluster.pillar_keyword,
 pillar_word_count: clusterPlanCluster.pillar_word_count,
 pillar_content_type: clusterPlanCluster.pillar_content_type,
 supporting_articles: clusterPlanCluster.supporting_content.map(sc => ({
 keyword: sc.keyword,
 content_type: sc.content_type,
 word_count_estimate: sc.word_count_estimate,
 search_intent: sc.search_intent,
 })),
 pillar_publish_date: clusterPlanDate,
 publish_time: clusterPlanTime,
 skip_weekends: true,
 }),
 });
 const data = await res.json();
 if (data.success) setClusterPlanResult(data);
 } catch (e) { console.error("Regenerate plan error", e); }
 finally { setClusterPlanLoading(false); }
 }, [clusterPlanCluster, clusterPlanDate, clusterPlanTime]);

 const handleConfirmClusterPlan = useCallback(async () => {
 if (!clusterPlanResult || !clusterPlanCluster) return;
 setClusterPlanConfirming(true);
 try {
 const res = await fetch(`${API_BASE}/api/v1/cluster-plan/confirm`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 workspace_id: alertWorkspaceId || 1,
 cluster_name: clusterPlanCluster.cluster_name,
 cluster_id: clusterPlanCluster.cluster_id,
 schedule_plan: clusterPlanResult.schedule_plan,
 }),
 });
 const data = await res.json();
 if (data.success) {
 setClusterPlanDone(true);
 }
 } catch (e) { console.error("Confirm plan error", e); }
 finally { setClusterPlanConfirming(false); }
 }, [clusterPlanResult, clusterPlanCluster, alertWorkspaceId]);

 // ── Export handlers ──────────────────────────────────────────────
 const handleExportCSV = useCallback(() => {
 if (!clusterResult && !suggestResult) return;
 const rows = ["Keyword,Volume,KD,CPC,Intent,Source,Cluster"];
 if (clusterResult) {
 clusterResult.clusters.forEach(c => {
 c.keywords.forEach(kw => {
 rows.push(`"${kw.keyword}",${kw.search_volume || ""},${kw.keyword_difficulty || ""},${kw.cpc || ""},${kw.search_intent || ""},${kw.data_source || ""},"${c.cluster_name}"`);
 });
 });
 }
 if (suggestResult) {
 const clusteredKws = clusterResult
 ? new Set(clusterResult.clusters.flatMap((c: any) => c.keywords.map((k: any) => k.keyword.toLowerCase())))
 : new Set();
 suggestResult.keywords
 .filter((k: any) => !clusteredKws.has(k.keyword.toLowerCase()))
 .forEach((k: any) => {
 rows.push(`"${k.keyword}",,,,,"Google Suggest"`);
 });
 }
 const blob = new Blob([rows.join("\n")], { type: "text/csv" });
 const url = URL.createObjectURL(blob);
 const a = document.createElement("a"); a.href = url; a.download = `keywords_${Date.now()}.csv`; a.click();
 URL.revokeObjectURL(url);
 }, [clusterResult, suggestResult]);

 const handleExportExcel = useCallback(() => {
 // Export as TSV (opens in Excel)
 if (!clusterResult && !suggestResult) return;
 const rows = ["Keyword\tVolume\tKD\tCPC\tIntent\tSource\tCluster"];
 if (clusterResult) {
 clusterResult.clusters.forEach(c => {
 c.keywords.forEach(kw => {
 rows.push(`${kw.keyword}\t${kw.search_volume || ""}\t${kw.keyword_difficulty || ""}\t${kw.cpc || ""}\t${kw.search_intent || ""}\t${kw.data_source || ""}\t${c.cluster_name}`);
 });
 });
 }
 if (suggestResult) {
 const clusteredKws = clusterResult
 ? new Set(clusterResult.clusters.flatMap((c: any) => c.keywords.map((k: any) => k.keyword.toLowerCase())))
 : new Set();
 suggestResult.keywords
 .filter((k: any) => !clusteredKws.has(k.keyword.toLowerCase()))
 .forEach((k: any) => {
 rows.push(`${k.keyword}\t\t\t\t\tGoogle Suggest\t`);
 });
 }
 const blob = new Blob([rows.join("\n")], { type: "application/vnd.ms-excel" });
 const url = URL.createObjectURL(blob);
 const a = document.createElement("a"); a.href = url; a.download = `keywords_${Date.now()}.xls`; a.click();
 URL.revokeObjectURL(url);
 }, [clusterResult, suggestResult]);

 const handleExportPDF = useCallback(async () => {
 if (!alertWorkspaceId) return;
 setPdfLoading(true);
 try {
 const params = new URLSearchParams({
 type: pdfType,
 date_range: "last_30_days",
 });
 if (pdfType === "client" && clientLogo) params.set("client_logo_url", clientLogo);
 const res = await fetch(`${API_BASE}/api/v1/reports/keyword-pdf/${alertWorkspaceId}?${params}`);
 if (!res.ok) throw new Error("PDF generation failed");
 const blob = await res.blob();
 const url = URL.createObjectURL(blob);
 const a = document.createElement("a"); a.href = url; a.download = `keyword_report_${clientName || "internal"}_${Date.now()}.pdf`; a.click();
 URL.revokeObjectURL(url);
 setShowPDFModal(false);
 } catch (e) { setError("Tạo PDF thất bại: " + (e instanceof Error ? e.message : "")); }
 finally { setPdfLoading(false); }
 }, [alertWorkspaceId, pdfType, clientLogo, clientName]);

 const handleSeasonalCheck = useCallback(async () => {
 const keywords = keywordsText.split("\n").map(k => k.trim()).filter(Boolean);
 if (!keywords.length) return;
 setSeasonalLoading(true);
 try {
 const res = await fetch(`${API_BASE}/api/v1/trends/seasonal-detection`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ keywords: keywords.slice(0, 25), geo: "VN" }),
 });
 const data = await res.json();
 setSeasonalResult(data.keywords || []);
 setShowSeasonal(true);
 } catch (e) { console.error(e); }
 finally { setSeasonalLoading(false); }
 }, [keywordsText]);

 return (
 <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-3 md:p-6">
 {/* ═══ TOAST NOTIFICATION ═══ */}
 {toast && (
 <div className={`fixed top-4 right-4 z-[9999] max-w-md px-5 py-3 rounded-xl shadow-2xl border backdrop-blur-sm transition-all duration-300 animate-slide-in flex items-center gap-3 ${
 toast.type === "success" ? "bg-emerald-500/15 border-emerald-500/30 text-emerald-300" :
 toast.type === "error" ? "bg-red-500/15 border-red-500/30 text-red-300" :
 "bg-blue-500/15 border-blue-500/30 text-blue-300"
 }`}>
 <span className="text-sm font-medium">{toast.message}</span>
 <button onClick={() => setToast(null)} className="ml-2 text-gray-400 hover:text-white shrink-0">
 <X size={14} />
 </button>
 </div>
 )}
 <style jsx>{`
 @keyframes slideIn {
 from { transform: translateX(100%); opacity: 0; }
 to { transform: translateX(0); opacity: 1; }
 }
 .animate-slide-in { animation: slideIn 0.3s ease-out; }
 `}</style>

 {/* Header + Multi-Site View */}
 <div className="flex items-start justify-between mb-6">
 <div>
 <h1 className="text-xl md:text-2xl font-bold text-white flex items-center gap-3">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-violet-500 to-fuchsia-500 flex items-center justify-center">
 <Target className="text-white" size={22} />
 </div>
 Keyword Intelligence
 <span className="text-xs bg-violet-500/10 text-violet-400 border border-violet-500/30 px-2 py-0.5 rounded-full font-medium">Module 5</span>
 </h1>
 <p className="text-gray-500 mt-2 text-sm">
 Phân nhóm keywords tự động → Pillar + Supporting Content → Content Gap Analysis
 </p>
 </div>
 {/* Multi-Site Workspace Dropdown */}
 <div className="flex items-center gap-2">
 <WorkspaceSwitcher value={alertWorkspaceId} onChange={setAlertWorkspaceId} />
 </div>
 </div>

 {/* ═══ ALERT BANNER (compact, top notification) ═══ */}
 {alertSummary && alertSummary.unread > 0 && (
 <div className="mb-4 bg-gradient-to-r from-rose-500/10 via-orange-500/10 to-transparent border border-rose-500/20 rounded-xl px-5 py-3 flex items-center justify-between animate-pulse-slow">
 <div className="flex items-center gap-4">
 <div className="w-9 h-9 rounded-lg bg-rose-500/20 border border-rose-500/30 flex items-center justify-center">
 <BellRing size={18} className="text-rose-400" />
 </div>
 <div>
 <p className="text-white text-sm font-bold">
 🔔 {alertSummary.unread} biến động mới
 {alertSummary.recent_7d > 0 && <span className="text-gray-400 font-normal"> trong 7 ngày qua</span>}
 </p>
 <div className="flex items-center gap-3 mt-0.5">
 {(alertSummary.by_severity.critical || 0) > 0 && (
 <span className="text-[10px] text-red-400">🚨 {alertSummary.by_severity.critical} nghiêm trọng</span>
 )}
 {(alertSummary.by_severity.warning || 0) > 0 && (
 <span className="text-[10px] text-amber-400">📉 {alertSummary.by_severity.warning} cảnh báo</span>
 )}
 {(alertSummary.by_severity.success || 0) > 0 && (
 <span className="text-[10px] text-emerald-400">📈 {alertSummary.by_severity.success} tăng hạng</span>
 )}
 </div>
 </div>
 </div>
 <button
 onClick={() => setAlertsExpanded(true)}
 className="text-rose-400 text-xs font-medium flex items-center gap-1 hover:text-rose-300 transition-colors px-3 py-1.5 rounded-lg bg-rose-500/10 border border-rose-500/20"
 >
 Xem chi tiết <ArrowRight size={12} />
 </button>
 </div>
 )}

 {/* ═══ KEYWORD ALERT PANEL ═══ */}
 {/* Lịch sử các lượt chạy — đặt trên Alerts để thấy ngay việc đã làm */}
 <ResearchHistory
   workspaceId={alertWorkspaceId}
   reloadKey={historyKey}
   onRestore={(action, result) => restoreRun(action, result)}
 />

 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl mb-6 overflow-hidden">
 {/* Alert Header Bar */}
 <button
 onClick={() => setAlertsExpanded(!alertsExpanded)}
 className="w-full flex items-center justify-between px-5 py-3.5 hover:bg-gray-800/30 transition-colors"
 >
 <div className="flex items-center gap-3">
 <div className={`w-8 h-8 rounded-lg flex items-center justify-center ${
 (alertSummary?.unread || 0) > 0
 ? "bg-gradient-to-br from-rose-500/20 to-orange-500/20 border border-rose-500/30"
 : "bg-gray-800 border border-gray-700"
 }`}>
 {(alertSummary?.unread || 0) > 0
 ? <BellRing size={16} className="text-rose-400" />
 : <Bell size={16} className="text-gray-500" />
 }
 </div>
 <div className="text-left">
 <span className="text-white text-sm font-bold">Keyword Alerts</span>
 {alertSummary && alertSummary.unread > 0 && (
 <span className="ml-2 px-2 py-0.5 bg-rose-500/20 text-rose-400 text-[10px] font-bold rounded-full border border-rose-500/30">
 {alertSummary.unread} chưa đọc
 </span>
 )}
 </div>
 </div>
 <div className="flex items-center gap-3">
 {/* Mini severity badges */}
 {alertSummary && (
 <div className="hidden md:flex items-center gap-2">
 {alertSummary.by_severity.critical > 0 && (
 <span className="px-2 py-0.5 bg-red-500/10 text-red-400 text-[10px] font-bold rounded border border-red-500/20">
 🚨 {alertSummary.by_severity.critical}
 </span>
 )}
 {alertSummary.by_severity.warning > 0 && (
 <span className="px-2 py-0.5 bg-amber-500/10 text-amber-400 text-[10px] font-bold rounded border border-amber-500/20">
 ⚠️ {alertSummary.by_severity.warning}
 </span>
 )}
 {alertSummary.by_severity.success > 0 && (
 <span className="px-2 py-0.5 bg-emerald-500/10 text-emerald-400 text-[10px] font-bold rounded border border-emerald-500/20">
 📈 {alertSummary.by_severity.success}
 </span>
 )}
 <span className="text-gray-500 text-[10px]">Tổng: {alertSummary.total}</span>
 </div>
 )}
 {alertsExpanded
 ? <ChevronUp size={16} className="text-gray-500" />
 : <ChevronDown size={16} className="text-gray-500" />
 }
 </div>
 </button>

 {/* Expanded Alert Content */}
 {alertsExpanded && (
 <div className="border-t border-gray-800 p-5">
 {/* Controls Row */}
 <div className="flex flex-wrap items-center gap-3 mb-4">
 {/* Workspace selector */}
 <select
 value={alertWorkspaceId}
 onChange={(e) => setAlertWorkspaceId(parseInt(e.target.value))}
 className="bg-[#111315] border border-gray-700 rounded-lg px-3 py-1.5 text-sm text-white focus:outline-none focus:border-violet-500/50"
 >
 {workspaces.map(ws => (
 <option key={ws.id} value={ws.id}>{ws.name}</option>
 ))}
 </select>

 {/* Severity filter */}
 <div className="flex bg-[#111315] border border-gray-700 rounded-lg overflow-x-auto scrollbar-hide max-w-full">
 {["all", "critical", "warning", "success", "unread"].map(f => (
 <button key={f} onClick={() => setAlertFilter(f)}
 className={`shrink-0 whitespace-nowrap px-3 py-1.5 text-[10px] font-medium transition-all ${
 alertFilter === f
 ? f === "critical" ? "bg-red-500/20 text-red-400"
 : f === "warning" ? "bg-amber-500/20 text-amber-400"
 : f === "success" ? "bg-emerald-500/20 text-emerald-400"
 : f === "unread" ? "bg-rose-500/20 text-rose-400"
 : "bg-violet-500/20 text-violet-400"
 : "text-gray-500 hover:text-white"
 }`}>
 {f === "all" ? "Tất cả" : f === "critical" ? "🚨 Critical" : f === "warning" ? "⚠️ Warning" : f === "success" ? "📈 Gains" : "Chưa đọc"}
 </button>
 ))}
 </div>

 {/* Actions */}
 <div className="ml-auto flex items-center gap-2">
 <button onClick={handleMarkAllRead}
 className="text-[10px] text-gray-500 hover:text-white flex items-center gap-1 px-2 py-1.5 rounded-lg hover:bg-gray-800 transition-all"
 title="Đánh dấu tất cả đã đọc">
 <CheckCheck size={12} /> Đọc hết
 </button>
 <button onClick={handleRunCheck} disabled={checkLoading}
 className="text-[10px] text-violet-400 flex items-center gap-1 px-3 py-1.5 rounded-lg bg-violet-500/10 border border-violet-500/30 hover:bg-violet-500/20 transition-all disabled:opacity-40"
 title="Chạy kiểm tra biến động">
 <RefreshCw size={12} className={checkLoading ? "animate-spin" : ""} />
 {checkLoading ? "Đang check..." : "Check now"}
 </button>
 </div>
 </div>

 {/* Alerts List */}
 {alertsLoading ? (
 <div className="flex items-center justify-center py-8">
 <Loader2 className="text-violet-400 animate-spin" size={24} />
 </div>
 ) : filteredAlerts.length === 0 ? (
 <div className="text-center py-8">
 <Bell size={32} className="text-gray-700 mx-auto mb-2" />
 <p className="text-gray-500 text-sm">Chưa có alert nào{alertFilter !== "all" ? " cho filter này" : ""}.</p>
 <p className="text-gray-600 text-xs mt-1">Alerts được tạo tự động khi phát hiện biến động ranking ≥5 hạng.</p>
 </div>
 ) : (
 <div className="space-y-2 max-h-[400px] overflow-y-auto pr-1">
 {filteredAlerts.map(alert => (
 <AlertCard key={alert.id} alert={alert} onMarkRead={handleMarkRead} />
 ))}
 </div>
 )}
 </div>
 )}
 </div>

 {/* Input Form */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-6 mb-6">
 {/* Input Mode Toggle */}
 <div className="flex gap-2 mb-5 overflow-x-auto pb-2 scrollbar-hide">
 <button onClick={() => setInputMode("keywords")}
 className={`px-4 py-2 rounded-lg text-sm font-medium transition-all ${inputMode === "keywords" ? "bg-violet-500/20 text-violet-400 border border-violet-500/40" : "bg-gray-800/50 text-gray-400 border border-gray-700 hover:text-white"}`}>
 <Clipboard size={14} className="inline mr-1.5" />Paste Keywords
 </button>
 <button onClick={() => setInputMode("domain")}
 className={`px-4 py-2 rounded-lg text-sm font-medium transition-all ${inputMode === "domain" ? "bg-violet-500/20 text-violet-400 border border-violet-500/40" : "bg-gray-800/50 text-gray-400 border border-gray-700 hover:text-white"}`}>
 <Globe size={14} className="inline mr-1.5" />Nhập Domain
 </button>
 </div>

 <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
 {/* Main Input */}
 <div>
 {inputMode === "keywords" ? (
 <>
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-2">Danh sách Keywords (mỗi dòng 1 keyword) *</label>
 <textarea ref={textareaRef} value={keywordsText} onChange={(e) => setKeywordsText(e.target.value)}
 placeholder={"seo onpage\nseo offpage\nkiểm tra index google\ncông cụ seo miễn phí\ntối ưu tốc độ website\n..."}
 rows={6}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-4 py-3 text-white text-sm placeholder:text-gray-600 focus:border-violet-500/50 focus:outline-none transition-all resize-none font-mono" />
 </>
 ) : (
 <>
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-2">Domain website *</label>
 <input type="text" value={domain} onChange={(e) => setDomain(e.target.value)}
 placeholder="example.com"
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-4 py-3 text-white text-sm placeholder:text-gray-600 focus:border-violet-500/50 focus:outline-none transition-all" />
 <p className="text-gray-600 text-[10px] mt-1">GSC sẽ kéo Top 100 keywords thực tế (cần chọn đúng Workspace)</p>
 </>
 )}
 </div>

 {/* Competitors + Options */}
 <div className="space-y-4">
 <div>
 <div className="flex items-center justify-between mb-2">
 <label className="block text-xs text-gray-500 uppercase tracking-wider">Domain đối thủ (mỗi dòng 1 domain, tuỳ chọn)</label>
 <button onClick={handleAutoCompetitors} disabled={autoCompLoading || !alertWorkspaceId}
 className="px-2.5 py-1 bg-fuchsia-500/10 text-fuchsia-400 border border-fuchsia-500/30 rounded-lg text-[10px] font-medium hover:bg-fuchsia-500/20 transition-all disabled:opacity-40 flex items-center gap-1">
 {autoCompLoading ? <Loader2 size={10} className="animate-spin" /> : <Sparkles size={10} />}
 {autoCompLoading ? "Đang tìm..." : "✨ Auto Scan"}
 </button>
 </div>
 <textarea value={competitors} onChange={(e) => setCompetitors(e.target.value)}
 placeholder={"competitor1.com\ncompetitor2.com\ncompetitor3.com"}
 rows={3}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-4 py-3 text-white text-sm placeholder:text-gray-600 focus:border-violet-500/50 focus:outline-none transition-all resize-none font-mono" />
 </div>
 <div>
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-2">Ngôn ngữ</label>
 <select value={language} onChange={(e) => setLanguage(e.target.value)}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-4 py-3 text-white text-sm focus:border-violet-500/50 focus:outline-none transition-all">
 <option value="vi">Tiếng Việt</option>
 <option value="en">English</option>
 </select>
 </div>
 </div>
 </div>

 {/* Action Buttons */}
 <div className="flex flex-wrap gap-3">
 <button onClick={handleCluster} disabled={loading || gapLoading}
 className="bg-violet-500 hover:bg-violet-400 disabled:bg-gray-700 disabled:text-gray-500 text-white font-bold py-2.5 px-6 rounded-lg transition-all duration-300 flex items-center gap-2 shadow-[0_0_15px_rgba(139,92,246,0.2)] active:scale-95 disabled:shadow-none">
 {loading ? <><Loader2 size={18} className="animate-spin" />Đang phân tích (30-60s)...</> : <><Sparkles size={18} />Cluster Keywords</>}
 </button>

 <button onClick={handleContentGap} disabled={gapLoading || loading || (!domain.trim() && !keywordsText.trim())}
 className="bg-cyan-500/10 text-cyan-400 border border-cyan-500/30 hover:bg-cyan-500/20 disabled:opacity-40 font-bold py-2.5 px-6 rounded-lg transition-all flex items-center gap-2">
 {gapLoading ? <><Loader2 size={18} className="animate-spin" />Phân tích Gap...</> : <><BarChart3 size={18} />Content Gap Analysis</>}
 </button>

 <button onClick={handleTrends} disabled={trendsLoading || loading || !keywordsText.trim()}
 className="bg-orange-500/10 text-orange-400 border border-orange-500/30 hover:bg-orange-500/20 disabled:opacity-40 font-bold py-2.5 px-6 rounded-lg transition-all flex items-center gap-2">
 {trendsLoading ? <><Loader2 size={18} className="animate-spin" />Đang lấy Trends...</> : <><TrendingUp size={18} />Google Trends</>}
 </button>


  <div className="flex items-center gap-1.5">

  <button onClick={handleCompetitorOrganic} disabled={compOrgLoading || !competitors.trim()}

  className="bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 hover:bg-emerald-500/20 disabled:opacity-40 font-bold py-2.5 px-6 rounded-lg transition-all flex items-center gap-2">

  {compOrgLoading ? <><Loader2 size={18} className="animate-spin" />Scanning...</> : <><Globe size={18} />Competitor Organic</>}

  </button>

  <select value={compOrgLimit} onChange={(e) => setCompOrgLimit(Number(e.target.value))}

  className="bg-[#111315] border border-emerald-500/30 text-emerald-400 text-xs rounded-lg px-2 py-2.5 focus:border-emerald-500/50 focus:outline-none" title="Số keyword tối đa mỗi domain">

  <option value={10}>10 kw</option>

  <option value={20}>20 kw</option>

  <option value={50}>50 kw</option>

  <option value={100}>100 kw</option>

  <option value={200}>200 kw</option>

  <option value={500}>500 kw</option>

  </select>

  </div>

  <div className="flex items-center gap-1.5">
  <button onClick={handleCompetitorAds} disabled={compAdsLoading || !competitors.trim()}
   className="bg-rose-500/10 text-rose-400 border border-rose-500/30 hover:bg-rose-500/20 disabled:opacity-40 font-bold py-2.5 px-6 rounded-lg transition-all flex items-center gap-2">
   {compAdsLoading ? <><Loader2 size={18} className="animate-spin" />Scanning Ads...</> : <><DollarSign size={18} />Competitor Ads</>}
  </button>
   <button onClick={() => setActiveTab("keyword-ads-lookup")}
    className={`px-4 py-2 text-sm rounded-md font-medium transition-all ${activeTab === "keyword-ads-lookup" ? "bg-orange-500/20 text-orange-400" : "text-gray-400 hover:text-white"}`}>
    <Search size={14} className="inline mr-1.5" />Keyword Ads Lookup
   </button>
  </div>


 <button onClick={handleTrendingNow} disabled={trendingLoading}
 className="bg-rose-500/10 text-rose-400 border border-rose-500/30 hover:bg-rose-500/20 disabled:opacity-40 font-bold py-2.5 px-5 rounded-lg transition-all flex items-center gap-2">
 {trendingLoading ? <Loader2 size={18} className="animate-spin" /> : <><Zap size={18} />Trending VN</>}
 </button>

 <button onClick={handleGoogleSuggest} disabled={suggestLoading || !keywordsText.trim()}
 className="bg-purple-500/10 text-purple-400 border border-purple-500/30 hover:bg-purple-500/20 disabled:opacity-40 font-bold py-2.5 px-5 rounded-lg transition-all flex items-center gap-2">
 {suggestLoading ? <><Loader2 size={18} className="animate-spin" />Suggest...</> : <><Lightbulb size={18} />Google Suggest</>}
 </button>

 <button onClick={handlePAA} disabled={paaLoading || !keywordsText.trim()}
 className="bg-amber-500/10 text-amber-400 border border-amber-500/30 hover:bg-amber-500/20 disabled:opacity-40 font-bold py-2.5 px-5 rounded-lg transition-all flex items-center gap-2">
 {paaLoading ? <><Loader2 size={18} className="animate-spin" />PAA...</> : <><MessageCircleQuestion size={18} />People Also Ask</>}
 </button>

 {/* Suggest/PAA result badges */}
 {suggestResult && (
 <span className="px-2.5 py-1 bg-purple-500/10 text-purple-400 rounded-lg text-[10px] font-bold border border-purple-500/20 animate-fade-in">
 +{suggestResult.total} suggest keywords
 </span>
 )}
 {paaResult && (
 <span className="px-2.5 py-1 bg-amber-500/10 text-amber-400 rounded-lg text-[10px] font-bold border border-amber-500/20 animate-fade-in">
 {paaResult.total_paa} PAA + {paaResult.total_related} related
 </span>
 )}

 {/* Divider */}
 <div className="w-px h-10 bg-gray-700 mx-1" />

 {/* Export Buttons */}
 <button onClick={handleExportCSV} disabled={!clusterResult}
 className="bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 hover:bg-emerald-500/20 disabled:opacity-30 font-medium py-2.5 px-4 rounded-lg transition-all flex items-center gap-1.5 text-sm">
 <Download size={14} />CSV
 </button>
 <button onClick={handleExportExcel} disabled={!clusterResult}
 className="bg-blue-500/10 text-blue-400 border border-blue-500/30 hover:bg-blue-500/20 disabled:opacity-30 font-medium py-2.5 px-4 rounded-lg transition-all flex items-center gap-1.5 text-sm">
 <FileSpreadsheet size={14} />Excel
 </button>
 <button onClick={() => setShowPDFModal(true)}
 className="bg-fuchsia-500/10 text-fuchsia-400 border border-fuchsia-500/30 hover:bg-fuchsia-500/20 font-medium py-2.5 px-4 rounded-lg transition-all flex items-center gap-1.5 text-sm">
 <FileText size={14} />PDF Report
 </button>
 </div>
 </div>

 {/* Error */}
 {error && (
 <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-4 mb-6 flex items-start gap-3">
 <AlertCircle className="text-red-400 shrink-0" size={18} />
 <p className="text-red-400 text-sm">{error}</p>
 </div>
 )}

 {/* Loading */}
 {(loading || gapLoading) && (
 <div className="flex flex-col items-center py-16 gap-4">
 <div className="relative"><div className="w-16 h-16 border-4 border-gray-700 rounded-full" /><div className="absolute inset-0 w-16 h-16 border-4 border-violet-500 border-t-transparent rounded-full animate-spin" /></div>
 <p className="text-gray-400 text-sm">{loading ? "Gemini AI đang phân nhóm keywords..." : "Đang phân tích Content Gap..."}</p>
 <div className="text-xs text-gray-600 space-y-1 text-center">
 <p>1. Semantic Analysis → 2. Intent Grouping → 3. Pillar Assignment</p>
 <p>4. Content Type → 5. Word Count Estimation</p>
 </div>
 </div>
 )}

 {/* Results Section */}
 {(clusterResult || gapResult || trendsResult || trendingNow.length > 0 || compOrgResult) && !loading && !gapLoading && (
 <>
 {/* ═══ FILTER BAR ═══ */}
 <div className="flex items-center justify-between mb-4 flex-wrap gap-3">
 <div className="flex gap-1 bg-[#1A1D21] p-1 rounded-lg border border-gray-800">
 {[
 { id: "all", label: "Tất cả", icon: null },
 { id: "rising", label: "📈 Đang tăng", icon: null },
 { id: "falling", label: "📉 Đang giảm", icon: null },
 { id: "new", label: "🆕 Mới vào top", icon: null },
 { id: "warning", label: "⚠️ Cần chú ý", icon: null },
 { id: "seasonal", label: "🌊 Seasonal", icon: null },
 ].map(f => (
 <button key={f.id} onClick={() => setKwFilter(f.id)}
 className={`px-3 py-1.5 text-xs rounded-md font-medium transition-all ${kwFilter === f.id ? "bg-violet-500/20 text-violet-400" : "text-gray-500 hover:text-white"}`}>
 {f.label}
 </button>
 ))}
 </div>
 </div>

 {/* Tab Switcher */}
 <div className="flex gap-1 mb-6 bg-[#1A1D21] p-1 rounded-lg border border-gray-800 w-fit">
 <button onClick={() => setActiveTab("clusters")}
 className={`px-4 py-2 text-sm rounded-md font-medium transition-all ${activeTab === "clusters" ? "bg-violet-500/20 text-violet-400" : "text-gray-400 hover:text-white"}`}>
 <Layers size={14} className="inline mr-1.5" />Topic Clusters {clusterResult && `(${clusterResult.total_clusters})`}
 </button>
  <button onClick={() => setActiveTab("topical-map")}
  className={`px-4 py-2 text-sm rounded-md font-medium transition-all ${activeTab === "topical-map" ? "bg-fuchsia-500/20 text-fuchsia-400" : "text-gray-400 hover:text-white"}`}>
  <Network size={14} className="inline mr-1.5" />Topical Map
  </button>
 <button onClick={() => setActiveTab("content-gap")}
 className={`px-4 py-2 text-sm rounded-md font-medium transition-all ${activeTab === "content-gap" ? "bg-cyan-500/20 text-cyan-400" : "text-gray-400 hover:text-white"}`}>
 <Search size={14} className="inline mr-1.5" />Content Gap {gapResult && `(${gapResult.total_gaps})`}
 </button>
 <button onClick={() => setActiveTab("trends")}
 className={`px-4 py-2 text-sm rounded-md font-medium transition-all ${activeTab === "trends" ? "bg-orange-500/20 text-orange-400" : "text-gray-400 hover:text-white"}`}>
 <TrendingUp size={14} className="inline mr-1.5" />Google Trends {trendsResult && `(${Object.keys(trendsResult).length})`}
 </button>
  <button onClick={() => setActiveTab("competitor-organic")}

  className={`px-4 py-2 text-sm rounded-md font-medium transition-all ${activeTab === "competitor-organic" ? "bg-emerald-500/20 text-emerald-400" : "text-gray-400 hover:text-white"}`}>

  <Globe size={14} className="inline mr-1.5" />Competitor Organic {compOrgResult && `(${compOrgResult.total_unique_keywords})`}

  </button>
   <button onClick={() => setActiveTab("competitor-ads")}
    className={`px-4 py-2 text-sm rounded-md font-medium transition-all ${activeTab === "competitor-ads" ? "bg-rose-500/20 text-rose-400" : "text-gray-400 hover:text-white"}`}>
    <DollarSign size={14} className="inline mr-1.5" />Competitor Ads {compAdsResult && `(${compAdsResult.total_ads_keywords})`}
   </button>

 </div>

 {activeTab === "clusters" && clusterResult && <ClusterResults data={clusterResult} kwFilter={kwFilter} enhancingKD={enhancingKD} onEnhanceKD={handleEnhanceKD} onCreateArticle={handleCreateArticle} onPlanCluster={handleOpenClusterPlan} onSerpOverview={handleSerpOverview} />}
  {activeTab === "topical-map" && clusterResult && <TopicalMapVisualization data={clusterResult} />}
 {activeTab === "content-gap" && gapResult && <ContentGapResults data={gapResult} />}
  {activeTab === "competitor-organic" && compOrgResult && (
  <CompetitorOrganicResults data={compOrgResult} domainFilter={compOrgDomainFilter} setDomainFilter={setCompOrgDomainFilter} sort={compOrgSort} setSort={setCompOrgSort} posFilter={compOrgPosFilter} setPosFilter={setCompOrgPosFilter} />
  )}
   {activeTab === "competitor-ads" && compAdsResult && (
   <CompetitorAdsResults data={compAdsResult} />
   )}
   {activeTab === "keyword-ads-lookup" && (
   <KeywordAdsLookup defaultLanguage={language} />
   )}
 {activeTab === "trends" && (
 <div className="space-y-4">
 <TrendsResults data={trendsResult} trending={trendingNow} />
 {/* Seasonal Detection Widget */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
 <div className="flex items-center justify-between mb-3">
 <h3 className="text-white font-bold text-sm flex items-center gap-2">
 <Waves size={16} className="text-blue-400" />
 Phát hiện Từ khóa Mùa vụ (Seasonal)
 </h3>
 <button onClick={handleSeasonalCheck} disabled={seasonalLoading || !keywordsText.trim()}
 className="text-xs bg-blue-500/10 text-blue-400 border border-blue-500/30 px-3 py-1.5 rounded-lg hover:bg-blue-500/20 disabled:opacity-40 transition-all flex items-center gap-1.5">
 {seasonalLoading ? <Loader2 size={12} className="animate-spin" /> : <Waves size={12} />}
 Kiểm tra Seasonal
 </button>
 </div>
 {showSeasonal && seasonalResult.length > 0 ? (
 <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2">
 {seasonalResult.map((item, i) => (
 <div key={i} className={`p-3 rounded-lg border text-xs ${
 item.is_seasonal
 ? "bg-blue-500/5 border-blue-500/20"
 : "bg-gray-800/30 border-gray-700/50"
 }`}>
 <p className="text-white font-medium mb-1">{item.keyword}</p>
 <div className="flex items-center gap-2">
 {item.is_seasonal ? (
 <>
 <span className="px-1.5 py-0.5 rounded bg-blue-500/20 text-blue-400 text-[9px] font-bold">SEASONAL</span>
 <span className="text-gray-400">Đỉnh: {item.peak_month}</span>
 <span className="text-gray-500">σ={item.volatility}</span>
 </>
 ) : (
 <span className="px-1.5 py-0.5 rounded bg-gray-500/20 text-gray-500 text-[9px] font-bold">ỔN ĐỊNH</span>
 )}
 </div>
 </div>
 ))}
 </div>
 ) : showSeasonal ? (
 <p className="text-gray-500 text-xs">Chưa phát hiện từ khóa seasonal.</p>
 ) : (
 <p className="text-gray-600 text-xs">Nhấn "Kiểm tra Seasonal" để AI phân tích tính mùa vụ của các từ khóa.</p>
 )}
 </div>
 </div>
 )}
 </>
 )}

 {/* ═══ PDF EXPORT MODAL ═══ */}
 {showPDFModal && (
 <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm">
 <div className="bg-[#1A1D21] border border-gray-700 rounded-2xl w-full max-w-md p-6 shadow-2xl animate-fade-in">
 <div className="flex items-center justify-between mb-5">
 <h3 className="text-white font-bold text-lg flex items-center gap-2">
 <FileText size={20} className="text-fuchsia-400" />
 Tạo báo cáo PDF
 </h3>
 <button onClick={() => setShowPDFModal(false)} className="text-gray-500 hover:text-white transition-colors">
 <X size={20} />
 </button>
 </div>

 {/* Report Type */}
 <div className="space-y-3 mb-5">
 <label className={`flex items-center gap-3 p-3 rounded-lg border cursor-pointer transition-all hover:bg-gray-800/50 ${
 pdfType === "internal" ? "border-violet-500/40 bg-violet-500/5" : "border-gray-700"
 }`} onClick={() => setPdfType("internal")}>
 <div className={`w-4 h-4 rounded-full border-2 flex items-center justify-center ${
 pdfType === "internal" ? "border-violet-400" : "border-gray-600"
 }`}>
 {pdfType === "internal" && <div className="w-2 h-2 rounded-full bg-violet-400" />}
 </div>
 <div>
 <p className="text-white text-sm font-medium">Nội bộ (logo GenSeo AI)</p>
 <p className="text-gray-500 text-xs">Báo cáo dùng nội bộ team</p>
 </div>
 </label>

 <label className={`flex items-center gap-3 p-3 rounded-lg border cursor-pointer transition-all hover:bg-gray-800/50 ${
 pdfType === "client" ? "border-fuchsia-500/40 bg-fuchsia-500/5" : "border-gray-700"
 }`} onClick={() => setPdfType("client")}>
 <div className={`w-4 h-4 rounded-full border-2 flex items-center justify-center ${
 pdfType === "client" ? "border-fuchsia-400" : "border-gray-600"
 }`}>
 {pdfType === "client" && <div className="w-2 h-2 rounded-full bg-fuchsia-400" />}
 </div>
 <div>
 <p className="text-white text-sm font-medium">Gửi khách hàng</p>
 <p className="text-gray-500 text-xs">Branded report với logo khách</p>
 </div>
 </label>
 </div>

 {/* Client branding options */}
 {pdfType === "client" && (
 <div className="space-y-3 mb-5 pl-1 border-l-2 border-fuchsia-500/30 ml-2">
 <div className="pl-4">
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-1.5">Tên khách hàng</label>
 <input type="text" value={clientName} onChange={e => setClientName(e.target.value)}
 placeholder="VD: Matbao JSC"
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-white text-sm placeholder:text-gray-600 focus:border-fuchsia-500/50 focus:outline-none" />
 </div>
 <div className="pl-4">
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-1.5">Logo URL (tuỳ chọn)</label>
 <input type="text" value={clientLogo || ""} onChange={e => setClientLogo(e.target.value || null)}
 placeholder="https://example.com/logo.png"
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-white text-sm placeholder:text-gray-600 focus:border-fuchsia-500/50 focus:outline-none" />
 </div>
 </div>
 )}

 <button onClick={handleExportPDF} disabled={pdfLoading}
 className="w-full bg-gradient-to-r from-violet-500 to-fuchsia-500 hover:from-violet-400 hover:to-fuchsia-400 text-white font-bold py-3 rounded-lg transition-all flex items-center justify-center gap-2 shadow-lg disabled:opacity-50">
 {pdfLoading ? <><Loader2 size={18} className="animate-spin" />Đang tạo PDF...</> : <><Download size={18} />Tạo PDF</>}
 </button>
 </div>
 </div>
 )}

 {/* ── Cluster Plan Modal ── */}
 {clusterPlanModal && (
 <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm" onClick={() => !clusterPlanConfirming && setClusterPlanModal(false)}>
 <div className="bg-[#1A1D21] border border-gray-700 rounded-2xl shadow-2xl w-full max-w-lg mx-4 max-h-[90vh] overflow-y-auto" onClick={e => e.stopPropagation()}>
 {/* Header */}
 <div className="p-5 border-b border-gray-800 flex items-center justify-between">
 <div className="flex items-center gap-3">
 <div className="w-9 h-9 rounded-lg bg-gradient-to-br from-cyan-500/20 to-violet-500/20 border border-cyan-500/30 flex items-center justify-center">
 <CalendarDays size={18} className="text-cyan-400" />
 </div>
 <div>
 <h3 className="text-white font-bold text-sm">Lên Kế Hoạch Cluster #{clusterPlanCluster?.cluster_id}</h3>
 <p className="text-gray-500 text-xs truncate max-w-[280px]">{clusterPlanCluster?.cluster_name}</p>
 </div>
 </div>
 <button onClick={() => setClusterPlanModal(false)} className="text-gray-500 hover:text-white transition-colors p-1">
 <X size={18} />
 </button>
 </div>

 <div className="p-5 space-y-4">
 {/* Done State */}
 {clusterPlanDone ? (
 <div className="text-center py-8">
 <CalendarCheck size={48} className="text-emerald-400 mx-auto mb-3" />
 <h4 className="text-white font-bold text-lg mb-1">Đã lên kế hoạch thành công!</h4>
 <p className="text-gray-400 text-sm mb-4">{clusterPlanResult?.total_articles} bài đã được schedule cho cluster "{clusterPlanCluster?.cluster_name}"</p>
 <button onClick={() => setClusterPlanModal(false)}
 className="bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 px-6 py-2.5 rounded-lg text-sm font-medium hover:bg-emerald-500/20 transition-all">
 Đóng
 </button>
 </div>
 ) : (
 <>
 {/* Date/Time picker */}
 <div className="bg-[#111315] rounded-lg p-4 border border-gray-800">
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-2">Pillar bắt đầu từ</label>
 <div className="flex gap-3">
 <div className="flex-1">
 <div className="relative">
 <CalendarDays size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" />
 <input type="date" value={clusterPlanDate} onChange={e => setClusterPlanDate(e.target.value)}
 className="w-full bg-[#1A1D21] border border-gray-700 rounded-lg pl-9 pr-3 py-2.5 text-white text-sm focus:border-cyan-500/50 focus:outline-none" />
 </div>
 </div>
 <div className="w-32">
 <div className="relative">
 <Clock size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" />
 <input type="time" value={clusterPlanTime} onChange={e => setClusterPlanTime(e.target.value)}
 className="w-full bg-[#1A1D21] border border-gray-700 rounded-lg pl-9 pr-3 py-2.5 text-white text-sm focus:border-cyan-500/50 focus:outline-none" />
 </div>
 </div>
 <button onClick={handleRegeneratePlan} disabled={clusterPlanLoading}
 className="bg-cyan-500/10 text-cyan-400 border border-cyan-500/30 px-3 rounded-lg text-xs font-medium hover:bg-cyan-500/20 transition-all disabled:opacity-50">
 <RefreshCw size={14} className={clusterPlanLoading ? "animate-spin" : ""} />
 </button>
 </div>
 </div>

 {/* Schedule Preview */}
 <div>
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-2">Kế hoạch tự động</label>
 {clusterPlanLoading ? (
 <div className="flex items-center justify-center py-8">
 <Loader2 size={20} className="animate-spin text-cyan-400" />
 <span className="text-gray-500 text-sm ml-2">Đang tạo kế hoạch...</span>
 </div>
 ) : clusterPlanResult?.schedule_plan ? (
 <div className="space-y-0 border border-gray-800 rounded-lg overflow-hidden">
 {clusterPlanResult.schedule_plan.map((item: any, idx: number) => (
 <div key={idx} className={`flex items-center gap-3 p-3 border-b border-gray-800/50 last:border-0 ${item.role === "pillar" ? "bg-amber-500/5" : "bg-[#111315]"}`}>
 <div className="flex flex-col items-center gap-0.5 shrink-0 w-8">
 <div className={`w-3 h-3 rounded-full border-2 ${item.role === "pillar" ? "border-amber-400 bg-amber-400/30" : "border-violet-400 bg-violet-400/30"}`} />
 {idx < clusterPlanResult.schedule_plan.length - 1 && <div className="w-[2px] h-6 bg-gray-700" />}
 </div>
 <div className="text-center shrink-0 w-16">
 <p className="text-white text-xs font-bold">{item.day_label}</p>
 <p className="text-gray-500 text-[10px]">{item.time_label}</p>
 </div>
 <div className="flex-1 min-w-0">
 <span className={`text-[9px] px-1.5 py-0.5 rounded font-bold uppercase ${item.role === "pillar" ? "bg-amber-500/10 text-amber-400 border border-amber-500/20" : "bg-violet-500/10 text-violet-400 border border-violet-500/20"}`}>
 {item.role === "pillar" ? "📌 Pillar" : "📎 Supporting"}
 </span>
 <p className="text-white text-xs font-medium truncate mt-0.5">{item.keyword}</p>
 <div className="flex items-center gap-2 mt-0.5">
 <span className="text-[10px] text-gray-500">~{item.word_count?.toLocaleString()} từ</span>
 {item.role === "supporting" && <span className="text-[10px] text-cyan-500 flex items-center gap-0.5"><Link size={8} />Internal link → Pillar</span>}
 </div>
 </div>
 </div>
 ))}
 </div>
 ) : null}
 </div>

 {/* Summary */}
 {clusterPlanResult && (
 <div className="bg-[#111315] rounded-lg p-3 border border-gray-800 flex items-center justify-between">
 <div className="flex items-center gap-4">
 <span className="text-gray-500 text-xs">⏱ Hoàn thành:</span>
 <span className="text-white text-xs font-bold">
 {clusterPlanResult.estimated_complete ? new Date(clusterPlanResult.estimated_complete).toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit", year: "numeric" }) : "—"}
 </span>
 </div>
 <div className="flex items-center gap-4">
 <span className="text-gray-500 text-xs">📊 {clusterPlanResult.total_articles} bài</span>
 <span className="text-gray-500 text-xs">📝 {clusterPlanResult.total_words?.toLocaleString()} từ</span>
 </div>
 </div>
 )}

 {/* Actions */}
 <div className="flex gap-3 pt-2">
 <button onClick={() => setClusterPlanModal(false)}
 className="flex-1 bg-gray-800/50 text-gray-400 border border-gray-700 py-2.5 rounded-lg text-sm font-medium hover:bg-gray-800 transition-all">
 ❌ Bỏ qua
 </button>
 <button onClick={handleConfirmClusterPlan}
 disabled={clusterPlanConfirming || !clusterPlanResult}
 className="flex-1 bg-gradient-to-r from-cyan-500 to-violet-500 hover:from-cyan-400 hover:to-violet-400 text-white font-bold py-2.5 rounded-lg transition-all flex items-center justify-center gap-2 text-sm shadow-lg disabled:opacity-50">
 {clusterPlanConfirming ? <><Loader2 size={16} className="animate-spin" />Đang lưu...</> : <>📅 Xác nhận lên kế hoạch →</>}
 </button>
 </div>
 </>
 )}
 </div>
 </div>
 </div>
 )}
 {/* ═══ SERP OVERVIEW SLIDE PANEL ═══ */}
 {serpKeyword && (
 <SerpOverviewPanel
 keyword={serpKeyword}
 data={serpData}
 loading={serpLoading}
 onClose={() => { setSerpKeyword(null); setSerpData(null); }}
 onCreateArticle={(kw) => {
 sessionStorage.setItem("content_engine_prefill", JSON.stringify({
 primary_keyword: kw,
 serp_data: serpData,
 source: "serp_overview",
 }));
 router.push("/content-engine?source=serp_overview");
 }}
 />
 )}
 </div>
 );
}

// ── Cluster Results ──────────────────────────────────────────────────

function ClusterResults({ data, kwFilter, enhancingKD, onEnhanceKD, onCreateArticle, onPlanCluster, onSerpOverview }: { data: ClusterResponse; kwFilter?: string; enhancingKD?: string | null; onEnhanceKD?: (kw: KeywordItem) => void; onCreateArticle?: (spec: any) => void; onPlanCluster?: (cluster: TopicCluster) => void; onSerpOverview?: (keyword: string) => void }) {
 const [viewMode, setViewMode] = useState<"list" | "map">("list");

 return (
 <div className="space-y-6 animate-fade-in">
 {/* Overview Stats */}
 {(() => {
 // Compute KD distribution from all keywords
 const allKws = data.clusters.flatMap(c => c.keywords);
 const kdEasy = allKws.filter(k => k.keyword_difficulty != null && k.keyword_difficulty < 40).length;
 const kdMedium = allKws.filter(k => k.keyword_difficulty != null && k.keyword_difficulty >= 40 && k.keyword_difficulty < 70).length;
 const kdHard = allKws.filter(k => k.keyword_difficulty != null && k.keyword_difficulty >= 70).length;
 const kdTotal = kdEasy + kdMedium + kdHard;
 const kdAvg = kdTotal > 0 ? Math.round(allKws.filter(k => k.keyword_difficulty != null).reduce((s,k) => s + (k.keyword_difficulty || 0), 0) / kdTotal) : 0;
 return (
 <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
 <StatCard label="Keywords" value={data.total_keywords} icon={<Target size={16} />} color="violet" />
 <StatCard label="Clusters" value={data.total_clusters} icon={<Layers size={16} />} color="fuchsia" />
 <StatCard label="Pillar Articles" value={data.total_pillar_articles} icon={<Crown size={16} />} color="amber" />
 <StatCard label="Supporting" value={data.total_supporting_articles} icon={<FileText size={16} />} color="cyan" />
 <StatCard label="Tổng Words" value={data.total_estimated_words.toLocaleString()} icon={<BarChart3 size={16} />} color="emerald" />
 {/* KD Distribution */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3 flex flex-col gap-1.5">
 <div className="flex items-center justify-between">
 <span className="text-gray-500 text-[10px] font-medium uppercase">KD Overview</span>
 <span className="text-white text-sm font-bold">{kdAvg > 0 ? `${kdAvg}%` : "—"}</span>
 </div>
 {kdTotal > 0 ? (
 <>
 <div className="flex h-2 rounded-full overflow-hidden bg-gray-800">
 {kdEasy > 0 && <div className="bg-emerald-500" style={{ width: `${(kdEasy/kdTotal)*100}%` }} />}
 {kdMedium > 0 && <div className="bg-amber-500" style={{ width: `${(kdMedium/kdTotal)*100}%` }} />}
 {kdHard > 0 && <div className="bg-red-500" style={{ width: `${(kdHard/kdTotal)*100}%` }} />}
 </div>
 <div className="flex justify-between text-[9px]">
 <span className="text-emerald-400">{kdEasy} Easy</span>
 <span className="text-amber-400">{kdMedium} Med</span>
 <span className="text-red-400">{kdHard} Hard</span>
 </div>
 </>
 ) : (
 <span className="text-[10px] text-gray-600">No KD data</span>
 )}
 </div>
 </div>
 );
 })()}

 {/* Content Type Breakdown & View Toggle */}
 <div className="flex flex-col md:flex-row items-center justify-between gap-4">
 {Object.keys(data.content_types_breakdown).length > 0 ? (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3 flex-1 flex flex-col md:flex-row items-center gap-4">
 <h3 className="text-white font-bold text-sm flex items-center gap-2 shrink-0">
 <BarChart3 size={16} className="text-violet-400" />Content Types:
 </h3>
 <div className="flex flex-wrap gap-2">
 {Object.entries(data.content_types_breakdown).map(([type, count]) => (
 <span key={type} className="px-3 py-1 bg-violet-500/10 text-violet-400 border border-violet-500/20 rounded-lg text-[11px] font-medium">
 {CONTENT_TYPE_LABELS[type] || type}: {count}
 </span>
 ))}
 </div>
 </div>
 ) : <div className="flex-1" />}

 <div className="flex bg-[#1A1D21] p-1 border border-gray-800 rounded-xl shrink-0">
 <button onClick={() => setViewMode("list")} className={`flex items-center gap-1.5 px-4 py-1.5 rounded-lg text-xs font-bold transition-all ${
 viewMode === "list" ? "bg-gray-800 text-white shadow-sm" : "text-gray-500 hover:text-gray-300"
 }`}>
 <List size={14} /> List View
 </button>
 <button onClick={() => setViewMode("map")} className={`flex items-center gap-1.5 px-4 py-1.5 rounded-lg text-xs font-bold transition-all ${
 viewMode === "map" ? "bg-gradient-to-r from-cyan-500/20 to-violet-500/20 text-cyan-400 border-cyan-500/30 shadow-sm" : "text-gray-500 hover:text-gray-300"
 }`}>
 <Network size={14} /> Topical Map
 </button>
 </div>
 </div>

 {viewMode === "map" ? (
 <TopicalMapView clusters={data.clusters} onCreateArticle={onCreateArticle} onPlanCluster={onPlanCluster} />
 ) : (
 <div className="space-y-4">
 {data.clusters.map((cluster) => (
 <ClusterCard key={cluster.cluster_id} cluster={cluster} enhancingKD={enhancingKD} onEnhanceKD={onEnhanceKD} onCreateArticle={onCreateArticle} onPlanCluster={onPlanCluster} onSerpOverview={onSerpOverview} />
 ))}
 </div>
 )}
 </div>
 );
}

const CONTENT_TYPE_LABELS: Record<string, string> = {
 guide_101: "📚 Guide 101",
 thong_tin: "📰 Thông tin",
 tai_nguyen: "📦 Tài nguyên",
 danh_gia: "⭐ Đánh giá",
 thuong_mai: "🛒 Thương mại",
};

const STATUS_LABELS: Record<string, { label: string; color: string }> = {
 chua_len_ke_hoach: { label: "📋 Chưa lên KH", color: "text-gray-400 bg-gray-500/10 border-gray-500/20" },
 cho_xu_ly: { label: "⏳ Chờ xử lý", color: "text-amber-400 bg-amber-500/10 border-amber-500/20" },
 dang_viet: { label: "✍️ Đang viết", color: "text-blue-400 bg-blue-500/10 border-blue-500/20" },
 cho_duyet: { label: "👀 Chờ duyệt", color: "text-purple-400 bg-purple-500/10 border-purple-500/20" },
 da_publish: { label: "✅ Đã publish", color: "text-emerald-400 bg-emerald-500/10 border-emerald-500/20" },
 can_cap_nhat: { label: "🔄 Cần update", color: "text-orange-400 bg-orange-500/10 border-orange-500/20" },
};

const DIFFICULTY_COLORS: Record<string, string> = {
 easy: "text-emerald-400 bg-emerald-500/10",
 medium: "text-amber-400 bg-amber-500/10",
 hard: "text-red-400 bg-red-500/10",
};

function ClusterCard({ cluster, enhancingKD, onEnhanceKD, onCreateArticle, onPlanCluster, onSerpOverview }: { cluster: TopicCluster; enhancingKD?: string | null; onEnhanceKD?: (kw: KeywordItem) => void; onCreateArticle?: (spec: any) => void; onPlanCluster?: (cluster: TopicCluster) => void; onSerpOverview?: (keyword: string) => void }) {
 const [expanded, setExpanded] = useState(false);

 return (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden transition-all duration-300">
 {/* Cluster Header */}
 <button onClick={() => setExpanded(!expanded)} className="w-full p-5 flex items-center justify-between hover:bg-gray-800/30 transition-colors">
 <div className="flex items-center gap-4 min-w-0">
 <div className="w-10 h-10 rounded-lg bg-gradient-to-br from-violet-500/20 to-fuchsia-500/20 border border-violet-500/30 flex items-center justify-center shrink-0">
 <span className="text-violet-400 font-bold text-sm">#{cluster.cluster_id}</span>
 </div>
 <div className="text-left min-w-0">
 <h3 className="text-white font-bold text-sm truncate">{cluster.cluster_name}</h3>
 <div className="flex items-center gap-2 mt-1 flex-wrap">
 <span className="px-2 py-0.5 bg-amber-500/10 text-amber-400 rounded text-[10px] font-medium border border-amber-500/20">
 <Crown size={10} className="inline mr-1" />{cluster.pillar_keyword}
 </span>
 <span className="text-gray-500 text-[10px]">{CONTENT_TYPE_LABELS[cluster.pillar_content_type] || cluster.pillar_content_type}</span>
 {cluster.cluster_difficulty && (
 <span className={`px-1.5 py-0.5 rounded text-[10px] font-medium ${DIFFICULTY_COLORS[cluster.cluster_difficulty] || ""}`}>
 {cluster.cluster_difficulty.toUpperCase()}
 </span>
 )}
 </div>
 </div>
 </div>
 <div className="flex items-center gap-4 shrink-0">
 <div className="text-right hidden md:block">
 <p className="text-white text-sm font-bold">{cluster.keywords.length} KWs</p>
 <p className="text-gray-500 text-[10px]">{cluster.total_search_volume?.toLocaleString() || "N/A"} vol</p>
 </div>
 <div className="text-right hidden md:block">
 <p className="text-cyan-400 text-sm font-bold">{cluster.supporting_content.length + 1}</p>
 <p className="text-gray-500 text-[10px]">bài viết</p>
 </div>
 {expanded ? <ChevronUp size={18} className="text-gray-500" /> : <ChevronDown size={18} className="text-gray-500" />}
 </div>
 </button>

 {/* Expanded Content */}
 {expanded && (
 <div className="border-t border-gray-800 p-5 space-y-4">
 {/* Cluster Actions */}
 <div className="flex items-center gap-2">
 {onPlanCluster && (
 <button
 onClick={(e) => { e.stopPropagation(); onPlanCluster(cluster); }}
 className="bg-cyan-500/10 text-cyan-400 border border-cyan-500/30 px-3 py-1.5 rounded-lg text-xs font-medium hover:bg-cyan-500/20 transition-all flex items-center gap-1.5"
 >
 <CalendarDays size={13} />📅 Lên KH Cluster
 </button>
 )}
 </div>
 {/* Pillar Content */}
 <div className="bg-gradient-to-r from-amber-500/5 to-transparent border border-amber-500/20 rounded-lg p-4">
 <div className="flex items-center justify-between mb-2">
 <h4 className="text-amber-400 text-xs font-bold uppercase tracking-wider flex items-center gap-1.5">
 <Crown size={14} />Pillar Content
 </h4>
 <span className="text-gray-500 text-[10px]">~{cluster.pillar_word_count.toLocaleString()} từ</span>
 </div>
 <p className="text-white font-medium text-sm">{cluster.pillar_keyword}</p>
 <div className="flex items-center gap-2 mt-2">
 <span className="text-[10px] text-gray-500">{CONTENT_TYPE_LABELS[cluster.pillar_content_type]}</span>
 {cluster.pillar_search_volume && <span className="text-[10px] text-gray-500">| Vol: {cluster.pillar_search_volume.toLocaleString()}</span>}
 {onCreateArticle && (
 <button
 onClick={(e) => { e.stopPropagation(); onCreateArticle({
 keyword: cluster.pillar_keyword,
 role: "pillar",
 word_count: cluster.pillar_word_count,
 content_type: cluster.pillar_content_type,
 volume: cluster.pillar_search_volume,
 kd: null, cpc: null,
 cluster_id: cluster.cluster_id,
 cluster_name: cluster.cluster_name,
 pillar_keyword: cluster.pillar_keyword,
 cluster_difficulty: cluster.cluster_difficulty,
 }); }}
 className="ml-auto bg-amber-500/10 text-amber-400 border border-amber-500/30 px-2.5 py-1 rounded-lg text-[10px] font-medium hover:bg-amber-500/20 transition-all flex items-center gap-1"
 >
 <ArrowRight size={10} />Tạo bài Pillar
 </button>
 )}
 </div>
 </div>

 {/* Keywords Table */}
 {cluster.keywords.length > 0 && (
 <div>
 <h4 className="text-gray-400 text-xs font-bold uppercase tracking-wider mb-2">Keywords trong Cluster ({cluster.keywords.length})</h4>
 <div className="-mx-4 mb-2 border-y border-gray-800">
 <MetricLegend
 keys={["kw_volume", "kw_kd", "kw_ctr", "kw_cpc", "kw_competition", "kw_intent", "kw_business_value", "kw_source", "kw_serp"]}
 label="Mười cột dưới đây nghĩa là gì? (đọc cột Source trước)"
 />
 </div>
 <div className="overflow-x-auto">
 <table className="w-full text-xs">
 <thead><tr className="text-gray-500 border-b border-gray-800">
 <th className="text-left py-2 px-2 font-medium">Keyword</th>
 <th className="text-right py-2 px-2 font-medium cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("kw_volume")}>Volume</th>
 <th className="text-right py-2 px-2 font-medium cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("kw_kd")}>KD</th>
 <th className="text-right py-2 px-2 font-medium cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("kw_ctr")}>CTR</th>
 <th className="text-right py-2 px-2 font-medium cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("kw_cpc")}>CPC</th>
 <th className="text-left py-2 px-2 font-medium cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("kw_competition")}>Competition</th>
 <th className="text-left py-2 px-2 font-medium cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("kw_intent")}>Intent</th>
 <th className="text-center py-2 px-2 font-medium cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("kw_business_value")}>Value</th>
 <th className="text-center py-2 px-2 font-medium cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("kw_source")}>Source</th>
 <th className="text-center py-2 px-2 font-medium cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("kw_serp")}>SERP</th>
 </tr></thead>
 <tbody>
 {cluster.keywords.map((kw, i) => (
 <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/30">
 <td className="py-2 px-2 text-white">
 {kw.is_pillar && <Crown size={10} className="inline mr-1 text-amber-400" />}
 {kw.keyword}
 </td>
 <td className="py-2 px-2 text-right">
 <div className="flex flex-col items-end">
 <span className="font-medium text-white">{kw.search_volume?.toLocaleString() || "—"}</span>
 {kw.seasonality && kw.seasonality.length > 0 && (
 <svg width="40" height="12" className="mt-0.5 opacity-70 block">
 <polyline points={kw.seasonality.map((d, i) => `${(i / (kw.seasonality!.length - 1)) * 40},${12 - ((d - Math.min(...kw.seasonality!)) / (Math.max(...kw.seasonality!, 1) - Math.min(...kw.seasonality!) || 1)) * 12}`).join(" ")} fill="none" stroke="#fbbf24" strokeWidth="1.5" strokeLinejoin="round" />
 </svg>
 )}
 </div>
 </td>
 <td className="py-2 px-2 text-right relative group">
 <div className="flex items-center justify-end gap-1">
 {kw.keyword_difficulty != null ? (
 <span className={`cursor-help px-1.5 py-0.5 rounded text-[10px] font-medium ${
 kw.keyword_difficulty >= 70 ? "bg-red-500/15 text-red-400" :
 kw.keyword_difficulty >= 40 ? "bg-amber-500/15 text-amber-400" :
 "bg-emerald-500/15 text-emerald-400"
 }`}>{kw.keyword_difficulty}</span>
 ) : "—"}
 {onEnhanceKD && (
 <button 
  onClick={(e) => { e.stopPropagation(); onEnhanceKD(kw); }}
  disabled={enhancingKD === kw.keyword}
  className="p-1 rounded hover:bg-violet-500/20 text-violet-400 transition-colors disabled:opacity-50"
  title="AI Evaluate KD using SERP"
 >
  {enhancingKD === kw.keyword ? <Loader2 size={12} className="animate-spin" /> : <Sparkles size={12} />}
 </button>
 )}
 </div>
 {kw.kd_breakdown && (
  <div className="absolute right-0 top-full mt-1 z-50 hidden group-hover:block w-48 bg-[#1A1D21] border border-gray-700 rounded-lg shadow-xl p-2 text-left shadow-black/50">
   <div className="flex items-center gap-1.5 mb-2 border-b border-gray-700 pb-1">
     <Sparkles size={12} className="text-violet-400" />
     <span className="text-[10px] font-bold text-violet-300">Enhanced KD by AI</span>
   </div>
   <div className="space-y-1">
     <div className="flex justify-between text-[10px]"><span className="text-gray-500">Thương hiệu (DA):</span><span className="text-white">{kw.kd_breakdown.authority}</span></div>
     <div className="flex justify-between text-[10px]"><span className="text-gray-500">Chất lượng bài:</span><span className="text-white">{kw.kd_breakdown.content_quality}</span></div>
     <div className="flex justify-between text-[10px]"><span className="text-gray-500">Cạnh tranh chung:</span><span className="text-white">{kw.kd_breakdown.competition}</span></div>
   </div>
   {kw.kd_reason && <p className="text-[9px] text-gray-400 mt-1.5 pt-1.5 border-t border-gray-800 italic leading-tight">{kw.kd_reason}</p>}
  </div>
 )}
 </td>
 <td className="py-2 px-2 text-right">
 {kw.organic_ctr != null ? (
 <span className="text-gray-400 text-xs">{kw.organic_ctr}%</span>
 ) : "—"}
 </td>
 <td className="py-2 px-2 text-right text-gray-400">{kw.cpc != null ? `$${kw.cpc}` : "—"}</td>
 <td className="py-2 px-2">
 {kw.competition_level ? (
 <span className={`px-1.5 py-0.5 rounded text-[10px] font-medium ${
 kw.competition_level === "HIGH" ? "bg-red-500/10 text-red-400" :
 kw.competition_level === "MEDIUM" ? "bg-amber-500/10 text-amber-400" :
 "bg-emerald-500/10 text-emerald-400"
 }`}>{kw.competition_level}</span>
 ) : "—"}
 </td>
 <td className="py-2 px-2">
 <span className={`px-1.5 py-0.5 rounded text-[10px] ${kw.search_intent === "transactional" ? "bg-emerald-500/10 text-emerald-400" : kw.search_intent === "commercial" ? "bg-amber-500/10 text-amber-400" : "bg-blue-500/10 text-blue-400"}`}>
 {kw.search_intent || "info"}
 </span>
 </td>
 <td className="py-2 px-2 text-center">
 {kw.business_value != null ? (
 <span className="text-amber-400 text-[10px]">{"🔥".repeat(kw.business_value)}</span>
 ) : "—"}
 </td>
 <td className="py-2 px-2 text-center">
 {(() => {
 const src = kw.data_source || "";
 const badges: Record<string, { label: string; bg: string }> = {
 dataforseo: { label: "LIVE", bg: "bg-emerald-500/10 text-emerald-400 border-emerald-500/20" },
 gsc: { label: "GSC", bg: "bg-blue-500/10 text-blue-400 border-blue-500/20" },
 suggest: { label: "SUGGEST", bg: "bg-purple-500/10 text-purple-400 border-purple-500/20" },
 paa: { label: "PAA", bg: "bg-amber-500/10 text-amber-400 border-amber-500/20" },
 serper: { label: "PAA", bg: "bg-amber-500/10 text-amber-400 border-amber-500/20" },
 trends: { label: "TRENDS", bg: "bg-teal-500/10 text-teal-400 border-teal-500/20" },
 manual: { label: "MANUAL", bg: "bg-gray-500/10 text-gray-500 border-gray-500/20" },
 };
 const badge = badges[src] || { label: "AI", bg: "bg-gray-500/10 text-gray-500 border-gray-500/20" };
 return (
 <span className={`px-1.5 py-0.5 rounded text-[9px] font-medium border ${badge.bg}`}>{badge.label}</span>
 );
 })()}
 </td>
 <td className="py-2 px-2 text-center">
 <button
 onClick={() => onSerpOverview?.(kw.keyword)}
 className="px-1.5 py-0.5 rounded text-[9px] font-medium bg-violet-500/10 text-violet-400 border border-violet-500/20 hover:bg-violet-500/20 transition-colors"
 title={`SERP Overview: ${kw.keyword}`}
 >
 🔍
 </button>
 </td>
 </tr>
 ))}
 </tbody>
 </table>
 </div>
 </div>
 )}

 {/* Supporting Content */}
 {cluster.supporting_content.length > 0 && (
 <div>
 <h4 className="text-gray-400 text-xs font-bold uppercase tracking-wider mb-2">Supporting Content ({cluster.supporting_content.length} bài)</h4>
 <div className="space-y-2">
 {cluster.supporting_content.map((sc, i) => {
 const statusInfo = STATUS_LABELS[sc.status] || STATUS_LABELS.chua_len_ke_hoach;
 return (
 <div key={i} className="flex items-center justify-between p-3 bg-[#111315] rounded-lg border border-gray-800/60 group hover:border-gray-700 transition-all">
 <div className="min-w-0">
 <p className="text-white text-sm font-medium truncate">{sc.keyword}</p>
 <div className="flex items-center gap-2 mt-1">
 <span className="text-[10px] text-gray-500">{CONTENT_TYPE_LABELS[sc.content_type] || sc.content_type}</span>
 <span className="text-[10px] text-gray-500">~{sc.word_count_estimate.toLocaleString()} từ</span>
 <span className={`px-1.5 py-0.5 rounded text-[10px] border ${statusInfo.color}`}>{statusInfo.label}</span>
 </div>
 </div>
 <button
 onClick={(e) => { e.stopPropagation(); onCreateArticle && onCreateArticle({
 keyword: sc.keyword,
 role: "supporting",
 word_count: sc.word_count_estimate,
 content_type: sc.content_type,
 search_intent: sc.search_intent,
 volume: null, kd: null, cpc: null,
 cluster_id: cluster.cluster_id,
 cluster_name: cluster.cluster_name,
 pillar_keyword: cluster.pillar_keyword,
 cluster_difficulty: cluster.cluster_difficulty,
 }); }}
 className="opacity-0 group-hover:opacity-100 transition-opacity bg-violet-500/10 text-violet-400 border border-violet-500/30 px-3 py-1.5 rounded-lg text-xs font-medium hover:bg-violet-500/20 flex items-center gap-1 shrink-0"
 >
 <ArrowRight size={12} />Tạo bài
 </button>
 </div>
 );
 })}
 </div>
 </div>
 )}
 </div>
 )}
 </div>
 );
}

// ── Content Gap Results ──────────────────────────────────────────────

function ContentGapResults({ data }: { data: ContentGapResponse }) {
 const router = useRouter();

 const handleCreateContent = (keyword: string, contentType: string) => {
 const prefill = {
 primary_keyword: keyword,
 content_type: contentType || "informational",
 source: "content_gap",
 };
 sessionStorage.setItem("content_engine_prefill", JSON.stringify(prefill));
 router.push("/content-engine?source=content_gap");
 };

 return (
 <div className="space-y-6 animate-fade-in">
 {/* Stats */}
 <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
 <StatCard label="Total Gaps" value={data.total_gaps} icon={<Search size={16} />} color="cyan" />
 <StatCard label="Content Gaps" value={data.content_gaps.length} icon={<FileText size={16} />} color="red" />
 <StatCard label="Optimization Gaps" value={data.optimization_gaps.length} icon={<TrendingUp size={16} />} color="amber" />
 <StatCard label="Đối thủ" value={data.competitors_analyzed.length} icon={<Globe size={16} />} color="violet" />
 </div>

 {/* Content Gaps */}
 {data.content_gaps.length > 0 && (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 <div className="p-4 border-b border-gray-800">
 <h3 className="text-white font-bold text-sm flex items-center gap-2">
 <AlertCircle size={16} className="text-red-400" />
 Content Gap — Cần tạo bài mới ({data.content_gaps.length})
 </h3>
 </div>
 <div className="overflow-x-auto">
 <table className="w-full text-sm">
 <thead><tr className="text-gray-500 text-xs uppercase bg-black/20">
 <th className="text-left p-3">Keyword</th>
 <th className="text-right p-3">Volume</th>
 <th className="text-right p-3">CTR</th>
 <th className="text-right p-3">Đối thủ</th>
 <th className="text-center p-3">Value</th>
 <th className="text-center p-3">Priority</th>
 <th className="text-center p-3">Action</th>
 </tr></thead>
 <tbody>
 {data.content_gaps.map((g, i) => (
 <tr key={i} className="border-t border-gray-800/50 hover:bg-gray-800/20">
 <td className="p-3 text-white font-medium">{g.keyword}</td>
 <td className="p-3 text-right">
 <div className="flex flex-col items-end">
 <span className="text-gray-400">{g.search_volume?.toLocaleString() || "—"}</span>
 {g.seasonality && g.seasonality.length > 0 && (
 <svg width="40" height="12" className="mt-0.5 opacity-70 block">
 <polyline points={g.seasonality.map((d, i) => `${(i / (g.seasonality!.length - 1)) * 40},${12 - ((d - Math.min(...g.seasonality!)) / (Math.max(...g.seasonality!, 1) - Math.min(...g.seasonality!) || 1)) * 12}`).join(" ")} fill="none" stroke="#fbbf24" strokeWidth="1.5" strokeLinejoin="round" />
 </svg>
 )}
 </div>
 </td>
 <td className="p-3 text-right text-gray-500 text-xs">{g.organic_ctr != null ? `${g.organic_ctr}%` : "—"}</td>
 <td className="p-3 text-right text-gray-500 text-xs">{g.competitor_domain || "—"}</td>
 <td className="p-3 text-center text-[10px] text-amber-400">{g.business_value != null ? "🔥".repeat(g.business_value) : "—"}</td>
 <td className="p-3 text-center">
 <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
 g.priority === "critical" ? "bg-red-500/20 text-red-400" :
 g.priority === "high" ? "bg-orange-500/20 text-orange-400" :
 g.priority === "medium" ? "bg-amber-500/20 text-amber-400" :
 "bg-gray-500/20 text-gray-400"
 }`}>{g.priority}</span>
 </td>
 <td className="p-3 text-center">
 <button onClick={() => handleCreateContent(g.keyword, g.suggested_content_type)}
 className="px-2.5 py-1 bg-emerald-500/10 text-emerald-400 rounded-md text-[10px] hover:bg-emerald-500/20 border border-emerald-500/20 flex items-center gap-1 mx-auto transition-colors">
 <Zap size={10} /> Tạo Content
 </button>
 </td>
 </tr>
 ))}
 </tbody>
 </table>
 </div>
 </div>
 )}

 {/* Optimization Gaps */}
 {data.optimization_gaps.length > 0 && (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 <div className="p-4 border-b border-gray-800">
 <h3 className="text-white font-bold text-sm flex items-center gap-2">
 <TrendingUp size={16} className="text-amber-400" />
 Optimization Gap — Cần cải thiện ({data.optimization_gaps.length})
 </h3>
 </div>
 <div className="overflow-x-auto">
 <table className="w-full text-sm">
 <thead><tr className="text-gray-500 text-xs uppercase bg-black/20">
 <th className="text-left p-3">Keyword</th>
 <th className="text-right p-3">Volume</th>
 <th className="text-right p-3">CTR</th>
 <th className="text-center p-3">Vị trí ta</th>
 <th className="text-center p-3">Đối thủ</th>
 <th className="text-center p-3">Value</th>
 <th className="text-center p-3">Priority</th>
 <th className="text-center p-3">Actions</th>
 </tr></thead>
 <tbody>
 {data.optimization_gaps.map((g, i) => (
 <tr key={i} className="border-t border-gray-800/50 hover:bg-gray-800/20">
 <td className="p-3 text-white font-medium">{g.keyword}</td>
 <td className="p-3 text-right">
 <div className="flex flex-col items-end">
 <span className="text-gray-400">{g.search_volume?.toLocaleString() || "—"}</span>
 {g.seasonality && g.seasonality.length > 0 && (
 <svg width="40" height="12" className="mt-0.5 opacity-70 block">
 <polyline points={g.seasonality.map((d, i) => `${(i / (g.seasonality!.length - 1)) * 40},${12 - ((d - Math.min(...g.seasonality!)) / (Math.max(...g.seasonality!, 1) - Math.min(...g.seasonality!) || 1)) * 12}`).join(" ")} fill="none" stroke="#fbbf24" strokeWidth="1.5" strokeLinejoin="round" />
 </svg>
 )}
 </div>
 </td>
 <td className="p-3 text-right text-gray-500 text-xs">{g.organic_ctr != null ? `${g.organic_ctr}%` : "—"}</td>
 <td className="p-3 text-center text-red-400 font-bold">#{g.our_position || "—"}</td>
 <td className="p-3 text-center text-emerald-400 font-bold">#{g.competitor_position || "—"}</td>
 <td className="p-3 text-center text-[10px] text-amber-400">{g.business_value != null ? "🔥".repeat(g.business_value) : "—"}</td>
 <td className="p-3 text-center">
 <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
 g.priority === "critical" ? "bg-red-500/20 text-red-400" :
 g.priority === "high" ? "bg-orange-500/20 text-orange-400" :
 "bg-amber-500/20 text-amber-400"
 }`}>{g.priority}</span>
 </td>
 <td className="p-3">
 <div className="flex items-center justify-center gap-1.5">
 <button onClick={() => handleCreateContent(g.keyword, g.suggested_content_type)}
 className="px-2 py-1 bg-blue-500/10 text-blue-400 rounded-md text-[10px] hover:bg-blue-500/20 border border-blue-500/20 flex items-center gap-1 transition-colors">
 <FileText size={9} /> Viết lại
 </button>
 {/* Needs the page that actually ranks — this used to send the
     keyword itself as target_url, which produced broken links. */}
 <button
 disabled={!g.our_url}
 title={g.our_url ? `Bơm internal link về ${g.our_url}` : "Chưa có dữ liệu GSC cho từ khoá này nên chưa biết trang nào đang xếp hạng"}
 onClick={() => { if (g.our_url) window.location.href = `/internal-links?target_url=${encodeURIComponent(g.our_url)}`; }}
 className={`px-2 py-1 rounded-md text-[10px] border flex items-center gap-1 transition-colors ${
 g.our_url
 ? "bg-purple-500/10 text-purple-400 hover:bg-purple-500/20 border-purple-500/20"
 : "bg-gray-700/20 text-gray-600 border-gray-700/30 cursor-not-allowed"
 }`}>
 <Link2 size={9} /> Bơm Link
 </button>
 </div>
 </td>
 </tr>
 ))}
 </tbody>
 </table>
 </div>
 </div>
 )}
 </div>
 );
}

// ── Workspace Picker Modal ────────────────────────────────────────────
interface WsItem { id: number; name: string; site_url?: string; }

function WorkspacePickerModal({
 isOpen, onClose, prefillData, keyword, actionLabel, source,
}: {
 isOpen: boolean;
 onClose: () => void;
 prefillData: Record<string, any> | null;
 keyword: string;
 actionLabel: string;
 source: string;
}) {
 const router = useRouter();
 const [workspaces, setWorkspaces] = useState<WsItem[]>([]);
 const [selectedWs, setSelectedWs] = useState<number | null>(null);
 const [wsLoading, setWsLoading] = useState(true);
 const [navigating, setNavigating] = useState(false);

 useEffect(() => {
 if (!isOpen) return;
 setWsLoading(true);
 const API = process.env.NEXT_PUBLIC_API_URL ?? "";
 fetch(`${API}/api/v1/workspaces/`)
 .then(r => r.json())
 .then(d => {
 const list = d.workspaces || [];
 setWorkspaces(list);
 if (list.length > 0) setSelectedWs(list[0].id);
 })
 .catch(() => {})
 .finally(() => setWsLoading(false));
 }, [isOpen]);

 const handleConfirm = () => {
 if (!selectedWs || !prefillData) return;
 setNavigating(true);

 const finalPrefill = {
 ...prefillData,
 workspace_id: selectedWs,
 workspace_name: workspaces.find(w => w.id === selectedWs)?.name || "",
 };

 sessionStorage.setItem("content_engine_prefill", JSON.stringify(finalPrefill));
 onClose();
 router.push(`/content-engine?source=${source}`);
 };

 if (!isOpen) return null;

 return (
 <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-[1000] flex items-center justify-center" onClick={onClose}>
 <div className="bg-[#1A1D21] border border-gray-700 rounded-2xl w-[480px] max-h-[80vh] overflow-hidden shadow-2xl" onClick={e => e.stopPropagation()}>
 {/* Header */}
 <div className="p-5 border-b border-gray-800">
 <div className="flex items-center justify-between">
 <div className="flex items-center gap-2">
 <span className="text-lg">🗂️</span>
 <h3 className="text-white font-bold text-sm">Chọn Workspace</h3>
 </div>
 <button onClick={onClose} className="text-gray-500 hover:text-white p-1 rounded-lg hover:bg-gray-800 transition-all">
 <X size={16} />
 </button>
 </div>
 </div>

 {/* Context Banner */}
 <div className="mx-5 mt-4 mb-3 bg-violet-500/10 border border-violet-500/20 rounded-xl p-3 flex items-center gap-2">
 <span className="px-2 py-0.5 rounded-full bg-violet-500/20 text-violet-400 text-[10px] font-bold border border-violet-500/30 uppercase shrink-0">
 {source === "content_gap" ? "Content Gap" : "Optimization"}
 </span>
 <span className="text-white font-semibold text-sm truncate">{keyword}</span>
 <span className="text-gray-500 text-xs shrink-0">→ {actionLabel}</span>
 </div>

 {/* Workspace List */}
 <div className="px-5 pb-3 max-h-[40vh] overflow-y-auto">
 {wsLoading ? (
 <div className="flex items-center justify-center py-8 text-gray-500">
 <Loader2 size={18} className="animate-spin mr-2" />
 Đang tải workspaces...
 </div>
 ) : workspaces.length === 0 ? (
 <div className="text-center py-8">
 <p className="text-gray-500 text-sm mb-3">Chưa có workspace nào.</p>
 <a href="/workspaces" className="text-cyan-400 text-sm hover:text-cyan-300">
 + Tạo Workspace mới
 </a>
 </div>
 ) : (
 <div className="space-y-2">
 {workspaces.map(ws => (
 <label
 key={ws.id}
 className={`flex items-center gap-3 p-3.5 rounded-xl border cursor-pointer transition-all ${
 selectedWs === ws.id
 ? "border-cyan-500/50 bg-cyan-500/5 shadow-lg shadow-cyan-500/5"
 : "border-gray-800 hover:border-gray-700 bg-[#111315]"
 }`}
 >
 <input
 type="radio"
 name="workspace"
 value={ws.id}
 checked={selectedWs === ws.id}
 onChange={() => setSelectedWs(ws.id)}
 className="accent-cyan-500 shrink-0"
 />
 <div className="flex-1 min-w-0">
 <p className={`font-semibold text-sm ${
 selectedWs === ws.id ? "text-cyan-400" : "text-white"
 }`}>
 {ws.name}
 </p>
 <p className="text-gray-500 text-[11px] truncate">
 🌐 {ws.site_url || "Chưa cài domain"}
 </p>
 </div>
 {selectedWs === ws.id && (
 <CheckCircle size={16} className="text-cyan-400 shrink-0" />
 )}
 </label>
 ))}
 </div>
 )}
 </div>

 {/* Footer */}
 <div className="p-5 border-t border-gray-800 flex items-center gap-3">
 <button onClick={onClose}
 className="flex-1 px-4 py-2.5 rounded-xl text-sm font-medium bg-gray-800 text-gray-300 hover:bg-gray-700 transition-all">
 Hủy
 </button>
 <button onClick={handleConfirm}
 disabled={!selectedWs || navigating}
 className="flex-[2] px-4 py-2.5 rounded-xl text-sm font-bold bg-gradient-to-r from-cyan-500 to-blue-500 hover:from-cyan-400 hover:to-blue-400 text-white transition-all disabled:from-gray-700 disabled:to-gray-700 disabled:text-gray-500 flex items-center justify-center gap-2">
 {navigating ? (
 <><Loader2 size={14} className="animate-spin" />Đang mở Content Engine...</>
 ) : (
 <><ArrowRight size={14} />Tạo bài cho "{keyword}"</>
 )}
 </button>
 </div>
 </div>
 </div>
 );
}

// ── Gap Table Component ────────────────────────────────────────────

function GapTable({ items }: { items: ContentGapItem[] }) {
 const router = useRouter();
 const [loadingRow, setLoadingRow] = useState<number | null>(null);

 // ── Workspace Picker modal state ──
 const [pickerOpen, setPickerOpen] = useState(false);
 const [pendingPrefill, setPendingPrefill] = useState<Record<string, any> | null>(null);
 const [pendingKeyword, setPendingKeyword] = useState("");
 const [pendingAction, setPendingAction] = useState("");
 const [pendingSource, setPendingSource] = useState("content_gap");

 // ── Action label → content template mapping ──
 const ACTION_TEMPLATE_MAP: Record<string, string> = {
 "tạo bài viết hướng dẫn": "how_to_guide",
 "tạo bài mới": "general_article",
 "tạo trang dịch vụ": "service_page",
 "xây dựng landing page": "landing_page",
 "tạo bài viết review": "review_article",
 "tạo bài viết đánh giá": "review_article",
 "tạo trang danh mục": "category_page",
 "tạo công cụ": "tool_page",
 "tạo bài viết định nghĩa": "definition_article",
 "cập nhật bảng giá": "pricing_page",
 "cải thiện bài hiện có": "optimization",
 "tối ưu on-page": "optimization",
 "cập nhật nội dung": "optimization",
 };

 const getTemplateType = (actionLabel: string): string => {
 const lower = actionLabel.toLowerCase();
 for (const [key, val] of Object.entries(ACTION_TEMPLATE_MAP)) {
 if (lower.includes(key)) return val;
 }
 return "general_article";
 };

 const buildCompetitorContext = (item: ContentGapItem): string => {
 const parts: string[] = [];
 if (item.competitor_position) {
 parts.push(`Đối thủ ${item.competitor_domain || ""} đang ở #${item.competitor_position}`);
 }
 if (item.search_volume) {
 parts.push(`volume ${item.search_volume.toLocaleString()}`);
 }
 if (item.our_position) {
 parts.push(`Mình ở #${item.our_position} — cần vượt lên`);
 } else {
 parts.push(`Mình chưa có bài → cần tạo mới hoàn toàn`);
 }
 if (item.traffic_opportunity) {
 parts.push(`Traffic bỏ lỡ: ~${item.traffic_opportunity.toLocaleString()} visits/tháng`);
 }
 return parts.join(". ") + ".";
 };

 // ── Optimization action → destination mapping ──
 const OPT_ACTION_MAP: Record<string, { dest: string; mode: string }> = {
 "tối ưu on-page": { dest: "article_manager", mode: "onpage" },
 "bổ sung internal link": { dest: "article_manager", mode: "interlink" },
 "cải thiện tốc độ": { dest: "seo_audit", mode: "speed" },
 "thêm schema": { dest: "article_manager", mode: "schema" },
 "cập nhật nội dung": { dest: "article_manager", mode: "rewrite" },
 "tối ưu title tag": { dest: "article_manager", mode: "meta" },
 "tối ưu title": { dest: "article_manager", mode: "meta" },
 "tối ưu meta": { dest: "article_manager", mode: "meta" },
 "tăng backlink": { dest: "link_building", mode: "backlink" },
 "cải thiện bài hiện có": { dest: "article_manager", mode: "rewrite" },
 "cập nhật bảng giá": { dest: "article_manager", mode: "rewrite" },
 };

 const getOptAction = (actionLabel: string) => {
 const lower = actionLabel.toLowerCase();
 for (const [key, val] of Object.entries(OPT_ACTION_MAP)) {
 if (lower.includes(key)) return val;
 }
 return { dest: "article_manager", mode: "general" };
 };

 // ── Content Gap action: create NEW article ──
 const handleContentGapAction = (item: ContentGapItem) => {
 const templateType = getTemplateType(item.suggested_action);

 const prefill = {
 primary_keyword: item.keyword,
 volume: item.search_volume,
 competitor_pos: item.competitor_position ? `#${item.competitor_position}` : "—",
 my_pos: item.our_position ? `#${item.our_position}` : "—",
 traffic_opp: item.traffic_opportunity,
 priority: item.priority?.toUpperCase(),
 template_type: templateType,
 action_label: item.suggested_action,
 search_intent: "informational",
 gap_type: item.gap_type,
 competitor_context: buildCompetitorContext(item),
 yeu_cau_bo_sung: [
 `⚔️ Content Gap ${item.priority?.toUpperCase()} — Chưa có bài.`,
 item.competitor_position ? `Đối thủ ${item.competitor_domain || ""} rank #${item.competitor_position}.` : "",
 "Mình chưa có bài → tạo mới hoàn toàn.",
 item.traffic_opportunity ? `Traffic opportunity: ~${item.traffic_opportunity.toLocaleString()} visits/tháng.` : "",
 `Action: ${item.suggested_action}.`,
 "Viết nội dung vượt trội hơn đối thủ về: độ dài, E-E-A-T, CTA rõ ràng, bảng so sánh.",
 ].filter(Boolean).join("\n"),
 source: "content_gap",
 source_page: "keyword_intel",
 };

 // Open workspace picker modal instead of navigating directly
 setPendingPrefill(prefill);
 setPendingKeyword(item.keyword);
 setPendingAction(item.suggested_action);
 setPendingSource("content_gap");
 setPickerOpen(true);
 };

 // ── Optimization Gap action: improve EXISTING article ──
 const handleOptimizationAction = async (item: ContentGapItem, rowIndex: number) => {
 setLoadingRow(rowIndex);
 const { dest, mode } = getOptAction(item.suggested_action);
 const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "";

 try {
 // Search for existing article by keyword
 const res = await fetch(
 `${API_BASE}/api/v1/articles/search-by-keyword?keyword=${encodeURIComponent(item.keyword)}`
 );
 const data = await res.json();
 const article = data.found ? data.article : null;

 // Build optimization context
 const context = {
 primary_keyword: item.keyword,
 volume: item.search_volume,
 competitor_pos: item.competitor_position ? `#${item.competitor_position}` : "—",
 my_pos: item.our_position ? `#${item.our_position}` : "—",
 traffic_opp: item.traffic_opportunity,
 priority: item.priority?.toUpperCase(),
 action_label: item.suggested_action,
 opt_mode: mode,
 article_id: article?.id || null,
 article_url: article?.wp_post_url || null,
 gap_type: "optimization_gap",
 competitor_context: buildCompetitorContext(item),
 yeu_cau_bo_sung: [
 `🔧 Optimization Gap ${item.priority?.toUpperCase()} — Cần cải thiện.`,
 item.competitor_position ? `Đối thủ ${item.competitor_domain || ""} rank #${item.competitor_position}.` : "",
 item.our_position ? `Mình đang ở #${item.our_position} — cần vượt lên.` : "",
 item.traffic_opportunity ? `Traffic opportunity: ~${item.traffic_opportunity.toLocaleString()} visits/tháng.` : "",
 `Action: ${item.suggested_action}. Mode: ${mode}.`,
 "Cải thiện nội dung: thêm dữ liệu mới, cập nhật thống kê, tối ưu E-E-A-T, cải thiện CTA.",
 ].filter(Boolean).join("\n"),
 source: "optimization_gap",
 source_page: "keyword_intel",
 };

 // Route based on destination
 switch (dest) {
 case "seo_audit":
 sessionStorage.setItem("optimization_context", JSON.stringify(context));
 router.push(
 `/seo-audit${article?.wp_post_url ? `?url=${encodeURIComponent(article.wp_post_url)}&focus=speed` : ""}` +
 `&source=opt_gap`
 );
 break;

 case "link_building":
 sessionStorage.setItem("optimization_context", JSON.stringify(context));
 router.push(
 `/link-building?keyword=${encodeURIComponent(item.keyword)}&source=opt_gap`
 );
 break;

 case "article_manager":
 default:
 // Navigate to Article Manager with optimization checklist sidebar
 sessionStorage.setItem("optimization_context", JSON.stringify(context));
 router.push(
 `/article-manager?source=opt_gap&mode=${mode}`
 );
 break;
 }
 } catch (e) {
 // Fallback: open workspace picker
 const fallbackPrefill = {
 primary_keyword: item.keyword,
 gap_type: "optimization_gap",
 yeu_cau_bo_sung: `Cải thiện bài hiện có cho keyword: ${item.keyword}. Action: ${item.suggested_action}`,
 source: "optimization_gap",
 source_page: "keyword_intel",
 };
 setPendingPrefill(fallbackPrefill);
 setPendingKeyword(item.keyword);
 setPendingAction(item.suggested_action);
 setPendingSource("optimization_gap");
 setPickerOpen(true);
 } finally {
 setLoadingRow(null);
 }
 };

 // ── Dispatch action based on gap type ──
 const handleAction = (item: ContentGapItem, rowIndex: number) => {
 if (item.gap_type === "optimization_gap") {
 handleOptimizationAction(item, rowIndex);
 } else {
 handleContentGapAction(item);
 }
 };

 const priorityColors: Record<string, string> = {
 critical: "bg-red-500/10 text-red-400 border-red-500/30",
 high: "bg-amber-500/10 text-amber-400 border-amber-500/30",
 medium: "bg-blue-500/10 text-blue-400 border-blue-500/30",
 low: "bg-gray-500/10 text-gray-400 border-gray-500/30",
 };

 return (
 <>
 <MetricLegend
 keys={["kw_volume", "ci_ranks", "kw_traffic_opp", "kw_priority"]}
 label="Traffic Opp. và Priority ở bảng này do AI ước lượng — bấm xem rõ"
 />
 <table className="w-full text-xs">
 <thead><tr className="text-gray-500 border-b border-gray-800 bg-[#111315]">
 <th className="text-left py-3 px-4 font-medium">Keyword</th>
 <th className="text-right py-3 px-4 font-medium">Volume</th>
 <th className="text-right py-3 px-4 font-medium">Đối thủ Pos</th>
 <th className="text-right py-3 px-4 font-medium">Mình Pos</th>
 <th className="text-right py-3 px-4 font-medium cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("kw_traffic_opp")}>Traffic Opp.</th>
 <th className="text-center py-3 px-4 font-medium cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("kw_priority")}>Priority</th>
 <th className="text-left py-3 px-4 font-medium">Action</th>
 </tr></thead>
 <tbody>
 {items.map((item, i) => {
 const isOpt = item.gap_type === "optimization_gap";
 const isLoading = loadingRow === i;
 return (
 <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/30 transition-colors">
 <td className="py-3 px-4 text-white font-medium">{item.keyword}</td>
 <td className="py-3 px-4 text-right text-gray-400">{item.search_volume?.toLocaleString() || "—"}</td>
 <td className="py-3 px-4 text-right text-emerald-400 font-medium">#{item.competitor_position || "—"}</td>
 <td className="py-3 px-4 text-right text-red-400 font-medium">{item.our_position ? `#${item.our_position}` : "—"}</td>
 <td className="py-3 px-4 text-right text-cyan-400 font-medium">{item.traffic_opportunity?.toLocaleString() || "—"}</td>
 <td className="py-3 px-4 text-center">
 <span className={`px-2 py-0.5 rounded-full border text-[10px] font-bold uppercase ${priorityColors[item.priority] || priorityColors.medium}`}>
 {item.priority}
 </span>
 </td>
 <td className="py-3 px-4">
 <button
 onClick={() => handleAction(item, i)}
 disabled={isLoading}
 title={isOpt
 ? `Cải thiện: ${item.keyword} (bạn: ${item.our_position ? `#${item.our_position}` : "—"} → đối thủ: ${item.competitor_position ? `#${item.competitor_position}` : "—"})`
 : `Tạo bài cho: ${item.keyword}`
 }
 className={`px-2.5 py-1 rounded text-[10px] font-medium transition-all flex items-center gap-1 cursor-pointer hover:scale-[1.02] active:scale-95 disabled:opacity-50 disabled:cursor-wait ${
 isOpt
 ? "bg-amber-500/10 text-amber-400 border border-amber-500/30 hover:bg-amber-500/20"
 : "bg-violet-500/10 text-violet-400 border border-violet-500/30 hover:bg-violet-500/20"
 }`}
 >
 {isLoading ? (
 <><Loader2 size={10} className="animate-spin" />Đang tìm bài...</>
 ) : (
 <><Zap size={10} />{item.suggested_action}</>
 )}
 </button>
 </td>
 </tr>
 );
 })}
 </tbody>
 </table>

 {/* ── Workspace Picker Modal ── */}
 {pickerOpen && (
 <WorkspacePickerModal
 isOpen={pickerOpen}
 onClose={() => { setPickerOpen(false); setPendingPrefill(null); }}
 prefillData={pendingPrefill}
 keyword={pendingKeyword}
 actionLabel={pendingAction}
 source={pendingSource}
 />
 )}
 </>
 );
}

// ── Shared Components ───────────────────────────────────────────────

// ── Trends Results Component ──────────────────────────────────────────

const DIRECTION_BADGE: Record<string, { label: string; icon: string; color: string }> = {
 rising: { label: "Tăng", icon: "↑", color: "text-emerald-400 bg-emerald-500/10 border-emerald-500/20" },
 falling: { label: "Giảm", icon: "↓", color: "text-red-400 bg-red-500/10 border-red-500/20" },
 stable: { label: "Ổn định", icon: "→", color: "text-blue-400 bg-blue-500/10 border-blue-500/20" },
 no_data: { label: "N/A", icon: "?", color: "text-gray-500 bg-gray-500/10 border-gray-500/20" },
 error: { label: "Lỗi", icon: "!", color: "text-red-400 bg-red-500/10 border-red-500/20" },
};

function TrendsResults({ data, trending }: { data: Record<string, TrendItem> | null; trending: TrendingItem[] }) {
 return (
 <div className="space-y-6 animate-fade-in">
 {/* Keyword Trends Table */}
 {data && Object.keys(data).length > 0 && (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 <div className="p-4 border-b border-gray-800">
 <h3 className="text-white font-bold text-sm flex items-center gap-2">
 <TrendingUp size={16} className="text-orange-400" />
 Keyword Trends — Interest Analysis ({Object.keys(data).length} keywords)
 {Object.values(data).some((d: any) => d.source === "dataforseo") && (
 <span className="px-2 py-0.5 bg-emerald-500/10 text-emerald-400 text-[9px] font-bold rounded border border-emerald-500/20">via DataForSEO</span>
 )}
 </h3>
 <p className="text-gray-500 text-xs mt-1">Index 0-100 (relative), khu vực VN</p>
 </div>
 <div className="overflow-x-auto">
 <table className="w-full text-xs">
 <thead>
 <tr className="text-gray-500 border-b border-gray-800 bg-[#111315]">
 <th className="text-left py-3 px-4 font-medium">Keyword</th>
 <th className="text-center py-3 px-4 font-medium w-[200px]">Trend</th>
 <th className="text-center py-3 px-4 font-medium w-20">Volume</th>
 <th className="text-center py-3 px-4 font-medium w-16">Avg</th>
 <th className="text-center py-3 px-4 font-medium w-16">Peak</th>
 <th className="text-center py-3 px-4 font-medium w-24">Xu hướng</th>
 </tr>
 </thead>
 <tbody>
 {Object.entries(data).map(([kw, item]) => {
 const dir = DIRECTION_BADGE[item.trend_direction] || DIRECTION_BADGE.no_data;
 const maxVal = Math.max(...(item.trend_data.length > 0 ? item.trend_data : [1]));
 const anyItem = item as any;
 return (
 <tr key={kw} className="border-b border-gray-800/50 hover:bg-gray-800/30 transition-colors">
 <td className="py-3 px-4 text-white font-medium">{kw}</td>
 <td className="py-3 px-4">
 {/* Mini sparkline bar chart or single bar for DataForSEO */}
 <div className="flex items-end gap-[1px] h-6">
 {item.trend_data.length > 1 ? item.trend_data.map((val, i) => (
 <div key={i}
 className={`flex-1 rounded-t-sm transition-all ${val >= 70 ? "bg-emerald-400" : val >= 40 ? "bg-amber-400" : "bg-gray-600"}`}
 style={{ height: `${Math.max((val / Math.max(maxVal, 1)) * 100, 4)}%`, minWidth: 2 }}
 title={`${item.dates[i] || ""}: ${val}`}
 />
 )) : item.trend_data.length === 1 ? (
 <div className="flex items-center gap-2 w-full">
 <div className="flex-1 bg-gray-800 rounded-full h-2 overflow-hidden">
 <div className={`h-full rounded-full ${item.trend_data[0] >= 70 ? "bg-emerald-400" : item.trend_data[0] >= 40 ? "bg-amber-400" : "bg-gray-500"}`}
 style={{ width: `${item.trend_data[0]}%` }} />
 </div>
 <span className="text-gray-400 text-[10px] w-8">{item.trend_data[0]}</span>
 </div>
 ) : (
 <span className="text-gray-600 text-[10px]">No data</span>
 )}
 </div>
 </td>
 <td className="py-3 px-4 text-center text-cyan-400 font-medium">{anyItem.search_volume?.toLocaleString() || "—"}</td>
 <td className="py-3 px-4 text-center text-gray-400 font-medium">{item.avg_index}</td>
 <td className="py-3 px-4 text-center text-white font-bold">{item.peak_index}</td>
 <td className="py-3 px-4 text-center">
 <span className={`inline-flex items-center gap-1 text-[10px] px-2 py-0.5 rounded border font-medium ${dir.color}`}>
 {dir.icon} {dir.label}
 </span>
 </td>
 </tr>
 );
 })}
 </tbody>
 </table>
 </div>
 </div>
 )}

 {/* Trending Now */}
 {trending.length > 0 && (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 <div className="p-4 border-b border-gray-800">
 <h3 className="text-white font-bold text-sm flex items-center gap-2">
 <Zap size={16} className="text-rose-400" />
 Đang Trending tại Việt Nam
 </h3>
 </div>
 <div className="grid grid-cols-2 md:grid-cols-4 gap-0">
 {trending.map((item) => (
 <div key={item.rank} className="flex items-center gap-3 p-3 border-b border-r border-gray-800/50 hover:bg-gray-800/30 transition-colors">
 <span className={`w-6 h-6 rounded-md flex items-center justify-center text-[10px] font-bold ${
 item.rank <= 3 ? "bg-rose-500/20 text-rose-400 border border-rose-500/30"
 : item.rank <= 10 ? "bg-orange-500/10 text-orange-400 border border-orange-500/20"
 : "bg-gray-500/10 text-gray-500 border border-gray-500/20"
 }`}>{item.rank}</span>
 <span className="text-white text-xs font-medium truncate">{item.keyword}</span>
 </div>
 ))}
 </div>
 </div>
 )}

 {/* Empty state */}
 {(!data || Object.keys(data).length === 0) && trending.length === 0 && (
 <div className="text-center py-16">
 <TrendingUp size={48} className="text-gray-700 mx-auto mb-4" />
 <p className="text-gray-500 text-sm">Nhập keywords và nhấn "Google Trends" để xem dữ liệu xu hướng.</p>
 </div>
 )}
 </div>
 );
}

function StatCard({ label, value, icon, color }: { label: string; value: number | string; icon: React.ReactNode; color: string }) {
 const colorMap: Record<string, string> = {
 violet: "text-violet-400 bg-violet-500/10 border-violet-500/20",
 fuchsia: "text-fuchsia-400 bg-fuchsia-500/10 border-fuchsia-500/20",
 amber: "text-amber-400 bg-amber-500/10 border-amber-500/20",
 cyan: "text-cyan-400 bg-cyan-500/10 border-cyan-500/20",
 emerald: "text-emerald-400 bg-emerald-500/10 border-emerald-500/20",
 red: "text-red-400 bg-red-500/10 border-red-500/20",
 };
 const c = colorMap[color] || colorMap.violet;

 return (
 <div className={`rounded-xl p-4 border ${c}`}>
 <div className="flex items-center gap-2 mb-2 opacity-70">{icon}<span className="text-[10px] uppercase tracking-wider font-medium">{label}</span></div>
 <p className="text-xl font-bold text-white">{value}</p>
 </div>
 );
}


// ── Alert Card ───────────────────────────────────────────────────────

const SEVERITY_CONFIG: Record<string, { icon: React.ReactNode; bg: string; border: string; color: string; label: string }> = {
 critical: {
 icon: <AlertCircle size={16} />,
 bg: "bg-red-500/5", border: "border-red-500/20",
 color: "text-red-400", label: "Nghiêm trọng",
 },
 warning: {
 icon: <AlertTriangle size={16} />,
 bg: "bg-amber-500/5", border: "border-amber-500/20",
 color: "text-amber-400", label: "Cảnh báo",
 },
 success: {
 icon: <TrendingUp size={16} />,
 bg: "bg-emerald-500/5", border: "border-emerald-500/20",
 color: "text-emerald-400", label: "Tín hiệu tốt",
 },
 info: {
 icon: <Info size={16} />,
 bg: "bg-blue-500/5", border: "border-blue-500/20",
 color: "text-blue-400", label: "Thông tin",
 },
};

function AlertCard({ alert, onMarkRead }: { alert: KeywordAlertItem; onMarkRead: (ids: number[]) => void }) {
 const sc = SEVERITY_CONFIG[alert.severity] || SEVERITY_CONFIG.info;
 const timeAgo = getTimeAgo(alert.created_at);

 return (
 <div className={`flex items-start gap-3 p-3 rounded-lg border transition-all ${
 alert.is_read
 ? "bg-[#111315]/50 border-gray-800/40 opacity-60"
 : `${sc.bg} ${sc.border}`
 }`}>
 {/* Severity Icon */}
 <div className={`shrink-0 mt-0.5 ${sc.color}`}>{sc.icon}</div>

 {/* Content */}
 <div className="flex-1 min-w-0">
 <p className={`text-sm font-medium ${alert.is_read ? "text-gray-400" : "text-white"}`}>
 {alert.message}
 </p>
 <div className="flex items-center gap-3 mt-1.5 flex-wrap">
 <span className="text-[10px] text-gray-500">🔑 {alert.keyword}</span>
 {alert.old_value != null && alert.new_value != null && (
 <span className="text-[10px] text-gray-500">
 #{alert.old_value} → #{alert.new_value}
 </span>
 )}
 <span className="text-[10px] text-gray-600">{timeAgo}</span>
 <span className={`px-1.5 py-0.5 rounded text-[8px] font-bold uppercase ${sc.bg} ${sc.color} border ${sc.border}`}>
 {sc.label}
 </span>
 </div>
 </div>

 {/* Mark as Read */}
 {!alert.is_read && (
 <button
 onClick={(e) => { e.stopPropagation(); onMarkRead([alert.id]); }}
 className="shrink-0 p-1.5 rounded-lg text-gray-500 hover:text-white hover:bg-gray-800 transition-all"
 title="Đánh dấu đã đọc"
 >
 <Eye size={14} />
 </button>
 )}
 </div>
 );
}

// ═══════════════════════════════════════════════════════════════════
// SERP OVERVIEW SLIDE PANEL
// ═══════════════════════════════════════════════════════════════════

function SerpOverviewPanel({
 keyword, data, loading, onClose, onCreateArticle,
}: {
 keyword: string;
 data: any;
 loading: boolean;
 onClose: () => void;
 onCreateArticle?: (kw: string) => void;
}) {
 const ctEmoji: Record<string, string> = {
 listicle: "📝", guide: "📖", review: "⚖️", product: "🛒",
 news: "📰", definition: "📚", video: "🎬", article: "📄",
 };

 const diffColor: Record<string, string> = {
 easy: "text-emerald-400", medium: "text-amber-400", hard: "text-red-400",
 };

 const featureEmoji: Record<string, string> = {
 featured_snippet: "⭐ Featured Snippet",
 people_also_ask: "❓ PAA",
 video_carousel: "🎬 Video",
 image_pack: "🖼️ Images",
 knowledge_graph: "📊 Knowledge",
 top_stories: "📰 News",
 shopping: "🛒 Shopping",
 };

 return (
 <div className="fixed right-0 top-0 h-full w-full md:w-[420px] bg-[#111315] border-l border-gray-800 z-50 shadow-2xl overflow-y-auto">
 {/* Header */}
 <div className="sticky top-0 bg-[#111315] border-b border-gray-800 p-4 flex items-center justify-between z-10">
 <div>
 <h3 className="text-white font-bold text-sm flex items-center gap-2">
 <Globe size={16} className="text-violet-400" />
 SERP Overview
 </h3>
 <p className="text-violet-400 text-xs mt-1 font-medium">"{keyword}"</p>
 </div>
 <button onClick={onClose} className="text-gray-500 hover:text-white p-1.5 rounded-lg hover:bg-white/5 transition-all">
 <X size={16} />
 </button>
 </div>

 {loading ? (
 <div className="flex items-center justify-center py-20">
 <Loader2 size={24} className="animate-spin text-violet-400" />
 <span className="ml-3 text-gray-400 text-sm">Đang phân tích SERP...</span>
 </div>
 ) : data ? (
 <div className="p-4 space-y-5">
 {/* Quick Stats */}
 <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
 <div className="bg-[#1A1D21] border border-gray-800 rounded-lg p-3 text-center">
 <p className="text-lg font-bold text-white">{data.total_results}</p>
 <p className="text-[10px] text-gray-500">Results</p>
 </div>
 <div className="bg-[#1A1D21] border border-gray-800 rounded-lg p-3 text-center">
 <p className="text-lg font-bold text-cyan-400">{data.avg_word_count?.toLocaleString()}</p>
 <p className="text-[10px] text-gray-500">Avg Words</p>
 </div>
 <div className="bg-[#1A1D21] border border-gray-800 rounded-lg p-3 text-center">
 <p className={`text-lg font-bold ${diffColor[data.difficulty_signal] || 'text-white'}`}>
 {data.difficulty_signal === 'easy' ? '🟢' : data.difficulty_signal === 'hard' ? '🔴' : '🟡'}
 </p>
 <p className="text-[10px] text-gray-500">{data.difficulty_signal}</p>
 </div>
 </div>

 {/* Content Type Distribution */}
 {data.content_type_distribution && Object.keys(data.content_type_distribution).length > 0 && (
 <div>
 <p className="text-xs text-gray-500 uppercase tracking-wide mb-2">Content Type</p>
 <div className="flex flex-wrap gap-2">
 {Object.entries(data.content_type_distribution).map(([type, count]: [string, any]) => (
 <span key={type} className="px-2.5 py-1 rounded-lg bg-[#1A1D21] border border-gray-800 text-xs text-gray-300 flex items-center gap-1">
 {ctEmoji[type] || '📄'} {type}
 <span className="text-violet-400 font-bold ml-1">{count as number}</span>
 </span>
 ))}
 </div>
 <p className="text-[10px] text-gray-600 mt-1">
 Dominant: <span className="text-violet-400">{ctEmoji[data.dominant_content_type] || '📄'} {data.dominant_content_type}</span>
 </p>
 </div>
 )}

 {/* SERP Features */}
 {data.serp_features?.length > 0 && (
 <div>
 <p className="text-xs text-gray-500 uppercase tracking-wide mb-2">SERP Features</p>
 <div className="flex flex-wrap gap-1.5">
 {data.serp_features.map((f: string, i: number) => (
 <span key={i} className="px-2.5 py-1 rounded-full bg-violet-500/10 border border-violet-500/20 text-[11px] text-violet-400">
 {featureEmoji[f] || f}
 </span>
 ))}
 </div>
 </div>
 )}

 {/* Featured Snippet */}
 {data.featured_snippet && (
 <div className="bg-amber-500/5 border border-amber-500/20 rounded-xl p-3">
 <p className="text-[10px] text-amber-400 font-medium mb-1">⭐ Featured Snippet</p>
 <p className="text-xs text-white font-medium">{data.featured_snippet.title}</p>
 <p className="text-[10px] text-gray-400 mt-1 line-clamp-2">{data.featured_snippet.snippet}</p>
 </div>
 )}

 {/* Top 10 Results */}
 <div>
 <p className="text-xs text-gray-500 uppercase tracking-wide mb-2">Top 10 Results</p>
 <div className="space-y-1">
 {(data.results || []).map((r: any, i: number) => (
 <div key={i} className="flex items-start gap-2.5 p-2.5 rounded-lg hover:bg-white/[0.02] transition-all border border-transparent hover:border-gray-800">
 <span className={`text-xs font-bold min-w-[20px] text-center mt-0.5 ${
 i < 3 ? 'text-emerald-400' : 'text-gray-600'
 }`}>#{r.position}</span>
 <div className="flex-1 overflow-hidden">
 <p className="text-xs text-gray-200 font-medium leading-tight truncate">{r.title}</p>
 <p className="text-[10px] text-blue-400/60 truncate mt-0.5">{r.domain}</p>
 <div className="flex items-center gap-2 mt-1">
 <span className="text-[9px] px-1.5 py-0.5 rounded bg-[#1A1D21] text-gray-400">
 {ctEmoji[r.content_type] || '📄'} {r.content_type}
 </span>
 <span className="text-[9px] text-gray-600">~{r.estimated_word_count?.toLocaleString()}w</span>
 </div>
 </div>
 <a href={r.url} target="_blank" rel="noopener noreferrer" className="text-gray-600 hover:text-violet-400 mt-0.5">
 <ExternalLink size={12} />
 </a>
 </div>
 ))}
 </div>
 </div>

 {/* Opportunity Notes */}
 {data.opportunity_notes?.length > 0 && (
 <div>
 <p className="text-xs text-gray-500 uppercase tracking-wide mb-2">💡 Cơ hội</p>
 {data.opportunity_notes.map((n: string, i: number) => (
 <div key={i} className="flex items-start gap-2 p-2.5 bg-emerald-500/5 border border-emerald-500/15 rounded-lg mb-1.5">
 <Sparkles size={12} className="text-emerald-400 mt-0.5 shrink-0" />
 <p className="text-[11px] text-gray-300 leading-relaxed">{n}</p>
 </div>
 ))}
 </div>
 )}

 {/* PAA */}
 {data.people_also_ask?.length > 0 && (
 <details>
 <summary className="text-xs text-gray-500 uppercase tracking-wide cursor-pointer">❓ People Also Ask ({data.people_also_ask.length})</summary>
 <div className="mt-2 space-y-1">
 {data.people_also_ask.map((q: string, i: number) => (
 <p key={i} className="text-xs text-gray-400 pl-4 border-l-2 border-gray-800 py-1">{q}</p>
 ))}
 </div>
 </details>
 )}

 {/* Related Searches */}
 {data.related_searches?.length > 0 && (
 <details>
 <summary className="text-xs text-gray-500 uppercase tracking-wide cursor-pointer">🔗 Related Searches ({data.related_searches.length})</summary>
 <div className="mt-2 flex flex-wrap gap-1.5">
 {data.related_searches.map((s: string, i: number) => (
 <span key={i} className="text-[10px] px-2 py-1 rounded-full bg-[#1A1D21] border border-gray-800 text-gray-400">{s}</span>
 ))}
 </div>
 </details>
 )}

 {/* Create Article CTA */}
 <button
 onClick={() => onCreateArticle?.(keyword)}
 className="w-full py-3 rounded-xl bg-gradient-to-r from-violet-500 to-fuchsia-500 text-white font-semibold text-sm hover:from-violet-400 hover:to-fuchsia-400 transition-all shadow-lg shadow-violet-500/20 flex items-center justify-center gap-2"
 >
 <FileText size={14} />
 Tạo bài viết cho "{keyword}"
 </button>
 </div>
 ) : (
 <div className="flex items-center justify-center py-20 text-gray-600 text-sm">Không có dữ liệu</div>
 )}
 </div>
 );
}

import { ExternalLink } from "lucide-react";
import { MetricLegend } from "@/components/MetricLegend";
import { glossaryTitle } from "@/lib/metric-glossary";

function getTimeAgo(dateStr: string): string {
 const now = new Date();
 const date = new Date(dateStr);
 const diffMs = now.getTime() - date.getTime();
 const diffMin = Math.floor(diffMs / 60000);
 const diffHr = Math.floor(diffMin / 60);
 const diffDay = Math.floor(diffHr / 24);

 if (diffMin < 1) return "Vừa xong";
 if (diffMin < 60) return `${diffMin} phút trước`;
 if (diffHr < 24) return `${diffHr} giờ trước`;
 if (diffDay < 7) return `${diffDay} ngày trước`;
 return date.toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit" });
}

// ── Topical Map View ──────────────────────────────────────────────────

function TopicalMapView({ clusters, onCreateArticle, onPlanCluster }: { clusters: TopicCluster[]; onCreateArticle?: (spec: any) => void; onPlanCluster?: (cl: TopicCluster) => void }) {
 return (
 <div className="space-y-12 animate-fade-in py-8 overflow-x-auto min-w-[800px] w-full">
 {clusters.map((cluster) => (
 <div key={cluster.cluster_id} className="flex flex-col items-center relative mb-16 last:mb-0">
 
 {/* Action Row Hover overlay */}
 <div className="absolute top-0 right-0 opacity-0 hover:opacity-100 transition-opacity z-10 flex gap-2 p-2">
 {onPlanCluster && (
 <button onClick={() => onPlanCluster(cluster)} className="bg-cyan-500 text-white rounded p-1.5 hover:bg-cyan-400 shadow-lg text-xs flex gap-1 items-center font-bold">
 <CalendarDays size={12} /> Plan Full Cluster
 </button>
 )}
 </div>

 {/* Root Node (Pillar) */}
 <div className="bg-[#1a1a1e] border-2 border-amber-500/50 rounded-2xl p-4 z-10 relative flex flex-col items-center text-center max-w-[280px] shadow-[0_0_20px_rgba(245,158,11,0.15)]">
 <div className="absolute -top-3 px-2 py-0.5 bg-amber-500 text-white rounded-full text-[10px] font-bold shadow-md shadow-amber-500/20 border border-amber-400 flex items-center gap-1">
 <Crown size={10} /> PILLAR CONTENT
 </div>
 <div className="text-gray-400 font-medium text-[10px] mt-1 mb-1">Cụm: {cluster.cluster_name}</div>
 <h3 className="text-white font-bold text-sm leading-snug">{cluster.pillar_keyword}</h3>
 <div className="text-xs text-gray-500 mt-2 flex gap-2 justify-center">
 <span className="bg-gray-800 px-1.5 rounded">{CONTENT_TYPE_LABELS[cluster.pillar_content_type] || cluster.pillar_content_type}</span>
 <span className="bg-gray-800 px-1.5 rounded">Vol: {cluster.pillar_search_volume || 0}</span>
 </div>
 {onCreateArticle && (
 <button onClick={() => onCreateArticle({
 keyword: cluster.pillar_keyword, role: "pillar",
 word_count: cluster.pillar_word_count,
 content_type: cluster.pillar_content_type, volume: cluster.pillar_search_volume,
 cluster_id: cluster.cluster_id, cluster_name: cluster.cluster_name
 })} className="mt-3 bg-amber-500/10 text-amber-500 hover:bg-amber-500/20 border border-amber-500/30 text-[10px] font-bold px-3 py-1 rounded w-full flex items-center justify-center gap-1 transition-colors">
 <Crown size={10}/> Write Pillar
 </button>
 )}
 </div>

 {/* Visual Link down */}
 {cluster.supporting_content.length > 0 && (
 <div className="w-[2px] h-8 bg-gradient-to-b from-amber-500/50 to-cyan-500/30 relative z-0"></div>
 )}

 {/* Children row */}
 {cluster.supporting_content.length > 0 && (
 <div className="flex gap-x-8 gap-y-12 flex-wrap items-start justify-center relative px-8 pb-4">
 {/* Horizontal line connecting siblings (only logic for the first visual layer) */}
 {cluster.supporting_content.length > 1 && (
 <div className="absolute top-0 left-0 right-0 mx-[15%] h-[2px] bg-cyan-500/30 z-0"></div>
 )}

 {cluster.supporting_content.map((item, i) => (
 <div key={i} className="relative pt-6 flex flex-col items-center">
 {/* Vertical connector to child */}
 <div className="absolute top-0 left-1/2 -ml-px w-[2px] h-6 bg-cyan-500/30 z-0"></div>
 
 {/* Child Node */}
 <div className="bg-[#1A1D21] border border-cyan-500/30 rounded-xl p-3 z-10 w-[200px] text-center shadow-lg transition-transform hover:-translate-y-1 hover:shadow-cyan-500/20 group">
 <span className="text-[9px] text-cyan-400 font-bold bg-cyan-500/10 px-2 py-0.5 rounded border border-cyan-500/20 uppercase">
 Supporting
 </span>
 <h4 className="text-gray-200 text-xs font-semibold my-2 line-clamp-2" title={item.keyword}>{item.keyword}</h4>
 <div className="text-[10px] text-gray-500 flex flex-wrap gap-1 justify-center mt-1">
 <span className="bg-[#111315] px-1 rounded border border-gray-800">
 Vol: {cluster.keywords.find(k => k.keyword === item.keyword)?.search_volume || 0}
 </span>
 <span className="bg-[#111315] px-1 rounded border border-gray-800">
 {CONTENT_TYPE_LABELS[item.content_type] || item.content_type}
 </span>
 </div>

 {onCreateArticle && (
 <button onClick={() => onCreateArticle({
 keyword: item.keyword, role: "supporting",
 word_count: item.word_count_estimate,
 content_type: item.content_type, volume: cluster.keywords.find(k => k.keyword === item.keyword)?.search_volume || null,
 cluster_id: cluster.cluster_id, cluster_name: cluster.cluster_name
 })} className="mt-2 text-cyan-500 hover:bg-cyan-500 bg-cyan-500/10 hover:text-white border border-cyan-500/20 text-[10px] font-bold py-1 w-full rounded transition-all opacity-0 group-hover:opacity-100 flex items-center justify-center gap-1">
 <FileText size={10}/> Write Content
 </button>
 )}
 </div>
 </div>
 ))}
 </div>
 )}
 </div>
 ))}
 </div>
 );
}

