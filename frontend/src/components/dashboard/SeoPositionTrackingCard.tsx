"use client";

/**
 * Theo dõi thứ hạng — Position Tracking diagnostic. Two REAL at-a-glance reads:
 *  • WHERE rankings sit now — a stacked distribution bar over non-overlapping
 *    buckets (1-3 / 4-10 / 11-20 / 21-50 / 51-100 / >100), from rank_tracker.
 *  • MOMENTUM — improving vs declining keyword counts.
 * One card, no floating micro-charts. Routes to Rank Tracker.
 */

import { BarChart3, TrendingUp, TrendingDown } from "lucide-react";
import type { OverviewData } from "./types";
import { Panel } from "./Panel";
import { useModuleNav } from "./nav";
import { fmtFull } from "./format";
import { isRouteHidden } from "@/lib/hidden-modules";

const BUCKETS = [
  { key: "top3", label: "1–3", color: "#5eead4" },
  { key: "top4_10", label: "4–10", color: "#38a89d" },
  { key: "top11_20", label: "11–20", color: "#7aa2f7" },
  { key: "top21_50", label: "21–50", color: "#d9a441" },
  { key: "top51_100", label: "51–100", color: "#6b7686" },
  { key: "unranked", label: ">100", color: "#3a3f4b" },
] as const;

export function SeoPositionTrackingCard({ data }: { data: OverviewData }) {
  const nav = useModuleNav();
  const s = data.summary;
  const dist = s.rank_distribution || {};
  const segs = BUCKETS.map((b) => ({ ...b, n: (dist as Record<string, number>)[b.key] || 0 }));
  const total = segs.reduce((a, b) => a + b.n, 0);
  const improving = s.improving_count || 0;
  const declining = s.declining_count || 0;

  return (
    <Panel
      icon={<BarChart3 size={16} />}
      tone="ok"
      title="Theo dõi thứ hạng"
      subtitle={`${fmtFull(s.tracked_keywords_total)} từ khóa · vị trí TB ${s.avg_position ?? "—"}`}
      freshness="Nguồn: Rank Tracker"
      cta={isRouteHidden("/rank-tracker") ? undefined : [{ label: "Mở Rank Tracker", onClick: () => nav("/rank-tracker"), primary: true }]}
    >
      {total > 0 ? (
        <>
          {/* distribution stacked bar */}
          <div className="flex h-2.5 rounded-full overflow-hidden mb-3" style={{ background: "var(--ds-s3)" }}>
            {segs.map((b) => b.n > 0 && (
              <div key={b.key} title={`${b.label}: ${b.n}`} style={{ width: `${(b.n / total) * 100}%`, background: b.color }} />
            ))}
          </div>
          {/* counts shown directly — number is the hero, no hover needed */}
          <div className="grid grid-cols-3 sm:grid-cols-6 gap-2 mb-3">
            {segs.map((b) => (
              <div key={b.key} className="text-center rounded-[var(--ds-r-sm)] py-1.5" style={{ background: "var(--ds-s2)" }}>
                <div className="text-base font-semibold tnum leading-none" style={{ color: b.n > 0 ? b.color : "var(--ds-t4)" }}>{b.n}</div>
                <div className="text-[10px] text-[var(--ds-t4)] mt-1 flex items-center justify-center gap-1">
                  <span className="w-1.5 h-1.5 rounded-full shrink-0" style={{ background: b.color }} />{b.label}
                </div>
              </div>
            ))}
          </div>

          {/* momentum */}
          <div className="grid grid-cols-2 gap-2 pt-2.5 border-t" style={{ borderColor: "var(--ds-bd)" }}>
            <div className="flex items-center gap-2">
              <TrendingUp size={15} style={{ color: "var(--ds-ok)" }} />
              <span className="min-w-0">
                <span className="block text-base font-semibold tnum text-[var(--ds-t1)] leading-none">{fmtFull(improving)}</span>
                <span className="block text-[10px] text-[var(--ds-t4)]">cải thiện</span>
              </span>
            </div>
            <div className="flex items-center gap-2">
              <TrendingDown size={15} style={{ color: "var(--ds-bad)" }} />
              <span className="min-w-0">
                <span className="block text-base font-semibold tnum text-[var(--ds-t1)] leading-none">{fmtFull(declining)}</span>
                <span className="block text-[10px] text-[var(--ds-t4)]">tụt hạng</span>
              </span>
            </div>
          </div>
        </>
      ) : (
        <p className="text-[12px] text-[var(--ds-t4)] py-3">
          Chưa có từ khóa nào lọt top 100{isRouteHidden("/rank-tracker") ? "." : " — thêm từ khóa trong Rank Tracker."}
        </p>
      )}
    </Panel>
  );
}
