"use client";

import { Activity, AlertOctagon, AlertTriangle } from "lucide-react";
import type { OverviewData } from "./types";
import { Panel } from "./Panel";
import { useModuleNav } from "./nav";

/** Tầng 5 — Recent traffic anomaly alerts (compact). */
export function RecentAlertsPanel({ data }: { data: OverviewData }) {
  const nav = useModuleNav();
  const counts = data.insights.anomaly_counts;
  if (!counts || Object.keys(counts).length === 0) return null;

  const crit = counts.critical || 0;
  const warn = counts.warning || 0;

  return (
    <Panel
      icon={<Activity size={16} />}
      tone={crit ? "bad" : "warn"}
      title="Cảnh báo traffic gần đây"
      subtitle="Bất thường lưu lượng trong kỳ"
      freshness="Nguồn: Traffic Anomaly"
      cta={[{ label: "Mở Traffic Anomaly", onClick: () => nav("/traffic-anomaly") }]}
    >
      <div className="flex items-center gap-2 flex-wrap">
        {crit > 0 && (
          <span
            className="inline-flex items-center gap-1.5 rounded-[var(--ds-r-sm)] px-3 py-2 text-sm tnum"
            style={{ background: "var(--ds-bad-bg)", color: "var(--ds-bad)", border: "1px solid var(--ds-bd)" }}
          >
            <AlertOctagon size={14} />
            <b className="font-semibold">{crit}</b> nghiêm trọng
          </span>
        )}
        {warn > 0 && (
          <span
            className="inline-flex items-center gap-1.5 rounded-[var(--ds-r-sm)] px-3 py-2 text-sm tnum"
            style={{ background: "var(--ds-warn-bg)", color: "var(--ds-warn)", border: "1px solid var(--ds-bd)" }}
          >
            <AlertTriangle size={14} />
            <b className="font-semibold">{warn}</b> cảnh báo
          </span>
        )}
      </div>
    </Panel>
  );
}
