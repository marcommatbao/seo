"use client";

import { ReactNode } from "react";
import { ArrowRight } from "lucide-react";
import type { Tone } from "./tokens";

const TONE_VAR: Record<Tone, string> = {
  ok: "var(--ds-ok)",
  warn: "var(--ds-warn)",
  bad: "var(--ds-bad)",
  accent: "var(--ds-accent)",
  neutral: "var(--ds-t2)",
};

export interface PanelCTA {
  label: string;
  onClick: () => void;
  primary?: boolean;
}

/** Shared card chrome for Tier-4 / Tier-5 blocks. Flat tone-coloured icon (no
 *  decorative circle), optional emphasis rail, freshness note, and a CTA row
 *  with a single primary + ghost secondaries. */
export function Panel({
  icon,
  title,
  subtitle,
  tone = "neutral",
  emphasis = false,
  headerRight,
  freshness,
  children,
  cta,
}: {
  icon?: ReactNode;
  title: string;
  subtitle?: string;
  tone?: Tone;
  emphasis?: boolean;
  headerRight?: ReactNode;
  freshness?: string;
  children: ReactNode;
  cta?: PanelCTA[];
}) {
  return (
    <div
      className="ds-card relative p-4 flex flex-col overflow-hidden h-full"
      style={emphasis ? { borderColor: "var(--ds-bd-accent)" } : undefined}
    >
      {emphasis && (
        <span className="absolute left-0 top-0 bottom-0 w-[3px]" style={{ background: "var(--ds-accent)" }} />
      )}
      <div className="flex items-start gap-2.5 mb-3">
        {icon && (
          <span className="mt-0.5 shrink-0" style={{ color: TONE_VAR[tone] }}>
            {icon}
          </span>
        )}
        <div className="min-w-0 flex-1">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-[var(--ds-t1)] leading-tight">{title}</h3>
            {headerRight}
          </div>
          {subtitle && <p className="text-[11px] text-[var(--ds-t3)] mt-0.5 leading-snug">{subtitle}</p>}
        </div>
      </div>

      <div className="flex-1">{children}</div>

      {(cta?.length || freshness) && (
        <div
          className="flex flex-wrap items-center gap-2 mt-3 pt-3 border-t"
          style={{ borderColor: "var(--ds-bd)" }}
        >
          {cta?.map((c) => (
            <button
              key={c.label}
              onClick={c.onClick}
              className="ds-focus inline-flex items-center gap-1 text-[11px] font-medium rounded-[var(--ds-r-sm)] px-2.5 py-1.5 transition-colors"
              style={
                c.primary
                  ? { background: "var(--ds-accent-bg)", color: "var(--ds-accent)", border: "1px solid var(--ds-bd-accent)" }
                  : { background: "transparent", color: "var(--ds-t2)", border: "1px solid var(--ds-bd)" }
              }
              onMouseEnter={(e) => {
                if (!c.primary) e.currentTarget.style.background = "var(--ds-s2)";
              }}
              onMouseLeave={(e) => {
                if (!c.primary) e.currentTarget.style.background = "transparent";
              }}
            >
              {c.label}
              <ArrowRight size={11} />
            </button>
          ))}
          {freshness && <span className="text-[10px] text-[var(--ds-t4)] ml-auto">{freshness}</span>}
        </div>
      )}
    </div>
  );
}
