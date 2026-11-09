"use client";

/**
 * Top trang & từ khóa kéo traffic — the pages and queries actually bringing
 * clicks (from the GSC snapshot top_pages / top_keywords). At-a-glance "what's
 * working". Real data; hidden when GSC has no breakdown.
 */

import { FileText, Search } from "lucide-react";
import type { OverviewData } from "./types";
import { Panel } from "./Panel";
import { useModuleNav } from "./nav";
import { fmtNum } from "./format";

export function SeoTopContentCard({ data }: { data: OverviewData }) {
  const nav = useModuleNav();
  const pages = data.insights.top_pages || [];
  const kws = data.insights.top_keywords || [];
  if (pages.length === 0 && kws.length === 0) return null;

  const pathOf = (u: string) => { try { return new URL(u).pathname || u; } catch { return u; } };

  return (
    <Panel
      icon={<FileText size={16} />}
      tone="accent"
      title="Top trang & từ khóa kéo traffic"
      subtitle="Theo clicks · từ GSC"
      freshness={data.as_of.traffic ? `Nguồn: GSC · ${data.as_of.traffic}` : "Nguồn: GSC"}
      cta={[{ label: "Mở GSC Command", onClick: () => nav("/gsc-command") }]}
    >
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Top pages */}
        <div>
          <p className="text-[10px] uppercase tracking-[0.04em] text-[var(--ds-t4)] mb-1.5 flex items-center gap-1">
            <FileText size={11} /> Trang nhiều click nhất
          </p>
          <div className="space-y-1">
            {pages.length === 0 ? (
              <p className="text-[11px] text-[var(--ds-t4)]">—</p>
            ) : pages.map((p, i) => (
              <div key={i} className="flex items-center gap-2 text-[11px]">
                <span className="min-w-0 flex-1 text-[var(--ds-t2)] truncate" title={p.url}>{pathOf(p.url)}</span>
                <span className="shrink-0 tnum font-semibold text-[var(--ds-t1)]">{fmtNum(p.clicks)}</span>
              </div>
            ))}
          </div>
        </div>
        {/* Top keywords */}
        <div>
          <p className="text-[10px] uppercase tracking-[0.04em] text-[var(--ds-t4)] mb-1.5 flex items-center gap-1">
            <Search size={11} /> Từ khóa nhiều click nhất
          </p>
          <div className="space-y-1">
            {kws.length === 0 ? (
              <p className="text-[11px] text-[var(--ds-t4)]">—</p>
            ) : kws.map((k, i) => (
              <div key={i} className="flex items-center gap-2 text-[11px]">
                <span className="min-w-0 flex-1 text-[var(--ds-t2)] truncate">{k.keyword || k.query || k.url || "—"}</span>
                <span className="shrink-0 tnum font-semibold text-[var(--ds-t1)]">{fmtNum(k.clicks)}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </Panel>
  );
}
