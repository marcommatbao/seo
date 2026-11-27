"use client";

import React, { useState, useEffect, useCallback } from "react";
import { toast } from "sonner";
import { Search, Plus, Settings, Loader2, Mail, ArrowRight, ExternalLink, Globe } from "lucide-react";
import CampaignModal from "./CampaignModal";
import ProspectModal from "./ProspectModal";
import EmailComposer from "./EmailComposer";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

const STATUS_ORDER = [
 { key: "new", label: "Mới", color: "#6b7280", tw: "gray" },
 { key: "researching", label: "Research", color: "#8b5cf6", tw: "violet" },
 { key: "contacted", label: "Đã liên hệ", color: "#3b82f6", tw: "blue" },
 { key: "followed_up", label: "Follow-up", color: "#60a5fa", tw: "sky" },
 { key: "replied", label: "Đã reply", color: "#f59e0b", tw: "amber" },
 { key: "negotiating", label: "Đàm phán", color: "#f97316", tw: "orange" },
 { key: "won", label: "✅ Thành công", color: "#4ade80", tw: "emerald" },
 { key: "lost", label: "❌ Thất bại", color: "#ef4444", tw: "red" },
];

export default function OutreachTab({ workspaceId }: { workspaceId: number }) {
 const [campaigns, setCampaigns] = useState<any[]>([]);
 const [activeCampaign, setActiveCampaign] = useState<any>(null);
 const [prospects, setProspects] = useState<any[]>([]);
 const [funnel, setFunnel] = useState<any>({});
 const [winRate, setWinRate] = useState(0);
 const [loading, setLoading] = useState(false);
 const [view, setView] = useState<"table" | "kanban">("table");

 // Modals
 const [showCampaignModal, setShowCampaignModal] = useState(false);
 const [editCampaign, setEditCampaign] = useState<any>(null);
 const [showProspect, setShowProspect] = useState(false);
 const [editProspect, setEditProspect] = useState<any>(null);
 const [showEmail, setShowEmail] = useState(false);
 const [emailProspect, setEmailProspect] = useState<any>(null);

 // Filters
 const [statusFilter, setStatusFilter] = useState("");
 const [search, setSearch] = useState("");

 // Fetch campaigns
 const fetchCampaigns = useCallback(async () => {
 try {
 const res = await fetch(`${API}/api/v1/link-building/outreach/campaigns?workspace_id=${workspaceId}`);
 if (res.ok) {
 const data = await res.json();
 const list = data.campaigns || [];
 setCampaigns(list);
 if (list.length && !activeCampaign) setActiveCampaign(list[0]);
 }
 } catch { /* ignore */ }
 }, [workspaceId]);

 useEffect(() => { fetchCampaigns(); }, [fetchCampaigns]);

 // Fetch prospects when campaign changes
 const fetchProspects = useCallback(async () => {
 if (!activeCampaign) return;
 setLoading(true);
 try {
 const params = new URLSearchParams({ workspace_id: workspaceId.toString() });
 if (statusFilter) params.set("status", statusFilter);
 if (search) params.set("search", search);
 const res = await fetch(`${API}/api/v1/link-building/outreach/campaigns/${activeCampaign.id}/prospects?${params.toString()}`);
 if (res.ok) {
 const data = await res.json();
 setProspects(data.prospects || []);
 setFunnel(data.funnel || {});
 setWinRate(data.win_rate || 0);
 }
 } catch { /* ignore */ }
 finally { setLoading(false); }
 }, [activeCampaign, workspaceId, statusFilter, search]);

 useEffect(() => { fetchProspects(); }, [fetchProspects]);

 // Quick status update
 const handleStatusChange = async (prospectId: number, newStatus: string) => {
 try {
 await fetch(`${API}/api/v1/link-building/outreach/prospects/${prospectId}/status?workspace_id=${workspaceId}`, {
 method: "PATCH", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ status: newStatus }),
 });
 toast.success(STATUS_ORDER.find(s => s.key === newStatus)?.label || "Đã cập nhật");
 fetchProspects();
 } catch { toast.error("Lỗi cập nhật"); }
 };

 const handleEmail = (prospect: any) => { setEmailProspect(prospect); setShowEmail(true); };

 return (
 <div className="grid grid-cols-1 lg:grid-cols-[240px_1fr] gap-4 min-h-[600px]">
 {/* ── LEFT: CAMPAIGNS SIDEBAR ── */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3 flex flex-col gap-2 h-fit lg:sticky lg:top-4">
 <div className="flex items-center justify-between px-1 py-2">
 <span className="text-[10px] font-bold text-gray-500 uppercase tracking-widest">Campaigns</span>
 <button onClick={() => { setEditCampaign(null); setShowCampaignModal(true); }}
 className="w-6 h-6 rounded-md bg-blue-500/10 text-blue-400 hover:bg-blue-500/20 flex items-center justify-center transition-colors">
 <Plus size={14} />
 </button>
 </div>

 <div className="space-y-1">
 {campaigns.map(c => {
 const isActive = activeCampaign?.id === c.id;
 const progressPct = Math.min((c.won_count || 0) / Math.max(c.target_links || 1, 1) * 100, 100);
 return (
 <div key={c.id} onClick={() => setActiveCampaign(c)}
 className={`p-3 rounded-lg cursor-pointer transition-all relative group ${isActive ? "bg-blue-500/10 border border-blue-500/20" : "border border-transparent hover:bg-gray-800/50"}`}>
 <div className="text-sm font-semibold text-gray-200 truncate pr-6">{c.name}</div>
 <div className="flex gap-2 text-[10px] text-gray-500 mt-1">
 <span className="text-emerald-400 font-bold">{c.won_count || 0} won</span>
 <span>{c.total_prospects || 0} prospects</span>
 </div>
 <div className="h-1 bg-gray-800 rounded-full overflow-hidden mt-2">
 <div className="h-full bg-blue-500 rounded-full transition-all duration-500" style={{ width: `${progressPct}%` }} />
 </div>
 <div className="text-[10px] text-gray-500 mt-1">{c.won_count || 0}/{c.target_links || 0} links</div>
 <button onClick={e => { e.stopPropagation(); setEditCampaign(c); setShowCampaignModal(true); }}
 className="absolute top-2 right-2 w-5 h-5 rounded text-gray-500 hover:text-white hover:bg-gray-700 flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity text-xs">
 <Settings size={12} />
 </button>
 </div>
 );
 })}

 {campaigns.length === 0 && (
 <div className="py-8 text-center text-sm text-gray-500 flex flex-col items-center gap-3">
 <p>Chưa có campaign</p>
 <button onClick={() => { setEditCampaign(null); setShowCampaignModal(true); }}
 className="px-3 py-1.5 bg-blue-600 text-white rounded-lg text-xs font-bold hover:bg-blue-500 transition-colors">
 Tạo campaign đầu tiên
 </button>
 </div>
 )}
 </div>
 </div>

 {/* ── RIGHT: PROSPECTS ── */}
 <div className="flex flex-col gap-4">
 {activeCampaign ? (<>
 {/* Campaign header */}
 <div className="flex items-center justify-between flex-wrap gap-3">
 <div>
 <h2 className="text-lg font-bold text-white">{activeCampaign.name}</h2>
 <span className="text-xs text-gray-500">
 {activeCampaign.goal} · Reply rate: <strong className="text-gray-300">{Math.round((activeCampaign.replied_count || 0) / Math.max(activeCampaign.contacted_count || 1, 1) * 100)}%</strong> · Win rate: <strong className="text-emerald-400">{winRate}%</strong>
 </span>
 </div>
 <div className="flex items-center gap-2">
 {/* View toggle */}
 <div className="flex border border-gray-700 rounded-lg overflow-hidden">
 <button onClick={() => setView("table")} className={`px-3 py-1.5 text-sm transition-colors ${view === "table" ? "bg-blue-500/15 text-blue-400" : "text-gray-500 hover:text-gray-300"}`}>☰</button>
 <button onClick={() => setView("kanban")} className={`px-3 py-1.5 text-sm transition-colors ${view === "kanban" ? "bg-blue-500/15 text-blue-400" : "text-gray-500 hover:text-gray-300"}`}>⊞</button>
 </div>
 <button onClick={() => { setEditProspect(null); setShowProspect(true); }}
 className="px-3 py-1.5 bg-blue-600 text-white rounded-lg text-xs font-bold hover:bg-blue-500 transition-colors flex items-center gap-1.5">
 <Plus size={12} /> Thêm prospect
 </button>
 </div>
 </div>

 {/* Funnel bar */}
 <FunnelBar funnel={funnel} active={statusFilter} onFilter={setStatusFilter} />

 {/* Search */}
 <div className="flex items-center gap-3">
 <div className="relative">
 <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" />
 <input type="text" placeholder="Tìm domain, contact..." value={search} onChange={e => setSearch(e.target.value)}
 className="bg-[#111315] border border-gray-800 rounded-lg pl-9 pr-3 py-2 text-sm text-white w-56 focus:outline-none focus:border-blue-500 transition-colors" />
 </div>
 <span className="text-xs text-gray-500 font-medium">{prospects.length} prospects</span>
 </div>

 {/* Content */}
 {loading ? (
 <div className="flex items-center justify-center py-16 text-gray-500 text-sm gap-2"><Loader2 size={16} className="animate-spin" /> Đang tải...</div>
 ) : view === "table" ? (
 <ProspectTable prospects={prospects} onStatusChange={handleStatusChange} onEdit={(p: any) => { setEditProspect(p); setShowProspect(true); }} onEmail={handleEmail} />
 ) : (
 <ProspectKanban prospects={prospects} onStatusChange={handleStatusChange} onEdit={(p: any) => { setEditProspect(p); setShowProspect(true); }} onEmail={handleEmail} />
 )}
 </>) : (
 <div className="flex flex-col items-center justify-center py-20 text-gray-500 gap-3">
 <div className="text-4xl opacity-50">📨</div>
 <p>Chọn hoặc tạo campaign để bắt đầu</p>
 </div>
 )}
 </div>

 {/* ── MODALS ── */}
 {showCampaignModal && (
 <CampaignModal campaign={editCampaign} workspaceId={workspaceId}
 onSave={() => { setShowCampaignModal(false); fetchCampaigns(); }}
 onClose={() => setShowCampaignModal(false)} />
 )}
 {showProspect && (
 <ProspectModal prospect={editProspect} campaign={activeCampaign} workspaceId={workspaceId}
 onSave={() => { setShowProspect(false); setEditProspect(null); fetchProspects(); }}
 onClose={() => { setShowProspect(false); setEditProspect(null); }} />
 )}
 {showEmail && emailProspect && (
 <EmailComposer prospect={emailProspect} campaign={activeCampaign} workspaceId={workspaceId}
 onSent={() => { setShowEmail(false); setEmailProspect(null); fetchProspects(); }}
 onClose={() => { setShowEmail(false); setEmailProspect(null); }} />
 )}
 </div>
 );
}


// ── Funnel Bar ─────────────────────────
function FunnelBar({ funnel, active, onFilter }: { funnel: any; active: string; onFilter: (s: string) => void }) {
 const total = Object.values(funnel).reduce((s: number, v: any) => s + v, 0);

 return (
 <div className="flex gap-1 overflow-x-auto py-1">
 <button onClick={() => onFilter("")}
 className={`flex flex-col items-center px-3 py-2 border rounded-lg cursor-pointer whitespace-nowrap min-w-[64px] transition-all shrink-0 ${active === "" ? "bg-gray-800/50 border-gray-600 font-semibold" : "border-gray-800 bg-[#1A1D21] hover:bg-gray-800/30"}`}>
 <span className="text-base font-bold tabular-nums text-white">{total}</span>
 <span className="text-[10px] text-gray-400">Tất cả</span>
 </button>
 {STATUS_ORDER.map(s => {
 const count = funnel[s.key] || 0;
 const isActive = active === s.key;
 return (
 <button key={s.key} onClick={() => onFilter(active === s.key ? "" : s.key)}
 className={`flex flex-col items-center px-3 py-2 border rounded-lg cursor-pointer whitespace-nowrap min-w-[64px] transition-all shrink-0 ${isActive ? "bg-gray-800/50 font-semibold" : "bg-[#1A1D21] hover:bg-gray-800/30"} ${count === 0 ? "opacity-40" : ""}`}
 style={isActive ? { borderColor: s.color + "66", color: s.color } : { borderColor: "#374151" }}>
 <span className="text-base font-bold tabular-nums" style={count > 0 ? { color: s.color } : { color: "#6b7280" }}>{count}</span>
 <span className="text-[10px] text-gray-400">{s.label}</span>
 </button>
 );
 })}
 </div>
 );
}


// ── Prospect Table ─────────────────────
function ProspectTable({ prospects, onStatusChange, onEdit, onEmail }: any) {
 if (!prospects.length) return (
 <div className="flex flex-col items-center justify-center py-16 text-gray-500 gap-3">
 <div className="text-4xl opacity-50">📭</div>
 <p className="text-sm">Chưa có prospect nào trong campaign này</p>
 </div>
 );

 return (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden overflow-x-auto">
 <table className="w-full text-xs text-left whitespace-nowrap min-w-[900px]">
 <thead>
 <tr className="bg-[#111315] border-b border-gray-800 text-gray-500 uppercase tracking-wider font-semibold text-[10px]">
 <th className="p-3">Domain</th>
 <th className="p-3 text-center">DR</th>
 <th className="p-3">Contact</th>
 <th className="p-3 text-center">Emails</th>
 <th className="p-3">Status</th>
 <th className="p-3">Next follow-up</th>
 <th className="p-3">Priority</th>
 <th className="p-3 text-right">Actions</th>
 </tr>
 </thead>
 <tbody>
 {prospects.map((p: any) => <ProspectRow key={p.id} prospect={p} onStatusChange={onStatusChange} onEdit={onEdit} onEmail={onEmail} />)}
 </tbody>
 </table>
 </div>
 );
}


// ── Prospect Row ───────────────────────
function ProspectRow({ prospect: p, onStatusChange, onEdit, onEmail }: any) {
 const [showMenu, setShowMenu] = useState(false);
 const statusCfg = STATUS_ORDER.find(s => s.key === p.status) || STATUS_ORDER[0];

 const isFollowupDue = p.next_followup_at && new Date(p.next_followup_at) <= new Date() && ["contacted", "followed_up"].includes(p.status);
 const priorityColor: any = { low: "#6b7280", medium: "#f59e0b", high: "#f97316" };

 return (
 <tr className={`border-b border-gray-800/50 hover:bg-gray-800/30 transition-colors group ${isFollowupDue ? "bg-amber-500/5" : ""}`}>
 {/* Domain */}
 <td className="p-3">
 <div className="flex items-center gap-2">
 {/* eslint-disable-next-line @next/next/no-img-element */}
 <img src={`https://www.google.com/s2/favicons?domain=${p.prospect_domain}&sz=16`} width={16} height={16} loading="lazy" alt="" className="rounded-sm opacity-80" onError={e => (e.currentTarget.style.display = "none")} />
 <div>
 <a href={p.prospect_url} target="_blank" rel="noopener noreferrer" className="text-sm text-gray-200 hover:text-blue-400 font-medium truncate max-w-[160px] block">
 {p.prospect_domain}
 </a>
 {p.link_url && <span className="text-[10px] text-emerald-400 block">✅ Link nhận được</span>}
 </div>
 </div>
 </td>

 {/* DR */}
 <td className="p-3 text-center">
 <span className={`font-bold text-sm ${p.domain_rating >= 50 ? "text-amber-500" : p.domain_rating >= 20 ? "text-blue-400" : "text-gray-500"}`}>{p.domain_rating}</span>
 </td>

 {/* Contact */}
 <td className="p-3">
 <div className="flex flex-col">
 {p.contact_name && <span className="text-xs text-gray-200 font-medium">{p.contact_name}</span>}
 {p.contact_email && <span className="text-[10px] text-gray-500">{p.contact_email}</span>}
 {!p.contact_name && !p.contact_email && <span className="text-[10px] text-gray-600 italic">Chưa có contact</span>}
 </div>
 </td>

 {/* Emails sent dots */}
 <td className="p-3 text-center">
 <div className="flex items-center justify-center gap-1">
 {[0, 1, 2].map(i => (
 <span key={i} className={`w-2 h-2 rounded-full ${i < (p.emails_sent || 0) ? "bg-blue-500" : "bg-gray-700"}`}
 title={i < (p.emails_sent || 0) ? `Email #${i + 1} đã gửi` : "Chưa gửi"} />
 ))}
 {isFollowupDue && <span className="text-[10px] text-amber-400 font-bold ml-1 animate-pulse">⏰</span>}
 </div>
 </td>

 {/* Status dropdown */}
 <td className="p-3">
 <div className="relative">
 <button onClick={() => setShowMenu(m => !m)}
 className="px-2 py-1 border rounded-md text-[11px] font-semibold cursor-pointer flex items-center gap-1 whitespace-nowrap transition-all"
 style={{ borderColor: statusCfg.color + "66", color: statusCfg.color, background: statusCfg.color + "18" }}>
 {statusCfg.label} <span className="text-[9px] opacity-60">▾</span>
 </button>
 {showMenu && (
 <>
 <div className="fixed inset-0 z-40" onClick={() => setShowMenu(false)} />
 <div className="absolute top-full left-0 z-50 mt-1 bg-[#1A1D21] border border-gray-700 rounded-lg shadow-xl min-w-[140px] overflow-hidden">
 {STATUS_ORDER.map(s => (
 <button key={s.key} onClick={() => { setShowMenu(false); if (s.key !== p.status) onStatusChange(p.id, s.key); }}
 className={`w-full text-left px-3 py-2 text-xs font-medium hover:bg-gray-800/50 transition-colors ${p.status === s.key ? "bg-gray-800/30" : ""}`}
 style={{ color: s.color }}>
 {s.label}
 </button>
 ))}
 </div>
 </>
 )}
 </div>
 </td>

 {/* Next followup */}
 <td className="p-3 text-xs">
 {p.next_followup_at ? (
 <span className={isFollowupDue ? "text-amber-400 font-bold" : "text-gray-500"}>{new Date(p.next_followup_at).toLocaleDateString("vi-VN")}</span>
 ) : <span className="text-gray-600">—</span>}
 </td>

 {/* Priority */}
 <td className="p-3">
 <span className="text-[11px] font-medium" style={{ color: priorityColor[p.priority] || "#6b7280" }}>● {p.priority}</span>
 </td>

 {/* Actions */}
 <td className="p-3 text-right">
 <div className="flex items-center justify-end gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
 <button onClick={() => onEmail(p)} className="p-1.5 text-gray-400 hover:text-cyan-400 hover:bg-cyan-500/10 rounded-md transition" title="Compose email"><Mail size={13} /></button>
 <button onClick={() => onEdit(p)} className="p-1.5 text-gray-400 hover:text-amber-400 hover:bg-amber-500/10 rounded-md transition" title="Sửa prospect"><Settings size={13} /></button>
 </div>
 </td>
 </tr>
 );
}


// ── Prospect Kanban ────────────────────
function ProspectKanban({ prospects, onStatusChange, onEdit, onEmail }: any) {
 const columns = STATUS_ORDER.slice(0, 6); // Show 6 main columns (skip won/lost)

 return (
 <div className="flex gap-3 overflow-x-auto pb-4">
 {columns.map(col => {
 const cards = prospects.filter((p: any) => p.status === col.key);
 return (
 <div key={col.key} className="flex-shrink-0 w-[200px] bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 {/* Column header */}
 <div className="p-3 border-b border-gray-800 flex items-center justify-between text-sm font-semibold"
 style={{ borderTopWidth: 3, borderTopStyle: "solid", borderTopColor: col.color }}>
 <span style={{ color: col.color }}>{col.label}</span>
 <span className="bg-gray-800 rounded-full px-2 py-0.5 text-[10px] font-bold text-gray-400">{cards.length}</span>
 </div>
 {/* Cards */}
 <div className="p-2 space-y-2 min-h-[120px]">
 {cards.map((p: any) => (
 <KanbanCard key={p.id} prospect={p} colColor={col.color} onStatusChange={onStatusChange} onEdit={onEdit} onEmail={onEmail} />
 ))}
 {cards.length === 0 && <div className="text-center text-[10px] text-gray-600 py-6">Trống</div>}
 </div>
 </div>
 );
 })}
 </div>
 );
}


function KanbanCard({ prospect: p, colColor, onStatusChange, onEdit, onEmail }: any) {
 const nextStatus = STATUS_ORDER[STATUS_ORDER.findIndex(s => s.key === p.status) + 1];

 return (
 <div className="bg-[#111315] border border-gray-800 rounded-lg p-3 cursor-pointer hover:shadow-lg hover:-translate-y-0.5 transition-all group">
 <div className="flex items-center justify-between mb-1">
 <span className="text-xs font-semibold text-gray-200 truncate max-w-[110px]">{p.prospect_domain}</span>
 <span className={`text-[10px] font-bold ${p.domain_rating >= 50 ? "text-amber-500" : "text-gray-500"}`}>DR {p.domain_rating}</span>
 </div>
 {p.contact_name && <div className="text-[10px] text-gray-500 mb-2">👤 {p.contact_name}</div>}
 <div className="flex items-center justify-between">
 <div className="flex gap-0.5">
 {[0, 1, 2].map(i => (
 <span key={i} className={`w-1.5 h-1.5 rounded-full ${i < (p.emails_sent || 0) ? "bg-blue-500" : "bg-gray-700"}`} />
 ))}
 </div>
 <div className="flex gap-1 items-center opacity-0 group-hover:opacity-100 transition-opacity">
 <button onClick={() => onEmail(p)} className="text-gray-400 hover:text-cyan-400 p-1 rounded transition"><Mail size={11} /></button>
 <button onClick={() => onEdit(p)} className="text-gray-400 hover:text-amber-400 p-1 rounded transition"><Settings size={11} /></button>
 {nextStatus && (
 <button onClick={() => onStatusChange(p.id, nextStatus.key)} title={`→ ${nextStatus.label}`}
 className="text-sm font-bold p-1 rounded hover:bg-gray-800 transition" style={{ color: nextStatus.color }}>
 →
 </button>
 )}
 </div>
 </div>
 </div>
 );
}
