"use client";

import { ListChecks } from "lucide-react";
import type { OverviewData } from "./types";
import { Panel } from "./Panel";
import { useModuleNav } from "./nav";
import { fmtFull } from "./format";

/** Tầng 4·B — Index Health & Technical. Segmented bar visualises indexed vs
 *  not-indexed vs error. */
export function IndexHealthPanel({ data }: { data: OverviewData }) {
  const nav = useModuleNav();
  const s = data.summary;
  const alerts = data.insights.index_alerts || [];
  const rate = s.index_rate ?? 0;
  const indexed = s.indexed_urls ?? 0;
  const notIndexed = s.not_indexed_urls ?? 0;
  const errors = s.index_errors ?? 0;
  const total = indexed + notIndexed + errors;
  const pct = (n: number) => (total ? (n / total) * 100 : 0);
  const tone = rate >= 80 ? "ok" : rate >= 50 ? "warn" : "bad";

  return (
    <Panel
      icon={<ListChecks size={16} />}
      tone={tone}
      title="Sức khỏe index"
      subtitle="Khả năng được Google index"
      freshness="Nguồn: Index Manager · GSC"
      headerRight={
        <span
          className="text-sm font-semibold tnum"
          style={{ color: tone === "ok" ? "var(--ds-ok)" : tone === "warn" ? "var(--ds-warn)" : "var(--ds-bad)" }}
        >
          {rate}%
        </span>
      }
      cta={[
        { label: "Gửi URL index", onClick: () => nav("/index-manager"), primary: true },
        { label: "Chạy SEO Audit", onClick: () => nav("/seo-audit") },
        { label: "GSC Command", onClick: () => nav("/gsc-command") },
      ]}
    >
      {/* Segmented bar */}
      <div className="flex h-2 rounded-full overflow-hidden mb-2.5" style={{ background: "var(--ds-s3)" }}>
        <div style={{ width: `${pct(indexed)}%`, background: "var(--ds-ok)" }} />
        <div style={{ width: `${pct(notIndexed)}%`, background: "var(--ds-warn)" }} />
        <div style={{ width: `${pct(errors)}%`, background: "var(--ds-bad)" }} />
      </div>
      <div className="flex items-center gap-3 text-[11px] text-[var(--ds-t3)] mb-3 flex-wrap">
        <Legend color="var(--ds-ok)" label={`${fmtFull(indexed)} indexed`} />
        <Legend color="var(--ds-warn)" label={`${fmtFull(notIndexed)} chưa index`} />
        {errors > 0 && <Legend color="var(--ds-bad)" label={`${fmtFull(errors)} lỗi`} />}
      </div>

      {alerts.length > 0 && (
        <ul className="space-y-1">
          {alerts.slice(0, 4).map((a, i) => (
            <li
              key={i}
              className="flex items-center justify-between gap-2 text-[11px] rounded-[var(--ds-r-sm)] px-2.5 py-1.5"
              style={{ background: "var(--ds-s2)" }}
            >
              <span className="text-[var(--ds-t2)] truncate">{a.url}</span>
              <span className="shrink-0" style={{ color: "var(--ds-warn)" }}>{a.status}</span>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

function Legend({ color, label }: { color: string; label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 tnum">
      <span className="w-2 h-2 rounded-full" style={{ background: color }} />
      {label}
    </span>
  );
}
