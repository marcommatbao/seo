"use client";

import { ReactNode } from "react";
import { ArrowUpRight, ArrowDownRight, Minus } from "lucide-react";
import type { Tone } from "./tokens";
import { TONE_HEX } from "./tokens";

export interface KpiSpark {
  values: number[];
}

const TONE_VAR: Record<Tone, string> = {
  ok: "var(--ds-ok)",
  warn: "var(--ds-warn)",
  bad: "var(--ds-bad)",
  accent: "var(--ds-accent)",
  neutral: "var(--ds-t2)",
};

/**
 * KPI card. Two sizes drive Tier-2 hierarchy:
 *  - "primary"  → AIO / ranking / index (taller, sparkline, priority tag)
 *  - "compact"  → backlinks / traffic (single-line, lighter)
 * `emphasis` adds a left accent rail (used by the #1 AI-Overview card).
 */
export function OverviewKpiCard({
  icon,
  label,
  value,
  sub,
  delta,
  tone = "neutral",
  spark,
  onClick,
  priority,
  variant = "primary",
  emphasis = false,
}: {
  icon: ReactNode;
  label: string;
  value: ReactNode;
  sub?: ReactNode;
  delta?: { text: string; tone: "up" | "down" | "flat" } | null;
  tone?: Tone;
  spark?: KpiSpark;
  onClick?: () => void;
  priority?: number;
  variant?: "primary" | "compact";
  emphasis?: boolean;
}) {
  const deltaColor =
    delta?.tone === "up" ? "var(--ds-ok)" : delta?.tone === "down" ? "var(--ds-bad)" : "var(--ds-t3)";
  const DeltaIcon = delta?.tone === "up" ? ArrowUpRight : delta?.tone === "down" ? ArrowDownRight : Minus;
  const toneColor = TONE_VAR[tone];

  if (variant === "compact") {
    return (
      <button
        onClick={onClick}
        disabled={!onClick}
        className={`ds-card ds-focus group relative text-left p-3.5 flex items-center gap-3 w-full ${onClick ? "ds-hover" : "cursor-default"}`}
      >
        <span className="shrink-0" style={{ color: toneColor }}>{icon}</span>
        <span className="flex-1 min-w-0">
          <span className="block text-[11px] uppercase tracking-[0.04em] text-[var(--ds-t3)] leading-tight">{label}</span>
          <span className="block text-lg font-semibold text-[var(--ds-t1)] tnum leading-snug">{value}</span>
          {sub && <span className="block text-[11px] text-[var(--ds-t4)] truncate">{sub}</span>}
        </span>
        {delta && (
          <span
            className="shrink-0 inline-flex items-center gap-0.5 text-[11px] font-medium tnum"
            style={{ color: deltaColor }}
          >
            <DeltaIcon size={12} />
            {delta.text}
          </span>
        )}
      </button>
    );
  }

  return (
    <button
      onClick={onClick}
      disabled={!onClick}
      className={`ds-card ds-focus group relative text-left p-4 flex flex-col gap-2.5 w-full overflow-hidden ${onClick ? "ds-hover" : "cursor-default"}`}
      style={emphasis ? { borderColor: "var(--ds-bd-accent)" } : undefined}
    >
      {emphasis && (
        <span
          className="absolute left-0 top-0 bottom-0 w-[3px]"
          style={{ background: "var(--ds-accent)" }}
        />
      )}
      <div className="flex items-center justify-between">
        <span className="flex items-center gap-2 min-w-0">
          <span className="shrink-0" style={{ color: toneColor }}>{icon}</span>
          <span className="text-[11px] uppercase tracking-[0.04em] text-[var(--ds-t3)] leading-tight truncate">{label}</span>
        </span>
        {priority !== undefined && (
          <span className="text-[10px] font-mono text-[var(--ds-t4)] shrink-0">#{priority}</span>
        )}
      </div>

      <div className="flex items-end justify-between gap-2">
        <div className="text-[26px] font-semibold text-[var(--ds-t1)] tnum leading-none">{value}</div>
        {spark && spark.values.length > 1 && <Sparkline values={spark.values} color={TONE_HEX[tone]} />}
      </div>

      <div className="flex items-center justify-between gap-2 min-h-[16px]">
        <span className="text-[11px] text-[var(--ds-t3)] truncate">{sub}</span>
        {delta && (
          <span className="inline-flex items-center gap-0.5 text-[11px] font-medium tnum shrink-0" style={{ color: deltaColor }}>
            <DeltaIcon size={12} />
            {delta.text}
          </span>
        )}
      </div>
    </button>
  );
}

function Sparkline({ values, color }: { values: number[]; color: string }) {
  const w = 60;
  const h = 24;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const pts = values
    .map((v, i) => {
      const x = (i / (values.length - 1)) * w;
      const y = h - ((v - min) / span) * (h - 2) - 1;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
  const lastX = w;
  const lastY = h - ((values[values.length - 1] - min) / span) * (h - 2) - 1;
  return (
    <svg width={w} height={h} className="shrink-0 overflow-visible">
      <polyline points={pts} fill="none" stroke={color} strokeWidth={1.5} strokeLinejoin="round" strokeLinecap="round" opacity={0.85} />
      <circle cx={lastX} cy={lastY} r={2} fill={color} />
    </svg>
  );
}
