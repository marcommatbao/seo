"use client";

/**
 * Weekly Summary adapter — "Tuần này Google / AI / SEO thay đổi gì".
 * Pulls ONLY high/critical knowledge items + policies activated in the last 7
 * days from /knowledge/digest (never the whole feed). Global (workspace-
 * independent). Calm state when there's nothing — not an error.
 */

import { useEffect, useState } from "react";
import Link from "next/link";
import { Newspaper, ArrowRight, ShieldCheck, AlertTriangle } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

const LEVEL_C: Record<string, string> = {
  critical: "text-red-400", high: "text-amber-400", medium: "text-teal-400",
};
const MODULE_LABELS: Record<string, string> = {
  content_engine: "Content Engine", seo_audit: "SEO Audit", article_manager: "Article Manager",
  content_planner: "Content Planner", ai_defense: "AI Defense", geo_monitor: "GEO Monitor",
  aio_intelligence: "AIO Intelligence", index_manager: "Index Manager", gsc_command: "GSC Command",
  backlink_monitor: "Backlink Monitor", weekly_summary: "Weekly Summary", dashboard: "Dashboard",
  rank_tracker: "Rank Tracker", content_decay: "Content Decay",
};
const ml = (m: string) => MODULE_LABELS[m] || m;

export function WeeklyKnowledgeSection() {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch(`${API}/api/v1/knowledge/digest?days=7`)
      .then((r) => (r.ok ? r.json() : null))
      .then(setData)
      .catch(() => setData(null))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="h-28 bg-[#1A1D21] border border-gray-800 rounded-xl animate-pulse mb-6" />;
  if (!data) return null;

  const items = data.items || [];
  const policies = data.activated_policies || [];

  return (
    <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 md:p-5 mb-6">
      <div className="flex items-center justify-between mb-3">
        <h2 className="text-sm font-bold text-white flex items-center gap-2">
          <Newspaper size={16} className="text-teal-400" />
          Tuần này Google / AI / SEO thay đổi gì
        </h2>
        <Link href="/knowledge" className="text-[11px] text-teal-400 hover:text-teal-300 inline-flex items-center gap-1">
          Xem Knowledge Center <ArrowRight size={12} />
        </Link>
      </div>

      {/* Policies activated this week */}
      {policies.length > 0 && (
        <div className="mb-3 flex items-start gap-2 text-xs px-3 py-2 rounded-lg bg-emerald-500/10 border border-emerald-500/20">
          <ShieldCheck size={14} className="text-emerald-400 mt-0.5 shrink-0" />
          <div>
            <span className="text-emerald-400 font-medium">Đã áp dụng {policies.length} policy mới tuần này</span>
            <ul className="mt-1 space-y-0.5">
              {policies.slice(0, 5).map((p: any) => (
                <li key={p.id} className="text-gray-300">
                  <span className="text-[9px] px-1 py-0.5 rounded bg-emerald-500/15 text-emerald-300 font-semibold mr-1">Activated</span>
                  {p.title} <span className="text-gray-500">→ {(p.affected_modules || []).map(ml).join(", ")}</span>
                  {p.summary && <span className="block text-gray-500 ml-1 leading-snug">{p.summary}</span>}
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {/* High/critical updates */}
      {items.length > 0 ? (
        <ul className="space-y-1.5">
          {items.slice(0, 8).map((it: any) => (
            <li key={it.id} className="flex items-start gap-2.5 text-xs">
              <span className={`font-bold tnum w-7 shrink-0 ${LEVEL_C[it.level] || "text-gray-400"}`}>{it.importance_score}</span>
              <div className="min-w-0">
                <a href={it.canonical_url} target="_blank" rel="noopener noreferrer" className="text-gray-200 hover:text-teal-400 font-medium">
                  {it.title}
                </a>
                <span className="text-gray-500 ml-1.5">
                  · {it.source_name}
                  {(it.affected_modules || []).length > 0 && <span> · ảnh hưởng {it.affected_modules.slice(0, 3).map(ml).join(", ")}</span>}
                </span>
                {it.summary && <span className="block text-gray-500 leading-snug line-clamp-1 mt-0.5">{it.summary}</span>}
              </div>
            </li>
          ))}
        </ul>
      ) : policies.length === 0 ? (
        <p className="text-xs text-gray-500 flex items-center gap-1.5">
          <AlertTriangle size={13} className="text-gray-600" />
          Tuần này chưa có cập nhật quan trọng (high/critical) nào.
        </p>
      ) : null}
    </div>
  );
}
