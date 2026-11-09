"use client";

import {
  Sparkles,
  FilePlus2,
  Search,
  TrendingDown,
  UploadCloud,
  SearchCheck,
} from "lucide-react";
import type { OverviewData } from "./types";
import { useModuleNav } from "./nav";
import { isRouteHidden } from "@/lib/hidden-modules";

/** Tầng 5 — Quick actions. One primary (create article) + ghost tool buttons.
 *  Each opens the matching module with workspace context preserved. Actions
 *  tied to a data source only appear when that source has data. */
export function QuickActionsPanel({ data }: { data: OverviewData }) {
  const nav = useModuleNav();
  const qa = data.quick_actions;

  const actions = [
    { show: qa.create_article, label: "Tạo bài viết mới", icon: <FilePlus2 size={15} />, path: "/content-engine", primary: true },
    { show: qa.show_ai_warnings, label: "Xem cảnh báo AI Overview", icon: <Sparkles size={15} />, path: "/ai-defense" },
    { show: qa.view_keyword_drops, label: "Từ khóa tụt hạng", icon: <TrendingDown size={15} />, path: "/rank-tracker" },
    { show: qa.run_seo_audit, label: "Chạy SEO Audit", icon: <Search size={15} />, path: "/seo-audit" },
    { show: qa.submit_index, label: "Gửi URL index", icon: <UploadCloud size={15} />, path: "/index-manager" },
    { show: qa.open_gsc_command, label: "Mở GSC Command", icon: <SearchCheck size={15} />, path: "/gsc-command" },
  ].filter((a) => a.show && !isRouteHidden(a.path));

  return (
    <div className="ds-card p-4 h-full">
      <h3 className="text-sm font-semibold text-[var(--ds-t1)] mb-3">Hành động nhanh</h3>
      <div className="grid grid-cols-2 gap-2">
        {actions.map((a) => (
          <button
            key={a.label}
            onClick={() => nav(a.path)}
            className="ds-focus flex items-center gap-2 rounded-[var(--ds-r)] px-3 py-2.5 text-[12px] font-medium text-left transition-colors"
            style={
              a.primary
                ? { background: "var(--ds-accent-bg)", color: "var(--ds-accent)", border: "1px solid var(--ds-bd-accent)" }
                : { background: "var(--ds-s2)", color: "var(--ds-t2)", border: "1px solid var(--ds-bd)" }
            }
            onMouseEnter={(e) => {
              if (!a.primary) e.currentTarget.style.borderColor = "var(--ds-bd-strong)";
            }}
            onMouseLeave={(e) => {
              if (!a.primary) e.currentTarget.style.borderColor = "var(--ds-bd)";
            }}
          >
            <span className="shrink-0" style={a.primary ? undefined : { color: "var(--ds-t3)" }}>
              {a.icon}
            </span>
            <span className="leading-tight">{a.label}</span>
          </button>
        ))}
      </div>
    </div>
  );
}
