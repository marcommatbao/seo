"use client";

import { RefreshCw } from "lucide-react";
import { PropertySwitcher } from "./PropertySwitcher";
import { TimeRangeSwitcher } from "./TimeRangeSwitcher";

/**
 * Tầng 1 — global context bar. Sticky so "which site / what range" stays
 * answered while scrolling. Left: property switcher + page label. Right: time
 * range, compare, refresh + last-synced freshness cue.
 */
export function DashboardHeader({
  onRefresh,
  refreshing,
  asOf,
}: {
  onRefresh: () => void;
  refreshing?: boolean;
  asOf?: string;
}) {
  return (
    <div
      className="sticky top-0 z-30 -mx-5 px-5 py-3 mb-5"
      style={{
        background: "color-mix(in srgb, var(--ds-bg) 88%, transparent)",
        backdropFilter: "blur(10px)",
        borderBottom: "1px solid var(--ds-bd)",
      }}
    >
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
        <div className="flex items-center gap-3 min-w-0">
          <PropertySwitcher />
          <div className="hidden sm:block pl-1 border-l min-w-0" style={{ borderColor: "var(--ds-bd)" }}>
            <h1 className="text-sm font-semibold text-[var(--ds-t1)] leading-tight pl-3">Tổng quan SEO</h1>
            <p className="text-[11px] text-[var(--ds-t3)] pl-3 leading-tight">Phân tích chiến lược theo website</p>
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          {asOf && (
            <span className="hidden md:inline-flex items-center gap-1.5 text-[11px] text-[var(--ds-t4)] pr-1">
              <span className="w-1.5 h-1.5 rounded-full" style={{ background: "var(--ds-ok)" }} />
              GSC đến {asOf.slice(0, 10)}
            </span>
          )}
          <TimeRangeSwitcher />
          <button
            onClick={onRefresh}
            disabled={refreshing}
            title="Làm mới dữ liệu"
            className="ds-hover ds-focus p-2 rounded-[var(--ds-r)] disabled:opacity-50"
            style={{ background: "var(--ds-s2)", border: "1px solid var(--ds-bd)" }}
          >
            <RefreshCw size={14} className={`text-[var(--ds-t2)] ${refreshing ? "animate-spin" : ""}`} />
          </button>
        </div>
      </div>
    </div>
  );
}
