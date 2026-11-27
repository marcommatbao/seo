"use client";
import React, { useState, useEffect } from "react";
import {
 Loader2, Network, ChevronDown, ChevronRight,
 Crown, FileText, AlertTriangle, Layers,
 BarChart3, Target,
} from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

interface TopicalHub {
 id: string;
 label: string;
 type: "hub";
 item_count: number;
 children: TopicalNode[];
}

interface TopicalNode {
 id: string;
 label: string;
 type: "pillar" | "supporting";
 status: string;
 status_label: string;
 status_color: string;
 keyword: string;
 word_count: number;
 content_type: string;
 item_id?: number;
 children?: TopicalNode[];
}

interface TopicalMapData {
 hubs: TopicalHub[];
 stats: {
 total_items: number;
 total_hubs: number;
 published: number;
 coverage_pct: number;
 total_words: number;
 avg_words: number;
 content_types_count: number;
 funnel_coverage: string[];
 };
 gaps: string[];
}

export default function TopicalMapTab({ workspaceId, planId }: { workspaceId: number; planId?: number }) {
 const [data, setData] = useState<TopicalMapData | null>(null);
 const [loading, setLoading] = useState(false);

 useEffect(() => {
 if (!workspaceId) return;
 setLoading(true);
 const params = new URLSearchParams({ workspace_id: String(workspaceId) });
 if (planId) params.append("plan_id", String(planId));

 fetch(`${API}/api/v1/content-planner/topical-map?${params}`)
 .then(r => r.json())
 .then(d => setData(d))
 .catch(e => console.error("Topical map error:", e))
 .finally(() => setLoading(false));
 }, [workspaceId, planId]);

 if (loading) {
 return (
 <div className="flex items-center justify-center py-20">
 <Loader2 size={24} className="animate-spin text-violet-400" />
 <span className="ml-3 text-gray-400 text-sm">Đang tạo Topical Map...</span>
 </div>
 );
 }

 if (!data || !data.hubs?.length) {
 return (
 <div className="text-center py-16">
 <Network size={48} className="text-gray-700 mx-auto mb-4" />
 <p className="text-gray-500 text-sm">Chưa có nội dung. Tạo Content Items để xem Topical Authority Map.</p>
 </div>
 );
 }

 return (
 <div className="space-y-6 animate-fade-in">
 {/* Stats bar */}
 <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
 <StatBox icon={<Layers size={14} />} label="Hubs" value={data.stats.total_hubs} color="violet" />
 <StatBox icon={<FileText size={14} />} label="Bài viết" value={data.stats.total_items} color="fuchsia" />
 <StatBox icon={<Target size={14} />} label="Published" value={data.stats.published} color="emerald" />
 <StatBox icon={<BarChart3 size={14} />} label="Coverage" value={`${data.stats.coverage_pct}%`} color="cyan" />
 <StatBox icon={<Crown size={14} />} label="Total Words" value={data.stats.total_words.toLocaleString()} color="amber" />
 </div>

 {/* Gap warnings */}
 {data.gaps.length > 0 && (
 <div className="bg-amber-500/5 border border-amber-500/20 rounded-xl p-4">
 <h4 className="text-amber-400 text-xs font-bold uppercase tracking-wider flex items-center gap-1.5 mb-3">
 <AlertTriangle size={14} /> Content Gaps ({data.gaps.length})
 </h4>
 <div className="space-y-1.5">
 {data.gaps.map((gap, i) => (
 <p key={i} className="text-xs text-gray-300 flex items-start gap-2">
 <span className="text-amber-400 mt-0.5">•</span>
 {gap}
 </p>
 ))}
 </div>
 </div>
 )}

 {/* Visual Map */}
 <div className="space-y-4">
 {data.hubs.map(hub => (
 <HubNode key={hub.id} hub={hub} />
 ))}
 </div>
 </div>
 );
}

// ── Hub Node ──────────────────────────────

function HubNode({ hub }: { hub: TopicalHub }) {
 const [expanded, setExpanded] = useState(true);

 return (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 {/* Hub header */}
 <button
 onClick={() => setExpanded(!expanded)}
 className="w-full p-4 flex items-center justify-between hover:bg-gray-800/30 transition-colors"
 >
 <div className="flex items-center gap-3">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-violet-500/20 to-fuchsia-500/20 border border-violet-500/30 flex items-center justify-center">
 <Network size={18} className="text-violet-400" />
 </div>
 <div className="text-left">
 <h3 className="text-white font-bold text-sm">{hub.label}</h3>
 <p className="text-gray-500 text-[10px] mt-0.5">{hub.item_count} bài · Hub</p>
 </div>
 </div>
 <div className="flex items-center gap-2">
 <span className="text-[10px] text-gray-600">{hub.item_count} items</span>
 {expanded ? <ChevronDown size={16} className="text-gray-500" /> : <ChevronRight size={16} className="text-gray-500" />}
 </div>
 </button>

 {/* Tree structure */}
 {expanded && hub.children.length > 0 && (
 <div className="px-4 pb-4">
 <div className="border-l-2 border-violet-500/30 ml-5 pl-6 space-y-2">
 {hub.children.map(node => (
 <TreeNode key={node.id} node={node} depth={0} />
 ))}
 </div>
 </div>
 )}
 </div>
 );
}

// ── Tree Node ──────────────────────────────

function TreeNode({ node, depth }: { node: TopicalNode; depth: number }) {
 const [expanded, setExpanded] = useState(depth === 0);
 const isPillar = node.type === "pillar";
 const hasChildren = node.children && node.children.length > 0;

 return (
 <div>
 <div
 className={`flex items-center gap-2.5 p-2.5 rounded-lg transition-all group ${
 isPillar
 ? "bg-amber-500/5 border border-amber-500/20 hover:border-amber-500/40"
 : "hover:bg-white/[0.02] border border-transparent hover:border-gray-800"
 }`}
 >
 {/* Expand toggle */}
 {hasChildren ? (
 <button onClick={() => setExpanded(!expanded)} className="text-gray-500 hover:text-white shrink-0">
 {expanded ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
 </button>
 ) : (
 <span className="w-3 shrink-0" />
 )}

 {/* Type badge */}
 {isPillar ? (
 <Crown size={14} className="text-amber-400 shrink-0" />
 ) : (
 <FileText size={14} className="text-gray-500 shrink-0" />
 )}

 {/* Content */}
 <div className="flex-1 min-w-0">
 <p className={`text-xs font-medium truncate ${isPillar ? "text-white" : "text-gray-300"}`}>
 {node.label}
 </p>
 <div className="flex items-center gap-2 mt-0.5">
 {node.keyword && (
 <span className="text-[9px] text-violet-400 bg-violet-500/10 px-1.5 py-0.5 rounded">
 {node.keyword}
 </span>
 )}
 {node.content_type && (
 <span className="text-[9px] text-gray-500">{node.content_type}</span>
 )}
 {node.word_count > 0 && (
 <span className="text-[9px] text-gray-600">~{node.word_count.toLocaleString()}w</span>
 )}
 </div>
 </div>

 {/* Status */}
 <span
 className="text-[9px] px-2 py-0.5 rounded-full font-medium border shrink-0"
 style={{
 color: node.status_color,
 borderColor: node.status_color + "40",
 backgroundColor: node.status_color + "15",
 }}
 >
 {node.status_label || node.status}
 </span>
 </div>

 {/* Children */}
 {expanded && hasChildren && (
 <div className="border-l-2 border-gray-800 ml-4 pl-4 mt-1 space-y-1">
 {node.children!.map(child => (
 <TreeNode key={child.id} node={child} depth={depth + 1} />
 ))}
 </div>
 )}
 </div>
 );
}

// ── Stat Box ──────────────────────────────

function StatBox({ icon, label, value, color }: { icon: React.ReactNode; label: string; value: string | number; color: string }) {
 const colorMap: Record<string, string> = {
 violet: "text-violet-400 bg-violet-500/10 border-violet-500/20",
 fuchsia: "text-fuchsia-400 bg-fuchsia-500/10 border-fuchsia-500/20",
 amber: "text-amber-400 bg-amber-500/10 border-amber-500/20",
 cyan: "text-cyan-400 bg-cyan-500/10 border-cyan-500/20",
 emerald: "text-emerald-400 bg-emerald-500/10 border-emerald-500/20",
 };
 const c = colorMap[color] || colorMap.violet;

 return (
 <div className={`rounded-xl p-3 border ${c}`}>
 <div className="flex items-center gap-1.5 mb-1 opacity-70">{icon}<span className="text-[10px] uppercase tracking-wider font-medium">{label}</span></div>
 <p className="text-lg font-bold text-white">{value}</p>
 </div>
 );
}
