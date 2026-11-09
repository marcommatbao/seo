"use client";

/**
 * Tầng 2 — Critical Alerts Strip. One compact, scannable row consolidating the
 * top workspace-scoped alerts (traffic anomalies, index errors, AI Overview
 * risk, backlink loss — from overview.insights.alerts, all REAL) PLUS global
 * Google/SEO updates (SEO Intel OS knowledge). Capped to the top 3 so it never
 * becomes a dump. When nothing is wrong it shows a calm healthy line, not a
 * blank box.
 */

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { AlertTriangle, Sparkles, ShieldCheck, ArrowRight } from "lucide-react";
import type { OverviewData, OverviewAlert } from "./types";
import { useModuleNav } from "./nav";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

export function SeoAlertStrip({ data }: { data: OverviewData }) {
  const nav = useModuleNav();
  const router = useRouter();
  const [knCount, setKnCount] = useState(0);
  const [knTop, setKnTop] = useState<string | null>(null);

  useEffect(() => {
    let off = false;
    fetch(`${API}/api/v1/knowledge/critical?days=7`)
      .then((r) => (r.ok ? r.json() : { items: [] }))
      .then((dd) => {
        if (off) return;
        setKnCount((dd.items || []).length);
        setKnTop(dd.items?.[0]?.title || null);
      })
      .catch(() => {});
    return () => { off = true; };
  }, []);

  const alerts: OverviewAlert[] = data.insights.alerts || [];
  const items = alerts.slice(0, 3);
  const nothing = items.length === 0 && knCount === 0;

  if (nothing) {
    return (
      <div
        className="flex items-center gap-2.5 mb-4 px-4 py-2 rounded-[var(--ds-r)]"
        style={{ background: "var(--ds-s2)", border: "1px solid var(--ds-bd)" }}
      >
        <ShieldCheck size={15} className="shrink-0" style={{ color: "var(--ds-ok)" }} />
        <span className="text-[12px] text-[var(--ds-t3)]">
          Không có cảnh báo nghiêm trọng cho <span className="text-[var(--ds-t2)] font-medium">{data.workspace.domain}</span> trong kỳ này.
        </span>
      </div>
    );
  }

  return (
    <div className="flex flex-wrap items-stretch gap-2 mb-4">
      {items.map((a) => {
        const bad = a.severity === "critical";
        const tone = bad ? "var(--ds-bad)" : "var(--ds-warn)";
        const bg = bad ? "var(--ds-bad-bg)" : "var(--ds-warn-bg)";
        return (
          <button
            key={a.key + a.severity}
            onClick={() => nav(`/${a.module}`)}
            className="ds-hover ds-focus group flex items-center gap-2 px-3 py-2 rounded-[var(--ds-r)] text-left"
            style={{ background: bg, border: `1px solid ${tone}` }}
          >
            <AlertTriangle size={14} className="shrink-0" style={{ color: tone }} />
            <span className="text-[12px] font-medium" style={{ color: tone }}>{a.text}</span>
            <ArrowRight size={12} className="shrink-0 opacity-60 group-hover:opacity-100" style={{ color: tone }} />
          </button>
        );
      })}

      {knCount > 0 && (
        <button
          onClick={() => router.push("/knowledge")}
          title={knTop || undefined}
          className="ds-hover ds-focus group flex items-center gap-2 px-3 py-2 rounded-[var(--ds-r)] text-left"
          style={{ background: "var(--ds-warn-bg)", border: "1px solid var(--ds-warn)" }}
        >
          <Sparkles size={14} className="shrink-0" style={{ color: "var(--ds-warn)" }} />
          <span className="text-[12px] font-medium" style={{ color: "var(--ds-warn)" }}>
            {knCount} cập nhật Google/SEO tuần này
          </span>
          <ArrowRight size={12} className="shrink-0 opacity-60 group-hover:opacity-100" style={{ color: "var(--ds-warn)" }} />
        </button>
      )}
    </div>
  );
}
