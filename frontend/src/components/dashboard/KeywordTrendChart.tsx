"use client";

import { useMemo, useState } from "react";
import {
  ResponsiveContainer,
  ComposedChart,
  Area,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";
import type { KeywordDistPoint, KeywordDistPrev } from "./types";
import { CHART } from "./tokens";

/**
 * Tầng 3 — dominant chart. Daily Top 3 / 10 / 100 keyword counts across the
 * SELECTED time range (real rank_history). Line weight encodes priority (Top 3
 * strongest, Top 100 muted); a faint area anchors the Top-3 series. Legend
 * toggles each line; compare mode overlays the previous period as dashed lines;
 * a grouped tooltip shows the per-day breakdown (with prev when comparing).
 */

const SERIES = [
  { key: "top3", label: "Top 3", color: CHART.top3, width: 2.5 },
  { key: "top10", label: "Top 10", color: CHART.top10, width: 2 },
  { key: "top100", label: "Top 100", color: CHART.top100, width: 1.5 },
] as const;

function fmtDate(iso: string): string {
  // "2026-06-05" → "5 Th6" (short, no year — axis stays readable)
  const [, m, d] = iso.split("-");
  return `${Number(d)}/${Number(m)}`;
}

export function KeywordTrendChart({
  points,
  prev,
}: {
  points: KeywordDistPoint[];
  prev?: KeywordDistPrev[];
}) {
  const [hidden, setHidden] = useState<Record<string, boolean>>({});

  const data = useMemo(() => {
    const base = points.map((p) => ({
      date: fmtDate(p.date),
      top3: p.top3,
      top10: p.top10,
      top100: p.top100,
      prev_top3: null as number | null,
      prev_top10: null as number | null,
      prev_top100: null as number | null,
    }));
    // Align previous-period overlay to the END (most-recent points match up).
    if (prev && prev.length) {
      const k = Math.min(base.length, prev.length);
      const tail = prev.slice(prev.length - k);
      const offset = base.length - k;
      for (let i = 0; i < k; i++) {
        base[offset + i].prev_top3 = tail[i].top3;
        base[offset + i].prev_top10 = tail[i].top10;
        base[offset + i].prev_top100 = tail[i].top100;
      }
    }
    return base;
  }, [points, prev]);

  const comparing = !!prev && prev.length > 0;
  const latest = data[data.length - 1];

  if (data.length < 2) {
    return (
      <div className="ds-card p-5">
        <ChartHeader latest={latest} />
        <div
          className="mt-4 rounded-[var(--ds-r)] px-4 py-6 text-center"
          style={{ background: "var(--ds-s2)", border: "1px dashed var(--ds-bd-strong)" }}
        >
          <p className="text-sm text-[var(--ds-t2)]">Chưa đủ lịch sử để vẽ xu hướng</p>
          <p className="text-xs text-[var(--ds-t4)] mt-1">
            Cần ít nhất 2 mốc thời gian — dữ liệu tích lũy sau mỗi lần quét rank.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="ds-card p-5">
      <div className="flex items-start justify-between mb-4 flex-wrap gap-3">
        <ChartHeader latest={latest} />
        <div className="flex items-center gap-1.5">
          {SERIES.map((s) => {
            const off = hidden[s.key];
            return (
              <button
                key={s.key}
                onClick={() => setHidden((h) => ({ ...h, [s.key]: !h[s.key] }))}
                className="ds-focus flex items-center gap-1.5 px-2.5 py-1 rounded-[var(--ds-r-sm)] text-xs font-medium transition-colors"
                style={{
                  background: off ? "transparent" : "var(--ds-s2)",
                  border: `1px solid ${off ? "var(--ds-bd)" : "var(--ds-bd-strong)"}`,
                  color: off ? "var(--ds-t4)" : "var(--ds-t1)",
                }}
              >
                <span
                  className="w-2.5 h-[3px] rounded-full"
                  style={{ background: off ? "var(--ds-t4)" : s.color }}
                />
                {s.label}
              </button>
            );
          })}
        </div>
      </div>

      <div style={{ width: "100%", height: 300 }}>
        <ResponsiveContainer>
          <ComposedChart data={data} margin={{ top: 8, right: 10, bottom: 0, left: -18 }}>
            <defs>
              <linearGradient id="dsTop3Fill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={CHART.top3} stopOpacity={0.16} />
                <stop offset="100%" stopColor={CHART.top3} stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid stroke={CHART.grid} vertical={false} />
            <XAxis
              dataKey="date"
              tick={{ fill: CHART.axis, fontSize: 11 }}
              axisLine={{ stroke: CHART.grid }}
              tickLine={false}
              tickMargin={8}
              minTickGap={24}
            />
            <YAxis
              tick={{ fill: CHART.axis, fontSize: 11 }}
              axisLine={false}
              tickLine={false}
              allowDecimals={false}
              width={44}
            />
            <Tooltip content={<DsTooltip />} cursor={{ stroke: "var(--ds-bd-strong)", strokeWidth: 1 }} />
            {!hidden.top3 && (
              <Area
                type="monotone"
                dataKey="top3"
                stroke="none"
                fill="url(#dsTop3Fill)"
                isAnimationActive={false}
              />
            )}
            {comparing &&
              SERIES.map(
                (s) =>
                  !hidden[s.key] && (
                    <Line
                      key={`prev-${s.key}`}
                      type="monotone"
                      dataKey={`prev_${s.key}`}
                      name={`${s.label} (kỳ trước)`}
                      stroke={s.color}
                      strokeWidth={1.5}
                      strokeDasharray="4 3"
                      strokeOpacity={0.5}
                      dot={false}
                      activeDot={false}
                      connectNulls
                      isAnimationActive={false}
                    />
                  ),
              )}
            {SERIES.map(
              (s) =>
                !hidden[s.key] && (
                  <Line
                    key={s.key}
                    type="monotone"
                    dataKey={s.key}
                    name={s.label}
                    stroke={s.color}
                    strokeWidth={s.width}
                    dot={false}
                    activeDot={{ r: 3.5, strokeWidth: 0 }}
                    isAnimationActive={false}
                  />
                ),
            )}
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

function ChartHeader({ latest }: { latest?: { top3: number; top10: number; top100: number } }) {
  return (
    <div>
      <h3 className="text-sm font-semibold text-[var(--ds-t1)] leading-tight">Xu hướng từ khóa Top 3 / 10 / 100</h3>
      <p className="text-[11px] text-[var(--ds-t3)] mt-0.5">
        Số từ khóa tích lũy theo thời gian
        {latest && (
          <span className="text-[var(--ds-t4)]">
            {" · "}hiện tại {latest.top3} / {latest.top10} / {latest.top100}
          </span>
        )}
      </p>
    </div>
  );
}

interface TPayload {
  name: string;
  value: number;
  color: string;
}
function DsTooltip({ active, payload, label }: { active?: boolean; payload?: TPayload[]; label?: string }) {
  if (!active || !payload || payload.length === 0) return null;
  const rows = payload.filter((p) => p.value != null);
  if (rows.length === 0) return null;
  return (
    <div
      className="rounded-[var(--ds-r)] px-3 py-2 text-xs"
      style={{ background: CHART.tooltipBg, border: `1px solid ${CHART.tooltipBorder}`, boxShadow: "var(--ds-elev-2)" }}
    >
      <div className="text-[var(--ds-t2)] font-medium mb-1.5">{label}</div>
      <div className="space-y-1">
        {rows.map((p) => (
          <div key={p.name} className="flex items-center justify-between gap-4">
            <span className="flex items-center gap-1.5 text-[var(--ds-t3)]">
              <span className="w-2 h-2 rounded-full" style={{ background: p.color }} />
              {p.name}
            </span>
            <span className="text-[var(--ds-t1)] font-semibold tnum">{p.value}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
