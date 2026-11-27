"use client";

/**
 * Data Readiness strip — explains WHY the overview is sparse: which data sources
 * are live for this site vs which need connecting/scanning. Each missing source
 * is a one-click path to enable it. Turns dead "—" cards into an onboarding map.
 * Derived purely from data_availability + workspace.gsc_connected (no new API).
 */

import { Check, Plug } from "lucide-react";
import type { OverviewData } from "./types";
import { useModuleNav } from "./nav";
import { isRouteHidden } from "@/lib/hidden-modules";

export function SeoDataReadinessStrip({ data }: { data: OverviewData }) {
  const nav = useModuleNav();
  const av = data.data_availability;
  const gscConnected = data.workspace.gsc_connected;

  const sources = [
    {
      label: "GSC", live: av.has_traffic, module: "gsc-command",
      // connected-but-not-synced vs never-connected → different verb
      action: gscConnected ? "đồng bộ" : "kết nối",
    },
    { label: "Rank Tracker", live: av.has_rank, module: "rank-tracker", action: "thêm từ khóa" },
    { label: "Index", live: av.has_index, module: "index-manager", action: "quét" },
    { label: "Backlink", live: av.has_backlinks, module: "backlink-monitor", action: "quét" },
    { label: "AI Visibility", live: av.has_aivis, module: "ai-defense", action: "scan" },
  ].filter((s) => !isRouteHidden(`/${s.module}`));
  const liveCount = sources.filter((s) => s.live).length;

  return (
    <div
      className="flex flex-wrap items-center gap-x-3 gap-y-2 px-3.5 py-2.5 rounded-[var(--ds-r)]"
      style={{ background: "var(--ds-s2)", border: "1px solid var(--ds-bd)" }}
    >
      <span className="text-[11px] font-medium text-[var(--ds-t3)] shrink-0">
        Nguồn dữ liệu <span className="text-[var(--ds-t1)] tnum">{liveCount}/{sources.length}</span>
      </span>
      <span className="w-px h-4 self-center" style={{ background: "var(--ds-bd)" }} />
      <div className="flex flex-wrap items-center gap-1.5">
        {sources.map((s) =>
          s.live ? (
            <span
              key={s.label}
              className="inline-flex items-center gap-1 px-2 py-1 rounded-full text-[11px] font-medium"
              style={{ background: "var(--ds-ok-bg)", color: "var(--ds-ok)" }}
            >
              <Check size={11} /> {s.label}
            </span>
          ) : (
            <button
              key={s.label}
              onClick={() => nav(`/${s.module}`)}
              className="ds-focus group inline-flex items-center gap-1 px-2 py-1 rounded-full text-[11px] font-medium transition-colors"
              style={{ background: "transparent", border: "1px dashed var(--ds-bd-strong)", color: "var(--ds-t4)" }}
              onMouseEnter={(e) => { e.currentTarget.style.color = "var(--ds-t2)"; }}
              onMouseLeave={(e) => { e.currentTarget.style.color = "var(--ds-t4)"; }}
            >
              <Plug size={11} /> {s.label}
              <span className="text-[var(--ds-accent)]">· {s.action}</span>
            </button>
          ),
        )}
      </div>
    </div>
  );
}
