"use client";

import { TrendingDown } from "lucide-react";
import type { OverviewData } from "./types";
import { Panel } from "./Panel";
import { useModuleNav } from "./nav";
import { isRouteHidden } from "@/lib/hidden-modules";

/** Tầng 5 — Largest keyword rank drops in the selected window. */
export function LargestKeywordDropsPanel({ data }: { data: OverviewData }) {
  const nav = useModuleNav();
  const drops = data.insights.largest_keyword_drops || [];
  if (drops.length === 0) return null;

  const window = drops[0]?.window === "30d" ? "30 ngày" : "7 ngày";

  return (
    <Panel
      icon={<TrendingDown size={16} />}
      tone="bad"
      title="Từ khóa tụt hạng nhiều nhất"
      subtitle={`Thay đổi vị trí trong ${window}`}
      freshness="Nguồn: Rank Tracker"
      cta={isRouteHidden("/rank-tracker") ? undefined : [{ label: "Mở Rank Tracker", onClick: () => nav("/rank-tracker") }]}
    >
      <ul className="space-y-1">
        {drops.slice(0, 6).map((k, i) => (
          <li
            key={i}
            className="flex items-center justify-between gap-2 text-xs rounded-[var(--ds-r-sm)] px-2.5 py-1.5"
            style={{ background: "var(--ds-s2)" }}
          >
            <span className="text-[var(--ds-t1)] truncate">{k.keyword}</span>
            <span className="flex items-center gap-2 shrink-0">
              {k.current_position != null && (
                <span className="text-[11px] text-[var(--ds-t4)] tnum">#{k.current_position}</span>
              )}
              <span className="font-medium tnum inline-flex items-center gap-0.5" style={{ color: "var(--ds-bad)" }}>
                <TrendingDown size={11} />
                {k.change}
              </span>
            </span>
          </li>
        ))}
      </ul>
    </Panel>
  );
}
