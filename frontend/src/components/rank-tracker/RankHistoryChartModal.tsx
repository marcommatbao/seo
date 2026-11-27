"use client";
import React, { useState, useEffect } from "react";
import { Loader2, X, AlertTriangle } from "lucide-react";
import {
 LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid
} from "recharts";
import { CHART } from "@/components/dashboard/tokens";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

interface Props {
 keywordId: number;
 keywordName: string;
 onClose: () => void;
}

export function RankHistoryChartModal({ keywordId, keywordName, onClose }: Props) {
 const [data, setData] = useState<any[]>([]);
 const [loading, setLoading] = useState(true);
 const [days, setDays] = useState(30);

 useEffect(() => {
 let active = true;
 const fetchHistory = async () => {
 setLoading(true);
 try {
 const res = await fetch(`${API}/api/v1/rank-tracker/history/${keywordId}?days=${days}`);
 if (!res.ok) throw new Error("Fetch failed");
 const json = await res.json();
 if (active) {
 const mapped = (json.history || []).map((item: any) => ({
 date: item.date,
 position: item.position || 101, // 101 means >100
 })).sort((a: any, b: any) => new Date(a.date).getTime() - new Date(b.date).getTime());
 setData(mapped);
 }
 } catch (err) {
 console.error(err);
 } finally {
 if (active) setLoading(false);
 }
 };
 fetchHistory();
 return () => { active = false; };
 }, [keywordId, days]);

 return (
 <div className="fixed inset-0 bg-black/60 z-[100] flex items-center justify-center p-4">
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl shadow-2xl w-full max-w-3xl overflow-hidden mt-10">
 {/* Header */}
 <div className="flex justify-between items-center p-4 border-b border-gray-800 bg-[#111315]">
 <div>
 <h3 className="font-bold text-white text-base">Rank History: <span className="text-violet-400">{keywordName}</span></h3>
 </div>
 <button onClick={onClose} className="p-1.5 text-gray-400 hover:text-white rounded-lg hover:bg-gray-800 transition-colors">
 <X size={18} />
 </button>
 </div>

 {/* Content */}
 <div className="p-5">
 {/* Controls */}
 <div className="flex gap-2 mb-6">
 {[30, 60, 90].map((d) => (
 <button
 key={d}
 onClick={() => setDays(d)}
 className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all ${
 days === d
 ? "bg-violet-500/20 text-violet-400 border border-violet-500/30"
 : "bg-[#111315] text-gray-400 border border-gray-800 hover:border-gray-600"
 }`}
 >
 {d} Days
 </button>
 ))}
 </div>

 {/* Chart Area */}
 <div className="h-[300px] relative bg-[#111315] rounded-lg border border-gray-800 p-4 pt-8 pr-8">
 {loading ? (
 <div className="absolute inset-0 flex items-center justify-center">
 <Loader2 size={24} className="text-violet-500 animate-spin" />
 </div>
 ) : data.length < 2 ? (
 <div className="absolute inset-0 flex flex-col items-center justify-center text-gray-500">
 <AlertTriangle size={32} className="mb-2 opacity-50 text-amber-500" />
 <p>Not enough data points to draw a chart yet.</p>
 </div>
 ) : (
 <ResponsiveContainer width="100%" height="100%">
 <LineChart data={data} margin={{ top: 5, right: 10, left: -20, bottom: 0 }}>
 <CartesianGrid strokeDasharray="3 3" stroke={CHART.grid} vertical={false} />
 <XAxis
 dataKey="date"
 stroke={CHART.axis}
 fontSize={11}
 tickFormatter={(v) => v.substring(5)}
 tickMargin={10}
 />
 <YAxis
 reversed={true}
 domain={[1, 100]}
 stroke={CHART.axis}
 fontSize={11}
 tickFormatter={(v) => (v > 100 ? '>100' : v)}
 />
 <Tooltip
 contentStyle={{ backgroundColor: CHART.tooltipBg, borderColor: CHART.tooltipBorder, borderRadius: '8px' }}
 itemStyle={{ color: CHART.top3 }}
 labelStyle={{ color: '#CBD5E0' }}
 formatter={(value: any) => [value > 100 ? 'Not in Top 100' : value, "Position"]}
 />
 <Line
 type="monotone"
 dataKey="position"
 stroke={CHART.top3}
 strokeWidth={2}
 dot={{ fill: CHART.tooltipBg, stroke: CHART.top3, strokeWidth: 2, r: 4 }}
 activeDot={{ r: 6, fill: CHART.top3 }}
 />
 </LineChart>
 </ResponsiveContainer>
 )}
 </div>
 </div>
 </div>
 </div>
 );
}
