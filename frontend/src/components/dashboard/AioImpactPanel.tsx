"use client";

import { Sparkles, AlertTriangle } from "lucide-react";
import { ResponsiveContainer, AreaChart, Area, YAxis } from "recharts";
import type { OverviewData } from "./types";
import { Panel } from "./Panel";
import { useModuleNav } from "./nav";
import { fmtNum } from "./format";
import { CHART } from "./tokens";

const SEV: Record<string, { color: string; bg: string }> = {
  critical: { color: "var(--ds-bad)", bg: "var(--ds-bad-bg)" },
  high: { color: "var(--ds-warn)", bg: "var(--ds-warn-bg)" },
  medium: { color: "var(--ds-warn)", bg: "var(--ds-warn-bg)" },
  low: { color: "var(--ds-t3)", bg: "var(--ds-s3)" },
};

/** Tầng 4·A — AI Overview Defense (priority #1, emphasised). Danger tone is
 *  reserved for the numbers/severity chips, not the whole panel. */
export function AioImpactPanel({ data }: { data: OverviewData }) {
  const nav = useModuleNav();
  const s = data.summary;
  const risks = data.insights.top_aio_risks || [];
  const sev = data.insights.aio_severity || {};
  const hasCritical = (sev.critical || 0) > 0;
  const affectedCount = s.aio_affected_keywords || 0;
  // Real AIO trend: #keywords whose SERP showed an AI Overview per day, derived
  // from rank_history.serp_features — a DIFFERENT metric than the impact count
  // above (which comes from the AI Defense ai_overview_impacts table). When the
  // count is 0 we suppress the trend entirely: showing "▼ đang giảm" next to a
  // "0 từ khóa ảnh hưởng" reads as a contradiction and breaks trust, even
  // though both numbers are individually valid.
  const trend = data.trends.aio_impact || [];
  const showTrend = affectedCount > 0 && trend.length >= 2;
  const trendUp =
    trend.length >= 2 && trend[trend.length - 1].affected > trend[0].affected;

  return (
    <Panel
      icon={<Sparkles size={16} />}
      tone={hasCritical ? "bad" : "accent"}
      emphasis
      title="Phòng vệ AI Overview"
      subtitle="Từ khóa bị AI Overview chiếm lưu lượng"
      headerRight={
        <span className="text-[10px] font-mono text-[var(--ds-t4)]">ƯU TIÊN #1</span>
      }
      freshness="Nguồn: AI Defense"
      cta={[{ label: "Xem cảnh báo AI Overview", onClick: () => nav("/ai-defense"), primary: true }]}
    >
      {/* Primary metric */}
      <div className="flex items-end gap-3 mb-3">
        <span className="text-3xl font-semibold text-[var(--ds-t1)] tnum leading-none">
          {fmtNum(s.aio_affected_keywords)}
        </span>
        <span className="text-[11px] text-[var(--ds-t3)] pb-0.5">
          từ khóa ảnh hưởng
          <br />
          <span style={{ color: hasCritical ? "var(--ds-bad)" : "var(--ds-t4)" }}>
            ~{fmtNum(s.aio_traffic_lost)} clicks/tháng rủi ro
          </span>
        </span>
      </div>

      {/* Real AIO trend over the selected range (amber = warning). Suppressed
          when affectedCount === 0 to avoid the "0 + đang giảm" contradiction. */}
      {showTrend && (
        <div className="mb-3">
          <div className="flex items-center justify-between text-[10px] text-[var(--ds-t4)] mb-1">
            <span>AI Overview xuất hiện trên SERP (theo ngày)</span>
            <span style={{ color: trendUp ? "var(--ds-bad)" : "var(--ds-ok)" }}>
              {trendUp ? "▲ đang tăng" : "▼ đang giảm"}
            </span>
          </div>
          <div style={{ width: "100%", height: 40 }}>
            <ResponsiveContainer>
              <AreaChart data={trend} margin={{ top: 2, right: 0, bottom: 0, left: 0 }}>
                <defs>
                  <linearGradient id="aioFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor={CHART.aio} stopOpacity={0.3} />
                    <stop offset="100%" stopColor={CHART.aio} stopOpacity={0} />
                  </linearGradient>
                </defs>
                <YAxis hide domain={[0, "dataMax + 1"]} />
                <Area
                  type="monotone"
                  dataKey="affected"
                  stroke={CHART.aio}
                  strokeWidth={1.5}
                  fill="url(#aioFill)"
                  isAnimationActive={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Severity chips */}
      <div className="flex items-center gap-1.5 mb-3 flex-wrap">
        {(["critical", "high", "medium", "low"] as const).map((k) =>
          sev[k] ? (
            <span
              key={k}
              className="text-[10px] px-2 py-0.5 rounded-full font-medium tnum"
              style={{ color: SEV[k].color, background: SEV[k].bg }}
            >
              {sev[k]} {k}
            </span>
          ) : null,
        )}
      </div>

      {/* Top risky keywords */}
      {risks.length > 0 ? (
        <ul className="space-y-1">
          {risks.slice(0, 5).map((r, i) => (
            <li
              key={i}
              className="flex items-center justify-between gap-2 text-xs rounded-[var(--ds-r-sm)] px-2.5 py-1.5"
              style={{ background: "var(--ds-s2)" }}
            >
              <span className="flex items-center gap-1.5 min-w-0">
                <AlertTriangle
                  size={12}
                  className="shrink-0"
                  style={{ color: r.severity === "critical" ? "var(--ds-bad)" : "var(--ds-warn)" }}
                />
                <span className="text-[var(--ds-t1)] truncate">{r.keyword}</span>
              </span>
              <span className="shrink-0 font-medium tnum" style={{ color: "var(--ds-bad)" }}>
                −{fmtNum(r.traffic_lost_estimate)}
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-xs text-[var(--ds-t3)]">Không có từ khóa rủi ro cao trong kỳ này.</p>
      )}
    </Panel>
  );
}
