"use client";

/**
 * Article Manager adapter — policy risk panel. Flags existing articles against
 * ENFORCED content policies (heuristic, gated server-side). Additive panel
 * above the article table — no redesign. Hidden when no relevant policy is
 * enforced or nothing is flagged.
 */

import { useCallback, useEffect, useState } from "react";
import { ShieldAlert, ChevronDown, ChevronRight } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

const FLAG_C: Record<string, string> = {
  "High policy risk": "bg-red-500/15 text-red-400 border-red-500/30",
  "Over-optimized": "bg-amber-500/15 text-amber-400 border-amber-500/30",
  "EEAT weak": "bg-orange-500/15 text-orange-400 border-orange-500/30",
  "Needs review": "bg-gray-600/30 text-gray-300 border-gray-600/40",
  "Potentially unoriginal": "bg-amber-500/15 text-amber-400 border-amber-500/30",
};
const FILTERS = ["High policy risk", "EEAT weak", "Over-optimized", "Needs review"];

export function ArticlePolicyRiskPanel({ workspaceId }: { workspaceId: string }) {
  const [data, setData] = useState<any>(null);
  const [open, setOpen] = useState(true);
  const [flag, setFlag] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!workspaceId) return;
    try {
      const d = await fetch(`${API}/api/v1/knowledge/article-risk/${workspaceId}`).then((r) => r.json());
      setData(d);
    } catch { setData(null); }
  }, [workspaceId]);
  useEffect(() => { load(); }, [load]);

  if (!data || !data.enabled || data.flagged === 0) return null;

  const articles = (data.articles || []).filter((a: any) => !flag || a.flags.includes(flag));

  return (
    <div className="bg-[#1A1D21] border border-amber-500/20 rounded-xl mb-4 overflow-hidden">
      <button onClick={() => setOpen(!open)} className="w-full flex items-center justify-between px-4 py-3 hover:bg-white/5 transition-colors">
        <span className="flex items-center gap-2 text-sm font-bold text-white">
          <ShieldAlert size={16} className="text-amber-400" />
          Cảnh báo Policy Risk
          <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-amber-500/15 text-amber-400">{data.flagged} bài</span>
          <span className="text-[10px] font-normal text-gray-500">· {data.active_policies} policy enforced</span>
        </span>
        {open ? <ChevronDown size={16} className="text-gray-500" /> : <ChevronRight size={16} className="text-gray-500" />}
      </button>

      {open && (
        <div className="px-4 pb-3">
          <div className="flex items-center gap-1.5 mb-2.5 flex-wrap">
            {FILTERS.map((f) => (
              <button key={f} onClick={() => setFlag(flag === f ? null : f)}
                className={`text-[10px] px-2 py-0.5 rounded-full border transition-colors ${flag === f ? FLAG_C[f] : "bg-transparent text-gray-500 border-gray-700 hover:border-gray-600"}`}>
                {f}
              </button>
            ))}
          </div>
          <div className="space-y-1.5 max-h-72 overflow-y-auto">
            {articles.slice(0, 50).map((a: any) => (
              <div key={a.id} className="flex items-start gap-2.5 text-xs px-2.5 py-1.5 rounded-lg bg-[#111315]">
                <div className="flex flex-wrap gap-1 shrink-0 max-w-[180px]">
                  {a.flags.map((f: string) => (
                    <span key={f} className={`text-[9px] px-1.5 py-0.5 rounded border ${FLAG_C[f] || FLAG_C["Needs review"]}`}>{f}</span>
                  ))}
                </div>
                <div className="min-w-0">
                  <p className="text-gray-200 font-medium truncate">{a.title}</p>
                  <p className="text-gray-500 text-[11px] leading-snug">{a.reason}</p>
                </div>
              </div>
            ))}
            {articles.length === 0 && <p className="text-[11px] text-gray-600 py-2">Không có bài nào khớp bộ lọc.</p>}
          </div>
        </div>
      )}
    </div>
  );
}
