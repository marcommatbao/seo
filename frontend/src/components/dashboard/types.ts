/** Shape returned by GET /api/v1/dashboard/overview (see backend
 *  app/api/routes/dashboard_overview.py). All fields optional/defensive — a
 *  module with no data simply omits its keys and sets data_availability=false. */

export interface OverviewSummary {
  aio_affected_keywords?: number;
  aio_traffic_lost?: number;
  tracked_keywords_total?: number;
  unranked_keywords?: number;
  top3_keywords?: number;
  top10_keywords?: number;
  top100_keywords?: number;
  avg_position?: number;
  improving_count?: number;
  declining_count?: number;
  rank_distribution?: {
    top3?: number; top4_10?: number; top11_20?: number;
    top21_50?: number; top51_100?: number; unranked?: number;
  };
  indexed_urls?: number;
  not_indexed_urls?: number;
  index_errors?: number;
  index_rate?: number;
  backlinks_new?: number;
  backlinks_lost?: number;
  backlinks_total?: number;
  referring_domains?: number;
  backlink_health?: number | null;
  clicks?: number;
  impressions?: number;
  ctr?: number;
  avg_position_gsc?: number;
  ai_visibility_score?: number | null;
  geo_score?: number | null;
  ai_mentions?: number;
  ai_citations?: number;
  ai_cited_pages?: number;
}

export interface OverviewDeltas {
  top3_keywords?: number;
  top10_keywords?: number;
  top100_keywords?: number;
  clicks?: number;
  impressions?: number;
  avg_position_gsc?: number;
}

export interface KeywordDistPoint {
  date: string;
  top3: number;
  top10: number;
  top100: number;
}

export interface KeywordDistPrev {
  top3: number;
  top10: number;
  top100: number;
}

export interface AioImpactPoint {
  date: string;
  affected: number;
}

export interface RankScanOutcome {
  ok: boolean;
  provider: string;
  checked: number;
  failed: number;
  reason?: string | null;
  previous_error?: string | null;
  at: string;
}

export interface OverviewInsights {
  rank_scan_outcome?: RankScanOutcome;
  aio_severity?: Record<string, number>;
  top_aio_risks?: {
    keyword: string;
    ctr_drop_pct: number;
    traffic_lost_estimate: number;
    severity: string;
  }[];
  largest_keyword_drops?: {
    keyword: string;
    current_position: number | null;
    change: number;
    window: string;
  }[];
  index_alerts?: { url: string; status: string }[];
  backlink_changes?: {
    new: { source_domain: string; first_seen: string | null }[];
    lost: { source_domain: string; lost_at: string | null }[];
  };
  anomaly_counts?: Record<string, number>;
  alerts?: OverviewAlert[];
  top_pages?: { url: string; clicks?: number; impressions?: number }[];
  top_keywords?: { keyword?: string; query?: string; url?: string; clicks?: number; impressions?: number }[];
}

export interface OverviewAlert {
  severity: "critical" | "warning";
  key: string;
  text: string;
  module: string;
  count: number;
}

/** Per-engine AI visibility breakdown (REAL, from ai_visibility_snapshots). */
export interface AiEngines {
  distribution?: {
    platform: string;   // openai | gemini | ai_overview | perplexity
    mentions: number;
    citations: number;
    mention_pct: number;
  }[];
  mentions_change_pct?: number;
  citations_change_pct?: number;
  share_of_voice?: number;
}

/** SEO Risk Score composite (deterministic — see dashboard_risk_service.py). */
export interface RiskScore {
  score: number;
  label: "low" | "moderate" | "elevated" | "high";
  has_signal: boolean;
  drivers: {
    key: string;
    label: string;
    points: number;
    detail: string;
    module?: string;
  }[];
}

/** GET /api/v1/dashboard/pages — page-level movers (Phase 2). */
export interface PageDecayRow {
  page_url: string;
  page_title: string | null;
  clicks_p3: number;
  clicks_p1: number;
  clicks_trend_pct: number;
  decay_score: number;
  severity: string;
}

export interface PageRiskRow {
  id: number;
  title: string;
  flags: string[];
  reason: string;
  word_count: number;
  status: string;
}

export interface PageIndexRow {
  url: string;
  status: string;
  coverage_state: string | null;
  is_deindex_alert: boolean;
}

export interface PagesData {
  winners: PageDecayRow[];
  losers: PageDecayRow[];
  refresh: PageDecayRow[];
  risky: { enabled: boolean; flagged: number; articles: PageRiskRow[]; policy_titles?: string[] };
  index_issues: PageIndexRow[];
  data_availability: { has_decay: boolean; has_risky: boolean; has_index: boolean };
}

export interface OverviewData {
  workspace: {
    id: number;
    name: string;
    domain: string;
    status: "healthy" | "warning" | "error";
    gsc_connected: boolean;
  };
  time_range: string;
  days: number;
  compare_previous: boolean;
  as_of: { traffic?: string };
  summary: OverviewSummary;
  deltas: OverviewDeltas;
  trends: {
    keyword_distribution?: KeywordDistPoint[];
    keyword_distribution_prev?: KeywordDistPrev[];
    aio_impact?: AioImpactPoint[];
  };
  insights: OverviewInsights;
  ai_engines?: AiEngines;
  risk?: RiskScore;
  competitors?: { domain: string; win: number; lose: number; tracked: number }[];
  quick_actions: Record<string, boolean>;
  data_availability: {
    has_aio: boolean;
    has_rank: boolean;
    has_index: boolean;
    has_backlinks: boolean;
    has_traffic: boolean;
    has_aivis: boolean;
  };
}
