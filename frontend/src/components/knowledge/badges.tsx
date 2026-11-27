"use client";

/**
 * Knowledge & Policy Center — shared badge/label system.
 * One semantic color language across Feed / Impact / Policy. Muted dark-
 * enterprise tones (cues, not fire alarms). Uses the design-system tokens.
 */

const TIER: Record<number, { label: string; c: string }> = {
  1: { label: "Tier 1 · Official", c: "var(--ds-ok)" },
  2: { label: "Tier 2 · Industry", c: "#5b9bd5" },
  3: { label: "Tier 3 · Watchlist", c: "var(--ds-t4)" },
};

const LEVEL: Record<string, { label: string; c: string; bg: string }> = {
  critical: { label: "Critical", c: "var(--ds-bad)", bg: "var(--ds-bad-bg)" },
  high: { label: "High", c: "var(--ds-warn)", bg: "var(--ds-warn-bg)" },
  medium: { label: "Medium", c: "var(--ds-accent)", bg: "var(--ds-accent-bg)" },
  watchlist: { label: "Watchlist", c: "var(--ds-t3)", bg: "var(--ds-s3)" },
  low: { label: "Low", c: "var(--ds-t4)", bg: "var(--ds-s2)" },
};

const CONFIDENCE: Record<string, { label: string; c: string }> = {
  high: { label: "Official", c: "var(--ds-ok)" },
  medium: { label: "Strong signal", c: "#5b9bd5" },
  low: { label: "Watchlist", c: "var(--ds-t4)" },
};

const POLICY: Record<string, { label: string; c: string; bg: string }> = {
  advisory: { label: "Advisory", c: "var(--ds-t3)", bg: "var(--ds-s3)" },
  recommended: { label: "Chờ duyệt", c: "var(--ds-warn)", bg: "var(--ds-warn-bg)" },
  enforced: { label: "Đang áp dụng", c: "var(--ds-ok)", bg: "var(--ds-ok-bg)" },
  archived: { label: "Lưu trữ", c: "var(--ds-t4)", bg: "var(--ds-s2)" },
};

const MODULE_LABELS: Record<string, string> = {
  content_engine: "Content Engine", seo_audit: "SEO Audit",
  article_manager: "Article Manager", content_planner: "Content Planner",
  ai_defense: "AI Defense", geo_monitor: "GEO Monitor",
  aio_intelligence: "AIO Intelligence", index_manager: "Index Manager",
  gsc_command: "GSC Command", backlink_monitor: "Backlink Monitor",
  weekly_summary: "Weekly Summary", dashboard: "Dashboard",
  rank_tracker: "Rank Tracker", content_decay: "Content Decay",
};

function Pill({ c, bg, children, dot }: { c: string; bg?: string; children: React.ReactNode; dot?: boolean }) {
  return (
    <span
      className="inline-flex items-center gap-1 text-[10px] font-medium px-1.5 py-0.5 rounded"
      style={{ color: c, background: bg ?? "transparent", border: bg ? "none" : `1px solid ${c}33` }}
    >
      {dot && <span className="w-1.5 h-1.5 rounded-full" style={{ background: c }} />}
      {children}
    </span>
  );
}

export function SourceTierBadge({ tier }: { tier: number }) {
  const t = TIER[tier] || TIER[3];
  return <Pill c={t.c} dot>{t.label}</Pill>;
}

export function ImportanceBadge({ level, score }: { level: string; score?: number }) {
  const l = LEVEL[level] || LEVEL.low;
  return <Pill c={l.c} bg={l.bg}>{score != null ? `${score} · ` : ""}{l.label}</Pill>;
}

export function ConfidenceBadge({ confidence }: { confidence: string }) {
  const cf = CONFIDENCE[confidence] || CONFIDENCE.low;
  return <Pill c={cf.c}>{cf.label}</Pill>;
}

export function PolicyStatusBadge({ status }: { status: string }) {
  const p = POLICY[status] || POLICY.advisory;
  return <Pill c={p.c} bg={p.bg} dot>{p.label}</Pill>;
}

export function ModuleChip({ module }: { module: string }) {
  return (
    <span
      className="inline-flex items-center text-[10px] px-1.5 py-0.5 rounded"
      style={{ background: "var(--ds-s3)", color: "var(--ds-t2)" }}
    >
      {MODULE_LABELS[module] || module}
    </span>
  );
}

export const moduleLabel = (m: string) => MODULE_LABELS[m] || m;
export const levelColor = (lv: string) => (LEVEL[lv] || LEVEL.low).c;
