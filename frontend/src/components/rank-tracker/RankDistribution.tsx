import React from 'react';
import { CHART } from '@/components/dashboard/tokens';

// Shared chart palette (teal strongest → muted tail) so this distribution reads
// the same as the Master Dashboard's Top 3/10/100 chart — one visual language.
const SCALE = {
 top3: CHART.top3,
 top10: CHART.top10,
 top20: '#2c6f6a',
 top50: '#586173',
 top100: CHART.top100,
 unranked: '#3a3f4a',
} as const;

export function RankDistribution({ dashboard }: { dashboard: any }) {
 if (!dashboard || !dashboard.keywords) return null;

 const keywords = dashboard.keywords;
 const groups = {
 top3: 0,
 top10: 0,
 top20: 0,
 top50: 0,
 top100: 0,
 unranked: 0,
 };

 keywords.forEach((kw: any) => {
 const p = kw.current_position;
 if (!p) groups.unranked++;
 else if (p <= 3) groups.top3++;
 else if (p <= 10) groups.top10++;
 else if (p <= 20) groups.top20++;
 else if (p <= 50) groups.top50++;
 else if (p <= 100) groups.top100++;
 else groups.unranked++;
 });

 const total = keywords.length || 1;
 const getW = (n: number) => `${Math.max((n / total) * 100, 0)}%`;

 return (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 mb-4">
 <h3 className="text-sm font-semibold text-gray-300 mb-3">Position Distribution</h3>
 <div className="flex h-6 rounded-full overflow-hidden mb-2">
 {groups.top3 > 0 && <div style={{ width: getW(groups.top3), background: SCALE.top3 }} className="hover:opacity-80 transition-opacity" title={`Top 3: ${groups.top3}`} />}
 {groups.top10 > 0 && <div style={{ width: getW(groups.top10), background: SCALE.top10 }} className="hover:opacity-80 transition-opacity" title={`4-10: ${groups.top10}`} />}
 {groups.top20 > 0 && <div style={{ width: getW(groups.top20), background: SCALE.top20 }} className="hover:opacity-80 transition-opacity" title={`11-20: ${groups.top20}`} />}
 {groups.top50 > 0 && <div style={{ width: getW(groups.top50), background: SCALE.top50 }} className="hover:opacity-80 transition-opacity" title={`21-50: ${groups.top50}`} />}
 {groups.top100 > 0 && <div style={{ width: getW(groups.top100), background: SCALE.top100 }} className="hover:opacity-80 transition-opacity" title={`51-100: ${groups.top100}`} />}
 {groups.unranked > 0 && <div style={{ width: getW(groups.unranked), background: SCALE.unranked }} className="hover:opacity-80 transition-opacity" title={`Unranked (>100): ${groups.unranked}`} />}
 </div>
 <div className="flex flex-wrap gap-4 text-[11px] text-gray-400 mt-2">
 <span className="flex items-center gap-1.5"><div className="w-2.5 h-2.5 rounded-full" style={{ background: SCALE.top3 }} /> Top 3 ({groups.top3})</span>
 <span className="flex items-center gap-1.5"><div className="w-2.5 h-2.5 rounded-full" style={{ background: SCALE.top10 }} /> 4-10 ({groups.top10})</span>
 <span className="flex items-center gap-1.5"><div className="w-2.5 h-2.5 rounded-full" style={{ background: SCALE.top20 }} /> 11-20 ({groups.top20})</span>
 <span className="flex items-center gap-1.5"><div className="w-2.5 h-2.5 rounded-full" style={{ background: SCALE.top50 }} /> 21-50 ({groups.top50})</span>
 <span className="flex items-center gap-1.5"><div className="w-2.5 h-2.5 rounded-full" style={{ background: SCALE.top100 }} /> 51-100 ({groups.top100})</span>
 <span className="flex items-center gap-1.5"><div className="w-2.5 h-2.5 rounded-full" style={{ background: SCALE.unranked }} /> Unranked ({groups.unranked})</span>
 </div>
 </div>
 );
}
