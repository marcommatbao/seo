"use client";

import { Link2, ArrowUpRight, ArrowDownRight } from "lucide-react";
import type { OverviewData } from "./types";
import { Panel } from "./Panel";
import { useModuleNav } from "./nav";
import { fmtFull, fmtNum } from "./format";

/** Tầng 5 — Backlink signals (new / lost / referring domains). Shows even with
 *  no data yet (a "chưa quét" CTA) so the overview always has a backlink block. */
export function BacklinkSignalsPanel({ data }: { data: OverviewData }) {
  const nav = useModuleNav();
  const s = data.summary;
  const ch = data.insights.backlink_changes;
  const hasData = data.data_availability.has_backlinks;

  if (!hasData) {
    return (
      <Panel
        icon={<Link2 size={16} />}
        tone="neutral"
        title="Tín hiệu backlink"
        subtitle="Chưa có dữ liệu backlink"
        freshness="Nguồn: Backlink Monitor"
        cta={[{ label: "Quét backlink", onClick: () => nav("/backlink-monitor"), primary: true }]}
      >
        <p className="text-[12px] text-[var(--ds-t4)] py-2">
          Bấm <span className="text-[var(--ds-t2)]">Quét backlink</span> ở Backlink Monitor để xem ref domains, backlink mới/mất (cần tài khoản DataForSEO còn credit).
        </p>
      </Panel>
    );
  }

  return (
    <Panel
      icon={<Link2 size={16} />}
      tone="ok"
      title="Tín hiệu backlink"
      subtitle={`${fmtFull(s.referring_domains)} ref domains · ${fmtNum(s.backlinks_total)} backlinks`}
      freshness="Nguồn: Backlink Monitor"
      cta={[{ label: "Mở Backlink Monitor", onClick: () => nav("/backlink-monitor") }]}
    >
      <div className="grid grid-cols-2 gap-2 mb-3">
        <div className="ds-card-i px-3 py-2">
          <div className="text-lg font-semibold tnum leading-none" style={{ color: "var(--ds-ok)" }}>
            +{fmtFull(s.backlinks_new)}
          </div>
          <div className="text-[11px] text-[var(--ds-t3)] mt-1">mới</div>
        </div>
        <div className="ds-card-i px-3 py-2">
          <div className="text-lg font-semibold tnum leading-none" style={{ color: "var(--ds-bad)" }}>
            −{fmtFull(s.backlinks_lost)}
          </div>
          <div className="text-[11px] text-[var(--ds-t3)] mt-1">mất</div>
        </div>
      </div>

      {ch && (ch.new.length > 0 || ch.lost.length > 0) && (
        <ul className="space-y-1">
          {ch.new.slice(0, 3).map((e, i) => (
            <li key={`n${i}`} className="flex items-center gap-1.5 text-[11px] text-[var(--ds-t2)]">
              <ArrowUpRight size={12} className="shrink-0" style={{ color: "var(--ds-ok)" }} />
              <span className="truncate">{e.source_domain}</span>
            </li>
          ))}
          {ch.lost.slice(0, 2).map((e, i) => (
            <li key={`l${i}`} className="flex items-center gap-1.5 text-[11px] text-[var(--ds-t3)]">
              <ArrowDownRight size={12} className="shrink-0" style={{ color: "var(--ds-bad)" }} />
              <span className="truncate line-through" style={{ textDecorationColor: "var(--ds-t4)" }}>
                {e.source_domain}
              </span>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}
