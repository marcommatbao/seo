"use client";

/**
 * Policy adapter — "Active Policies" block, reusable across module pages.
 * Shows ONLY enforced policies relevant to the given `modules` list with
 * action-oriented guidance — not the whole policy set. Reads
 * /knowledge/guardrails. Hidden when none. Defaults to the original AI
 * Defense set (ai_defense / geo_monitor / aio_intelligence) for backward
 * compatibility with existing callers that render <AIPolicyBlock /> bare.
 */

import { useEffect, useState } from "react";
import Link from "next/link";
import { Sparkles, ArrowRight, ShieldCheck } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";
const DEFAULT_MODULES = ["ai_defense", "geo_monitor", "aio_intelligence"];

export function AIPolicyBlock({ modules = DEFAULT_MODULES, title = "Active AI Search Policies" }: { modules?: string[]; title?: string }) {
  const [recs, setRecs] = useState<{ policy_id: number; policy_title: string; recommendation: string; module: string }[]>([]);
  const [enabled, setEnabled] = useState(true);

  useEffect(() => {
    const moduleSet = new Set(modules);
    fetch(`${API}/api/v1/knowledge/guardrails`)
      .then((r) => (r.ok ? r.json() : null))
      .then((g) => {
        if (!g) return;
        setEnabled(g.enabled);
        const out: any[] = [];
        const seen = new Set<string>();
        for (const m of g.modules || []) {
          if (!moduleSet.has(m.module)) continue;
          for (const r of m.recommendations || []) {
            const k = `${r.policy_id}:${r.recommendation}`;
            if (seen.has(k)) continue;
            seen.add(k);
            out.push({ ...r, module: m.module });
          }
        }
        setRecs(out);
      })
      .catch(() => {});
  }, [modules.join(",")]);

  if (recs.length === 0) return null;

  return (
    <div className="bg-[#1A1D21] border border-amber-500/20 rounded-xl p-4 mb-5">
      <div className="flex items-center justify-between mb-2.5">
        <h3 className="text-sm font-bold text-white flex items-center gap-2">
          <Sparkles size={15} className="text-amber-400" />
          {title}
          <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-amber-500/10 text-amber-400">{recs.length}</span>
        </h3>
        <Link href="/knowledge?tab=policy" className="text-[11px] text-amber-400 hover:text-amber-300 inline-flex items-center gap-1">
          Policy Center <ArrowRight size={12} />
        </Link>
      </div>
      {!enabled && (
        <p className="text-[11px] text-red-400 mb-2">⚠ Guardrails đang TẮT (kill-switch) — các policy này chưa được áp dụng vào sinh nội dung.</p>
      )}
      <ul className="space-y-1.5">
        {recs.slice(0, 6).map((r, i) => (
          <li key={i} className="flex items-start gap-2 text-xs px-2.5 py-1.5 rounded-lg bg-[#111315]">
            <ShieldCheck size={13} className="text-emerald-400 mt-0.5 shrink-0" />
            <span className="text-gray-300 leading-snug">
              {r.recommendation}
              <span className="block text-[10px] text-gray-600 mt-0.5">từ policy: {r.policy_title}</span>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
