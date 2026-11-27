"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
 Users, UserPlus, Palette, FileText, ClipboardCheck,
 Eye, EyeOff, CheckCircle, XCircle, Clock,
 Globe, Mail, Send, Download, ExternalLink,
 Shield, Edit3, MessageSquare, RefreshCw,
 Sparkles, Crown, Building, Lock, Loader2, Save, Trash2,
} from "lucide-react";
import { WorkspaceSwitcher } from "@/components/WorkspaceSwitcher";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

type Tab = "clients" | "whitelabel" | "reports" | "approvals";

const tab_cfg: Record<Tab, { label: string; icon: React.ReactNode; color: string }> = {
 clients: { label: "Client Workspace", icon: <Users size={14} />, color: "violet" },
 whitelabel: { label: "White-Label", icon: <Palette size={14} />, color: "cyan" },
 reports: { label: "Reports", icon: <FileText size={14} />, color: "emerald" },
 approvals: { label: "Approvals", icon: <ClipboardCheck size={14} />, color: "amber" },
};

export default function ClientPortalPage() {
 const [activeTab, setActiveTab] = useState<Tab>("clients");
 const [workspaces, setWorkspaces] = useState<any[]>([]);
 const [wsId, setWsId] = useState(1);

 useEffect(() => {
  fetch(`${API}/api/v1/workspaces`).then(r => r.json()).then(d => {
   const list = d.workspaces || d || [];
   setWorkspaces(list);
   if (list.length > 0) setWsId(list[0].id);
  }).catch(() => {});
 }, []);

 return (
  <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-3 md:p-6">
   <div className="mb-5 flex items-center justify-between gap-3">
    <div className="min-w-0">
     <h1 className="text-xl md:text-2xl font-bold text-white flex items-center gap-3">
      <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-violet-500 to-pink-500 flex items-center justify-center shrink-0"><Crown size={20} className="text-white" /></div>
      Client Portal & White-Label
      <span className="text-xs bg-violet-500/10 text-violet-400 border border-violet-500/30 px-2 py-0.5 rounded-full whitespace-nowrap">Module 13</span>
     </h1>
     <p className="text-gray-500 mt-1 text-sm">Quản lý clients, branding, reports tự động, approval workflow</p>
    </div>
    {/* Workspace Selector */}
    <div className="overflow-x-auto shrink min-w-0 pb-1">
     <div className="shrink-0 w-fit">
      <WorkspaceSwitcher value={wsId} onChange={setWsId} />
     </div>
    </div>
   </div>

   <div className="flex gap-2 mb-5 overflow-x-auto pb-2">
    {(Object.keys(tab_cfg) as Tab[]).map(key => {
     const t = tab_cfg[key]; const active = activeTab === key;
     const colors: Record<string, string> = {
      violet: active ? "bg-violet-500/15 text-violet-400 border-violet-500/30" : "",
      cyan: active ? "bg-cyan-500/15 text-cyan-400 border-cyan-500/30" : "",
      emerald: active ? "bg-emerald-500/15 text-emerald-400 border-emerald-500/30" : "",
      amber: active ? "bg-amber-500/15 text-amber-400 border-amber-500/30" : "",
     };
     return (
      <button key={key} onClick={() => setActiveTab(key)}
       className={`px-4 py-2.5 rounded-xl text-xs font-semibold flex items-center gap-2 whitespace-nowrap shrink-0 transition-all border ${active ? `${colors[t.color]} shadow-lg` : "bg-[#1A1D21] text-gray-500 border-gray-800 hover:border-gray-700"}`}>
       {t.icon}{t.label}
      </button>
     );
    })}
   </div>

   <div className={activeTab === "clients" ? "" : "hidden"}><ClientsTab wsId={wsId} /></div>
   <div className={activeTab === "whitelabel" ? "" : "hidden"}><WhiteLabelTab wsId={wsId} /></div>
   <div className={activeTab === "reports" ? "" : "hidden"}><ReportsTab wsId={wsId} /></div>
   <div className={activeTab === "approvals" ? "" : "hidden"}><ApprovalsTab wsId={wsId} /></div>
  </div>
 );
}


/* ════════════════════════════════════════════════════════════
 13A — Client Workspace
 ════════════════════════════════════════════════════════════ */

function ClientsTab({ wsId }: { wsId: number }) {
 const [clients, setClients] = useState<any[]>([]);
 const [showAddModal, setShowAddModal] = useState(false);
 const [loading, setLoading] = useState(true);
 const [email, setEmail] = useState(""); const [displayName, setDisplayName] = useState("");
 const [companyName, setCompanyName] = useState(""); const [role, setRole] = useState("viewer");

 const allModules = ["dashboard", "rank_tracker", "backlinks", "content_calendar", "reports", "local_seo", "ai_defense", "link_building"];

 const fetchClients = useCallback(async () => {
  setLoading(true);
  try { const res = await fetch(`${API}/api/v1/client-portal/clients/list?workspace_id=${wsId}`);
   if (res.ok) setClients(await res.json());
  } finally { setLoading(false); }
 }, [wsId]);

 useEffect(() => { fetchClients(); }, [fetchClients]);

 const handleAddClient = async (e: React.FormEvent) => {
  e.preventDefault();
  const res = await fetch(`${API}/api/v1/client-portal/clients/create`, {
   method: "POST", headers: { "Content-Type": "application/json" },
   body: JSON.stringify({ workspace_id: wsId, email, display_name: displayName, company_name: companyName, role, visible_modules: ["dashboard", "reports"] })
  });
  if (res.ok) { const data = await res.json(); alert(`Client đã tạo.\nPassword tạm: ${data.temp_password}`); setShowAddModal(false); fetchClients(); setEmail(""); setDisplayName(""); setCompanyName(""); }
 };

 const toggleActive = async (id: number) => { await fetch(`${API}/api/v1/client-portal/clients/${id}/toggle`, { method: "PATCH" }); fetchClients(); };
 const deleteClient = async (id: number) => { if (!confirm("Xóa client này?")) return; await fetch(`${API}/api/v1/client-portal/clients/${id}`, { method: "DELETE" }); fetchClients(); };

 const activeCount = clients.filter(c => c.is_active).length;

 return (
  <div className="space-y-5">
   <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
    {[
     { label: "Total Clients", value: clients.length, color: "text-violet-400", bg: "bg-violet-500/10" },
     { label: "Active", value: activeCount, color: "text-emerald-400", bg: "bg-emerald-500/10" },
     { label: "Inactive", value: clients.length - activeCount, color: "text-gray-400", bg: "bg-gray-500/10" },
     { label: "Total Logins", value: clients.reduce((acc: number, c: any) => acc + (c.login_count || 0), 0), color: "text-cyan-400", bg: "bg-cyan-500/10" },
    ].map((s, i) => (
     <div key={i} className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 text-center">
      <p className={`text-2xl font-bold ${s.color}`}>{s.value}</p>
      <p className="text-[10px] text-gray-500 mt-1">{s.label}</p>
     </div>
    ))}
   </div>

   <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
    <div className="flex items-center justify-between p-4 border-b border-gray-800">
     <h3 className="text-white font-bold text-sm">Client Accounts</h3>
     <button onClick={() => setShowAddModal(true)} className="text-[10px] bg-violet-500/10 text-violet-400 border border-violet-500/30 px-3 py-1.5 rounded-lg flex items-center gap-1"><UserPlus size={9} />Add Client</button>
    </div>
    {loading ? <div className="p-8 text-center"><Loader2 size={20} className="animate-spin mx-auto text-gray-600" /></div> : (
    <div className="overflow-x-auto">
     <table className="w-full text-xs">
      <thead><tr className="text-gray-500 border-b border-gray-800 text-[10px] uppercase tracking-wider">
       <th className="p-3 text-left">Client</th><th className="p-3">Role</th><th className="p-3">Modules</th><th className="p-3">Last Login</th><th className="p-3">Status</th><th className="p-3 text-right">Actions</th>
      </tr></thead>
      <tbody>{clients.map((c: any, i: number) => (
       <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/20">
        <td className="p-3"><div className="flex items-center gap-2">
         <div className="w-8 h-8 rounded-full bg-violet-500/10 flex items-center justify-center text-violet-400 text-xs font-bold">{(c.display_name || "?").split(" ").map((n: string) => n[0]).join("").slice(0, 2).toUpperCase()}</div>
         <div><span className="text-white font-medium block">{c.display_name}</span><span className="text-[10px] text-gray-600">{c.email} • {c.company_name}</span></div>
        </div></td>
        <td className="p-3 text-center"><span className={`text-[9px] px-1.5 py-0.5 rounded ${c.role === "editor" ? "bg-cyan-500/10 text-cyan-400" : c.role === "admin" ? "bg-amber-500/10 text-amber-400" : "bg-gray-500/10 text-gray-400"}`}>{c.role}</span></td>
        <td className="p-3"><div className="flex flex-wrap gap-1 justify-center">{allModules.map((m, j) => (
         <span key={j} className={`text-[8px] px-1 py-0.5 rounded ${(c.visible_modules || []).includes(m) ? "bg-emerald-500/10 text-emerald-400" : "bg-gray-800 text-gray-700"}`}>
          {(c.visible_modules || []).includes(m) ? <Eye size={7} className="inline" /> : <EyeOff size={7} className="inline" />}
         </span>
        ))}</div></td>
        <td className="p-3 text-center"><span className="text-[10px] text-gray-400">{c.last_login ? new Date(c.last_login).toLocaleDateString() : "Never"}</span><br /><span className="text-[9px] text-gray-600">{c.login_count || 0} logins</span></td>
        <td className="p-3 text-center cursor-pointer" onClick={() => toggleActive(c.id)}>{c.is_active ? <span className="text-[9px] bg-emerald-500/10 text-emerald-400 px-1.5 py-0.5 rounded">Active</span> : <span className="text-[9px] bg-gray-500/10 text-gray-400 px-1.5 py-0.5 rounded">Inactive</span>}</td>
        <td className="p-3 text-right"><button onClick={() => deleteClient(c.id)} className="text-gray-500 hover:text-red-400 p-1" title="Delete"><Trash2 size={12} /></button></td>
       </tr>
      ))}</tbody>
     </table>
     {clients.length === 0 && <div className="p-8 text-center text-gray-500 text-xs">Chưa có client nào. Bấm "Add Client" để tạo mới.</div>}
    </div>)}
   </div>

   {showAddModal && (
    <div className="fixed inset-0 bg-black/60 z-50 flex items-center justify-center p-4">
     <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl p-6 w-full max-w-md">
      <h3 className="text-white font-bold mb-4 flex items-center gap-2"><UserPlus size={16} className="text-violet-400" /> Add Client Account</h3>
      <form onSubmit={handleAddClient} className="space-y-3">
       <div><label className="text-xs text-gray-400 block mb-1">Company / Brand</label><input required value={companyName} onChange={e => setCompanyName(e.target.value)} className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-white text-xs focus:border-violet-500 focus:outline-none" /></div>
       <div><label className="text-xs text-gray-400 block mb-1">Display Name</label><input required value={displayName} onChange={e => setDisplayName(e.target.value)} className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-white text-xs focus:border-violet-500 focus:outline-none" /></div>
       <div><label className="text-xs text-gray-400 block mb-1">Email</label><input type="email" required value={email} onChange={e => setEmail(e.target.value)} className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-white text-xs focus:border-violet-500 focus:outline-none" /></div>
       <div><label className="text-xs text-gray-400 block mb-1">Role</label>
        <select value={role} onChange={e => setRole(e.target.value)} className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-white text-xs focus:border-violet-500 focus:outline-none">
         <option value="viewer">Viewer</option><option value="editor">Editor</option><option value="admin">Admin</option>
        </select>
       </div>
       <div className="flex gap-2 justify-end mt-4">
        <button type="button" onClick={() => setShowAddModal(false)} className="text-xs text-gray-400 px-3 hover:text-white">Cancel</button>
        <button type="submit" className="text-xs bg-violet-600 hover:bg-violet-500 px-4 py-2 rounded-lg text-white font-bold">Create</button>
       </div>
      </form>
     </div>
    </div>
   )}
  </div>
 );
}


/* ════════════════════════════════════════════════════════════
 13B — White-Label Dashboard (Connected to API)
 ════════════════════════════════════════════════════════════ */

function WhiteLabelTab({ wsId }: { wsId: number }) {
 const [cfg, setCfg] = useState<any>(null);
 const [loading, setLoading] = useState(true);
 const [saving, setSaving] = useState(false);

 useEffect(() => {
  setLoading(true);
  fetch(`${API}/api/v1/client-portal/whitelabel/config?workspace_id=${wsId}`)
   .then(r => r.json()).then(d => setCfg(d)).catch(() => {})
   .finally(() => setLoading(false));
 }, [wsId]);

 const update = (field: string, value: string) => setCfg((p: any) => ({ ...p, [field]: value }));

 const handleSave = async () => {
  setSaving(true);
  try {
   await fetch(`${API}/api/v1/client-portal/whitelabel/update`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ workspace_id: wsId, ...cfg }),
   });
   alert("✅ White-Label config đã lưu!");
  } catch { alert("❌ Lỗi lưu config"); }
  finally { setSaving(false); }
 };

 if (loading) return <div className="p-12 text-center"><Loader2 size={24} className="animate-spin mx-auto text-gray-600" /></div>;

 return (
  <div className="space-y-5">
   <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
    {/* Branding Config */}
    <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
     <h3 className="text-white font-bold text-sm mb-4 flex items-center gap-2"><Palette size={14} className="text-cyan-400" />Brand Configuration</h3>
     <div className="space-y-3">
      <div><label className="text-[10px] text-gray-500 block mb-1">Brand Name</label>
       <input type="text" value={cfg?.brand_name || ""} onChange={e => update("brand_name", e.target.value)} className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2 text-white text-xs focus:border-cyan-500 focus:outline-none" /></div>
      <div><label className="text-[10px] text-gray-500 block mb-1">Logo URL</label>
       <input type="text" value={cfg?.logo_url || ""} onChange={e => update("logo_url", e.target.value)} placeholder="https://youragency.com/logo.png" className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2 text-white text-xs focus:border-cyan-500 focus:outline-none" /></div>
      <div><label className="text-[10px] text-gray-500 block mb-1">Custom Domain</label>
       <div className="flex gap-2">
        <input type="text" value={cfg?.custom_domain || ""} onChange={e => update("custom_domain", e.target.value)} className="flex-1 bg-[#111315] border border-gray-800 rounded-lg px-3 py-2 text-white text-xs focus:border-cyan-500 focus:outline-none" />
        <span className={`text-[10px] px-2 flex items-center rounded-lg ${cfg?.custom_domain_verified ? "bg-emerald-500/10 text-emerald-400" : "bg-amber-500/10 text-amber-400"}`}>{cfg?.custom_domain_verified ? "Verified ✓" : "Unverified"}</span>
       </div></div>
      <div><label className="text-[10px] text-gray-500 block mb-1">Tagline</label>
       <input type="text" value={cfg?.tagline || ""} onChange={e => update("tagline", e.target.value)} className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2 text-white text-xs focus:border-cyan-500 focus:outline-none" /></div>
      <div><label className="text-[10px] text-gray-500 block mb-1">Support Email</label>
       <input type="text" value={cfg?.support_email || ""} onChange={e => update("support_email", e.target.value)} className="w-full bg-[#111315] border border-gray-800 rounded-lg px-3 py-2 text-white text-xs focus:border-cyan-500 focus:outline-none" /></div>
      <button onClick={handleSave} disabled={saving} className="w-full bg-cyan-500 hover:bg-cyan-400 disabled:bg-gray-700 text-white font-bold py-2 rounded-lg text-xs mt-2 flex items-center justify-center gap-2">
       {saving ? <><Loader2 size={12} className="animate-spin" /> Đang lưu...</> : <><Save size={12} /> Save White-Label Config</>}
      </button>
     </div>
    </div>

    {/* Color Picker + Preview */}
    <div className="space-y-5">
     <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
      <h3 className="text-white font-bold text-sm mb-4 flex items-center gap-2"><Sparkles size={14} className="text-violet-400" />Brand Colors</h3>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
       {[
        { label: "Primary", field: "primary_color" },
        { label: "Secondary", field: "secondary_color" },
        { label: "Accent", field: "accent_color" },
        { label: "Background", field: "bg_color" },
        { label: "Sidebar", field: "sidebar_color" },
       ].map((c, i) => (
        <div key={i} className="flex items-center gap-2 bg-[#111315] border border-gray-800/50 rounded-lg p-2">
         <input type="color" value={cfg?.[c.field] || "#000000"} onChange={e => update(c.field, e.target.value)} className="w-8 h-8 rounded-lg border border-gray-700 cursor-pointer" style={{ padding: 0 }} />
         <div><p className="text-[10px] text-gray-400">{c.label}</p><p className="text-[9px] text-gray-600 font-mono">{cfg?.[c.field] || "—"}</p></div>
        </div>
       ))}
      </div>
     </div>

     <div className="bg-[#1A1D21] border border-cyan-500/20 rounded-xl p-5">
      <h3 className="text-white font-bold text-sm mb-3 flex items-center gap-2"><Globe size={14} className="text-cyan-400" />Preview — Client View (minh hoạ, chưa có dữ liệu thật)</h3>
      <div className="border border-gray-800 rounded-lg p-3" style={{ backgroundColor: cfg?.bg_color || "#111315" }}>
       <div className="flex items-center gap-2 mb-3">
        {cfg?.logo_url ? <img src={cfg.logo_url} alt="Logo" className="w-6 h-6 rounded" /> : <div className="w-6 h-6 rounded flex items-center justify-center" style={{ backgroundColor: cfg?.primary_color || "#6366f1" }}><Crown size={12} className="text-white" /></div>}
        <span className="text-white text-xs font-bold">{cfg?.brand_name || "Your Agency"}</span>
        <span className="text-[8px] text-gray-600 ml-auto">{cfg?.custom_domain || "seo.youragency.com"}</span>
       </div>
       <div className="grid grid-cols-3 gap-2">
        {["Rankings", "Traffic", "Backlinks"].map((m, i) => (
         <div key={i} className="rounded p-2 text-center" style={{ backgroundColor: cfg?.sidebar_color || "#1A1D21", border: "1px solid #333" }}>
          <p className="text-[10px] text-gray-400">{m}</p>
          <p className="text-white text-sm font-bold" style={{ color: cfg?.accent_color || "#22c55e" }}>{["Chưa có dữ liệu", "Chưa có dữ liệu", "Chưa có dữ liệu"][i]}</p>
         </div>
        ))}
       </div>
       <p className="text-[8px] text-gray-700 mt-2 text-center">Powered by {cfg?.brand_name || "Your Agency"} • {cfg?.support_email || "support@youragency.com"}</p>
      </div>
     </div>
    </div>
   </div>
  </div>
 );
}


/* ════════════════════════════════════════════════════════════
 13C — Automated Client Reports (Connected to API)
 ════════════════════════════════════════════════════════════ */

function ReportsTab({ wsId }: { wsId: number }) {
 const [reports, setReports] = useState<any[]>([]);
 const [loading, setLoading] = useState(true);
 const [generating, setGenerating] = useState(false);
 const [reportType, setReportType] = useState("monthly");
 const [sections, setSections] = useState(["rankings", "traffic", "technical", "content", "backlinks"]);
 const [pdfRange, setPdfRange] = useState("last_30_days");
 const [pdfLoading, setPdfLoading] = useState(false);
 const [pdfError, setPdfError] = useState<string | null>(null);

 // PDF white-label: số liệu do server lấy từ dữ liệu đã đo của workspace — trình duyệt không gửi số
 const handleDownloadPdf = async () => {
  setPdfLoading(true); setPdfError(null);
  try {
   const res = await fetch(`${API}/api/v1/reports/white-label/${wsId}?date_range=${pdfRange}`, { method: "POST" });
   if (!res.ok) {
    let msg = `Tạo PDF thất bại (HTTP ${res.status})`;
    try { const d = await res.json(); if (typeof d?.detail === "string") msg = d.detail; } catch { /* body không phải JSON */ }
    throw new Error(msg);
   }
   const blob = await res.blob();
   const url = URL.createObjectURL(blob);
   const a = document.createElement("a");
   a.href = url;
   a.download = `bao-cao-seo-${new Date().toISOString().slice(0, 10)}.pdf`;
   a.click();
   URL.revokeObjectURL(url);
  } catch (e: unknown) {
   setPdfError(e instanceof Error ? e.message : "Tạo PDF thất bại");
  } finally { setPdfLoading(false); }
 };

 const fetchReports = useCallback(async () => {
  setLoading(true);
  try { const res = await fetch(`${API}/api/v1/client-portal/reports/list?workspace_id=${wsId}`);
   if (res.ok) setReports(await res.json());
  } finally { setLoading(false); }
 }, [wsId]);

 useEffect(() => { fetchReports(); }, [fetchReports]);

 const toggleSection = (s: string) => {
  setSections(prev => prev.includes(s) ? prev.filter(x => x !== s) : [...prev, s]);
 };

 const handleGenerate = async () => {
  setGenerating(true);
  try {
   const res = await fetch(`${API}/api/v1/client-portal/reports/generate`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ workspace_id: wsId, client_id: 0, report_type: reportType, sections }),
   });
   if (res.ok) { alert("✅ Report đã tạo thành công!"); fetchReports(); }
  } catch { alert("❌ Lỗi tạo report"); }
  finally { setGenerating(false); }
 };

 const allSections = [
  { s: "rankings", label: "Rankings" }, { s: "traffic", label: "Traffic (GA4)" },
  { s: "technical", label: "Technical Issues" }, { s: "content", label: "Content Published" },
  { s: "backlinks", label: "Backlinks" }, { s: "gbp", label: "GBP Performance" },
 ];

 return (
  <div className="space-y-5">
   {/* White-label PDF */}
   <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
    <div className="flex flex-wrap items-center justify-between gap-3">
     <div>
      <h3 className="text-white font-bold text-sm">Báo cáo PDF (white-label)</h3>
      <p className="text-[10px] text-gray-500">Số liệu lấy từ dữ liệu đã đo của workspace (Search Console, SEO Audit, PageSpeed). Mục chưa có dữ liệu ghi rõ &ldquo;Chưa có dữ liệu&rdquo;. Thương hiệu lấy từ tab White-label.</p>
     </div>
     <div className="flex items-center gap-2">
      <select aria-label="Khoảng thời gian báo cáo" value={pdfRange} onChange={e => setPdfRange(e.target.value)} className="bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-white text-xs">
       <option value="last_7_days">7 ngày</option><option value="last_30_days">30 ngày</option><option value="last_90_days">90 ngày</option>
      </select>
      <button onClick={handleDownloadPdf} disabled={pdfLoading} className="bg-violet-500 hover:bg-violet-400 disabled:bg-gray-700 text-white font-bold px-4 py-2 rounded-lg text-xs flex items-center gap-2">
       {pdfLoading ? <><Loader2 size={12} className="animate-spin" /> Đang tạo PDF...</> : <><Download size={12} />Tải báo cáo PDF</>}
      </button>
     </div>
    </div>
    {pdfError && <p className="text-[11px] text-red-400 mt-2" role="alert">{pdfError}</p>}
   </div>

   {/* Generate */}
   <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
    <div className="flex items-center justify-between">
     <div>
      <h3 className="text-white font-bold text-sm">Report Generator</h3>
      <p className="text-[10px] text-gray-500">Chọn sections và type để auto-generate báo cáo</p>
     </div>
     <div className="flex items-center gap-2">
      <select value={reportType} onChange={e => setReportType(e.target.value)} className="bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-white text-xs">
       <option value="weekly">Weekly</option><option value="biweekly">Bi-weekly</option><option value="monthly">Monthly</option>
      </select>
      <button onClick={handleGenerate} disabled={generating} className="bg-emerald-500 hover:bg-emerald-400 disabled:bg-gray-700 text-white font-bold px-4 py-2 rounded-lg text-xs flex items-center gap-2">
       {generating ? <><Loader2 size={12} className="animate-spin" /> Generating...</> : <><Sparkles size={12} />Generate Report</>}
      </button>
     </div>
    </div>
    <div className="flex flex-wrap gap-2 mt-3">
     {allSections.map((sec, i) => {
      const active = sections.includes(sec.s);
      return (
       <span key={i} onClick={() => toggleSection(sec.s)} className={`text-[10px] px-2.5 py-1 rounded-lg cursor-pointer transition-all ${active ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30" : "bg-gray-800 text-gray-500 border border-gray-700"}`}>
        {active ? <CheckCircle size={9} className="inline mr-1" /> : <XCircle size={9} className="inline mr-1" />}{sec.label}
       </span>
      );
     })}
    </div>
   </div>

   {/* Report List */}
   <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
    <div className="p-4 border-b border-gray-800"><h3 className="text-white font-bold text-sm">Generated Reports ({reports.length})</h3></div>
    {loading ? <div className="p-8 text-center"><Loader2 size={20} className="animate-spin mx-auto text-gray-600" /></div> : (
    <div className="overflow-x-auto">
     <table className="w-full text-xs">
      <thead><tr className="text-gray-500 border-b border-gray-800 text-[10px] uppercase tracking-wider">
       <th className="p-3 text-left">Report</th><th className="p-3">Type</th><th className="p-3">Sections</th><th className="p-3">Status</th><th className="p-3">Created</th>
      </tr></thead>
      <tbody>{reports.map((r: any, i: number) => (
       <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/20">
        <td className="p-3"><span className="text-white font-medium">{r.title}</span></td>
        <td className="p-3 text-center"><span className={`text-[9px] px-1.5 py-0.5 rounded ${r.report_type === "monthly" ? "bg-violet-500/10 text-violet-400" : "bg-cyan-500/10 text-cyan-400"}`}>{r.report_type}</span></td>
        <td className="p-3 text-center text-gray-400">{(r.sections || []).length}</td>
        <td className="p-3 text-center"><span className={`text-[9px] px-1.5 py-0.5 rounded ${r.status === "sent" ? "bg-blue-500/10 text-blue-400" : r.status === "viewed" ? "bg-emerald-500/10 text-emerald-400" : r.status === "ready" ? "bg-amber-500/10 text-amber-400" : "bg-gray-500/10 text-gray-400"}`}>{r.status}</span></td>
        <td className="p-3 text-center text-gray-500 text-[10px]">{r.created_at ? new Date(r.created_at).toLocaleDateString() : "—"}</td>
       </tr>
      ))}</tbody>
     </table>
     {reports.length === 0 && <div className="p-8 text-center text-gray-500 text-xs">Chưa có report nào. Bấm "Generate Report" để tạo.</div>}
    </div>)}
   </div>
  </div>
 );
}


/* ════════════════════════════════════════════════════════════
 13D — Client Approval Workflow (Connected to API)
 ════════════════════════════════════════════════════════════ */

function ApprovalsTab({ wsId }: { wsId: number }) {
 const [approvals, setApprovals] = useState<any[]>([]);
 const [loading, setLoading] = useState(true);
 const [showSubmit, setShowSubmit] = useState(false);
 const [submitTitle, setSubmitTitle] = useState(""); const [submitType, setSubmitType] = useState("blog_post");
 const [submitUrl, setSubmitUrl] = useState(""); const [submitBody, setSubmitBody] = useState("");
 const [submitPreviewUrl, setSubmitPreviewUrl] = useState("");
 const [reviewComment, setReviewComment] = useState(""); const [reviewingId, setReviewingId] = useState<number | null>(null);

 const fetchApprovals = useCallback(async () => {
  setLoading(true);
  try { const res = await fetch(`${API}/api/v1/client-portal/approvals/list?workspace_id=${wsId}`);
   if (res.ok) setApprovals(await res.json());
  } finally { setLoading(false); }
 }, [wsId]);

 useEffect(() => { fetchApprovals(); }, [fetchApprovals]);

 const handleSubmit = async (e: React.FormEvent) => {
  e.preventDefault();
  const res = await fetch(`${API}/api/v1/client-portal/approvals/submit`, {
   method: "POST", headers: { "Content-Type": "application/json" },
   body: JSON.stringify({ workspace_id: wsId, client_id: 0, content_type: submitType, content_title: submitTitle, content_url: submitUrl, preview_url: submitPreviewUrl, content_body: submitBody }),
  });
  if (res.ok) { setShowSubmit(false); fetchApprovals(); setSubmitTitle(""); setSubmitUrl(""); setSubmitPreviewUrl(""); setSubmitBody(""); }
 };

 const handleReview = async (id: number, action: string) => {
  await fetch(`${API}/api/v1/client-portal/approvals/review`, {
   method: "POST", headers: { "Content-Type": "application/json" },
   body: JSON.stringify({ approval_id: id, action, reviewer_name: "Admin", comment: reviewComment || "", inline_comments: [] }),
  });
  setReviewingId(null); setReviewComment(""); fetchApprovals();
 };

 const statusConfig: Record<string, { label: string; color: string; icon: React.ReactNode }> = {
  pending: { label: "Pending", color: "amber", icon: <Clock size={10} /> },
  approved: { label: "Approved", color: "emerald", icon: <CheckCircle size={10} /> },
  rejected: { label: "Rejected", color: "red", icon: <XCircle size={10} /> },
  revision_requested: { label: "Revision", color: "violet", icon: <Edit3 size={10} /> },
 };

 const pendingCount = approvals.filter(a => a.status === "pending").length;
 const approvedCount = approvals.filter(a => a.status === "approved").length;
 const revisionCount = approvals.filter(a => a.status === "revision_requested").length;
 const rejectedCount = approvals.filter(a => a.status === "rejected").length;

 return (
  <div className="space-y-5">
   <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
    {[
     { label: "Pending", value: pendingCount, color: "text-amber-400", bg: "bg-amber-500/10", icon: <Clock size={14} /> },
     { label: "Approved", value: approvedCount, color: "text-emerald-400", bg: "bg-emerald-500/10", icon: <CheckCircle size={14} /> },
     { label: "Revision", value: revisionCount, color: "text-violet-400", bg: "bg-violet-500/10", icon: <Edit3 size={14} /> },
     { label: "Rejected", value: rejectedCount, color: "text-red-400", bg: "bg-red-500/10", icon: <XCircle size={14} /> },
    ].map((s, i) => (
     <div key={i} className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
      <div className="flex items-center justify-between"><div className={s.color}>{s.icon}</div><span className="text-xl font-bold text-white">{s.value}</span></div>
      <p className="text-[10px] text-gray-500 mt-1">{s.label}</p>
     </div>
    ))}
   </div>

   <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
    <div className="flex items-center justify-between p-4 border-b border-gray-800">
     <h3 className="text-white font-bold text-sm">Approval Requests ({approvals.length})</h3>
     <button onClick={() => setShowSubmit(true)} className="text-[10px] bg-amber-500/10 text-amber-400 border border-amber-500/30 px-3 py-1.5 rounded-lg flex items-center gap-1"><ClipboardCheck size={9} />Submit for Approval</button>
    </div>
    {loading ? <div className="p-8 text-center"><Loader2 size={20} className="animate-spin mx-auto text-gray-600" /></div> : (
    <div className="divide-y divide-gray-800/50">
     {approvals.map((a: any, i: number) => {
      const sc = statusConfig[a.status] || statusConfig.pending;
      return (
       <div key={i} className="p-4 hover:bg-gray-800/20 transition-colors">
        <div className="flex items-start gap-4">
         <div className={`w-8 h-8 rounded-lg ${a.status === "approved" ? "bg-emerald-500/10 text-emerald-400" : a.status === "rejected" ? "bg-red-500/10 text-red-400" : a.status === "revision_requested" ? "bg-violet-500/10 text-violet-400" : "bg-amber-500/10 text-amber-400"} flex items-center justify-center mt-0.5`}>{sc.icon}</div>
         <div className="flex-1">
          <div className="flex items-center gap-2">
           <span className="text-white font-medium text-sm">{a.content_title}</span>
           <span className={`text-[9px] px-1.5 py-0.5 rounded ${a.content_type === "blog_post" ? "bg-cyan-500/10 text-cyan-400" : a.content_type === "meta_update" ? "bg-amber-500/10 text-amber-400" : "bg-violet-500/10 text-violet-400"}`}>{a.content_type?.replace("_", " ")}</span>
           <span className={`text-[9px] px-1.5 py-0.5 rounded ml-auto ${a.status === "approved" ? "bg-emerald-500/10 text-emerald-400" : a.status === "rejected" ? "bg-red-500/10 text-red-400" : a.status === "revision_requested" ? "bg-violet-500/10 text-violet-400" : "bg-amber-500/10 text-amber-400"}`}>{sc.label}</span>
          </div>
          <div className="flex items-center gap-3 mt-1 text-[10px] text-gray-500">
           <span><Clock size={9} className="inline mr-0.5" />{a.submitted_at ? new Date(a.submitted_at).toLocaleDateString() : "—"}</span>
           {a.reviewer_name && <span><Users size={9} className="inline mr-0.5" />{a.reviewer_name}</span>}
           {/* preview_url là tuỳ chọn và có thể null — backend không còn bịa link
               /preview/{random}. Không có link thì nói rõ, không render link chết. */}
           {a.preview_url
            ? <a href={a.preview_url} target="_blank" rel="noopener noreferrer" className="text-cyan-400 hover:text-cyan-300"><ExternalLink size={9} className="inline mr-0.5" />Xem bản xem trước</a>
            : <span className="text-gray-600"><Eye size={9} className="inline mr-0.5" />Không có bản xem trước</span>}
          </div>
          {a.reviewer_comment && <p className="text-[10px] text-gray-400 mt-1 italic">&quot;{a.reviewer_comment}&quot;</p>}
         </div>
         <div className="flex gap-1">
          {a.status === "pending" && (
           reviewingId === a.id ? (
            <div className="flex flex-col gap-1">
             <input value={reviewComment} onChange={e => setReviewComment(e.target.value)} placeholder="Comment..." className="bg-[#111315] border border-gray-700 rounded px-2 py-1 text-xs text-white w-32" />
             <div className="flex gap-1">
              <button onClick={() => handleReview(a.id, "approved")} className="text-[9px] bg-emerald-500/10 text-emerald-400 px-2 py-1 rounded">Approve</button>
              <button onClick={() => handleReview(a.id, "rejected")} className="text-[9px] bg-red-500/10 text-red-400 px-2 py-1 rounded">Reject</button>
              <button onClick={() => handleReview(a.id, "revision_requested")} className="text-[9px] bg-violet-500/10 text-violet-400 px-2 py-1 rounded">Revise</button>
             </div>
            </div>
           ) : <button onClick={() => setReviewingId(a.id)} className="text-[10px] bg-amber-500/10 text-amber-400 px-2 py-1 rounded">Review</button>
          )}
         </div>
        </div>
       </div>
      );
     })}
     {approvals.length === 0 && <div className="p-8 text-center text-gray-500 text-xs">Chưa có approval request nào.</div>}
    </div>)}
   </div>

   {showSubmit && (
    <div className="fixed inset-0 bg-black/60 z-50 flex items-center justify-center p-4">
     <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl p-6 w-full max-w-md">
      <h3 className="text-white font-bold mb-4 flex items-center gap-2"><ClipboardCheck size={16} className="text-amber-400" /> Submit for Approval</h3>
      <form onSubmit={handleSubmit} className="space-y-3">
       <div><label className="text-xs text-gray-400 block mb-1">Title</label><input required value={submitTitle} onChange={e => setSubmitTitle(e.target.value)} className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-white text-xs focus:border-amber-500 focus:outline-none" /></div>
       <div><label className="text-xs text-gray-400 block mb-1">Content Type</label>
        <select value={submitType} onChange={e => setSubmitType(e.target.value)} className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-white text-xs">
         <option value="blog_post">Blog Post</option><option value="page">Page</option><option value="meta_update">Meta Update</option><option value="schema_change">Schema Change</option>
        </select></div>
       <div><label className="text-xs text-gray-400 block mb-1">Content URL (optional)</label><input value={submitUrl} onChange={e => setSubmitUrl(e.target.value)} className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-white text-xs focus:border-amber-500 focus:outline-none" /></div>
       <div><label className="text-xs text-gray-400 block mb-1">Preview URL (optional)</label><input value={submitPreviewUrl} onChange={e => setSubmitPreviewUrl(e.target.value)} placeholder="Link xem trước thật (staging…), bỏ trống nếu chưa có" className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-white text-xs focus:border-amber-500 focus:outline-none" /></div>
       <div><label className="text-xs text-gray-400 block mb-1">Description</label><textarea value={submitBody} onChange={e => setSubmitBody(e.target.value)} rows={3} className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-white text-xs focus:border-amber-500 focus:outline-none resize-none" /></div>
       <div className="flex gap-2 justify-end mt-4">
        <button type="button" onClick={() => setShowSubmit(false)} className="text-xs text-gray-400 px-3 hover:text-white">Cancel</button>
        <button type="submit" className="text-xs bg-amber-600 hover:bg-amber-500 px-4 py-2 rounded-lg text-white font-bold">Submit</button>
       </div>
      </form>
     </div>
    </div>
   )}
  </div>
 );
}
