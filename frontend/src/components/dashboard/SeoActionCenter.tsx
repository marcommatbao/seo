"use client";

/**
 * Tầng 5 — Action Center. Upgrades the old flat quick-action list into a
 * "what should I do next?" panel: it derives RECOMMENDED actions from the real
 * signals already on the page (risk drivers + critical alerts), each with a
 * reason + priority, then offers a secondary row of proactive quick actions.
 * Nothing here is invented — every recommendation traces to a real driver/alert.
 */

import {
  FilePlus2, Search, SearchCheck, ArrowRight, Zap,
  AlertTriangle, ListChecks, Link2, Bot, Wrench, ShieldAlert,
} from "lucide-react";
import type { OverviewData } from "./types";
import { useModuleNav } from "./nav";

const MODULE: Record<string, { title: string; icon: React.ReactNode }> = {
  "traffic-anomaly": { title: "Điều tra bất thường traffic", icon: <AlertTriangle size={15} /> },
  "index-manager": { title: "Xử lý URL lỗi index", icon: <ListChecks size={15} /> },
  "ai-defense": { title: "Rà soát rủi ro AI Overview", icon: <Bot size={15} /> },
  "backlink-monitor": { title: "Kiểm tra backlink đã mất", icon: <Link2 size={15} /> },
  "seo-audit": { title: "Khắc phục lỗi kỹ thuật", icon: <Wrench size={15} /> },
  "knowledge": { title: "Xem chính sách SEO đang áp dụng", icon: <ShieldAlert size={15} /> },
};

interface Rec { key: string; severity: "critical" | "warning"; title: string; why: string; module: string }

export function SeoActionCenter({ data }: { data: OverviewData }) {
  const nav = useModuleNav();
  const qa = data.quick_actions;

  // Build recommendations: alerts first (most urgent), then risk drivers not
  // already covered by an alert's module. Dedupe by module, keep top 4.
  const recs: Rec[] = [];
  const seen = new Set<string>();
  for (const a of data.insights.alerts || []) {
    if (seen.has(a.module)) continue;
    seen.add(a.module);
    recs.push({ key: a.key, severity: a.severity, title: MODULE[a.module]?.title || a.text, why: a.text, module: a.module });
  }
  for (const dr of data.risk?.drivers || []) {
    if (!dr.module || seen.has(dr.module)) continue;
    seen.add(dr.module);
    recs.push({
      key: dr.key,
      severity: dr.points >= 15 ? "critical" : "warning",
      title: MODULE[dr.module]?.title || dr.label,
      why: `${dr.label}: ${dr.detail}`,
      module: dr.module,
    });
  }
  const top = recs.slice(0, 4);

  // Secondary proactive actions (always useful, not signal-driven)
  const quick = [
    { show: qa.create_article, label: "Tạo bài viết", icon: <FilePlus2 size={14} />, path: "/content-engine", primary: true },
    { show: qa.run_seo_audit, label: "Chạy SEO Audit", icon: <Search size={14} />, path: "/seo-audit" },
    { show: qa.open_gsc_command, label: "GSC Command", icon: <SearchCheck size={14} />, path: "/gsc-command" },
  ].filter((a) => a.show);

  return (
    <div className="ds-card p-4 h-full flex flex-col">
      <div className="flex items-center gap-2 mb-3">
        <Zap size={15} style={{ color: "var(--ds-accent)" }} />
        <h3 className="text-sm font-semibold text-[var(--ds-t1)]">Nên làm gì tiếp theo</h3>
      </div>

      {top.length > 0 ? (
        <div className="space-y-1.5 mb-3">
          {top.map((r) => {
            const bad = r.severity === "critical";
            const tone = bad ? "var(--ds-bad)" : "var(--ds-warn)";
            const bg = bad ? "var(--ds-bad-bg)" : "var(--ds-warn-bg)";
            return (
              <button
                key={r.module}
                onClick={() => nav(`/${r.module}`)}
                className="ds-hover ds-focus group w-full text-left flex items-center gap-2.5 px-3 py-2 rounded-[var(--ds-r)]"
                style={{ background: "var(--ds-s2)", border: "1px solid var(--ds-bd)" }}
              >
                <span className="shrink-0" style={{ color: tone }}>{MODULE[r.module]?.icon || <AlertTriangle size={15} />}</span>
                <span className="min-w-0 flex-1">
                  <span className="block text-[12px] font-medium text-[var(--ds-t1)] leading-tight truncate">{r.title}</span>
                  <span className="block text-[11px] text-[var(--ds-t3)] truncate">{r.why}</span>
                </span>
                <span className="shrink-0 text-[9px] font-semibold px-1.5 py-0.5 rounded-full" style={{ color: tone, background: bg }}>
                  {bad ? "Ưu tiên" : "Nên xem"}
                </span>
                <ArrowRight size={13} className="shrink-0 text-[var(--ds-t4)] group-hover:text-[var(--ds-t2)]" />
              </button>
            );
          })}
        </div>
      ) : (
        <p className="text-[12px] text-[var(--ds-t3)] mb-3 px-1">
          Không có việc gấp — site đang ổn định. Tận dụng để tạo nội dung mới.
        </p>
      )}

      {quick.length > 0 && (
        <div className="mt-auto pt-3 border-t flex flex-wrap gap-2" style={{ borderColor: "var(--ds-bd)" }}>
          {quick.map((a) => (
            <button
              key={a.label}
              onClick={() => nav(a.path)}
              className="ds-focus inline-flex items-center gap-1.5 rounded-[var(--ds-r-sm)] px-2.5 py-1.5 text-[11px] font-medium"
              style={
                a.primary
                  ? { background: "var(--ds-accent-bg)", color: "var(--ds-accent)", border: "1px solid var(--ds-bd-accent)" }
                  : { background: "transparent", color: "var(--ds-t2)", border: "1px solid var(--ds-bd)" }
              }
            >
              <span style={a.primary ? undefined : { color: "var(--ds-t3)" }}>{a.icon}</span>
              {a.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
