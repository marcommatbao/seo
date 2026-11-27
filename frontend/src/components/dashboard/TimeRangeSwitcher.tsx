"use client";

import { GitCompareArrows } from "lucide-react";
import { useWorkspaceStore, type TimeRange } from "@/store/workspaceStore";

const OPTIONS: { key: TimeRange; label: string }[] = [
  { key: "7d", label: "7N" },
  { key: "30d", label: "30N" },
  { key: "this_month", label: "Tháng này" },
  { key: "3m", label: "3 tháng" },
];

export function TimeRangeSwitcher() {
  const timeRange = useWorkspaceStore((s) => s.timeRange);
  const setTimeRange = useWorkspaceStore((s) => s.setTimeRange);
  const compareMode = useWorkspaceStore((s) => s.compareMode);
  const setCompare = useWorkspaceStore((s) => s.setCompare);

  return (
    <div className="flex items-center gap-2">
      <div
        className="flex items-center rounded-[var(--ds-r)] p-0.5"
        style={{ background: "var(--ds-s2)", border: "1px solid var(--ds-bd)" }}
      >
        {OPTIONS.map((o) => {
          const on = timeRange === o.key;
          return (
            <button
              key={o.key}
              onClick={() => setTimeRange(o.key)}
              className="px-2.5 py-1.5 text-xs rounded-[var(--ds-r-sm)] transition-colors font-medium"
              style={
                on
                  ? { background: "var(--ds-s3)", color: "var(--ds-t1)" }
                  : { color: "var(--ds-t3)" }
              }
            >
              {o.label}
            </button>
          );
        })}
      </div>
      <button
        onClick={() => setCompare(!compareMode)}
        title="So sánh với kỳ trước"
        className="ds-focus inline-flex items-center gap-1.5 px-2.5 py-1.5 text-xs rounded-[var(--ds-r)] font-medium transition-colors"
        style={
          compareMode
            ? { background: "var(--ds-accent-bg)", color: "var(--ds-accent)", border: "1px solid var(--ds-bd-accent)" }
            : { background: "var(--ds-s2)", color: "var(--ds-t3)", border: "1px solid var(--ds-bd)" }
        }
      >
        <GitCompareArrows size={13} />
        Kỳ trước
      </button>
    </div>
  );
}
