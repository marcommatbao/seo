"use client";

import { MousePointerClick, Eye, Percent, MapPin, ListChecks } from "lucide-react";
import type { OverviewData } from "./types";
import { OverviewKpiCard } from "./OverviewKpiCard";
import { SeoRiskScoreCard } from "./SeoRiskScoreCard";
import { useModuleNav } from "./nav";
import { fmtNum, fmtFull, deltaMeta } from "./format";

/**
 * Tầng 3 — Executive KPI row (6 cards, Semrush-density scan band):
 *   Risk Score · Clicks · Impressions · CTR · Avg Position · Indexed Pages
 * GSC metrics are the latest snapshot with REAL stored deltas (no fabricated
 * sparklines — GSC has no per-day history). When a source isn't connected the
 * card shows an honest "—" + connect cue instead of a fake zero. AIO / ranking
 * / backlink detail lives in the panels below, not duplicated here.
 */
export function SeoExecutiveKpiRow({ data }: { data: OverviewData }) {
  const nav = useModuleNav();
  const s = data.summary;
  const d = data.deltas;
  const av = data.data_availability;
  // Distinguish "never connected" from "connected but not synced yet" so the
  // empty card guides the right action instead of a dead "—".
  const gscSub = data.workspace.gsc_connected ? "Bấm để đồng bộ GSC" : "Bấm để kết nối GSC";

  return (
    <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
      <SeoRiskScoreCard risk={data.risk} />

      {/* Organic clicks */}
      <OverviewKpiCard
        tone="accent"
        icon={<MousePointerClick size={15} />}
        label="Organic Clicks"
        value={av.has_traffic ? fmtNum(s.clicks) : "—"}
        sub={av.has_traffic ? (data.as_of.traffic ? `tính đến ${data.as_of.traffic}` : "GSC") : gscSub}
        delta={av.has_traffic ? deltaMeta(d.clicks, { isPct: true }) : null}
        onClick={() => nav("/gsc-command")}
      />

      {/* Impressions */}
      <OverviewKpiCard
        tone="accent"
        icon={<Eye size={15} />}
        label="Impressions"
        value={av.has_traffic ? fmtNum(s.impressions) : "—"}
        sub={av.has_traffic ? (data.as_of.traffic ? `tính đến ${data.as_of.traffic}` : "GSC") : gscSub}
        delta={av.has_traffic ? deltaMeta(d.impressions, { isPct: true }) : null}
        onClick={() => nav("/gsc-command")}
      />

      {/* CTR */}
      <OverviewKpiCard
        tone="neutral"
        icon={<Percent size={15} />}
        label="CTR"
        value={av.has_traffic ? `${s.ctr ?? "—"}%` : "—"}
        sub={av.has_traffic ? "trung bình" : gscSub}
        onClick={() => nav("/gsc-command")}
      />

      {/* Avg position (lower is better → invert delta colour) */}
      <OverviewKpiCard
        tone="neutral"
        icon={<MapPin size={15} />}
        label="Vị trí TB"
        value={av.has_traffic ? (s.avg_position_gsc ?? "—") : "—"}
        sub={av.has_traffic ? "trên Google" : gscSub}
        delta={av.has_traffic ? deltaMeta(d.avg_position_gsc, { goodWhenUp: false }) : null}
        onClick={() => nav("/gsc-command")}
      />

      {/* Indexed pages */}
      <OverviewKpiCard
        tone={av.has_index ? ((s.index_rate ?? 0) >= 80 ? "ok" : (s.index_rate ?? 0) >= 50 ? "warn" : "bad") : "neutral"}
        icon={<ListChecks size={15} />}
        label="Trang đã index"
        value={av.has_index ? fmtFull(s.indexed_urls) : "—"}
        sub={av.has_index ? `${s.index_rate ?? 0}% · ${fmtFull(s.not_indexed_urls)} chưa index` : "Bấm để quét index"}
        onClick={() => nav("/index-manager")}
      />
    </div>
  );
}
