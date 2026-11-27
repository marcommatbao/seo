"use client";

import { MousePointerClick, Eye, Percent, Crosshair } from "lucide-react";
import type { OverviewData } from "./types";
import { Panel } from "./Panel";
import { useModuleNav } from "./nav";
import { fmtNum, deltaMeta } from "./format";

/** Tầng 4·C — Traffic Context (GSC). Compact metric grid that explains whether
 *  ranking/AIO shifts are translating into real clicks. */
export function TrafficContextPanel({ data }: { data: OverviewData }) {
  const nav = useModuleNav();
  const s = data.summary;
  const d = data.deltas;
  const asOf = data.as_of?.traffic?.slice(0, 10);

  const metrics = [
    {
      icon: <MousePointerClick size={13} />,
      label: "Clicks",
      value: fmtNum(s.clicks),
      delta: data.compare_previous ? deltaMeta(d.clicks, { isPct: true }) : null,
    },
    {
      icon: <Eye size={13} />,
      label: "Impressions",
      value: fmtNum(s.impressions),
      delta: data.compare_previous ? deltaMeta(d.impressions, { isPct: true }) : null,
    },
    { icon: <Percent size={13} />, label: "CTR", value: `${s.ctr ?? "—"}%`, delta: null },
    {
      icon: <Crosshair size={13} />,
      label: "Vị trí TB",
      value: `${s.avg_position_gsc ?? "—"}`,
      delta: data.compare_previous ? deltaMeta(d.avg_position_gsc, { goodWhenUp: false }) : null,
    },
  ];

  return (
    <Panel
      icon={<MousePointerClick size={16} />}
      tone="accent"
      title="Hiệu suất tìm kiếm"
      subtitle="Click · hiển thị · CTR · vị trí"
      freshness={asOf ? `Nguồn: GSC · cập nhật ${asOf}` : "Nguồn: GSC"}
      cta={[{ label: "Mở GSC Command", onClick: () => nav("/gsc-command") }]}
    >
      <div className="grid grid-cols-2 gap-2">
        {metrics.map((m) => (
          <div key={m.label} className="ds-card-i px-3 py-2.5">
            <div className="flex items-center gap-1.5 text-[11px] text-[var(--ds-t3)] mb-1">
              <span className="text-[var(--ds-t4)]">{m.icon}</span>
              {m.label}
            </div>
            <div className="flex items-baseline justify-between gap-2">
              <span className="text-lg font-semibold text-[var(--ds-t1)] tnum leading-none">{m.value}</span>
              {m.delta && (
                <span
                  className="text-[11px] font-medium tnum"
                  style={{
                    color:
                      m.delta.tone === "up"
                        ? "var(--ds-ok)"
                        : m.delta.tone === "down"
                          ? "var(--ds-bad)"
                          : "var(--ds-t3)",
                  }}
                >
                  {m.delta.text}
                </span>
              )}
            </div>
          </div>
        ))}
      </div>
    </Panel>
  );
}
