"use client";

import React, { useState, useEffect } from "react";
import { Loader2, TrendingUp, TrendingDown, Minus } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

export function TopPagesTab({ workspaceId }: { workspaceId: number }) {
 const [data, setData] = useState<any>(null);
 const [loading, setLoading] = useState(true);

 useEffect(() => {
 setLoading(true);
 fetch(`${API}/api/v1/social-backlinks/top-pages/${workspaceId}`)
 .then(r => r.json())
 .then(d => setData(d))
 .catch(() => {})
 .finally(() => setLoading(false));
 }, [workspaceId]);

 if (loading) return <div className="h-[300px] flex items-center justify-center"><Loader2 className="animate-spin text-pink-500" size={28} /></div>;

 const pages = data?.pages || [];

 return (
 <div className="bg-[#16191c] border border-gray-800 rounded-xl overflow-hidden">
 <div className="p-4 border-b border-gray-800">
 <h3 className="text-sm font-semibold text-white">🏆 Top Pages Nhận Social Backlinks</h3>
 <p className="text-gray-500 text-xs mt-1">Xếp hạng target URL được backlink nhiều nhất</p>
 </div>

 {pages.length === 0 ? (
 <div className="p-16 text-center text-gray-500">Chưa có dữ liệu</div>
 ) : (
 <div className="overflow-x-auto">
 <table className="w-full text-xs">
 <thead className="bg-[#13161a] text-gray-500 border-b border-gray-800">
 <tr>
 <th className="p-3 text-left w-12">#</th>
 <th className="p-3 text-left">Target URL</th>
 <th className="p-3 text-center w-28">Backlinks</th>
 <th className="p-3 text-center">DoF / NoF</th>
 <th className="p-3 text-center">Avg DA</th>
 <th className="p-3 text-center">Index Rate</th>
 <th className="p-3 text-center w-24">Delta %</th>
 </tr>
 </thead>
 <tbody>
 {pages.map((p: any, i: number) => (
 <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/30 transition-colors">
 <td className="p-3">
 <span className={`w-6 h-6 rounded-full flex items-center justify-center text-[10px] font-bold ${
 i === 0 ? "bg-amber-500/20 text-amber-400"
 : i === 1 ? "bg-gray-400/20 text-gray-300"
 : i === 2 ? "bg-orange-500/20 text-orange-400"
 : "bg-gray-800 text-gray-500"
 }`}>{i + 1}</span>
 </td>
 <td className="p-3 text-blue-400 font-medium">{p.target_url}</td>
 <td className="p-3 text-center text-white font-bold text-sm">{p.backlink_count}</td>
 
 <td className="p-3 text-center text-[10px]">
 <span className="text-emerald-400 font-bold">{p.dofollow_count || 0}</span>
 <span className="text-gray-600 mx-1">/</span>
 <span className="text-gray-400">{p.nofollow_count || 0}</span>
 </td>
 
 <td className="p-3 text-center">
 <span className="text-amber-400 font-medium">{p.avg_da || 0}</span>
 </td>
 
 <td className="p-3 text-center">
 <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
 (p.index_rate || 0) >= 80 ? 'bg-emerald-500/20 text-emerald-400' 
 : (p.index_rate || 0) >= 50 ? 'bg-amber-500/20 text-amber-400' 
 : 'bg-red-500/20 text-red-400'
 }`}>
 {p.index_rate || 0}%
 </span>
 </td>

 <td className="p-3 text-center">
 {p.delta_percentage > 0 ? (
 <span className="text-emerald-400 flex items-center justify-center gap-1 font-bold">
 <TrendingUp size={12} /> +{p.delta_percentage}%
 </span>
 ) : p.delta_percentage < 0 ? (
 <span className="text-red-400 flex items-center justify-center gap-1 font-bold">
 <TrendingDown size={12} /> {p.delta_percentage}%
 </span>
 ) : (
 <span className="text-gray-500 flex items-center justify-center gap-1">
 <Minus size={12} /> 0%
 </span>
 )}
 </td>
 </tr>
 ))}
 </tbody>
 </table>
 </div>
 )}
 </div>
 );
}
