import React, { useState } from "react";
import { ExternalLink, Search, Loader2, Plus, X, ArrowRight } from "lucide-react";
import { toast } from "sonner";

export function CompetitorGapPanel({ workspaceId }: { workspaceId: number }) {
 const [competitors, setCompetitors] = useState<string[]>([]);
 const [input, setInput] = useState("");
 const [gaps, setGaps] = useState<any[]>([]);
 const [analyzing, setAnalyzing] = useState(false);

 const handleAdd = (e?: React.FormEvent) => {
 if (e) e.preventDefault();
 const val = input.trim().toLowerCase().replace(/^https?:\/\//, "").replace(/\/$/, "");
 if (!val) return;
 if (competitors.includes(val)) {
 toast.error("Đối thủ này đã được thêm!");
 return;
 }
 if (competitors.length >= 5) {
 toast.error("Tối đa 5 đối thủ!");
 return;
 }
 setCompetitors([...competitors, val]);
 setInput("");
 };

 const removeCompetitor = (c: string) => {
 setCompetitors(competitors.filter(x => x !== c));
 };

 const handleAnalyze = async () => {
 if (competitors.length === 0) {
 toast.error("Vui lòng thêm ít nhất 1 đối thủ.");
 return;
 }
 setAnalyzing(true);
 try {
 const API = process.env.NEXT_PUBLIC_API_URL ?? "";
 const res = await fetch(`${API}/api/v1/backlinks/competitor-gap`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 workspace_id: workspaceId,
 competitor_domains: competitors,
 }),
 });
 if (res.ok) {
 const data = await res.json();
 setGaps(data.gaps || []);
 if ((data.gaps || []).length === 0) {
 toast.info("Không tìm thấy gap nào giữa bạn và các đối thủ này.");
 }
 } else {
 toast.error("Phân tích lỗi từ máy chủ.");
 }
 } catch (e) {
 toast.error("Mất kết nối mạng.");
 } finally {
 setAnalyzing(false);
 }
 };

 return (
 <div className="flex flex-col h-full bg-[#1A1D21]">
 {/* Search Header */}
 <div className="p-4 border-b border-gray-800 flex gap-4">
 <div className="flex-1">
 <form onSubmit={handleAdd} className="relative">
 <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" size={16} />
 <input
 type="text"
 value={input}
 onChange={e => setInput(e.target.value)}
 placeholder="VD: ahrefs.com, semrush.com..."
 className="w-full bg-[#111315] border border-gray-800 text-sm text-gray-200 rounded-lg pl-10 pr-4 py-2 outline-none focus:border-indigo-500/50 transition-colors"
 />
 <button type="submit" className="absolute right-2 top-1/2 -translate-y-1/2 text-indigo-400 hover:text-indigo-300">
 <Plus size={18} />
 </button>
 </form>
 <div className="flex flex-wrap gap-2 mt-3">
 {competitors.map(c => (
 <span key={c} className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-indigo-500/10 text-indigo-400 border border-indigo-500/20 text-xs">
 {c}
 <button onClick={() => removeCompetitor(c)} className="hover:text-white"><X size={12} /></button>
 </span>
 ))}
 </div>
 </div>
 <div className="w-[150px] flex items-start">
 <button
 onClick={handleAnalyze}
 disabled={analyzing || competitors.length === 0}
 className="w-full h-[38px] flex items-center justify-center gap-2 bg-indigo-500 hover:bg-indigo-400 disabled:bg-gray-800 disabled:opacity-50 text-white font-medium rounded-lg text-sm transition-colors"
 >
 {analyzing ? <Loader2 size={16} className="animate-spin" /> : <ArrowRight size={16} />}
 Phân tích
 </button>
 </div>
 </div>

 {/* Results Table */}
 <div className="flex-1 overflow-auto">
 {gaps.length === 0 && !analyzing ? (
 <div className="p-10 text-center text-gray-600">
 <Search size={32} className="mx-auto mb-2 opacity-30" />
 <p className="font-medium text-white mb-1">Link Intersect Tool 🔗</p>
 <p>Nhập domains đối thủ (tối đa 5) để phân tích Link Intersect.</p>
 <p className="text-xs mt-1 text-gray-500">Chức năng sẽ tìm domains đang link cho đối thủ nhưng chưa link cho bạn.</p>
 </div>
 ) : analyzing ? (
 <div className="p-10 flex flex-col items-center justify-center text-gray-500">
 <Loader2 size={32} className="animate-spin text-indigo-500 mb-2" />
 <p className="text-sm">Đang so sánh chéo hàng ngàn backlinks...</p>
 </div>
 ) : (
 <table className="w-full text-xs text-left">
 <thead>
 <tr className="border-b border-gray-800 text-gray-500 bg-[#1A1D21] sticky top-0">
 <th className="p-3 font-medium">Domain Nguồn</th>
 <th className="p-3 font-medium text-center">Domain Rating (DR)</th>
 <th className="p-3 font-medium text-center">Opportunity Level</th>
 <th className="p-3 font-medium">Đối thủ có Link</th>
 </tr>
 </thead>
 <tbody>
 {gaps.map((g, idx) => (
 <tr key={idx} className="border-b border-gray-800/50 hover:bg-gray-800/30 transition-colors">
 <td className="p-3 font-medium text-blue-400">{g.source_domain}</td>
 <td className="p-3 text-center">
 <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${g.domain_rating >= 50 ? 'bg-emerald-500/10 text-emerald-400' : g.domain_rating >= 25 ? 'bg-amber-500/10 text-amber-400' : 'bg-gray-500/10 text-gray-400'}`}>
 {g.domain_rating}
 </span>
 </td>
 <td className="p-3 text-center">
 <span className={`px-2 py-0.5 rounded text-[10px] ${g.opportunity_level === "high" ? "bg-emerald-500/20 text-emerald-400" : "bg-gray-800 text-gray-400"}`}>
 {g.opportunity_level === "high" ? "Cao" : "Thấp"}
 </span>
 </td>
 <td className="p-3">
 <div className="flex gap-1 flex-wrap">
 {(g.links_to_competitors || []).map((c: string, ci: number) => (
 <span key={ci} className="bg-gray-800 text-gray-400 px-1.5 py-0.5 rounded text-[10px] border border-gray-700">
 {c}
 </span>
 ))}
 </div>
 </td>
 </tr>
 ))}
 </tbody>
 </table>
 )}
 </div>
 </div>
 );
}
