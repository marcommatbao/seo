"use client";

/**
 * Thứ hạng vs đối thủ — for each configured competitor, how many tracked
 * keywords you outrank them on vs they outrank you (from stored CompetitorRank).
 * Read-only; shows a setup CTA when no competitor has been added yet.
 */

import { Swords, ArrowRight } from "lucide-react";
import type { OverviewData } from "./types";
import { Panel } from "./Panel";
import { useModuleNav } from "./nav";
import { isRouteHidden } from "@/lib/hidden-modules";

export function SeoCompetitorCard({ data }: { data: OverviewData }) {
  const nav = useModuleNav();
  const comps = data.competitors || [];
  // Rank Tracker đang tạm ẩn → giữ nguyên số liệu, chỉ bỏ mọi lối bấm sang đó.
  const rankHidden = isRouteHidden("/rank-tracker");

  return (
    <Panel
      icon={<Swords size={16} />}
      tone="accent"
      title="Thứ hạng vs đối thủ"
      subtitle="Số từ khóa bạn hơn / kém mỗi đối thủ"
      freshness="Nguồn: Rank Tracker"
      cta={rankHidden ? undefined : [{ label: "So sánh đối thủ", onClick: () => nav("/rank-tracker"), primary: true }]}
    >
      {comps.length === 0 ? (
        <p className="text-[12px] text-[var(--ds-t4)] py-2">
          {rankHidden ? (
            "Chưa khai báo đối thủ nào."
          ) : (
            <>
              Chưa khai báo đối thủ. Thêm domain đối thủ ở <span className="text-[var(--ds-t2)]">Rank Tracker → So sánh đối thủ</span> để xem bạn hơn/kém ai trên từng từ khóa.
            </>
          )}
        </p>
      ) : (
        <div className="space-y-2">
          {comps.map((c) => {
            const tot = Math.max(1, c.win + c.lose);
            const winPct = (c.win / tot) * 100;
            const leading = c.win >= c.lose;
            return (
              <button
                key={c.domain}
                onClick={rankHidden ? undefined : () => nav("/rank-tracker")}
                disabled={rankHidden}
                className={`ds-focus group w-full text-left ${rankHidden ? "cursor-default" : "ds-hover"}`}
              >
                <div className="flex items-center justify-between gap-2 mb-1">
                  <span className="text-[12px] font-medium text-[var(--ds-t1)] truncate">{c.domain}</span>
                  <span className="shrink-0 text-[11px] tnum" style={{ color: leading ? "var(--ds-ok)" : "var(--ds-bad)" }}>
                    {leading ? "Đang dẫn" : "Đang kém"} · {c.tracked} từ
                  </span>
                </div>
                {/* win vs lose bar */}
                <div className="flex h-2 rounded-full overflow-hidden" style={{ background: "var(--ds-s3)" }}>
                  <div style={{ width: `${winPct}%`, background: "var(--ds-ok)" }} title={`Bạn hơn: ${c.win}`} />
                  <div style={{ width: `${100 - winPct}%`, background: "var(--ds-bad)" }} title={`Đối thủ hơn: ${c.lose}`} />
                </div>
                <div className="flex items-center justify-between text-[10px] mt-0.5">
                  <span style={{ color: "var(--ds-ok)" }}>Bạn hơn {c.win}</span>
                  <span style={{ color: "var(--ds-bad)" }}>Họ hơn {c.lose}</span>
                </div>
              </button>
            );
          })}
          {!rankHidden && (
            <button onClick={() => nav("/rank-tracker")} className="ds-focus text-[11px] text-[var(--ds-accent)] inline-flex items-center gap-1 pt-1">
              Xem chi tiết từng từ khóa <ArrowRight size={11} />
            </button>
          )}
        </div>
      )}
    </Panel>
  );
}
