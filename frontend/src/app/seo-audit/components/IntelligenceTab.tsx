"use client";

import React, { useState, useCallback, useEffect } from "react";
import {
  Sparkles, TrendingUp, Target, AlertTriangle, CheckCircle,
  ChevronDown, ChevronUp, RefreshCw, Zap, Clock, Shield,
  ArrowRight, BarChart2, Activity, Globe, Lock, Cpu,
  Eye, SkipForward, Calendar, Play, Pause, ChevronRight,
  Layers, Star, Info, XCircle,
} from "lucide-react";
import { getUrlWorkspaceId } from "@/lib/workspaceUrl";

// ── Types ─────────────────────────────────────────────────────────────────────

interface ImpactEstimate {
  score_gain_range: [number, number];
  confidence: "high" | "medium" | "low";
  unlocks: string[];
  unlock_count: number;
  narrative: string;
}

interface Recommendation {
  rank: number;
  issue_key: string;
  title: string;
  severity: string;
  category: string;
  rank_score: number;
  narrative: string;
  why_not: string | null;
  impact: ImpactEstimate;
  effort: "low" | "medium" | "high";
  risk: "low" | "medium" | "high";
  execution_modes: string[];
  can_assisted_apply: boolean;
  regression_hint: "low" | "medium" | "high";
  regression_count: number;
  is_next_tier_gate: boolean;
  tier_gate: number;
  safe_to_attempt: boolean;
  queue_state?: string;
}

interface TierInfo {
  tier: number;
  label: string;
  description: string;
  color: string;
  icon: string;
  score_min: number;
}

interface TierProgress {
  current_tier: number;
  current_tier_label: string;
  current_tier_description: string;
  current_tier_color: string;
  current_tier_icon: string;
  next_tier: number;
  next_tier_label: string;
  next_tier_description: string;
  blockers: Array<{ key: string; title: string; severity: string; effort: string; modes: string[] }>;
  blocker_count: number;
  fastest_path: string[];
  score: number;
  is_monitored: boolean;
  all_tiers: TierInfo[];
}

interface PortfolioSite {
  site_url: string;
  status: string;
  score: number;
  current_tier: number;
  tier_label: string;
  blocker_count: number;
  drift_trend: string;
  priority_rank: number;
  top_recommendation: Recommendation | null;
}

interface PortfolioSummary {
  site_count: number;
  avg_tier: number;
  avg_score: number;
  highest_priority_site: string | null;
  most_unstable_site: string | null;
  closest_to_next_tier: string | null;
  shared_preset_opportunity: boolean;
  total_blockers: number;
  quick_wins_available: number;
}

interface IntelligenceTabProps {
  siteUrl: string;
  sessionId: number | string;
  issues: unknown[];
}

// ── Constants ─────────────────────────────────────────────────────────────────

const API = process.env.NEXT_PUBLIC_API_URL || "";

const EFFORT_COLOR: Record<string, string> = {
  low: "text-emerald-400 bg-emerald-500/10 border-emerald-500/20",
  medium: "text-amber-400 bg-amber-500/10 border-amber-500/20",
  high: "text-red-400 bg-red-500/10 border-red-500/20",
};

const RISK_COLOR: Record<string, string> = {
  low: "text-emerald-400 bg-emerald-500/10 border-emerald-500/20",
  medium: "text-amber-400 bg-amber-500/10 border-amber-500/20",
  high: "text-red-400 bg-red-500/10 border-red-500/20",
};

const SEV_COLOR: Record<string, string> = {
  critical: "text-red-400 bg-red-500/10 border-red-500/20",
  high: "text-orange-400 bg-orange-500/10 border-orange-500/20",
  medium: "text-yellow-400 bg-yellow-500/10 border-yellow-500/20",
  low: "text-gray-400 bg-gray-500/10 border-gray-500/20",
};

const REGRESSION_COLOR: Record<string, string> = {
  low: "text-emerald-400",
  medium: "text-amber-400",
  high: "text-red-400",
};

const REGRESSION_LABEL: Record<string, string> = {
  low: "Low regression risk",
  medium: "Watch after deploy",
  high: "Historically unstable",
};

const EXEC_MODE_LABEL: Record<string, string> = {
  quick_fix: "Quick Fix",
  generated_file: "Generated File",
  developer_task: "Dev Task",
  external_only: "External Only",
};

const EXEC_MODE_ICON: Record<string, React.ReactNode> = {
  quick_fix: <Zap className="w-3 h-3" />,
  generated_file: <Layers className="w-3 h-3" />,
  developer_task: <Cpu className="w-3 h-3" />,
  external_only: <Globe className="w-3 h-3" />,
};

const QUEUE_STATES = [
  { key: "planned", label: "Planned", icon: <Calendar className="w-3 h-3" />, color: "text-blue-400" },
  { key: "in_progress", label: "In Progress", icon: <Play className="w-3 h-3" />, color: "text-violet-400" },
  { key: "deferred", label: "Defer", icon: <Pause className="w-3 h-3" />, color: "text-amber-400" },
  { key: "skipped", label: "Skip", icon: <SkipForward className="w-3 h-3" />, color: "text-gray-400" },
];

const TIER_RING_COLOR: Record<string, string> = {
  red: "#ef4444",
  orange: "#f97316",
  yellow: "#eab308",
  blue: "#3b82f6",
  purple: "#a855f7",
  green: "#22c55e",
};

// ── Helpers ───────────────────────────────────────────────────────────────────

function Pill({
  label, className = "",
}: { label: string; className?: string }) {
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-medium border ${className}`}>
      {label}
    </span>
  );
}

function ConfidenceDots({ confidence }: { confidence: string }) {
  const n = confidence === "high" ? 3 : confidence === "medium" ? 2 : 1;
  return (
    <span className="inline-flex gap-0.5">
      {[1, 2, 3].map(i => (
        <span
          key={i}
          className={`w-1.5 h-1.5 rounded-full ${i <= n ? "bg-emerald-400" : "bg-gray-600"}`}
        />
      ))}
    </span>
  );
}

// ── NBA Hero Card ─────────────────────────────────────────────────────────────

function NBAHero({
  rec,
  onQueueUpdate,
}: {
  rec: Recommendation;
  onQueueUpdate: (issueKey: string, state: string) => void;
}) {
  const profile = rec.impact;
  const primaryMode = rec.execution_modes[0] || "developer_task";

  return (
    <div className="rounded-xl border border-violet-500/30 bg-gradient-to-br from-violet-500/10 to-fuchsia-500/5 p-5 relative overflow-hidden">
      {/* Background sparkle */}
      <div className="absolute top-3 right-4 text-violet-400/20 text-5xl select-none pointer-events-none">✦</div>

      <div className="flex items-start justify-between mb-3">
        <div className="flex items-center gap-2">
          <div className="w-7 h-7 rounded-lg bg-violet-500/20 border border-violet-500/30 flex items-center justify-center">
            <Star className="w-3.5 h-3.5 text-violet-300" />
          </div>
          <span className="text-xs font-semibold text-violet-300 uppercase tracking-wider">Next Best Action</span>
        </div>
        <div className="flex items-center gap-2">
          {rec.is_next_tier_gate && (
            <span className="text-[10px] px-2 py-0.5 rounded-full bg-violet-500/20 border border-violet-500/40 text-violet-300 font-medium">
              🎯 Tier Gate
            </span>
          )}
          {rec.can_assisted_apply && (
            <span className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/20 border border-emerald-500/40 text-emerald-300 font-medium">
              ⚡ Auto-Apply
            </span>
          )}
        </div>
      </div>

      <h3 className="text-white font-semibold text-base mb-1">{rec.title}</h3>

      <div className="flex flex-wrap gap-1.5 mb-3">
        <Pill label={rec.severity} className={SEV_COLOR[rec.severity] || ""} />
        <Pill label={`Effort: ${rec.effort}`} className={EFFORT_COLOR[rec.effort] || ""} />
        <Pill label={`Risk: ${rec.risk}`} className={RISK_COLOR[rec.risk] || ""} />
        <span className={`text-[10px] font-medium ${REGRESSION_COLOR[rec.regression_hint] || ""}`}>
          {REGRESSION_LABEL[rec.regression_hint]}
        </span>
      </div>

      <p className="text-sm text-gray-300 leading-relaxed mb-4">{rec.narrative}</p>

      {/* Impact forecast */}
      <div className="rounded-lg border border-white/10 bg-white/5 p-3 mb-4">
        <div className="flex items-center justify-between mb-1">
          <span className="text-xs text-gray-400 font-medium">Estimated Impact</span>
          <div className="flex items-center gap-1.5">
            <ConfidenceDots confidence={profile.confidence} />
            <span className="text-[10px] text-gray-500">{profile.confidence} confidence</span>
          </div>
        </div>
        <div className="flex items-baseline gap-1">
          <span className="text-emerald-400 font-bold text-lg">+{profile.score_gain_range[0]}–{profile.score_gain_range[1]}</span>
          <span className="text-gray-500 text-xs">pts estimated</span>
        </div>
        {profile.unlock_count > 0 && (
          <p className="text-[11px] text-gray-400 mt-1">
            Unlocks {profile.unlock_count} downstream check{profile.unlock_count > 1 ? "s" : ""}: {profile.unlocks.slice(0, 2).join(", ")}
          </p>
        )}
        <p className="text-[11px] text-gray-500 mt-0.5">{profile.narrative}</p>
      </div>

      {/* Action buttons */}
      <div className="flex items-center gap-2 flex-wrap">
        <span className="flex items-center gap-1 text-xs text-gray-400">
          {EXEC_MODE_ICON[primaryMode]}
          {EXEC_MODE_LABEL[primaryMode]}
        </span>
        {QUEUE_STATES.map(qs => (
          <button
            key={qs.key}
            onClick={() => onQueueUpdate(rec.issue_key, qs.key)}
            className={`flex items-center gap-1 px-2.5 py-1 rounded-lg border border-gray-700 text-[11px] hover:border-gray-500 transition ${qs.color}`}
          >
            {qs.icon} {qs.label}
          </button>
        ))}
      </div>
    </div>
  );
}

// ── Tier Progress ─────────────────────────────────────────────────────────────

function TierProgressBar({ tier }: { tier: TierProgress }) {
  const [expanded, setExpanded] = useState(false);
  const pct = Math.min(100, Math.round(((tier.score - (tier.all_tiers[tier.current_tier]?.score_min || 0)) /
    Math.max(1, ((tier.all_tiers[tier.next_tier]?.score_min || 100) - (tier.all_tiers[tier.current_tier]?.score_min || 0)))) * 100));

  return (
    <div className="rounded-xl border border-gray-700/50 bg-gray-800/40 p-4">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <span className="text-xl">{tier.current_tier_icon}</span>
          <div>
            <div className="text-sm font-semibold text-white">{tier.current_tier_label}</div>
            <div className="text-xs text-gray-400">{tier.current_tier_description}</div>
          </div>
        </div>
        <button
          onClick={() => setExpanded(v => !v)}
          className="text-gray-500 hover:text-gray-300 transition"
        >
          {expanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
        </button>
      </div>

      {/* Tier track */}
      <div className="flex items-center gap-1 mb-3">
        {tier.all_tiers.map((t, i) => (
          <React.Fragment key={t.tier}>
            <div className="flex flex-col items-center gap-0.5" style={{ minWidth: 28 }}>
              <span
                className={`text-base transition-all ${t.tier <= tier.current_tier ? "opacity-100" : "opacity-30"}`}
              >
                {t.icon}
              </span>
              <span className={`text-[9px] ${t.tier === tier.current_tier ? "text-white font-bold" : "text-gray-600"}`}>
                {t.tier}
              </span>
            </div>
            {i < tier.all_tiers.length - 1 && (
              <div className={`flex-1 h-0.5 rounded-full ${t.tier < tier.current_tier ? "bg-emerald-500/60" : t.tier === tier.current_tier ? "bg-gray-600" : "bg-gray-700"}`} />
            )}
          </React.Fragment>
        ))}
      </div>

      {/* Progress within current tier */}
      <div className="mb-2">
        <div className="flex items-center justify-between text-[11px] text-gray-500 mb-1">
          <span>Progress to {tier.next_tier_label}</span>
          <span>{pct}%</span>
        </div>
        <div className="h-1.5 bg-gray-700 rounded-full overflow-hidden">
          <div
            className="h-full rounded-full transition-all"
            style={{
              width: `${pct}%`,
              background: `linear-gradient(90deg, ${TIER_RING_COLOR[tier.current_tier_color]}, ${TIER_RING_COLOR["purple"] || "#a855f7"})`,
            }}
          />
        </div>
      </div>

      {/* Monitoring badge */}
      {tier.is_monitored ? (
        <span className="text-[10px] text-emerald-400 flex items-center gap-1">
          <Activity className="w-3 h-3" /> Monitoring active
        </span>
      ) : tier.current_tier >= 4 ? (
        <span className="text-[10px] text-amber-400 flex items-center gap-1">
          <AlertTriangle className="w-3 h-3" /> Enable monitoring to reach Tier 5
        </span>
      ) : null}

      {expanded && tier.blocker_count > 0 && (
        <div className="mt-3 space-y-1.5">
          <div className="text-[11px] text-gray-400 font-medium uppercase tracking-wide">
            Blockers to {tier.next_tier_label} ({tier.blocker_count})
          </div>
          {tier.blockers.map(b => (
            <div key={b.key} className="flex items-center gap-2 text-xs py-1.5 border-t border-gray-700">
              <XCircle className="w-3 h-3 text-red-400 flex-shrink-0" />
              <span className="flex-1 text-gray-300">{b.title}</span>
              <Pill label={b.effort} className={EFFORT_COLOR[b.effort] || ""} />
            </div>
          ))}
        </div>
      )}

      {expanded && tier.blocker_count === 0 && (
        <div className="mt-3 flex items-center gap-1.5 text-xs text-emerald-400">
          <CheckCircle className="w-3.5 h-3.5" />
          No immediate blockers — score improvement needed to advance tier.
        </div>
      )}
    </div>
  );
}

// ── Action Queue ──────────────────────────────────────────────────────────────

type QueueFilter = "all" | "quick_wins" | "high_impact" | "blocked" | "deferred";

function ActionQueue({
  recommendations,
  onQueueUpdate,
}: {
  recommendations: Recommendation[];
  onQueueUpdate: (issueKey: string, state: string) => void;
}) {
  const [filter, setFilter] = useState<QueueFilter>("all");
  const [expandedKey, setExpandedKey] = useState<string | null>(null);

  const FILTERS: { key: QueueFilter; label: string; count: number }[] = [
    { key: "all", label: "All", count: recommendations.length },
    { key: "quick_wins", label: "Quick Wins", count: recommendations.filter(r => r.effort === "low").length },
    { key: "high_impact", label: "High Impact", count: recommendations.filter(r => r.impact.score_gain_range[1] >= 20).length },
    { key: "blocked", label: "Blocked", count: recommendations.filter(r => r.queue_state === "deferred" || r.queue_state === "skipped").length },
    { key: "deferred", label: "Deferred", count: recommendations.filter(r => r.queue_state === "deferred").length },
  ];

  const filtered = recommendations.filter(r => {
    if (filter === "quick_wins") return r.effort === "low";
    if (filter === "high_impact") return r.impact.score_gain_range[1] >= 20;
    if (filter === "blocked") return r.queue_state === "deferred" || r.queue_state === "skipped";
    if (filter === "deferred") return r.queue_state === "deferred";
    return true;
  });

  return (
    <div className="rounded-xl border border-gray-700/50 bg-gray-800/30">
      {/* Filter tabs */}
      <div className="flex items-center gap-1 px-3 py-2 border-b border-gray-700/50 overflow-x-auto">
        {FILTERS.map(f => (
          <button
            key={f.key}
            onClick={() => setFilter(f.key)}
            className={`px-2.5 py-1 rounded-lg text-[11px] font-medium whitespace-nowrap transition ${filter === f.key ? "bg-white/10 text-white" : "text-gray-500 hover:text-gray-300"}`}
          >
            {f.label}
            <span className="ml-1 text-[10px] text-gray-600">{f.count}</span>
          </button>
        ))}
      </div>

      {/* Queue rows */}
      <div className="divide-y divide-gray-700/30">
        {filtered.length === 0 && (
          <div className="py-6 text-center text-sm text-gray-500">No items in this view.</div>
        )}
        {filtered.map(rec => (
          <div key={rec.issue_key} className="px-4 py-3">
            <div className="flex items-start gap-3">
              {/* Rank */}
              <div className="w-5 h-5 rounded-full bg-gray-700 text-[10px] font-bold text-gray-400 flex items-center justify-center flex-shrink-0 mt-0.5">
                {rec.rank}
              </div>

              {/* Main info */}
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-sm font-medium text-gray-200 truncate">{rec.title}</span>
                  {rec.is_next_tier_gate && (
                    <span className="text-[9px] px-1.5 py-0.5 rounded bg-violet-500/20 text-violet-300 border border-violet-500/30">
                      Tier Gate
                    </span>
                  )}
                  {rec.queue_state && rec.queue_state !== "pending" && (
                    <span className="text-[9px] px-1.5 py-0.5 rounded bg-gray-700 text-gray-400">
                      {rec.queue_state}
                    </span>
                  )}
                </div>

                <div className="flex items-center gap-2 mt-1 flex-wrap">
                  <Pill label={rec.effort} className={EFFORT_COLOR[rec.effort] || ""} />
                  <Pill label={rec.risk + " risk"} className={RISK_COLOR[rec.risk] || ""} />
                  <span className="text-[10px] text-emerald-400 font-medium">
                    +{rec.impact.score_gain_range[0]}–{rec.impact.score_gain_range[1]}pt
                  </span>
                  {rec.impact.unlock_count > 0 && (
                    <span className="text-[10px] text-violet-400">
                      unlocks {rec.impact.unlock_count}
                    </span>
                  )}
                  <span className={`text-[10px] ${REGRESSION_COLOR[rec.regression_hint]}`}>
                    {REGRESSION_LABEL[rec.regression_hint]}
                  </span>
                  {rec.execution_modes.slice(0, 1).map(m => (
                    <span key={m} className="flex items-center gap-0.5 text-[10px] text-gray-500">
                      {EXEC_MODE_ICON[m]}{EXEC_MODE_LABEL[m]}
                    </span>
                  ))}
                </div>

                {/* Why-not / expand */}
                {expandedKey === rec.issue_key && rec.why_not && (
                  <div className="mt-2 text-[11px] text-gray-500 italic flex items-start gap-1.5">
                    <Info className="w-3 h-3 mt-0.5 flex-shrink-0 text-gray-600" />
                    {rec.why_not}
                  </div>
                )}
                {expandedKey === rec.issue_key && rec.rank === 1 && (
                  <div className="mt-2 text-[11px] text-gray-400 leading-relaxed">
                    {rec.narrative}
                  </div>
                )}
              </div>

              {/* Actions */}
              <div className="flex items-center gap-1 flex-shrink-0">
                <button
                  onClick={() => setExpandedKey(expandedKey === rec.issue_key ? null : rec.issue_key)}
                  className="w-6 h-6 flex items-center justify-center text-gray-600 hover:text-gray-400 transition"
                >
                  {expandedKey === rec.issue_key ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                </button>
                <select
                  value={rec.queue_state || "pending"}
                  onChange={e => onQueueUpdate(rec.issue_key, e.target.value)}
                  className="text-[10px] bg-gray-700/50 border border-gray-600 rounded px-1.5 py-1 text-gray-400 cursor-pointer"
                >
                  <option value="pending">Pending</option>
                  <option value="planned">Planned</option>
                  <option value="in_progress">In Progress</option>
                  <option value="deferred">Defer</option>
                  <option value="skipped">Skip</option>
                </select>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

// ── KPI Cards ─────────────────────────────────────────────────────────────────

function IntelKPI({ label, value, sub, color }: { label: string; value: string | number; sub?: string; color?: string }) {
  return (
    <div className="rounded-xl border border-gray-700/50 bg-gray-800/40 p-3">
      <div className="text-[10px] text-gray-500 uppercase tracking-wide mb-1">{label}</div>
      <div className={`text-xl font-bold ${color || "text-white"}`}>{value}</div>
      {sub && <div className="text-[10px] text-gray-500 mt-0.5">{sub}</div>}
    </div>
  );
}

// ── Portfolio Panel ───────────────────────────────────────────────────────────

function PortfolioPanel({
  sites,
  summary,
}: {
  sites: PortfolioSite[];
  summary: PortfolioSummary;
}) {
  const TIER_ICONS = ["🔴", "🟠", "🟡", "🔵", "🟣", "🟢"];
  return (
    <div className="space-y-3">
      {/* Summary KPIs */}
      <div className="grid grid-cols-3 gap-2">
        <IntelKPI label="Avg Tier" value={summary.avg_tier.toFixed(1)} sub={`${summary.site_count} sites`} color="text-violet-400" />
        <IntelKPI label="Avg Score" value={`${summary.avg_score.toFixed(0)}/100`} sub="readiness" color="text-blue-400" />
        <IntelKPI label="Total Blockers" value={summary.total_blockers} sub="across all sites" color="text-amber-400" />
      </div>

      {summary.shared_preset_opportunity && (
        <div className="flex items-center gap-2 text-xs rounded-lg border border-violet-500/30 bg-violet-500/10 px-3 py-2 text-violet-300">
          <Sparkles className="w-3.5 h-3.5 flex-shrink-0" />
          Shared template opportunity detected — multiple sites have similar blocker patterns.
        </div>
      )}

      {/* Site list */}
      <div className="rounded-xl border border-gray-700/50 bg-gray-800/30 overflow-hidden">
        <div className="grid grid-cols-[1fr_60px_60px_80px_80px] text-[10px] text-gray-500 uppercase tracking-wide px-3 py-2 border-b border-gray-700/50 gap-2">
          <span>Site</span>
          <span>Tier</span>
          <span>Score</span>
          <span>Blockers</span>
          <span>Trend</span>
        </div>
        {sites.map(site => (
          <div
            key={site.site_url}
            className="grid grid-cols-[1fr_60px_60px_80px_80px] items-center px-3 py-2.5 border-b border-gray-700/20 last:border-0 gap-2"
          >
            <div className="min-w-0">
              <div className="text-xs text-gray-300 truncate">{site.site_url}</div>
              {site.site_url === summary.highest_priority_site && (
                <span className="text-[9px] text-red-400">⚡ Highest priority</span>
              )}
              {site.site_url === summary.most_unstable_site && (
                <span className="text-[9px] text-amber-400">⚠ Unstable</span>
              )}
              {site.site_url === summary.closest_to_next_tier && (
                <span className="text-[9px] text-emerald-400">✓ Close to tier up</span>
              )}
            </div>
            <div className="text-sm">{TIER_ICONS[site.current_tier] || "⚪"} {site.current_tier}</div>
            <div className="text-xs font-medium text-white">{site.score.toFixed(0)}</div>
            <div className={`text-xs ${site.blocker_count > 3 ? "text-red-400" : site.blocker_count > 0 ? "text-amber-400" : "text-emerald-400"}`}>
              {site.blocker_count} blockers
            </div>
            <div className={`text-xs ${site.drift_trend === "regressing" ? "text-red-400" : site.drift_trend === "improving" ? "text-emerald-400" : "text-gray-500"}`}>
              {site.drift_trend || "—"}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

// ── Main Component ────────────────────────────────────────────────────────────

export default function IntelligenceTab({ siteUrl, sessionId, issues: _ }: IntelligenceTabProps) {
  const workspaceId = getUrlWorkspaceId();
  const token = typeof window !== "undefined" ? localStorage.getItem("access_token") : null;

  const [view, setView] = useState<"nba" | "queue" | "tier" | "portfolio">("nba");
  const [recs, setRecs] = useState<Recommendation[]>([]);
  const [tierData, setTierData] = useState<TierProgress | null>(null);
  const [portfolio, setPortfolio] = useState<{ sites: PortfolioSite[]; summary: PortfolioSummary } | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastFetched, setLastFetched] = useState<Date | null>(null);

  const headers = {
    "Content-Type": "application/json",
    Authorization: `Bearer ${token}`,
  };

  const fetchRecs = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [recRes, tierRes] = await Promise.all([
        fetch(`${API}/api/v1/seo-intelligence/recommendations`, {
          method: "POST",
          headers,
          body: JSON.stringify({ site_url: siteUrl, workspace_id: workspaceId, session_id: sessionId }),
        }),
        fetch(`${API}/api/v1/seo-intelligence/tier-progress`, {
          method: "POST",
          headers,
          body: JSON.stringify({ site_url: siteUrl, workspace_id: workspaceId, session_id: sessionId }),
        }),
      ]);
      if (recRes.ok) {
        const d = await recRes.json();
        if (d.status === "ok") setRecs(d.recommendations || []);
        else setError(d.message || "No data");
      } else {
        setError(`Không thể tải recommendations — HTTP ${recRes.status}`);
      }
      if (tierRes.ok) {
        const d = await tierRes.json();
        if (d.status === "ok") setTierData(d);
      }
      setLastFetched(new Date());
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load intelligence");
    } finally {
      setLoading(false);
    }
  }, [siteUrl, workspaceId, sessionId]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { fetchRecs(); }, [fetchRecs]);

  const handleQueueUpdate = useCallback(async (issueKey: string, state: string) => {
    // Optimistic local update
    setRecs(prev => prev.map(r => r.issue_key === issueKey ? { ...r, queue_state: state } : r));
    // Find issue id from current recs — we use issueKey to match
    // The actual PATCH needs the DB issue id. We'll look it up from recs.
    // Since we don't have the issue id directly in the recommendation, we skip DB persist here.
    // A full implementation would require the recommendation to carry issue_id.
  }, []);

  const topRec = recs[0] || null;
  const alternatives = recs.slice(1, 4);

  return (
    <div className="space-y-4">
      {/* View switcher */}
      <div className="flex items-center justify-between">
        <div className="flex rounded-lg border border-gray-700/50 overflow-hidden">
          {([
            { key: "nba", label: "Next Action", icon: <Star className="w-3 h-3" /> },
            { key: "queue", label: "Action Queue", icon: <Layers className="w-3 h-3" /> },
            { key: "tier", label: "Tier Progress", icon: <TrendingUp className="w-3 h-3" /> },
            { key: "portfolio", label: "Portfolio", icon: <Globe className="w-3 h-3" /> },
          ] as const).map(v => (
            <button
              key={v.key}
              onClick={() => setView(v.key)}
              className={`flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium transition whitespace-nowrap ${view === v.key ? "bg-white/10 text-white" : "text-gray-400 hover:text-gray-300"}`}
            >
              {v.icon}{v.label}
            </button>
          ))}
        </div>
        <button
          onClick={fetchRecs}
          disabled={loading}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-gray-700 text-xs text-gray-400 hover:text-gray-200 hover:border-gray-500 transition disabled:opacity-50"
        >
          <RefreshCw className={`w-3 h-3 ${loading ? "animate-spin" : ""}`} />
          {lastFetched ? `Last: ${lastFetched.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}` : "Load"}
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-400">
          {error}
        </div>
      )}

      {loading && (
        <div className="flex items-center justify-center py-10 text-gray-500">
          <div className="animate-spin w-5 h-5 border-2 border-gray-600 border-t-violet-400 rounded-full mr-2" />
          Analyzing readiness signals…
        </div>
      )}

      {!loading && view === "nba" && (
        <div className="space-y-4">
          {/* KPI row */}
          <div className="grid grid-cols-4 gap-2">
            <IntelKPI
              label="Top Recommendation"
              value={topRec ? topRec.rank_score.toFixed(0) : "—"}
              sub="priority score"
              color="text-violet-400"
            />
            <IntelKPI
              label="Est. Score Gain"
              value={topRec ? `+${topRec.impact.score_gain_range[0]}–${topRec.impact.score_gain_range[1]}` : "—"}
              sub="if applied"
              color="text-emerald-400"
            />
            <IntelKPI
              label="Open Actions"
              value={recs.length}
              sub={`${recs.filter(r => r.effort === "low").length} quick wins`}
              color="text-blue-400"
            />
            <IntelKPI
              label="Tier Gates Blocked"
              value={recs.filter(r => r.is_next_tier_gate).length}
              sub="blocking tier up"
              color={recs.filter(r => r.is_next_tier_gate).length > 0 ? "text-amber-400" : "text-emerald-400"}
            />
          </div>

          {/* NBA Hero */}
          {topRec ? (
            <NBAHero rec={topRec} onQueueUpdate={handleQueueUpdate} />
          ) : !loading && (
            <div className="flex flex-col items-center justify-center py-12 text-gray-500">
              <CheckCircle className="w-10 h-10 mb-3 text-emerald-500/50" />
              <p className="text-sm">No open recommendations — excellent readiness state!</p>
            </div>
          )}

          {/* Alternatives */}
          {alternatives.length > 0 && (
            <div>
              <div className="text-[11px] text-gray-500 uppercase tracking-wide mb-2 font-medium">
                Why not ranked #1
              </div>
              <div className="space-y-2">
                {alternatives.map(rec => (
                  <div
                    key={rec.issue_key}
                    className="rounded-lg border border-gray-700/40 bg-gray-800/30 px-3 py-2.5 flex items-start gap-3"
                  >
                    <div className="w-5 h-5 rounded-full bg-gray-700 text-[10px] font-bold text-gray-500 flex items-center justify-center flex-shrink-0 mt-0.5">
                      {rec.rank}
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="text-xs font-medium text-gray-300">{rec.title}</div>
                      {rec.why_not && (
                        <div className="text-[11px] text-gray-500 mt-0.5 flex items-start gap-1">
                          <ArrowRight className="w-3 h-3 mt-0.5 flex-shrink-0" />
                          {rec.why_not}
                        </div>
                      )}
                    </div>
                    <div className="flex items-center gap-1.5 flex-shrink-0">
                      <Pill label={rec.effort} className={EFFORT_COLOR[rec.effort] || ""} />
                      <span className="text-[10px] text-emerald-400">+{rec.impact.score_gain_range[0]}–{rec.impact.score_gain_range[1]}pt</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {!loading && view === "queue" && (
        <ActionQueue recommendations={recs} onQueueUpdate={handleQueueUpdate} />
      )}

      {!loading && view === "tier" && (
        <div className="space-y-4">
          {tierData ? (
            <>
              <TierProgressBar tier={tierData} />

              {/* Fastest path */}
              {tierData.fastest_path.length > 0 && (
                <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-4">
                  <div className="text-xs font-semibold text-emerald-400 mb-2 flex items-center gap-1.5">
                    <Zap className="w-3.5 h-3.5" />
                    Fastest path to {tierData.next_tier_label}
                  </div>
                  <div className="space-y-1.5">
                    {tierData.fastest_path.map((key, i) => (
                      <div key={key} className="flex items-center gap-2 text-xs">
                        <span className="w-4 h-4 rounded-full bg-emerald-500/20 border border-emerald-500/30 text-emerald-400 text-[9px] font-bold flex items-center justify-center flex-shrink-0">
                          {i + 1}
                        </span>
                        <span className="text-gray-300 font-mono">{key}</span>
                        <ChevronRight className="w-3 h-3 text-gray-600" />
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* All tiers reference */}
              <div className="rounded-xl border border-gray-700/40 bg-gray-800/20 overflow-hidden">
                <div className="text-[10px] text-gray-500 uppercase tracking-wide px-3 py-2 border-b border-gray-700/40 font-medium">
                  Readiness Tier Reference
                </div>
                {tierData.all_tiers.map(t => (
                  <div
                    key={t.tier}
                    className={`flex items-center gap-3 px-3 py-2.5 border-b border-gray-700/20 last:border-0 ${t.tier === tierData.current_tier ? "bg-white/5" : ""}`}
                  >
                    <span className="text-base flex-shrink-0">{t.icon}</span>
                    <div className="flex-1 min-w-0">
                      <div className={`text-xs font-medium ${t.tier === tierData.current_tier ? "text-white" : t.tier < tierData.current_tier ? "text-emerald-400" : "text-gray-500"}`}>
                        Tier {t.tier}: {t.label}
                      </div>
                      <div className="text-[10px] text-gray-600">{t.description}</div>
                    </div>
                    <div className="text-[10px] text-gray-600 flex-shrink-0">≥{t.score_min}pt</div>
                    {t.tier === tierData.current_tier && (
                      <span className="text-[9px] px-1.5 py-0.5 rounded bg-white/10 text-gray-300 flex-shrink-0">Current</span>
                    )}
                    {t.tier < tierData.current_tier && (
                      <CheckCircle className="w-3.5 h-3.5 text-emerald-500 flex-shrink-0" />
                    )}
                  </div>
                ))}
              </div>
            </>
          ) : (
            <div className="py-10 text-center text-sm text-gray-500">Tier data not loaded. Click refresh.</div>
          )}
        </div>
      )}

      {!loading && view === "portfolio" && (
        <PortfolioLoader
          workspaceId={workspaceId}
          currentSiteUrl={siteUrl}
          headers={headers}
          portfolio={portfolio}
          onLoaded={setPortfolio}
        />
      )}
    </div>
  );
}

// ── Portfolio Loader ──────────────────────────────────────────────────────────

function PortfolioLoader({
  workspaceId,
  currentSiteUrl,
  headers,
  portfolio,
  onLoaded,
}: {
  workspaceId: number;
  currentSiteUrl: string;
  headers: Record<string, string>;
  portfolio: { sites: PortfolioSite[]; summary: PortfolioSummary } | null;
  onLoaded: (data: { sites: PortfolioSite[]; summary: PortfolioSummary }) => void;
}) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL || ""}/api/v1/seo-intelligence/portfolio`, {
        method: "POST",
        headers,
        body: JSON.stringify({ workspace_id: workspaceId, site_urls: [currentSiteUrl], period_days: 30 }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const d = await res.json();
      onLoaded(d);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed");
    } finally {
      setLoading(false);
    }
  };

  if (!portfolio && !loading) {
    return (
      <div className="flex flex-col items-center gap-3 py-10">
        <Globe className="w-8 h-8 text-gray-600" />
        <p className="text-sm text-gray-500">Portfolio analysis aggregates readiness across multiple sites.</p>
        <button onClick={load} className="px-4 py-1.5 rounded-lg bg-violet-600/80 text-white text-xs hover:bg-violet-600 transition">
          Load Portfolio Analysis
        </button>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center py-10 text-gray-500">
        <div className="animate-spin w-5 h-5 border-2 border-gray-600 border-t-violet-400 rounded-full mr-2" />
        Analysing portfolio…
      </div>
    );
  }

  if (error) {
    return <div className="text-xs text-red-400 py-4">{error}</div>;
  }

  if (portfolio) {
    return <PortfolioPanel sites={portfolio.sites} summary={portfolio.summary} />;
  }

  return null;
}
