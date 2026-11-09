"use client";

import React, { useEffect, useState } from "react";
import {
 LineChart, Line, BarChart, Bar,
 PieChart, Pie, Cell,
 XAxis, YAxis, CartesianGrid,
 Tooltip, Legend, ResponsiveContainer,
} from "recharts";
import { AlertTriangle, Tag } from "lucide-react";

export default function DashboardTab({
 data, loading, onRefresh, workspaceId
}: {
 data: any;
 loading: boolean;
 onRefresh: () => void;
 workspaceId: number;
}) {
 const [anchorData, setAnchorData] = useState<any>(null);

 useEffect(() => {
 if (!workspaceId) return;
 const API = process.env.NEXT_PUBLIC_API_URL ?? "";
 fetch(`${API}/api/v1/link-building/analytics/anchor-text?workspace_id=${workspaceId}`)
 .then(r => r.json())
 .then(setAnchorData)
 .catch(console.error);
 }, [workspaceId]);

 if (loading) return <DashboardSkeleton />;
 if (!data) return null;

 return (
 <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
 {/* ── ROW 1: Velocity + DR Distribution ── */}
 <div className="md:col-span-2 bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <div className="flex items-baseline gap-2 mb-4">
 <h3 className="text-base font-semibold text-white">Link Velocity</h3>
 <span className="text-xs text-gray-500">12 tuần gần nhất</span>
 </div>
 <VelocityChart data={data.velocity} />
 </div>

 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <div className="flex items-baseline gap-2 mb-4">
 <h3 className="text-base font-semibold text-white">DR Distribution</h3>
 </div>
 <DrDistributionChart data={data.dr_distribution} />
 </div>

 {/* ── ROW 2: Tier + Category ── */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <div className="flex items-baseline gap-2 mb-4">
 <h3 className="text-base font-semibold text-white">Chất lượng Tier</h3>
 <span className="text-xs text-gray-500">Dựa trên Domain Rating</span>
 </div>
 <TierChart data={data.tier_distribution} />
 </div>

 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5 relative overflow-hidden">
 <div className="flex items-baseline gap-2 mb-4">
 <h3 className="text-base font-semibold text-white">Phân tích Anchor Text</h3>
 </div>
 <AnchorCloud data={anchorData} />
 </div>

 {/* ── ROW 3: Top Domains + Recent ── */}
 <div className="md:col-span-2 bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <div className="flex items-baseline gap-2 mb-4">
 <h3 className="text-base font-semibold text-white">Top Referring Domains</h3>
 <span className="text-xs text-gray-500">Theo Domain Rating</span>
 </div>
 <TopDomainsTable domains={data.top_domains} />
 </div>

 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <div className="flex items-baseline gap-2 mb-4">
 <h3 className="text-base font-semibold text-white">Outreach Pipeline</h3>
 </div>
 <OutreachStats data={data.outreach} />
 </div>

 {/* ── ROW 4: Recent gained + lost ── */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <div className="flex items-baseline gap-2 mb-4">
 <h3 className="text-base font-semibold text-white">🟢 Link Mới Tuần Này</h3>
 </div>
 <RecentLinkList links={data.recent_gained} type="gained" />
 </div>

 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 <div className="flex items-baseline gap-2 mb-4">
 <h3 className="text-base font-semibold text-white">🔴 Link Mất Tuần Này</h3>
 </div>
 <RecentLinkList links={data.recent_lost} type="lost" />
 </div>
 </div>
 );
}

// ── Anchor Cloud Component ─────────────────────
function AnchorCloud({ data }: { data: any }) {
 if (!data || !data.words || data.words.length === 0) return (
 <div className="h-40 flex items-center justify-center text-gray-500 text-sm">Chưa có dữ liệu Anchor</div>
 );

 const maxVal = Math.max(...data.words.map((w: any) => w.value));

 return (
 <div className="flex flex-col h-full gap-4">
 {data.over_optimized && (
 <div className="bg-red-500/10 border border-red-500/20 text-red-400 p-3 rounded-lg text-xs flex items-start gap-2">
 <AlertTriangle size={16} className="shrink-0 mt-0.5" />
 <div>
 <strong>Cảnh báo Over-optimization!</strong> Tỷ lệ Exact Match ("{data.top_anchor}") chiếm tới {data.top_exact_match_pct}%. Nguy cơ dính phạt Google Penguin rất cao.
 </div>
 </div>
 )}
 <div className="flex flex-wrap gap-2 flex-grow overflow-y-auto content-start justify-center pr-2 py-2">
 {data.words.map((w: any, idx: number) => {
 const size = 12 + (w.value / maxVal) * 20; // 12px to 32px
 const opacity = 0.5 + (w.value / maxVal) * 0.5; // 0.5 to 1.0
 return (
 <span key={idx} style={{ fontSize: `${size}px`, opacity }} className="text-blue-400 leading-none whitespace-nowrap inline-flex items-center gap-1 bg-blue-500/5 px-2 py-1 rounded-md border border-blue-500/10 hover:bg-blue-500/20 transition-colors cursor-default">
 <Tag size={size * 0.5} className="opacity-50" /> {w.text} <span className="text-[10px] opacity-50 bg-black/30 rounded px-1">{w.value}</span>
 </span>
 );
 })}
 </div>
 </div>
 );
}

// ── Velocity Chart ─────────────────────
function VelocityChart({ data }: { data: any[] }) {
 if (!data?.length) return (
 <div className="h-40 flex items-center justify-center text-gray-500 text-sm">
 Chưa có dữ liệu velocity
 </div>
 );

 return (
 <ResponsiveContainer width="100%" height={220}>
 <LineChart data={data} margin={{ top: 5, right: 20, left: 0, bottom: 5 }}>
 <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
 <XAxis
 dataKey="date"
 tickFormatter={d => new Date(d).toLocaleDateString("vi-VN", { month: "short", day: "numeric" })}
 tick={{ fontSize: 11, fill: "#9ca3af" }}
 />
 <YAxis tick={{ fontSize: 11, fill: "#9ca3af" }} />
 <Tooltip
 contentStyle={{ background: "#1A1D21", border: "1px solid #374151", borderRadius: "8px", color: "#fff" }}
 labelFormatter={d => new Date(d).toLocaleDateString("vi-VN")}
 />
 <Legend />
 <Line type="monotone" dataKey="total" name="Tổng links" stroke="#3b82f6" strokeWidth={2} dot={false} />
 <Line type="monotone" dataKey="gained" name="Mới" stroke="#10b981" strokeWidth={1.5} dot={false} />
 <Line type="monotone" dataKey="lost" name="Mất" stroke="#ef4444" strokeWidth={1.5} dot={false} strokeDasharray="4 2" />
 </LineChart>
 </ResponsiveContainer>
 );
}

// ── DR Distribution Chart ─────────────
const DR_COLORS = ["#6b7280", "#3b82f6", "#10b981", "#f59e0b", "#f97316"];
function DrDistributionChart({ data }: { data: any }) {
 const bars = [
 { key: "0_20", label: "DR 0-20" },
 { key: "20_40", label: "DR 20-40" },
 { key: "40_60", label: "DR 40-60" },
 { key: "60_80", label: "DR 60-80" },
 { key: "80_100", label: "DR 80-100" },
 ];
 const chartData = bars.map((b, i) => ({
 name: b.label,
 count: data?.[b.key] || 0,
 fill: DR_COLORS[i],
 }));

 return (
 <ResponsiveContainer width="100%" height={200}>
 <BarChart data={chartData} margin={{ top: 5, right: 10, left: -20, bottom: 5 }}>
 <CartesianGrid strokeDasharray="3 3" stroke="#374151" vertical={false} />
 <XAxis dataKey="name" tick={{ fontSize: 10, fill: "#9ca3af" }} />
 <YAxis tick={{ fontSize: 10, fill: "#9ca3af" }} />
 <Tooltip contentStyle={{ background: "#1A1D21", border: "1px solid #374151", borderRadius: "8px", color: "#fff" }} />
 <Bar dataKey="count" name="Links" radius={[4, 4, 0, 0]}>
 {chartData.map((e, i) => (
 <Cell key={i} fill={e.fill} />
 ))}
 </Bar>
 </BarChart>
 </ResponsiveContainer>
 );
}

// ── Tier Pie Chart ─────────────────────
const TIER_CONFIG: any = {
 tier1: { label: "Tier 1 (DR 50+)", color: "#f59e0b" },
 tier2: { label: "Tier 2 (DR 20-49)", color: "#3b82f6" },
 tier3: { label: "Tier 3 (DR <20)", color: "#6b7280" },
};
function TierChart({ data }: { data: any }) {
 const pieData = Object.entries(TIER_CONFIG).map(([k, cfg]: any) => ({
 name: cfg.label,
 value: data?.[k] || 0,
 color: cfg.color,
 })).filter(d => d.value > 0);

 if (!pieData.length) return <div className="h-40 flex items-center justify-center text-gray-500 text-sm">Chưa có data</div>;

 return (
 <div className="flex items-center gap-4">
 <ResponsiveContainer width="60%" height={160}>
 <PieChart>
 <Pie
 data={pieData}
 cx="50%" cy="50%"
 innerRadius={40}
 outerRadius={70}
 dataKey="value"
 stroke="none"
 >
 {pieData.map((e, i) => (
 <Cell key={i} fill={e.color} />
 ))}
 </Pie>
 <Tooltip contentStyle={{ background: "#1A1D21", border: "1px solid #374151", borderRadius: "8px", color: "#fff" }} />
 </PieChart>
 </ResponsiveContainer>
 <div className="flex-1 flex flex-col gap-2">
 {pieData.map((d, i) => (
 <div key={i} className="flex items-center gap-2 text-sm text-gray-300">
 <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ background: d.color }} />
 <span>{d.name}</span>
 <strong className="ml-auto font-medium tabular-nums">{d.value}</strong>
 </div>
 ))}
 </div>
 </div>
 );
}

// ── Category Chart ─────────────────────
const CAT_COLORS = ["#10b981", "#3b82f6", "#f59e0b", "#f97316", "#8b5cf6", "#f472b6", "#34d399", "#9ca3af"];
const CAT_LABELS: any = {
 guest_post: "Guest Post", directory: "Directory", forum: "Forum", social: "Social",
 news: "News", sponsor: "Sponsored", resource: "Resource", other: "Other",
};
function CategoryChart({ data }: { data: any }) {
 const entries = Object.entries(data || {}).sort((a: any, b: any) => b[1] - a[1]);

 if (!entries.length) return <div className="h-40 flex items-center justify-center text-gray-500 text-sm">Chưa có data</div>;

 const total: number = entries.reduce((s: number, [, v]: any) => s + v, 0);

 return (
 <div className="flex flex-col gap-2">
 {entries.map(([k, v]: any, i) => (
 <div key={k} className="flex items-center gap-2 text-sm">
 <span className="w-20 shrink-0 text-xs text-gray-400">{CAT_LABELS[k] || k}</span>
 <div className="flex-1 h-2 bg-gray-800 rounded-full overflow-hidden">
 <div
 className="h-full rounded-full transition-all duration-500"
 style={{
 width: `${(v / total) * 100}%`,
 background: CAT_COLORS[i % CAT_COLORS.length],
 }}
 />
 </div>
 <span className="w-8 text-right text-xs text-gray-400 tabular-nums">{v}</span>
 </div>
 ))}
 </div>
 );
}

// ── Top Domains Table ──────────────────
function TopDomainsTable({ domains }: { domains: any[] }) {
 if (!domains?.length) return <div className="h-40 flex items-center justify-center text-gray-500 text-sm">Chưa có data</div>;
 return (
 <table className="w-full text-sm text-left">
 <thead>
 <tr>
 <th className="pb-2 border-b border-gray-800 text-xs font-semibold text-gray-500 uppercase">#</th>
 <th className="pb-2 border-b border-gray-800 text-xs font-semibold text-gray-500 uppercase">Domain</th>
 <th className="pb-2 border-b border-gray-800 text-xs font-semibold text-gray-500 uppercase">DR</th>
 <th className="pb-2 border-b border-gray-800 text-xs font-semibold text-gray-500 uppercase">Links</th>
 <th className="pb-2 border-b border-gray-800 text-xs font-semibold text-gray-500 uppercase">Tier</th>
 </tr>
 </thead>
 <tbody>
 {domains.map((d, i) => (
 <tr key={d.domain}>
 <td className="py-2 border-b border-gray-800/50 text-gray-500">{i + 1}</td>
 <td className="py-2 border-b border-gray-800/50">
 <a href={`https://${d.domain}`} target="_blank" rel="noopener noreferrer" className="text-blue-400 hover:underline">
 {d.domain}
 </a>
 </td>
 <td className="py-2 border-b border-gray-800/50"><DrBadge dr={d.dr} /></td>
 <td className="py-2 border-b border-gray-800/50 text-gray-300">{d.links}</td>
 <td className="py-2 border-b border-gray-800/50"><TierBadge tier={calcTierFe(d.dr)} /></td>
 </tr>
 ))}
 </tbody>
 </table>
 );
}

// ── Outreach Stats ─────────────────────
function OutreachStats({ data }: { data: any }) {
 if (!data) return null;
 return (
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
 <div className="text-center p-3 bg-gray-800/30 rounded-lg">
 <div className="text-xl font-bold text-white tabular-nums">{data.active_campaigns}</div>
 <div className="text-xs text-gray-400 mt-1">Campaigns active</div>
 </div>
 <div className="text-center p-3 bg-gray-800/30 rounded-lg">
 <div className="text-xl font-bold text-white tabular-nums">{data.total_prospects}</div>
 <div className="text-xs text-gray-400 mt-1">Prospects</div>
 </div>
 <div className="text-center p-3 bg-gray-800/30 rounded-lg">
 <div className="text-xl font-bold text-emerald-400 tabular-nums">{data.won}</div>
 <div className="text-xs text-gray-400 mt-1">Links đạt được</div>
 </div>
 <div className="text-center p-3 bg-gray-800/30 rounded-lg">
 <div className="text-xl font-bold text-white tabular-nums">{data.reply_rate}%</div>
 <div className="text-xs text-gray-400 mt-1">Reply rate</div>
 </div>
 </div>
 );
}

// ── Recent Link List ───────────────────
function RecentLinkList({ links, type }: { links: any[]; type: "gained" | "lost" }) {
 if (!links?.length) return <div className="h-40 flex items-center justify-center text-gray-500 text-sm">Không có link {type === "gained" ? "mới" : "mất"}</div>;
 return (
 <ul className="space-y-2">
 {links.map(l => (
 <li key={l.id} className="flex items-center gap-2 p-2 bg-gray-800/30 rounded-lg">
 <DrBadge dr={l.domain_rating} />
 <div className="flex-1 min-w-0 flex flex-col">
 <a href={l.source_url} target="_blank" rel="noopener noreferrer" className="text-sm font-medium text-gray-200 hover:text-blue-400 truncate">
 {l.source_domain}
 </a>
 <span className="text-xs text-gray-500 truncate">{l.anchor_text || "(no anchor)"}</span>
 </div>
 <span className="text-xs text-gray-600 shrink-0 whitespace-nowrap">
 {new Date(type === "gained" ? l.first_seen_date : l.lost_date).toLocaleDateString()}
 </span>
 </li>
 ))}
 </ul>
 );
}

// ── Skeleton ───────────────────────────
function DashboardSkeleton() {
 return (
 <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
 {[...Array(6)].map((_, i) => (
 <div key={i} className={`bg-[#1A1D21] border border-gray-800 rounded-xl p-5 ${i < 2 ? "md:col-span-2" : ""}`}>
 <div className="h-5 w-1/3 bg-gray-800 rounded mb-4 animate-pulse" />
 <div className="h-40 bg-gray-800/50 rounded animate-pulse" />
 </div>
 ))}
 </div>
 );
}

// ── Utils ──────────────────────────────
function calcTierFe(dr: number) {
 if (dr >= 50) return 1;
 if (dr >= 20) return 2;
 return 3;
}
function DrBadge({ dr }: { dr: number }) {
 const color = dr >= 60 ? "#f59e0b" : dr >= 40 ? "#10b981" : dr >= 20 ? "#3b82f6" : "#6b7280";
 const bg = dr >= 60 ? "bg-amber-500/10" : dr >= 40 ? "bg-emerald-500/10" : dr >= 20 ? "bg-blue-500/10" : "bg-gray-500/10";
 const border = dr >= 60 ? "border-amber-500/30" : dr >= 40 ? "border-emerald-500/30" : dr >= 20 ? "border-blue-500/30" : "border-gray-500/30";
 const text = dr >= 60 ? "text-amber-500" : dr >= 40 ? "text-emerald-500" : dr >= 20 ? "text-blue-500" : "text-gray-400";
 return (
 <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-bold border ${bg} ${border} ${text}`}>
 DR {dr}
 </span>
 );
}
function TierBadge({ tier }: { tier: number }) {
 const cfg: any = {
 1: { label: "T1", color: "text-amber-500" },
 2: { label: "T2", color: "text-blue-500" },
 3: { label: "T3", color: "text-gray-400" },
 }[tier] || {};
 return <span className={`text-xs font-bold ${cfg.color}`}>{cfg.label}</span>;
}
