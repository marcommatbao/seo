"use client";

import { ShieldAlert, ShieldCheck } from "lucide-react";
import type { RiskScore } from "./types";
import { useModuleNav } from "./nav";

/**
 * SEO Risk Score — GenSeo's signature composite KPI. Deterministic 0–100 from
 * real signals (AI Overview, audit, index, anomalies, policy). Shows the score,
 * a risk label, and the top contributing driver; clicking jumps to that
 * driver's module. Sits as the first (emphasised) cell of the executive row.
 */
const LABELS: Record<RiskScore["label"], { text: string; tone: string; bg: string }> = {
  low: { text: "Thấp", tone: "var(--ds-ok)", bg: "var(--ds-ok-bg)" },
  moderate: { text: "Trung bình", tone: "var(--ds-warn)", bg: "var(--ds-warn-bg)" },
  elevated: { text: "Đáng chú ý", tone: "var(--ds-warn)", bg: "var(--ds-warn-bg)" },
  high: { text: "Cao", tone: "var(--ds-bad)", bg: "var(--ds-bad-bg)" },
};

export function SeoRiskScoreCard({ risk }: { risk?: RiskScore }) {
  const nav = useModuleNav();
  const meta = LABELS[risk?.label || "low"];
  const top = risk?.drivers?.[0];
  const hasSignal = risk?.has_signal;
  const Icon = (risk?.label === "low" || !hasSignal) ? ShieldCheck : ShieldAlert;

  // Full driver breakdown surfaced on hover (auditable, not a black box).
  const title = risk?.drivers?.length
    ? "Cấu thành: " + risk.drivers.map((d) => `${d.label} +${d.points} (${d.detail})`).join(" · ")
    : "Chưa đủ tín hiệu để chấm điểm rủi ro";

  return (
    <button
      onClick={() => nav(top?.module ? `/${top.module}` : "/knowledge")}
      title={title}
      className="ds-card ds-hover ds-focus group relative text-left p-4 flex flex-col gap-2.5 w-full overflow-hidden"
      style={{ borderColor: meta.tone, background: hasSignal ? meta.bg : undefined }}
    >
      <span className="absolute left-0 top-0 bottom-0 w-[3px]" style={{ background: meta.tone }} />
      <div className="flex items-center justify-between">
        <span className="flex items-center gap-2 min-w-0">
          <span className="shrink-0" style={{ color: meta.tone }}><Icon size={15} /></span>
          <span className="text-[11px] uppercase tracking-[0.04em] text-[var(--ds-t3)] leading-tight truncate">SEO Risk Score</span>
        </span>
        <span className="text-[10px] font-mono text-[var(--ds-t4)] shrink-0">★</span>
      </div>

      <div className="flex items-end gap-2">
        <div className="text-[26px] font-semibold tnum leading-none" style={{ color: hasSignal ? meta.tone : "var(--ds-t3)" }}>
          {hasSignal ? risk!.score : "—"}
          {hasSignal && <span className="text-[13px] text-[var(--ds-t4)] font-normal">/100</span>}
        </div>
        {hasSignal && (
          <span
            className="mb-0.5 text-[10px] font-semibold px-1.5 py-0.5 rounded-full"
            style={{ color: meta.tone, background: meta.bg }}
          >
            {meta.text}
          </span>
        )}
      </div>

      <div className="min-h-[16px]">
        <span className="text-[11px] text-[var(--ds-t3)] truncate">
          {!hasSignal
            ? "Chưa đủ dữ liệu"
            : top
              ? `Chủ yếu: ${top.label} (+${top.points})`
              : "Không có rủi ro đáng kể"}
        </span>
      </div>
    </button>
  );
}
