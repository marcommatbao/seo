"use client";

/**
 * Knowledge & Policy Center — actionable charts (CSS-based: light, dense, every
 * segment/bar is clickable to filter the list below). Reuses the app's design
 * tokens + a topic-family palette. Snapshot/distribution charts (meaningful at
 * any data volume); time-series/heatmap/timeline are deferred until enough
 * history accumulates. No pie/donut/neon — intelligence, not decoration.
 */

import { moduleLabel } from "./badges";

// Severity colors (shared meaning with the rest of the app)
const LEVEL_C: Record<string, string> = {
  critical: "var(--ds-bad)", high: "var(--ds-warn)", medium: "var(--ds-accent)",
  watchlist: "var(--ds-t3)", low: "var(--ds-t4)",
};
// Policy lifecycle colors
const POLICY_C: Record<string, string> = {
  recommended: "var(--ds-warn)", enforced: "var(--ds-ok)",
  advisory: "var(--ds-t3)", archived: "var(--ds-t4)",
};
// Topic family hues (same family ≈ same hue; never random per render)
const TOPIC_C: Record<string, string> = {
  spam_policy: "#e0655c", scaled_content_abuse: "#e0655c", site_reputation: "#e0655c",
  link_spam: "#e0655c", keyword_overoptimization: "#e0655c", duplicate_unoriginal_content: "#e0655c",
  people_first_content: "#3fb985", eeat: "#3fb985", trust_signals: "#3fb985",
  content_quality: "#38a89d", content_refresh: "#38a89d",
  ai_generated_content: "#d9a441", ai_overview: "#d9a441", ai_search_visibility: "#5b9bd5", geo_visibility: "#5b9bd5",
  indexing: "#5b9bd5", crawling: "#5b9bd5", technical_seo: "#6b7686", schema_or_metadata: "#6b7686",
  ranking_volatility: "#d9a441", google_core_update: "#d9a441",
};
const topicColor = (t: string) => TOPIC_C[t] || "#6b7686";

function Card({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="ds-card p-3.5">
      <h4 className="text-[11px] font-medium text-[var(--ds-t3)] mb-2.5">{title}</h4>
      {children}
    </div>
  );
}

/** Segmented horizontal bar (importance distribution / policy pipeline). */
function SegmentedBar({
  segments, active, onClick,
}: {
  segments: { key: string; label: string; count: number; color: string }[];
  active?: string | null;
  onClick?: (key: string) => void;
}) {
  const total = segments.reduce((s, x) => s + x.count, 0) || 1;
  const shown = segments.filter((s) => s.count > 0);
  return (
    <div>
      <div className="flex h-6 rounded-md overflow-hidden mb-2" style={{ background: "var(--ds-s2)" }}>
        {shown.map((s) => (
          <button key={s.key} onClick={() => onClick?.(s.key)} title={`${s.label}: ${s.count}`}
            className="transition-opacity hover:opacity-80" disabled={!onClick}
            style={{
              width: `${(s.count / total) * 100}%`, background: s.color,
              opacity: active && active !== s.key ? 0.45 : 1, cursor: onClick ? "pointer" : "default",
            }} />
        ))}
      </div>
      <div className="flex flex-wrap gap-x-3 gap-y-1">
        {segments.map((s) => (
          <button key={s.key} onClick={() => onClick?.(s.key)} disabled={!onClick}
            className="flex items-center gap-1.5 text-[10px]" style={{ cursor: onClick ? "pointer" : "default" }}>
            <span className="w-2 h-2 rounded-full" style={{ background: s.color, opacity: active && active !== s.key ? 0.45 : 1 }} />
            <span style={{ color: active === s.key ? "var(--ds-t1)" : "var(--ds-t3)" }}>{s.label}</span>
            <span className="tnum text-[var(--ds-t4)]">{s.count}</span>
          </button>
        ))}
      </div>
    </div>
  );
}

/** Ranked horizontal bars (module impact / topic ranking). */
function RankedBars({
  rows, active, onClick,
}: {
  rows: { key: string; label: string; count: number; color: string }[];
  active?: string | null;
  onClick?: (key: string) => void;
}) {
  const max = Math.max(1, ...rows.map((r) => r.count));
  if (rows.length === 0) return <p className="text-[11px] text-[var(--ds-t4)]">Chưa có dữ liệu</p>;
  return (
    <div className="space-y-1.5">
      {rows.map((r) => (
        <button key={r.key} onClick={() => onClick?.(r.key)} disabled={!onClick}
          className="w-full flex items-center gap-2 group" style={{ cursor: onClick ? "pointer" : "default" }}>
          <span className="text-[10px] w-28 text-right truncate shrink-0"
            style={{ color: active === r.key ? "var(--ds-t1)" : "var(--ds-t3)" }}>{r.label}</span>
          <span className="flex-1 h-4 rounded-sm overflow-hidden" style={{ background: "var(--ds-s2)" }}>
            <span className="block h-full rounded-sm transition-all group-hover:opacity-80"
              style={{ width: `${(r.count / max) * 100}%`, background: r.color, opacity: active && active !== r.key ? 0.45 : 1 }} />
          </span>
          <span className="text-[10px] tnum w-6 text-left shrink-0 text-[var(--ds-t4)]">{r.count}</span>
        </button>
      ))}
    </div>
  );
}

// ── Public charts ──────────────────────────────────────────────────────

const LEVEL_ORDER = ["critical", "high", "medium", "watchlist", "low"] as const;

export function ImportanceDistribution({ byLevel, active, onPick }: { byLevel: Record<string, number>; active?: string | null; onPick?: (l: string) => void }) {
  const segments = LEVEL_ORDER.map((k) => ({ key: k, label: k, count: byLevel?.[k] || 0, color: LEVEL_C[k] }));
  if (segments.every((s) => s.count === 0)) return null;
  return <Card title="Phân bố mức độ quan trọng"><SegmentedBar segments={segments} active={active} onClick={onPick} /></Card>;
}

export function TopicRanking({ topics, active, onPick }: { topics: { topic: string; count: number }[]; active?: string | null; onPick?: (t: string) => void }) {
  const rows = (topics || []).slice(0, 8).map((t) => ({ key: t.topic, label: t.topic.replace(/_/g, " "), count: t.count, color: topicColor(t.topic) }));
  if (rows.length === 0) return null;
  return <Card title="Chủ đề đang nóng"><RankedBars rows={rows} active={active} onClick={onPick} /></Card>;
}

export function ModuleImpactChart({ modules, active, onPick }: { modules: { module: string; label?: string; count: number }[]; active?: string | null; onPick?: (m: string) => void }) {
  const rows = (modules || []).slice(0, 8).map((m) => ({ key: m.module, label: m.label || moduleLabel(m.module), count: m.count, color: "var(--ds-accent)" }));
  if (rows.length === 0) return null;
  return <Card title="Module bị ảnh hưởng nhiều nhất"><RankedBars rows={rows} active={active} onClick={onPick} /></Card>;
}

const PIPELINE_ORDER = ["recommended", "enforced", "advisory", "archived"] as const;
const PIPELINE_LABEL: Record<string, string> = { recommended: "Chờ duyệt", enforced: "Đang áp dụng", advisory: "Advisory", archived: "Lưu trữ" };

export function PolicyPipelineChart({ policies, active, onPick }: { policies: Record<string, number>; active?: string | null; onPick?: (s: string) => void }) {
  const segments = PIPELINE_ORDER.map((k) => ({ key: k, label: PIPELINE_LABEL[k], count: policies?.[k] || 0, color: POLICY_C[k] }));
  if (segments.every((s) => s.count === 0)) return null;
  return <Card title="Pipeline policy (bấm để lọc)"><SegmentedBar segments={segments} active={active} onClick={onPick} /></Card>;
}
