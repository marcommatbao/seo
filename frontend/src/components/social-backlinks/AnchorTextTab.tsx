"use client";

import React, { useState, useEffect } from "react";
import { Loader2 } from "lucide-react";
import { PieChart, Pie, Cell, ResponsiveContainer, Legend, Tooltip } from "recharts";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

const TYPE_COLORS: Record<string, string> = {
 url: "#6b7280",
 branded: "#8b5cf6",
 keyword: "#ec4899",
 generic: "#f59e0b",
};

const TYPE_LABELS: Record<string, string> = {
 url: "Naked URL",
 branded: "Branded",
 keyword: "Keyword",
 generic: "Generic",
};

export function AnchorTextTab({ workspaceId }: { workspaceId: number }) {
 const [data, setData] = useState<any>(null);
 const [loading, setLoading] = useState(true);

 useEffect(() => {
 setLoading(true);
 fetch(`${API}/api/v1/social-backlinks/anchor-analysis/${workspaceId}`)
 .then(r => r.json())
 .then(d => setData(d))
 .catch(() => {})
 .finally(() => setLoading(false));
 }, [workspaceId]);

 if (loading) return <div className="h-[300px] flex items-center justify-center"><Loader2 className="animate-spin text-pink-500" size={28} /></div>;
 if (!data) return null;

 const donutData = Object.entries(data.type_mix || {}).map(([key, val]) => ({
 name: TYPE_LABELS[key] || key,
 value: val as number,
 fill: TYPE_COLORS[key] || "#6b7280",
 }));

 return (
 <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
 {/* Distribution Table */}
 <div className="lg:col-span-2 bg-[#16191c] border border-gray-800 rounded-xl overflow-hidden">
 <div className="p-4 border-b border-gray-800">
 <h3 className="text-sm font-semibold text-white">🔤 Anchor Text Distribution</h3>
 </div>
 {data.distribution?.length === 0 ? (
 <div className="p-16 text-center text-gray-500">Chưa có dữ liệu</div>
 ) : (
 <div className="overflow-x-auto">
 <table className="w-full text-xs">
 <thead className="bg-[#13161a] text-gray-500 border-b border-gray-800">
 <tr>
 <th className="p-3 text-left">Anchor Text</th>
 <th className="p-3 w-24">Type</th>
 <th className="p-3 w-20 text-center">Count</th>
 </tr>
 </thead>
 <tbody>
 {data.distribution?.map((a: any, i: number) => (
 <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/30 transition-colors">
 <td className="p-3 text-white font-medium">{a.anchor_text}</td>
 <td className="p-3">
 <span
 className="px-2 py-0.5 rounded text-[10px] font-bold"
 style={{
 backgroundColor: `${TYPE_COLORS[a.type] || "#6b7280"}20`,
 color: TYPE_COLORS[a.type] || "#6b7280",
 }}
 >
 {TYPE_LABELS[a.type] || a.type}
 </span>
 </td>
 <td className="p-3 text-center text-white font-bold">{a.count}</td>
 </tr>
 ))}
 </tbody>
 </table>
 </div>
 )}
 </div>

 {/* Donut Chart */}
 <div className="bg-[#16191c] border border-gray-800 rounded-xl p-4">
 <h3 className="text-sm font-semibold text-white mb-4">🎯 Type Mix</h3>
 {donutData.length > 0 ? (
 <ResponsiveContainer width="100%" height={250}>
 <PieChart>
 <Pie
 data={donutData}
 cx="50%"
 cy="50%"
 innerRadius={50}
 outerRadius={80}
 paddingAngle={3}
 dataKey="value"
 nameKey="name"
 >
 {donutData.map((entry, i) => (
 <Cell key={i} fill={entry.fill} />
 ))}
 </Pie>
 <Tooltip
 formatter={(value: any) => `${value}%`}
 contentStyle={{ backgroundColor: "#1A1D21", border: "1px solid #374151", borderRadius: "8px", fontSize: "12px" }}
 />
 <Legend
 iconSize={8}
 wrapperStyle={{ fontSize: "11px", color: "#9ca3af" }}
 />
 </PieChart>
 </ResponsiveContainer>
 ) : (
 <div className="h-[250px] flex items-center justify-center text-gray-500">Chưa có data</div>
 )}

 {/* Risk Indicators & Recommendations */}
 <div className="mt-6 border-t border-gray-800 pt-4">
 <h4 className="text-xs font-semibold uppercase tracking-wider text-gray-500 mb-3">AI Diagnostics</h4>
 <div className="space-y-3">
 {data.type_mix?.keyword > 30 ? (
 <div className="flex items-start gap-2 bg-red-500/10 border border-red-500/20 p-2.5 rounded-lg">
 <span className="text-red-400 mt-0.5">⚠️</span>
 <div>
 <p className="text-xs font-medium text-red-400">Rủi ro Over-optimization</p>
 <p className="text-[10px] text-red-400/80">Tỷ lệ Keyword Anchor quá cao ({data.type_mix.keyword}%). Khuyến nghị dưới 30%.</p>
 </div>
 </div>
 ) : (
 <div className="flex items-start gap-2 bg-emerald-500/10 border border-emerald-500/20 p-2.5 rounded-lg">
 <span className="text-emerald-400 mt-0.5">✅</span>
 <div>
 <p className="text-xs font-medium text-emerald-400">Keyword Ratio An Toàn</p>
 <p className="text-[10px] text-emerald-400/80">Tỷ lệ Keyword Anchor đang ở mức an toàn (hiện tại: {data.type_mix?.keyword || 0}%).</p>
 </div>
 </div>
 )}

 {data.type_mix?.branded < 30 ? (
 <div className="flex items-start gap-2 bg-amber-500/10 border border-amber-500/20 p-2.5 rounded-lg">
 <span className="text-amber-400 mt-0.5">💡</span>
 <div>
 <p className="text-xs font-medium text-amber-400">Khuyến nghị Tăng cường Brand</p>
 <p className="text-[10px] text-amber-400/80">Branded Anchor hơi thấp ({data.type_mix.branded}%). Tăng lên 40%+ để xây dựng authority tự nhiên.</p>
 </div>
 </div>
 ) : (
 <div className="flex items-start gap-2 bg-blue-500/10 border border-blue-500/20 p-2.5 rounded-lg">
 <span className="text-blue-400 mt-0.5">✅</span>
 <div>
 <p className="text-xs font-medium text-blue-400">Branded Authority Tốt</p>
 <p className="text-[10px] text-blue-400/80">Tỷ lệ Branded rất tốt ({data.type_mix?.branded || 0}%).</p>
 </div>
 </div>
 )}
 </div>
 </div>
 </div>
 </div>
 );
}
