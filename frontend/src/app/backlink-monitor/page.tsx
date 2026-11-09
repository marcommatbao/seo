"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
 Link2, Shield, AlertTriangle, TrendingUp, TrendingDown,
 RefreshCw, Loader2, Mail, FileText, ExternalLink,
 ChevronDown, ChevronUp, Download,
 Upload, Info, X,
} from "lucide-react";
import { toast } from "sonner";
import { OutreachEmailModal } from "@/components/backlink-monitor/OutreachEmailModal";
import { CompetitorGapPanel } from "@/components/backlink-monitor/CompetitorGapPanel";
import { VelocityTab } from "./components/VelocityTab";
import { useWorkspaceContextSync } from "@/hooks/useWorkspaceContextSync";
import { WorkspaceSwitcher } from "@/components/WorkspaceSwitcher";
import { AIPolicyBlock } from "@/components/knowledge/AIPolicyBlock";
import { MetricLegend } from "@/components/MetricLegend";
import { glossaryTitle } from "@/lib/metric-glossary";

// Cột của từng tab — nghĩa lấy từ từ điển chung, trang này không tự viết.
const LEGEND_KEYS: Record<string, string[]> = {
 all: ["source", "target", "dr", "link_type", "anchor", "link_status"],
 new: ["source", "target", "dr", "link_type", "anchor", "quality_grade"],
 lost: ["source_lost", "target", "dr", "lost_reason", "outreach_action"],
 toxic: ["toxic_domain", "dr", "spam_score", "toxic_reason", "disavow"],
};

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

// ai_quality_label lưu hạng chữ A/B/C/D (đúng vocabulary Gemini trả về trong
// ai_score_backlink và cùng hệ với /audit). Trước đây ô này chỉ nhận ra
// "high"/"spam" — hai giá trị backend KHÔNG bao giờ ghi — nên luôn hiện dấu "—".
// Bảng màu theo gradeColor() của app/audit/page.tsx.
// Hình dạng một dòng backlink trả về từ /api/v1/backlinks/* (_entry_to_dict).
interface BacklinkRow {
 id?: number;
 source_url?: string;
 source_domain?: string;
 target_url?: string;
 anchor_text?: string | null;
 domain_rating?: number;
 link_type?: string;
 entry_type?: string;
}

// Kết quả POST /api/v1/backlinks/scan — dùng để báo con số thật của lượt quét.
interface ScanResult {
 success?: boolean;
 entries_synced?: number;
 detail_source?: string | null;
 detail_available?: number;
 new_links?: number;
 lost_links?: number;
 toxic_links?: number;
}

function backlinkGradeStyle(grade: string): string {
 if (grade === "A") return "bg-emerald-500/10 text-emerald-400";
 if (grade === "B") return "bg-cyan-500/10 text-cyan-400";
 if (grade === "C") return "bg-amber-500/10 text-amber-400";
 if (grade === "D") return "bg-red-500/10 text-red-400";
 return "bg-gray-500/10 text-gray-500";
}

export default function BacklinkMonitorPage() {
 const [workspaces, setWorkspaces] = useState<any[]>([]);
 const [workspaceId, setWorkspaceId] = useState(1);
 useWorkspaceContextSync(workspaces, workspaceId, setWorkspaceId);
 const [profile, setProfile] = useState<any>(null);
 const [newLinks, setNewLinks] = useState<any[]>([]);
 const [lostLinks, setLostLinks] = useState<any[]>([]);
 const [toxicLinks, setToxicLinks] = useState<any[]>([]);
 const [allLinks, setAllLinks] = useState<{ total: number; shown: number; scan_limit?: number; items: BacklinkRow[] }>({ total: 0, shown: 0, items: [] });
 // Kết quả lượt quét gần nhất — để nói THẬT đang xem bao nhiêu trên tổng bao nhiêu.
 const [scanInfo, setScanInfo] = useState<ScanResult | null>(null);
 const [loading, setLoading] = useState(true);
 const [scanning, setScanning] = useState(false);
 const [activeTab, setActiveTab] = useState<"all" | "new" | "lost" | "toxic" | "gap" | "velocity">("all");
 const [noSubscription, setNoSubscription] = useState(false);
 const [csvFallback, setCsvFallback] = useState<{ available: boolean; count: number; source?: string } | null>(null);
 const [showImportHint, setShowImportHint] = useState(false);
 const [outreachData, setOutreachData] = useState<{ sourceDomain: string; targetUrl: string } | null>(null);

 const fetchDisavow = async () => {
 try {
 const res = await fetch(`${API}/api/v1/backlinks/disavow/${workspaceId}`);
 if (!res.ok) throw new Error("API failed");
 const data = await res.json();
 
 // trigger download
 const blob = new Blob([data.content], { type: "text/plain" });
 const url = window.URL.createObjectURL(blob);
 const a = document.createElement("a");
 a.href = url;
 a.download = `disavow_${workspaceId}.txt`;
 document.body.appendChild(a);
 a.click();
 document.body.removeChild(a);
 window.URL.revokeObjectURL(url);
 
 toast.success("Đã tải xuống file Disavow!");
 } catch (err) {
 console.error(err);
 toast.error("Lỗi tạo file Disavow");
 }
 };

 const fetchData = useCallback(async () => {
 try {
 const [pRes, nRes, lRes, tRes, aRes] = await Promise.all([
 fetch(`${API}/api/v1/backlinks/profile/${workspaceId}`),
 fetch(`${API}/api/v1/backlinks/new/${workspaceId}`),
 fetch(`${API}/api/v1/backlinks/lost/${workspaceId}`),
 fetch(`${API}/api/v1/backlinks/toxic/${workspaceId}`),
 fetch(`${API}/api/v1/backlinks/all/${workspaceId}?limit=300`),
 ]);
 setProfile(await pRes.json());
 setNewLinks(await nRes.json());
 setLostLinks(await lRes.json());
 setToxicLinks(await tRes.json());
 const all = await aRes.json();
 setAllLinks(all && Array.isArray(all.items) ? all : { total: 0, shown: 0, items: [] });
 } catch (e) { console.error(e); }
 finally { setLoading(false); }
 }, [workspaceId]);

 useEffect(() => {
 fetch(`${API}/api/v1/workspaces`)
 .then(r => r.json())
 .then(data => {
 const list = data.workspaces || [];
 setWorkspaces(list);
 if (list.length > 0) setWorkspaceId(list[0].id);
 })
 .catch(e => console.error(e));
 }, []);

 useEffect(() => { if (workspaceId) fetchData(); }, [fetchData]);

 const handleScan = async () => {
 setScanning(true);
 try {
 const res = await fetch(`${API}/api/v1/backlinks/scan`, {
 method: "POST", headers: {"Content-Type": "application/json"},
 body: JSON.stringify({ workspace_id: workspaceId }),
 });
 const data = await res.json();
 if (!data.success) {
   if (data.code === "BACKLINKS_NOT_SUBSCRIBED") {
     setNoSubscription(true);
     setCsvFallback(data.fallback || { available: false, count: 0 });
     if (data.fallback?.available) {
       toast.info(`Đã tải ${data.fallback.count} backlinks từ CSV import`);
       await fetchData();
     }
   } else {
     toast.error(data.error || "Lỗi API quét Backlink");
   }
   setScanning(false);
   return;
 }
 setNoSubscription(false);
 setScanInfo(data);
 if (data.entries_synced) {
   toast.success(`Quét xong — tải về ${Number(data.entries_synced).toLocaleString("vi-VN")} link chi tiết`);
 } else {
   toast.success("Quét xong số tổng, nhưng chưa tải được danh sách từng link");
 }
 await fetchData();
 } catch (e) { console.error(e); toast.error("Lỗi Network khi quét Backlink"); }
 finally { setScanning(false); }
 };

 const healthScore = profile?.health_score || 0;
 const healthColor = healthScore >= 70 ? "emerald" : healthScore >= 40 ? "amber" : "red";

 if (loading) return <div className="min-h-screen bg-[#111315] flex items-center justify-center"><Loader2 className="text-blue-400 animate-spin" size={32} /></div>;

 return (
 <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-3 md:p-6">
 {/* Header */}
 <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
 <div className="min-w-0">
 <h1 className="text-xl md:text-2xl font-bold text-white flex items-center gap-3">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center shrink-0"><Link2 size={20} className="text-white" /></div>
 Backlink Monitor
 <span className="text-xs bg-indigo-500/10 text-indigo-400 border border-indigo-500/30 px-2 py-0.5 rounded-full whitespace-nowrap">Module 7 v6.0</span>
 </h1>
 <p className="text-gray-500 mt-1 text-sm">Theo dõi hồ sơ backlink — Phát hiện link mới/mất — Toxic detector</p>
 </div>
 {/* Bộ chọn website phải nằm NGOÀI vùng cuộn: overflow-x-auto cắt mất
     menu thả xuống (định vị absolute), nên bấm vào thì menu mở mà
     không nhìn thấy — trông y như không chọn được website. */}
 <div className="flex items-start gap-2 flex-wrap">
 <div className="shrink-0 w-fit"><WorkspaceSwitcher value={workspaceId} onChange={setWorkspaceId} /></div>
 <div className="flex gap-2 overflow-x-auto pb-1 max-w-full">
 <button onClick={handleScan} disabled={scanning} className="shrink-0 whitespace-nowrap bg-indigo-500 hover:bg-indigo-400 text-white font-bold py-2 px-4 rounded-lg flex items-center gap-2 text-sm disabled:opacity-50">
 {scanning ? <Loader2 size={14} className="animate-spin" /> : <RefreshCw size={14} />}Scan Backlinks
 </button>
 <a href="/link-building" title="Import CSV từ Ahrefs/Semrush/Moz" className="shrink-0 whitespace-nowrap inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium border border-gray-700 text-gray-400 hover:text-gray-200 hover:border-gray-500 transition-colors">
   <Upload size={13} />Import CSV
 </a>
 </div>
 </div>
 </div>

 {/* SEO Intelligence OS — active link-spam/reputation policies (adapter) */}
 <AIPolicyBlock modules={["backlink_monitor"]} title="Active Backlink Policies" />

 {/* DataForSEO Backlinks not subscribed — friendly banner */}
 {noSubscription && (
 <div className="mb-5 rounded-xl border p-4" style={{ borderColor: "#854d0e", background: "#1c1208" }}>
   <div className="flex items-start justify-between gap-3">
     <div className="flex items-start gap-3 flex-1">
       <Info size={18} className="text-amber-400 shrink-0 mt-0.5" />
       <div>
         <p className="text-amber-300 font-semibold text-sm mb-1">DataForSEO Backlinks API chưa kích hoạt</p>
         <p className="text-amber-200/70 text-xs leading-relaxed">
           Gói DataForSEO hiện tại chưa bao gồm Backlinks API (cần đăng ký riêng).
           {csvFallback?.available
             ? ` Đã hiển thị ${csvFallback.count} backlinks từ CSV import.`
             : " Chưa có dữ liệu CSV nào được import."}
         </p>
         <div className="flex flex-wrap gap-2 mt-3">
           <a
             href="https://app.dataforseo.com/backlinks-subscription"
             target="_blank"
             rel="noopener noreferrer"
             className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold text-white bg-amber-600 hover:bg-amber-500 transition-colors"
           >
             <ExternalLink size={11} />Kích hoạt DataForSEO Backlinks
           </a>
           <button
             onClick={() => setShowImportHint(!showImportHint)}
             className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors"
             style={{ borderColor: "#854d0e", color: "#fcd34d", background: "transparent" }}
           >
             <Upload size={11} />Import CSV (Ahrefs / Semrush / Moz)
           </button>
         </div>
         {showImportHint && (
         <div className="mt-3 p-3 rounded-lg text-xs space-y-1.5" style={{ background: "#111", border: "1px solid #333" }}>
           <p className="text-gray-300 font-medium">Cách import backlinks miễn phí:</p>
           <ol className="text-gray-400 space-y-1 list-decimal list-inside">
             <li>Đăng ký trial <strong className="text-gray-300">Ahrefs / Semrush / Moz</strong> → vào mục Backlinks → Export CSV</li>
             <li>Vào <strong className="text-gray-300">Link Building → Import CSV</strong> trong sidebar</li>
             <li>Chọn nguồn (Ahrefs/Semrush/Moz) và upload file</li>
             <li>Quay lại trang này → bấm <strong className="text-gray-300">Scan Backlinks</strong> → dữ liệu CSV sẽ hiển thị</li>
           </ol>
           <a
             href="/link-building"
             className="mt-2 inline-flex items-center gap-1 text-indigo-400 hover:text-indigo-300 font-medium"
           >
             Đi đến Link Building → Import CSV →
           </a>
         </div>
         )}
       </div>
     </div>
     <button onClick={() => setNoSubscription(false)} className="text-amber-600 hover:text-amber-400 shrink-0"><X size={15} /></button>
   </div>
 </div>
 )}

 {/* Kết quả lượt quét gần nhất — nói rõ đã tải bao nhiêu, nguồn nào */}
 {scanInfo?.success && (
 <div className="mb-4 rounded-lg border border-gray-800 bg-[#1A1D21] px-4 py-2.5 text-[11px] text-gray-400 flex flex-wrap items-center gap-x-2 gap-y-1">
   <Info size={13} className="text-indigo-400 shrink-0" />
   {scanInfo.entries_synced ? (
     <span>
       Đã tải <strong className="text-gray-200">{Number(scanInfo.entries_synced).toLocaleString("vi-VN")}</strong> link chi tiết
       {(scanInfo.detail_available ?? 0) > (scanInfo.entries_synced ?? 0) && (
         <> trên tổng <strong className="text-gray-300">{Number(scanInfo.detail_available).toLocaleString("vi-VN")}</strong> link DataForSEO có</>
       )}
       {" "}· {Number(scanInfo.new_links || 0).toLocaleString("vi-VN")} mới
       {" "}· {Number(scanInfo.lost_links || 0).toLocaleString("vi-VN")} đã mất
       {" "}· {Number(scanInfo.toxic_links || 0).toLocaleString("vi-VN")} độc
       {scanInfo.detail_source === "link_building_import" && <> · nguồn: CSV đã import</>}
     </span>
   ) : (
     <span>Lấy được số tổng, nhưng chưa tải được danh sách từng link.</span>
   )}
   <button onClick={() => setScanInfo(null)} className="ml-auto text-gray-600 hover:text-gray-300"><X size={13} /></button>
 </div>
 )}

 {/* Stats Row */}
 <div className="grid grid-cols-2 md:grid-cols-5 gap-3 mb-6">
 {[
 { label: "Total Backlinks", value: profile?.total_backlinks || 0, color: "white" },
 { label: "Referring Domains", value: profile?.referring_domains || 0, color: "blue" },
 { label: "New (7d)", value: `+${profile?.new_links_7d || 0}`, color: "emerald" },
 { label: "Lost (7d)", value: `-${profile?.lost_links_7d || 0}`, color: "red" },
 { label: "Health Score", value: `${healthScore}/100`, color: healthColor },
 ].map((s, i) => (
 <div key={i} className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 text-center">
 <p className={`text-2xl font-bold text-${s.color}-400`}>{s.value}</p>
 <p className="text-gray-500 text-xs mt-1">{s.label}</p>
 </div>
 ))}
 </div>

 {/* Health Score Bar */}
 {profile?.health_score !== undefined && (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 mb-6">
 <div className="flex items-center justify-between mb-2">
 <h3 className="text-white font-bold text-sm flex items-center gap-2"><Shield size={14} className="text-indigo-400" />Backlink Health Score</h3>
 <span className={`text-${healthColor}-400 font-bold`}>{healthScore}/100</span>
 </div>
 <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
 {[
 { label: "Link Diversity", val: profile?.link_diversity_score || 0, max: 25 },
 { label: "Anchor Text", val: profile?.anchor_score || 0, max: 25 },
 { label: "DR Quality", val: profile?.dr_quality_score || 0, max: 25 },
 { label: "DoF/NoF Ratio", val: profile?.ratio_score || 0, max: 25 },
 ].map((item, i) => (
 <div key={i}>
 <div className="flex justify-between text-xs mb-1"><span className="text-gray-500">{item.label}</span><span className="text-white">{item.val}/{item.max}</span></div>
 <div className="w-full bg-gray-800 rounded-full h-1.5"><div className="bg-indigo-500 h-1.5 rounded-full" style={{ width: `${(item.val / item.max) * 100}%` }} /></div>
 </div>
 ))}
 </div>
 </div>
 )}

 {/* Tabs */}
 <div className="flex gap-2 mb-4 overflow-x-auto pb-2">
 {[
 { key: "all", label: `Tất cả (${allLinks.total.toLocaleString("vi-VN")})`, icon: <Link2 size={12} /> },
 { key: "new", label: `New Links (${newLinks.length})`, icon: <TrendingUp size={12} /> },
 { key: "lost", label: `Lost Links (${lostLinks.length})`, icon: <TrendingDown size={12} /> },
 { key: "toxic", label: `Toxic (${toxicLinks.length})`, icon: <AlertTriangle size={12} /> },
 { key: "gap", label: "Link Intersect", icon: <Link2 size={12} /> },
 { key: "velocity", label: "Velocity", icon: <TrendingUp size={12} /> },
 ].map(t => (
 <button key={t.key} onClick={() => setActiveTab(t.key as any)}
 className={`px-4 py-2 rounded-lg text-xs font-medium flex items-center gap-1.5 shrink-0 whitespace-nowrap transition-all ${activeTab === t.key ? "bg-indigo-500/20 text-indigo-400 border border-indigo-500/30" : "bg-[#1A1D21] text-gray-500 border border-gray-800 hover:text-gray-300"}`}>
 {t.icon}{t.label}
 </button>
 ))}
 </div>

 {/* Content */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 {/* Chú thích ý nghĩa từng cột — đổi theo tab vì mỗi tab một bộ cột khác nhau */}
 {LEGEND_KEYS[activeTab] && <MetricLegend keys={LEGEND_KEYS[activeTab]} />}
 {activeTab === "all" && (
 allLinks.items.length === 0 ? (
 <div className="p-10 text-center text-gray-600"><Link2 size={32} className="mx-auto mb-2 opacity-30" />
 <p>Chưa tải danh sách backlink chi tiết.</p>
 <p className="text-xs mt-1">Bấm &quot;Scan Backlinks&quot; — lượt quét sẽ tải về link từ 300 website có Domain Rank cao nhất đang trỏ về bạn.</p>
 </div>
 ) : (
 <>
 <div className="px-4 py-2.5 border-b border-gray-800 text-[11px] text-gray-500 flex flex-wrap items-center gap-x-2 gap-y-1">
   <span>Hiển thị <strong className="text-gray-300">{allLinks.shown.toLocaleString("vi-VN")}</strong> / {allLinks.total.toLocaleString("vi-VN")} link đã tải về</span>
   {profile?.total_backlinks > allLinks.total && (
     <span>· website có tổng <strong className="text-gray-400">{profile.total_backlinks.toLocaleString("vi-VN")}</strong> backlink; mỗi lượt quét lấy <strong className="text-gray-400">{(allLinks.scan_limit ?? 300).toLocaleString("vi-VN")}</strong> website khác nhau có Domain Rank cao nhất, mỗi website một link</span>
   )}
 </div>
 <div className="overflow-x-auto">
 <table className="w-full text-xs"><thead><tr className="text-gray-500 border-b border-gray-800"><th className="p-3 text-left cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("source")}>Source</th><th className="p-3 text-left cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("target")}>Target</th><th className="p-3 cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("dr")}>DR</th><th className="p-3 cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("link_type")}>Type</th><th className="p-3 cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("anchor")}>Anchor</th><th className="p-3 cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("link_status")}>Trạng thái</th></tr></thead>
 <tbody>{allLinks.items.map((l: BacklinkRow, i: number) => (
 <tr key={l.id ?? i} className="border-b border-gray-800/50 hover:bg-gray-800/20">
 <td className="p-3 text-blue-400 truncate max-w-[220px]" title={l.source_url}>{l.source_domain}</td>
 <td className="p-3 text-gray-400 truncate max-w-[180px]" title={l.target_url}>{l.target_url}</td>
 <td className="p-3 text-center"><span className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${(l.domain_rating ?? 0) > 50 ? "bg-emerald-500/10 text-emerald-400" : (l.domain_rating ?? 0) > 20 ? "bg-amber-500/10 text-amber-400" : "bg-gray-500/10 text-gray-500"}`}>{l.domain_rating}</span></td>
 <td className="p-3 text-center">{l.link_type === "dofollow" ? <span className="text-emerald-400 text-[10px]">DoF</span> : <span className="text-gray-500 text-[10px]">NoF</span>}</td>
 <td className="p-3 text-gray-400 truncate max-w-[160px]" title={l.anchor_text || ""}>{l.anchor_text || "—"}</td>
 <td className="p-3 text-center">
   {l.entry_type === "new" ? <span className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-emerald-500/10 text-emerald-400">Mới</span>
    : l.entry_type === "lost" ? <span className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-red-500/10 text-red-400">Đã mất</span>
    : <span className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-gray-500/10 text-gray-500">Đang có</span>}
 </td>
 </tr>
 ))}</tbody></table>
 </div>
 </>
 )
 )}

 {activeTab === "new" && (
 newLinks.length === 0 ? (
 <div className="p-10 text-center text-gray-600"><TrendingUp size={32} className="mx-auto mb-2 opacity-30" />
 <p>Không có link nào được đánh dấu &quot;mới&quot;.</p>
 {allLinks.total ? (
 <p className="text-xs mt-1 text-gray-500 max-w-md mx-auto">
   Lượt quét đã tải <strong className="text-gray-400">{allLinks.total.toLocaleString("vi-VN")}</strong> link
   (xem tab <strong className="text-gray-400">Tất cả</strong>), nhưng DataForSEO không đánh dấu link nào là
   mới phát hiện trong lần rà gần đây. Đây là thông tin thật, không phải lỗi quét.
 </p>
 ) : profile?.total_backlinks ? (
 <p className="text-xs mt-1 text-gray-500 max-w-md mx-auto">
   Mới chỉ có SỐ TỔNG (<strong className="text-gray-400">{profile.total_backlinks.toLocaleString("vi-VN")}</strong> backlink),
   chưa tải được danh sách từng link. Bấm <strong className="text-gray-400">Scan Backlinks</strong> lại; nếu
   vẫn trống thì tài khoản DataForSEO chưa mở Backlinks API — khi đó có thể
   <a href="/link-building" className="text-indigo-400 hover:text-indigo-300"> Import CSV</a>
   {" "}từ Ahrefs/Semrush/Moz thay thế.
 </p>
 ) : (
 <p className="text-xs mt-1">Bấm &quot;Scan Backlinks&quot; để quét.</p>
 )}
 </div>
 ) : (
 <table className="w-full text-xs"><thead><tr className="text-gray-500 border-b border-gray-800"><th className="p-3 text-left cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("source")}>Source</th><th className="p-3 text-left cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("target")}>Target</th><th className="p-3 cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("dr")}>DR</th><th className="p-3 cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("link_type")}>Type</th><th className="p-3 cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("anchor")}>Anchor</th><th className="p-3 cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("quality_grade")}>Quality</th></tr></thead>
 <tbody>{newLinks.map((l, i) => (
 <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/20">
 <td className="p-3 text-blue-400 truncate max-w-[200px]">{l.source_domain}</td>
 <td className="p-3 text-gray-400 truncate max-w-[150px]">{l.target_url}</td>
 <td className="p-3 text-center"><span className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${l.domain_rating > 50 ? "bg-emerald-500/10 text-emerald-400" : l.domain_rating > 20 ? "bg-amber-500/10 text-amber-400" : "bg-gray-500/10 text-gray-500"}`}>{l.domain_rating}</span></td>
 <td className="p-3 text-center">{l.link_type === "dofollow" ? <span className="text-emerald-400 text-[10px]">DoF</span> : <span className="text-gray-500 text-[10px]">NoF</span>}</td>
 <td className="p-3 text-gray-400 truncate max-w-[120px]">{l.anchor_text || "—"}</td>
 <td className="p-3 text-center">{l.ai_quality_label ? <span title={`${l.ai_analysis || "Chưa có nhận xét"}${l.ai_scored ? "" : "\n(hạng suy từ Domain Rating, chưa qua đánh giá AI)"}`} className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${backlinkGradeStyle(l.ai_quality_label)} ${l.ai_scored ? "" : "opacity-60"}`}>{l.ai_scored ? "" : "~"}{l.ai_quality_label}</span> : <span className="text-gray-600">—</span>}</td>
 </tr>
 ))}</tbody></table>
 )
 )}

 {activeTab === "lost" && (
 lostLinks.length === 0 ? (
 <div className="p-10 text-center text-gray-600"><TrendingDown size={32} className="mx-auto mb-2 opacity-30" /><p>Không có backlinks bị mất gần đây.</p></div>
 ) : (
 <table className="w-full text-xs"><thead><tr className="text-gray-500 border-b border-gray-800"><th className="p-3 text-left cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("source_lost")}>Source</th><th className="p-3 text-left cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("target")}>Target</th><th className="p-3 cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("dr")}>DR</th><th className="p-3 cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("lost_reason")}>Reason</th><th className="p-3 cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("outreach_action")}>Action</th></tr></thead>
 <tbody>{lostLinks.map((l, i) => (
 <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/20">
 <td className="p-3 text-red-400 truncate max-w-[200px]">{l.source_domain}</td>
 <td className="p-3 text-gray-400 truncate max-w-[150px]">{l.target_url}</td>
 <td className="p-3 text-center font-bold">{l.domain_rating}</td>
 <td className="p-3 text-center text-amber-400 text-[10px]">{l.lost_reason || "unknown"}</td>
 <td className="p-3 text-center">
 {l.domain_rating > 40 && (
 <button 
 onClick={() => setOutreachData({ sourceDomain: l.source_domain, targetUrl: l.target_url })}
 className="text-[10px] text-indigo-400 hover:text-indigo-300 flex items-center gap-1 mx-auto bg-indigo-500/10 px-2 py-1 rounded transition-colors"
 >
 <Mail size={10} />Outreach
 </button>
 )}
 </td>
 </tr>
 ))}</tbody></table>
 )
 )}

 {activeTab === "toxic" && (
 toxicLinks.length === 0 ? (
 <div className="p-10 text-center text-gray-600"><Shield size={32} className="mx-auto mb-2 opacity-30" /><p>Không phát hiện toxic links.</p></div>
 ) : (
 <div><table className="w-full text-xs"><thead><tr className="text-gray-500 border-b border-gray-800"><th className="p-3 text-left cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("toxic_domain")}>Domain</th><th className="p-3 cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("dr")}>DR</th><th className="p-3 cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("spam_score")}>Spam Score</th><th className="p-3 cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("toxic_reason")}>Reason</th><th className="p-3 cursor-help decoration-dotted underline underline-offset-4 decoration-gray-700" title={glossaryTitle("disavow")}>Disavow</th></tr></thead>
 <tbody>{toxicLinks.map((t, i) => (
 <tr key={i} className="border-b border-gray-800/50"><td className="p-3 text-red-400">{t.source_domain}</td><td className="p-3 text-center">{t.domain_rating}</td><td className="p-3 text-center text-red-400">{t.spam_score}%</td><td className="p-3 text-gray-500 text-[10px]">{t.toxic_reason}</td><td className="p-3 text-center">{t.disavow_recommended ? <span className="text-red-400 text-[10px]">⚠️ Yes</span> : <span className="text-gray-600">—</span>}</td></tr>
 ))}</tbody></table>
 <div className="p-3 border-t border-gray-800 flex justify-end">
 <button 
 onClick={fetchDisavow}
 className="text-xs bg-red-500/10 text-red-400 border border-red-500/20 px-3 py-1.5 rounded-lg flex items-center gap-1.5 hover:bg-red-500/20 transition-colors"
 >
 <Download size={12} /> Xuất Disavow File
 </button>
 </div></div>
 )
 )}

 {activeTab === "gap" && (
 <CompetitorGapPanel workspaceId={workspaceId} />
 )}

 {activeTab === "velocity" && (
 <VelocityTab workspaceId={workspaceId} />
 )}
 </div>

 {outreachData && (
 <OutreachEmailModal
 workspaceId={workspaceId}
 sourceDomain={outreachData.sourceDomain}
 targetUrl={outreachData.targetUrl}
 onClose={() => setOutreachData(null)}
 />
 )}
 </div>
 );
}
