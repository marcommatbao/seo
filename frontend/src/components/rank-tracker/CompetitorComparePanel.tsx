import React, { useState, useEffect } from "react";
import { Loader2, GitCompare, RefreshCw, Plus, X } from "lucide-react";
import { toast } from "sonner";

export const CompetitorComparePanel = ({ workspaceId, keywords }: { workspaceId: number, keywords: any[] }) => {
 const [competitors, setCompetitors] = useState<string[]>([]);
 const [newComp, setNewComp] = useState("");
 const [data, setData] = useState<any[]>([]);
 const [loading, setLoading] = useState(false);
 const [isOpen, setIsOpen] = useState(false);

 const fetchComparison = async () => {
 if (competitors.length === 0) return;
 setLoading(true);
 try {
 const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL ?? ""}/api/v1/rank-tracker/competitors`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 workspace_id: workspaceId,
 keyword_ids: keywords.map(k => k.id),
 competitor_domains: competitors
 })
 });
 const result = await res.json();
 setData(result);
 } catch (e) {
 console.error(e);
 toast.error("Lỗi khi fetch competitor ranks");
 } finally {
 setLoading(false);
 }
 };

 useEffect(() => {
 if (isOpen && competitors.length > 0) {
 fetchComparison();
 }
 }, [isOpen, competitors]);

 const addCompetitor = () => {
 if (!newComp.trim()) return;
 let clean = newComp.trim().replace(/^https?:\/\//, "").replace(/\/$/, "");
 if (!competitors.includes(clean)) {
 setCompetitors([...competitors, clean]);
 }
 setNewComp("");
 };

 const removeCompetitor = (c: string) => {
 setCompetitors(competitors.filter(x => x !== c));
 setData(data.filter(x => x.competitor_domain !== c));
 };

 // Group data by keyword
 const groupedData = keywords.map(kw => {
 const compRanks = competitors.reduce((acc, comp) => {
 const entry = data.find(d => d.keyword === kw.keyword && d.competitor_domain === comp);
 acc[comp] = entry ? entry.competitor_position : null;
 return acc;
 }, {} as any);
 return {
 keyword: kw.keyword,
 yourPos: kw.current_position,
 ...compRanks
 };
 });

 return (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden mb-6">
 <div 
 className="p-4 flex items-center justify-between cursor-pointer hover:bg-white/5 transition-colors"
 onClick={() => setIsOpen(!isOpen)}
 >
 <div className="flex items-center gap-2 text-white font-semibold">
 <GitCompare size={18} className="text-violet-400" />
 So Sánh Thứ Hạng Đối Thủ 
 <span className="text-gray-500 text-xs font-normal px-2 py-0.5 bg-gray-800 rounded-full">Phase 3</span>
 </div>
 <button className="text-gray-400">
 {isOpen ? "Thu gọn" : "Mở rộng"}
 </button>
 </div>

 {isOpen && (
 <div className="p-4 border-t border-gray-800 bg-[#141618]">
 <div className="flex flex-wrap gap-2 mb-4 items-center">
 {competitors.map(c => (
 <div key={c} className="flex items-center gap-1.5 px-3 py-1.5 bg-violet-500/10 border border-violet-500/20 text-violet-300 rounded-lg text-sm">
 {c}
 <button onClick={() => removeCompetitor(c)} className="hover:text-red-400"><X size={14}/></button>
 </div>
 ))}
 
 {competitors.length < 5 && (
 <div className="flex items-center gap-2">
 <input 
 value={newComp} 
 onChange={e => setNewComp(e.target.value)} 
 onKeyDown={e => e.key === "Enter" && addCompetitor()}
 placeholder="Thêm tên miền đối thủ (vd: ahrefs.com)" 
 className="bg-[#1A1D21] border border-gray-700 text-white text-sm rounded-lg px-3 py-1.5 focus:outline-none focus:border-violet-500 w-64" 
 />
 <button onClick={addCompetitor} className="bg-white/10 p-1.5 rounded-lg hover:bg-white/20 text-white transition-colors">
 <Plus size={16} />
 </button>
 </div>
 )}
 
 {competitors.length > 0 && (
 <button onClick={fetchComparison} disabled={loading} className="ml-auto text-xs flex items-center gap-1 px-3 py-1.5 bg-white/5 hover:bg-white/10 rounded border border-white/10 transition-colors">
 {loading ? <Loader2 size={12} className="animate-spin" /> : <RefreshCw size={12} />}
 Làm mới
 </button>
 )}
 </div>

 {competitors.length === 0 ? (
 <div className="py-8 text-center text-gray-500 text-sm">
 Thêm tên miền đối thủ ở trên để bắt đầu so sánh thứ hạng trực tiếp. Dữ liệu lấy từ top 100 kết quả tìm kiếm đã check gần nhất!
 </div>
 ) : (
 <div className="overflow-x-auto">
 <table className="w-full text-xs">
 <thead>
 <tr className="text-gray-500 border-b border-gray-800">
 <th className="p-3 text-left font-medium min-w-[200px]">Keyword</th>
 <th className="p-3 text-center font-medium bg-gray-800/20 text-white border-l border-gray-800">Dự án của bạn</th>
 {competitors.map(c => (
 <th key={c} className="p-3 text-center font-medium border-l border-gray-800">{c}</th>
 ))}
 </tr>
 </thead>
 <tbody>
 {groupedData.map((row, i) => (
 <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/20 transition-colors">
 <td className="p-3 text-gray-300 font-medium">{row.keyword}</td>
 <td className="p-3 text-center border-l border-gray-800 font-bold text-emerald-400">
 {row.yourPos ? `#${row.yourPos}` : "—"}
 </td>
 {competitors.map(c => (
 <td key={c} className={`p-3 text-center border-l border-gray-800 ${
 row[c] && row.yourPos && row[c] < row.yourPos ? "text-red-400 font-bold" // Đối thủ cao hơn
 : row[c] && row.yourPos && row[c] > row.yourPos ? "text-green-500" // Đối thủ thấp hơn
 : row[c] ? "text-yellow-500" // Cùng hạng (hiếm) hoặc dự án của bạn None
 : "text-gray-600"
 }`}>
 {row[c] ? `#${row[c]}` : "—"}
 </td>
 ))}
 </tr>
 ))}
 </tbody>
 </table>
 </div>
 )}
 </div>
 )}
 </div>
 );
};
