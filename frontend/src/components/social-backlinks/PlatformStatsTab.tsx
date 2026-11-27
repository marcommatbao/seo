"use client";

import React, { useState, useEffect } from "react";
import { Loader2 } from "lucide-react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from "recharts";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";
const COLORS = ["#ec4899", "#8b5cf6", "#06b6d4", "#f59e0b", "#10b981", "#ef4444", "#6366f1", "#14b8a6", "#f97316", "#a855f7"];

export function PlatformStatsTab({ workspaceId }: { workspaceId: number }) {
 const [data, setData] = useState<any>(null);
 const [loading, setLoading] = useState(true);

 useEffect(() => {
 setLoading(true);
 fetch(`${API}/api/v1/social-backlinks/platform-stats/${workspaceId}`)
 .then(r => r.json())
 .then(d => setData(d))
 .catch(() => {})
 .finally(() => setLoading(false));
 }, [workspaceId]);

 if (loading) return <div className="h-[400px] flex items-center justify-center"><Loader2 className="animate-spin text-pink-500" size={28} /></div>;
 if (!data?.platforms?.length) return <div className="h-[300px] flex items-center justify-center text-gray-500">Chưa có dữ liệu platform</div>;

 const chartData = data.platforms.map((p: any) => ({ name: p.name, links: p.total_links, indexed: p.indexed_count }));

 return (
 <div className="space-y-6">
 {/* Bar Chart */}
 <div className="bg-[#16191c] border border-gray-800 rounded-xl p-4">
 <h3 className="text-sm font-semibold text-white mb-4">📊 Links Per Platform</h3>
 <ResponsiveContainer width="100%" height={250}>
 <BarChart data={chartData} barGap={4}>
 <CartesianGrid strokeDasharray="3 3" stroke="#2a2f35" />
 <XAxis dataKey="name" stroke="#6b7280" fontSize={10} angle={-15} textAnchor="end" height={50} />
 <YAxis stroke="#6b7280" fontSize={11} />
 <Tooltip contentStyle={{ backgroundColor: "#1A1D21", border: "1px solid #374151", borderRadius: "8px", fontSize: "12px" }} />
 <Bar dataKey="links" name="Total Links" radius={[4, 4, 0, 0]}>
 {chartData.map((_: any, i: number) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
 </Bar>
 <Bar dataKey="indexed" name="Indexed" fill="#10b981" radius={[4, 4, 0, 0]} opacity={0.7} />
 </BarChart>
 </ResponsiveContainer>
 </div>

 {/* Platform Detail Table */}
 <div className="bg-[#16191c] border border-gray-800 rounded-xl overflow-hidden">
 <h3 className="text-sm font-semibold text-white p-4 border-b border-gray-800">📋 Chi tiết Platform</h3>
 <div className="overflow-x-auto">
 <table className="w-full text-xs">
 <thead className="bg-[#13161a] text-gray-500 border-b border-gray-800">
 <tr>
 <th className="p-3 text-left">Platform</th>
 <th className="p-3 text-center">Links</th>
 <th className="p-3 text-center">Indexed %</th>
 <th className="p-3 text-center">Avg DA</th>
 <th className="p-3 text-center">Health Score</th>
 <th className="p-3 text-center">Type</th>
 <th className="p-3 text-center">Tier</th>
 </tr>
 </thead>
 <tbody>
 {data.platforms.map((p: any, i: number) => {
 const healthScore = Math.round(p.avg_da * (p.indexed_percentage / 100));
 return (
 <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/30 transition-colors">
 <td className="p-3">
 <span className="text-white font-medium">{p.name}</span>
 <span className="text-gray-600 text-[10px] ml-2">{p.domain}</span>
 </td>
 <td className="p-3 text-center text-white font-bold">{p.total_links}</td>
 <td className="p-3 text-center">
 <span className={`font-bold ${
 p.indexed_percentage >= 80 ? "text-emerald-400"
 : p.indexed_percentage >= 40 ? "text-amber-400"
 : "text-red-400"
 }`}>{p.indexed_percentage}%</span>
 </td>
 <td className="p-3 text-center">
 <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
 p.avg_da >= 60 ? "bg-emerald-500/10 text-emerald-400"
 : p.avg_da >= 30 ? "bg-amber-500/10 text-amber-400"
 : "bg-red-500/10 text-red-400"
 }`}>{p.avg_da}</span>
 </td>
 <td className="p-3 text-center">
 <div className="flex items-center justify-center">
 <div className="w-16 bg-gray-800 rounded-full h-1.5 mr-2 overflow-hidden">
 <div className={`h-1.5 rounded-full ${
 healthScore >= 70 ? "bg-emerald-500" 
 : healthScore >= 40 ? "bg-amber-500" 
 : "bg-red-500"
 }`} style={{ width: `${healthScore}%` }}></div>
 </div>
 <span className="text-xs font-bold text-white">{healthScore}</span>
 </div>
 </td>
 <td className="p-3 text-center">
 {p.link_type === "dofollow"
 ? <span className="text-emerald-400 font-bold text-[10px]">DoFollow</span>
 : <span className="text-gray-500 text-[10px]">NoFollow</span>
 }
 </td>
 <td className="p-3 text-center">
 <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
 p.category === "tier1" ? "bg-pink-500/10 text-pink-400"
 : p.category === "tier2" ? "bg-cyan-500/10 text-cyan-400"
 : "bg-gray-500/10 text-gray-400"
 }`}>{p.category?.toUpperCase()}</span>
 </td>
 </tr>
 );
 })}
 </tbody>
 </table>
 </div>
 </div>
 </div>
 );
}
