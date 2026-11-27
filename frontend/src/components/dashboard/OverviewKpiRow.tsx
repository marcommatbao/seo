"use client";

import { Sparkles, BarChart3, ListChecks, Link2, MousePointerClick } from "lucide-react";
import type { OverviewData } from "./types";
import { OverviewKpiCard } from "./OverviewKpiCard";
import { useModuleNav } from "./nav";
import { isRouteHidden } from "@/lib/hidden-modules";
import { fmtNum, fmtFull, deltaMeta } from "./format";

/**
 * Tầng 2 — Executive summary. Split into two hierarchy bands so the row never
 * reads as 5 identical boxes:
 *   • primary band (taller): AI Overview [emphasised] · ranking · index
 *   • compact band (lighter): backlinks · traffic
 * Any card whose source has no data for this workspace is omitted.
 */
export function OverviewKpiRow({ data }: { data: OverviewData }) {
  const nav = useModuleNav();
  const s = data.summary;
  const d = data.deltas;
  const av = data.data_availability;
  const trend = data.trends.keyword_distribution || [];

  const primary: React.ReactNode[] = [];
  const compact: React.ReactNode[] = [];

  // #1 — AI Overview affected keywords (emphasised)
  if (av.has_aio) {
    const crit = data.insights.aio_severity?.critical || 0;
    const high = data.insights.aio_severity?.high || 0;
    primary.push(
      <OverviewKpiCard
        key="aio"
        priority={1}
        emphasis
        tone={crit > 0 ? "bad" : "accent"}
        icon={<Sparkles size={15} />}
        label="AI Overview ảnh hưởng"
        value={fmtFull(s.aio_affected_keywords)}
        sub={
          crit || high
            ? `${crit} nghiêm trọng · ${high} cao`
            : `~${fmtNum(s.aio_traffic_lost)} clicks/tháng rủi ro`
        }
        onClick={() => nav("/ai-defense")}
      />,
    );
  }

  // #2 — Keyword ranking snapshot
  if (av.has_rank) {
    primary.push(
      <OverviewKpiCard
        key="rank"
        priority={2}
        tone="ok"
        icon={<BarChart3 size={15} />}
        label="Top 3 / 10 / 100"
        value={
          <span className="flex items-baseline gap-1.5 tnum">
            <span>{fmtFull(s.top3_keywords)}</span>
            <span className="text-[var(--ds-t4)] text-lg font-normal">/</span>
            <span className="text-[var(--ds-t2)] text-[20px]">{fmtFull(s.top10_keywords)}</span>
            <span className="text-[var(--ds-t4)] text-lg font-normal">/</span>
            <span className="text-[var(--ds-t3)] text-[20px]">{fmtFull(s.top100_keywords)}</span>
          </span>
        }
        sub={`${fmtFull(s.tracked_keywords_total)} từ khóa · vị trí TB ${s.avg_position ?? "—"}`}
        delta={data.compare_previous ? deltaMeta(d.top10_keywords) : null}
        spark={trend.length > 1 ? { values: trend.map((t) => t.top10) } : undefined}
        onClick={isRouteHidden("/rank-tracker") ? undefined : () => nav("/rank-tracker")}
      />,
    );
  }

  // #3 — Index health
  if (av.has_index) {
    const rate = s.index_rate ?? 0;
    primary.push(
      <OverviewKpiCard
        key="index"
        priority={3}
        tone={rate >= 80 ? "ok" : rate >= 50 ? "warn" : "bad"}
        icon={<ListChecks size={15} />}
        label="Tỷ lệ index"
        value={`${rate}%`}
        sub={`${fmtFull(s.indexed_urls)} indexed · ${fmtFull(s.not_indexed_urls)} chưa index`}
        onClick={() => nav("/index-manager")}
      />,
    );
  }

  // #4 — Backlinks new / lost (compact)
  if (av.has_backlinks) {
    const net = (s.backlinks_new || 0) - (s.backlinks_lost || 0);
    compact.push(
      <OverviewKpiCard
        key="backlink"
        variant="compact"
        tone={net >= 0 ? "ok" : "bad"}
        icon={<Link2 size={15} />}
        label="Backlink mới / mất"
        value={
          <span className="flex items-baseline gap-1.5 tnum">
            <span style={{ color: "var(--ds-ok)" }}>+{fmtFull(s.backlinks_new)}</span>
            <span className="text-[var(--ds-t4)] text-sm font-normal">/</span>
            <span style={{ color: "var(--ds-bad)" }}>−{fmtFull(s.backlinks_lost)}</span>
          </span>
        }
        sub={`${fmtFull(s.referring_domains)} ref domains`}
        delta={{ text: `${net >= 0 ? "+" : ""}${net} ròng`, tone: net > 0 ? "up" : net < 0 ? "down" : "flat" }}
        onClick={() => nav("/backlink-monitor")}
      />,
    );
  }

  // #5 — Clicks / impressions (compact)
  if (av.has_traffic) {
    compact.push(
      <OverviewKpiCard
        key="traffic"
        variant="compact"
        tone="accent"
        icon={<MousePointerClick size={15} />}
        label="Clicks / Impressions"
        value={
          <span className="flex items-baseline gap-1.5 tnum">
            <span>{fmtNum(s.clicks)}</span>
            <span className="text-[var(--ds-t4)] text-xs font-normal">/ {fmtNum(s.impressions)}</span>
          </span>
        }
        sub={`CTR ${s.ctr ?? "—"}% · vị trí ${s.avg_position_gsc ?? "—"}`}
        delta={data.compare_previous ? deltaMeta(d.clicks, { isPct: true }) : null}
        onClick={() => nav("/gsc-command")}
      />,
    );
  }

  if (primary.length === 0 && compact.length === 0) return null;

  return (
    <div className="space-y-3">
      {primary.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">{primary}</div>
      )}
      {compact.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">{compact}</div>
      )}
    </div>
  );
}

export function KpiRowSkeleton() {
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
        {Array.from({ length: 3 }).map((_, i) => (
          <div key={i} className="ds-skel h-[116px]" />
        ))}
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        {Array.from({ length: 2 }).map((_, i) => (
          <div key={i} className="ds-skel h-[68px]" />
        ))}
      </div>
    </div>
  );
}
