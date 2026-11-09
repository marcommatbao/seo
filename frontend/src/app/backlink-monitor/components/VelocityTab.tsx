"use client";

import React, { useState, useEffect } from "react";
import {
 TrendingUp, TrendingDown, AlertTriangle, Shield, Loader2,
 BarChart3, Activity, Zap, RefreshCw
} from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

type SnapshotRecord = {
 id: number;
 date: string;
 total: number;
 domains: number;
 dofollow: number;
 nofollow: number;
 gained: number;
 lost: number;
 net: number;
 avg_dr: number;
 tier1: number;
 tier2: number;
 tier3: number;
 risk: string;
};

type BackendResponse = {
 history: SnapshotRecord[];
 total_snapshots: number;
};

export function VelocityTab({ workspaceId }: { workspaceId: number }) {
 const [history, setHistory] = useState<SnapshotRecord[]>([]);
 const [loading, setLoading] = useState(true);
 const [snapping, setSnapping] = useState(false);

 const fetchData = () => {
 if (!workspaceId) return;
 setLoading(true);
 fetch(`${API}/api/v1/link-building/velocity?workspace_id=${workspaceId}`)
 .then(r => r.json())
 .then((d: BackendResponse) => {
 setHistory(Array.isArray(d.history) ? d.history : []);
 })
 .catch(() => setHistory([]))
 .finally(() => setLoading(false));
 };

 useEffect(() => { fetchData(); }, [workspaceId]);

 const takeSnapshot = () => {
 setSnapping(true);
 fetch(`${API}/api/v1/link-building/velocity/snapshot?workspace_id=${workspaceId}`, { method: "POST" })
 .then(() => fetchData())
 .catch(() => {})
 .finally(() => setSnapping(false));
 };

 if (loading) return (
 <div className="p-10 flex items-center justify-center gap-2 text-gray-500">
 <Loader2 className="animate-spin" size={20} /> Đang tải dữ liệu velocity...
 </div>
 );

 if (history.length === 0) return (
 <div className="p-10 text-center">
 <Activity size={40} className="mx-auto mb-3 text-gray-600 opacity-40" />
 <p className="text-gray-400 text-sm mb-1">Chưa có dữ liệu Velocity</p>
 <p className="text-gray-600 text-xs mb-4">
 Nhấn nút bên dưới để tạo snapshot đầu tiên. Mỗi snapshot ghi nhận số backlink mới/mất trong 7 ngày qua.
 <br />Sau nhiều tuần, biểu đồ velocity sẽ giúp bạn theo dõi xu hướng backlink.
 </p>
 <button
 onClick={takeSnapshot}
 disabled={snapping}
 className="inline-flex items-center gap-2 px-5 py-2.5 bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium rounded-lg transition disabled:opacity-50"
 >
 {snapping ? <Loader2 size={16} className="animate-spin" /> : <Zap size={16} />}
 Tạo Snapshot Ngay
 </button>
 </div>
 );

 // Compute summary from history
 const latest = history[history.length - 1];
 const totalGained = history.reduce((s, h) => s + h.gained, 0);
 const totalLost = history.reduce((s, h) => s + h.lost, 0);
 const avgPerWeek = history.length > 0 ? Math.round(totalGained / history.length) : 0;
 const velocityPerDay = latest ? (latest.gained / 7).toFixed(1) : "0";
 const riskLevel = latest?.risk || "safe";
 const spamAlerts = 0; // Backend doesn't track spam yet

 const riskColor = riskLevel === "danger" ? "red" : riskLevel === "warning" ? "amber" : "emerald";
 const maxGained = Math.max(...history.map(h => h.gained), 1);

 return (
 <div className="p-5">
 {/* Snapshot Button */}
 <div className="flex justify-end mb-3">
 <button
 onClick={takeSnapshot}
 disabled={snapping}
 className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-indigo-600/20 border border-indigo-500/30 hover:bg-indigo-600/30 text-indigo-400 text-xs font-medium rounded-lg transition disabled:opacity-50"
 >
 {snapping ? <Loader2 size={12} className="animate-spin" /> : <RefreshCw size={12} />}
 Tạo Snapshot
 </button>
 </div>

 {/* Summary Cards */}
 <div className="grid grid-cols-2 md:grid-cols-6 gap-3 mb-6">
 <SumCard label="Avg Links/Week" value={avgPerWeek} color="blue" />
 <SumCard label="Current Velocity" value={`${velocityPerDay}/day`} color="indigo" />
 <div className={`bg-gradient-to-br from-${riskColor}-500/20 to-${riskColor}-600/5 border border-${riskColor}-500/30 rounded-xl p-4 text-center`}>
 <Shield size={18} className={`mx-auto mb-1.5 text-${riskColor}-400`} />
 <p className={`text-lg font-bold text-${riskColor}-400 uppercase`}>{riskLevel}</p>
 <p className="text-gray-500 text-[10px] mt-0.5 uppercase tracking-wider">Risk Level</p>
 </div>
 <SumCard label="Gained Total" value={totalGained} color="emerald" />
 <SumCard label="Lost Total" value={totalLost} color="red" />
 <SumCard label="Snapshots" value={history.length} color="gray" />
 </div>

 {/* Bar Chart */}
 <div className="bg-[#111315] border border-gray-800 rounded-xl p-5">
 <h3 className="text-white text-sm font-bold mb-4 flex items-center gap-2">
 <BarChart3 size={16} className="text-indigo-400" /> Link Velocity — {history.length} Snapshots
 </h3>
 <div className="flex items-end gap-2" style={{ height: 200 }}>
 {history.map((h, i) => {
 const barH = Math.max(4, (h.gained / maxGained) * 180);
 const lostH = Math.max(0, (h.lost / maxGained) * 180);
 const riskBg = h.risk === "danger" ? "bg-red-500" : h.risk === "warning" ? "bg-amber-500" : "bg-emerald-500";
 return (
 <div key={i} className="flex-1 flex flex-col items-center gap-1 group relative">
 {/* Tooltip */}
 <div className="absolute bottom-full mb-2 hidden group-hover:block z-10 bg-[#1A1D21] border border-gray-700 rounded-lg p-3 text-xs min-w-[160px] shadow-xl">
 <p className="text-white font-bold mb-1">{h.date}</p>
 <p className="text-emerald-400">Gained: {h.gained} (DoF: {h.dofollow} | NoF: {h.nofollow})</p>
 <p className="text-red-400">Lost: {h.lost}</p>
 <p className="text-gray-400">Net: {h.net} | DR avg: {h.avg_dr}</p>
 <p className="text-blue-400">Total: {h.total} | Domains: {h.domains}</p>
 <p className={`font-bold mt-1 text-${h.risk === "danger" ? "red" : h.risk === "warning" ? "amber" : "emerald"}-400`}>
 Risk: {h.risk || "safe"}
 </p>
 </div>
 {/* Bar */}
 <div className="w-full flex flex-col items-center gap-0.5">
 <div className={`w-full rounded-t ${riskBg} transition-all duration-500`}
 style={{ height: barH, opacity: 0.85 }} />
 {h.lost > 0 && (
 <div className="w-full rounded-b bg-red-500/50"
 style={{ height: lostH }} />
 )}
 </div>
 <span className="text-[9px] text-gray-500 mt-1">{h.date?.slice(5) || `#${i+1}`}</span>
 </div>
 );
 })}
 </div>
 {/* Legend */}
 <div className="flex gap-4 mt-4 text-[10px] text-gray-500 justify-center">
 <span className="flex items-center gap-1"><span className="w-2 h-2 rounded bg-emerald-500" /> Safe</span>
 <span className="flex items-center gap-1"><span className="w-2 h-2 rounded bg-amber-500" /> Warning</span>
 <span className="flex items-center gap-1"><span className="w-2 h-2 rounded bg-red-500" /> Danger</span>
 <span className="flex items-center gap-1"><span className="w-2 h-2 rounded bg-red-500/50" /> Lost</span>
 </div>
 </div>

 {/* Table */}
 <div className="mt-5 bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 <table className="w-full text-xs">
 <thead>
 <tr className="text-gray-500 border-b border-gray-800 bg-black/20">
 <th className="p-3 text-left">Date</th>
 <th className="p-3 text-center">Total</th>
 <th className="p-3 text-center">Domains</th>
 <th className="p-3 text-center">Gained</th>
 <th className="p-3 text-center">DoF</th>
 <th className="p-3 text-center">NoF</th>
 <th className="p-3 text-center">Lost</th>
 <th className="p-3 text-center">Net</th>
 <th className="p-3 text-center">Avg DR</th>
 <th className="p-3 text-center">Risk</th>
 </tr>
 </thead>
 <tbody>
 {history.map((h, i) => (
 <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/20">
 <td className="p-3 text-white font-bold">{h.date}</td>
 <td className="p-3 text-center text-gray-300">{h.total}</td>
 <td className="p-3 text-center text-blue-400">{h.domains}</td>
 <td className="p-3 text-center text-emerald-400 font-bold">{h.gained}</td>
 <td className="p-3 text-center text-blue-400">{h.dofollow}</td>
 <td className="p-3 text-center text-gray-500">{h.nofollow}</td>
 <td className="p-3 text-center text-red-400">{h.lost}</td>
 <td className="p-3 text-center text-white font-bold">{h.net}</td>
 <td className="p-3 text-center text-indigo-400">{h.avg_dr}</td>
 <td className="p-3 text-center">
 <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
 h.risk === "danger" ? "bg-red-500/10 text-red-400" :
 h.risk === "warning" ? "bg-amber-500/10 text-amber-400" :
 "bg-emerald-500/10 text-emerald-400"
 }`}>{h.risk || "safe"}</span>
 </td>
 </tr>
 ))}
 </tbody>
 </table>
 </div>
 </div>
 );
}

function SumCard({ label, value, color }: { label: string; value: string | number; color: string }) {
 const cls: Record<string, string> = {
 blue: "from-blue-500/20 to-blue-600/5 border-blue-500/30 text-blue-400",
 indigo: "from-indigo-500/20 to-indigo-600/5 border-indigo-500/30 text-indigo-400",
 emerald: "from-emerald-500/20 to-emerald-600/5 border-emerald-500/30 text-emerald-400",
 red: "from-red-500/20 to-red-600/5 border-red-500/30 text-red-400",
 gray: "from-gray-500/20 to-gray-600/5 border-gray-500/30 text-gray-400",
 };
 return (
 <div className={`bg-gradient-to-br ${cls[color] || cls.gray} border rounded-xl p-4 text-center`}>
 <p className="text-lg font-bold">{value}</p>
 <p className="text-gray-500 text-[10px] mt-0.5 uppercase tracking-wider">{label}</p>
 </div>
 );
}
