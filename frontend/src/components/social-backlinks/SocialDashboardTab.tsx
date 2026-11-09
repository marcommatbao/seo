"use client";

import React from "react";
import { Share2, CheckCircle, XCircle, TrendingUp, BarChart, Server, AlertTriangle } from "lucide-react";
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, Legend } from "recharts";

const COLORS = ["#ec4899", "#8b5cf6", "#06b6d4", "#f59e0b", "#10b981", "#ef4444", "#6366f1", "#14b8a6"];

export function SocialDashboardTab({ data }: { data: any }) {
 if (!data) return null;

 return (
 <div className="space-y-6">
 {/* 8 KPI Cards */}
 <div className="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-8 gap-3">
 <KPICard title="Total Links" value={data.total_links} color="pink" />
 <KPICard title="Đã Index" value={data.indexed} color="emerald" />
 <KPICard title="Chưa Index" value={data.not_indexed} color="red" />
 <KPICard title="Dofollow" value={`${data.dofollow_percentage}%`} color="violet" />
 <KPICard title="Avg DA" value={data.avg_da} color="amber" />
 <KPICard title="Platforms" value={data.platforms_active} color="cyan" />
 <KPICard title="Velocity" value={`${data.link_velocity}/tuần`} color="indigo" />
 <KPICard title="Rate Change" value={`${data.index_rate_change > 0 ? '+' : ''}${data.index_rate_change}%`} color="blue" />
 </div>

 <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
 {/* Trend Chart */}
 <div className="lg:col-span-2 bg-[#16191c] border border-gray-800 rounded-xl p-4">
 <h3 className="text-sm font-semibold text-white mb-4">📈 Link Growth Trend</h3>
 {data.trend_data && data.trend_data.length > 0 ? (
 <ResponsiveContainer width="100%" height={220}>
 <AreaChart data={data.trend_data}>
 <defs>
 <linearGradient id="gradTotal" x1="0" y1="0" x2="0" y2="1">
 <stop offset="5%" stopColor="#ec4899" stopOpacity={0.4} />
 <stop offset="95%" stopColor="#ec4899" stopOpacity={0} />
 </linearGradient>
 <linearGradient id="gradIndexed" x1="0" y1="0" x2="0" y2="1">
 <stop offset="5%" stopColor="#10b981" stopOpacity={0.4} />
 <stop offset="95%" stopColor="#10b981" stopOpacity={0} />
 </linearGradient>
 </defs>
 <CartesianGrid strokeDasharray="3 3" stroke="#2a2f35" />
 <XAxis dataKey="date" stroke="#6b7280" fontSize={11} />
 <YAxis stroke="#6b7280" fontSize={11} />
 <Tooltip
 contentStyle={{ backgroundColor: "#1A1D21", border: "1px solid #374151", borderRadius: "8px", fontSize: "12px" }}
 labelStyle={{ color: "#fff" }}
 />
 <Area type="monotone" dataKey="total" stroke="#ec4899" fill="url(#gradTotal)" strokeWidth={2} name="Total Links" />
 <Area type="monotone" dataKey="indexed" stroke="#10b981" fill="url(#gradIndexed)" strokeWidth={2} name="Indexed" />
 </AreaChart>
 </ResponsiveContainer>
 ) : (
 <div className="h-[220px] flex items-center justify-center text-gray-500">Chưa có data</div>
 )}
 </div>

 {/* Platform Donut */}
 <div className="bg-[#16191c] border border-gray-800 rounded-xl p-4">
 <h3 className="text-sm font-semibold text-white mb-4">🎯 Platform Mix</h3>
 {data.platform_distribution && data.platform_distribution.length > 0 ? (
 <ResponsiveContainer width="100%" height={220}>
 <PieChart>
 <Pie
 data={data.platform_distribution}
 cx="50%"
 cy="50%"
 innerRadius={45}
 outerRadius={75}
 paddingAngle={2}
 dataKey="value"
 nameKey="name"
 >
 {data.platform_distribution.map((_: any, i: number) => (
 <Cell key={i} fill={COLORS[i % COLORS.length]} />
 ))}
 </Pie>
 <Tooltip
 contentStyle={{ backgroundColor: "#1A1D21", border: "1px solid #374151", borderRadius: "8px", fontSize: "12px" }}
 />
 <Legend
 iconSize={8}
 wrapperStyle={{ fontSize: "10px", color: "#9ca3af" }}
 />
 </PieChart>
 </ResponsiveContainer>
 ) : (
 <div className="h-[220px] flex items-center justify-center text-gray-500">Chưa có data</div>
 )}
 </div>
 </div>

 {/* Recent Activity Table */}
 <div className="bg-[#16191c] border border-gray-800 rounded-xl overflow-hidden">
 <h3 className="text-sm font-semibold text-white p-4 border-b border-gray-800">🕐 Hoạt động gần đây</h3>
 <div className="overflow-x-auto">
 <table className="w-full text-xs">
 <thead>
 <tr className="text-gray-500 border-b border-gray-800 bg-[#13161a]">
 <th className="p-3 text-left">Platform</th>
 <th className="p-3 text-left">Profile URL</th>
 <th className="p-3 text-left">Target</th>
 <th className="p-3 text-center">DA</th>
 <th className="p-3 text-center">Type</th>
 <th className="p-3 text-center">Index</th>
 </tr>
 </thead>
 <tbody>
 {data.recent_activity?.map((l: any, i: number) => (
 <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/30 transition-colors">
 <td className="p-3">
 <span className="font-medium text-pink-400">{l.platform_name}</span>
 </td>
 <td className="p-3 text-blue-400 truncate max-w-[200px]">
 <a href={l.profile_url} target="_blank" rel="noopener noreferrer" className="hover:underline">{l.profile_url}</a>
 </td>
 <td className="p-3 text-gray-400 truncate max-w-[120px]">{l.target_url}</td>
 <td className="p-3 text-center">
 <span className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${
 l.da_score >= 60 ? "bg-emerald-500/10 text-emerald-400"
 : l.da_score >= 30 ? "bg-amber-500/10 text-amber-400"
 : "bg-red-500/10 text-red-400"
 }`}>{l.da_score}</span>
 </td>
 <td className="p-3 text-center">
 {l.link_type === "dofollow" ? (
 <span className="text-emerald-400 text-[10px] font-bold">DoF</span>
 ) : l.link_type === "mix" ? (
 <span className="text-amber-400 text-[10px] font-bold">Mix</span>
 ) : (
 <span className="text-gray-500 text-[10px]">NoF</span>
 )}
 </td>
 <td className="p-3 text-center">
 {l.is_indexed ? (
 <span className="bg-emerald-500/20 text-emerald-400 px-2 py-0.5 rounded-full text-[10px] font-bold flex items-center gap-1 justify-center">
 <CheckCircle size={10} /> Indexed
 </span>
 ) : (
 <span className="bg-red-500/10 text-red-400 px-2 py-0.5 rounded-full text-[10px] flex items-center gap-1 justify-center">
 <AlertTriangle size={10} /> Pending
 </span>
 )}
 </td>
 </tr>
 ))}
 {(!data.recent_activity || data.recent_activity.length === 0) && (
 <tr><td colSpan={6} className="p-8 text-center text-gray-500">Chưa có hoạt động nào</td></tr>
 )}
 </tbody>
 </table>
 </div>
 </div>
 </div>
 );
}

function KPICard({ title, value, color }: { title: string; value: any; color: string }) {
 const colorMap: Record<string, string> = {
 pink: "text-pink-400", emerald: "text-emerald-400", red: "text-red-400",
 violet: "text-violet-400", amber: "text-amber-400", cyan: "text-cyan-400",
 blue: "text-blue-400", indigo: "text-indigo-400",
 };
 const borderMap: Record<string, string> = {
 pink: "border-pink-500/20", emerald: "border-emerald-500/20", red: "border-red-500/20",
 violet: "border-violet-500/20", amber: "border-amber-500/20", cyan: "border-cyan-500/20",
 };
 return (
 <div className={`bg-[#16191c] border ${borderMap[color] || "border-gray-800"} rounded-xl p-4`}>
 <p className="text-gray-500 text-[11px] mb-1 uppercase tracking-wider">{title}</p>
 <p className={`text-2xl font-bold ${colorMap[color] || "text-white"}`}>{value}</p>
 </div>
 );
}
