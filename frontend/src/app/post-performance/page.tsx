"use client";

import React, { useState, useEffect } from "react";
import { BarChart3, TrendingUp, Link as LinkIcon, Calendar, ArrowRight, Loader2, MousePointerClick, Eye, Hash } from "lucide-react";
import { getUrlWorkspaceId } from "@/lib/workspaceUrl";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

export default function PostPerformancePage() {
 const [articles, setArticles] = useState<any[]>([]);
 const [loading, setLoading] = useState(true);
 const [selectedArticleId, setSelectedArticleId] = useState<string | null>(null);
 
 // Performance stat state
 const [perfData, setPerfData] = useState<any>(null);
 const [perfLoading, setPerfLoading] = useState(false);
 const [perfError, setPerfError] = useState<string | null>(null);

 useEffect(() => {
 fetchArticles();
 }, []);

 const fetchArticles = async () => {
 setLoading(true);
 try {
 const workspaceId = getUrlWorkspaceId();
 const now = new Date();
 const monthStr = `${now.getFullYear()}-${(now.getMonth() + 1).toString().padStart(2, '0')}`;
 const res = await fetch(`${API}/api/v1/articles/calendar/${workspaceId}?month=${monthStr}`);
 const data = await res.json();

 let all: any[] = [];
 if (data.articles_by_date) {
 Object.values(data.articles_by_date).forEach((arr: any) => {
 all.push(...arr);
 });
 }

 const published = all.filter(a => a.status === "published" && a.wp_post_url);
 setArticles(published);
 } catch (err) {
 console.error(err);
 } finally {
 setLoading(false);
 }
 };

 useEffect(() => {
 if (!selectedArticleId) return;
 const fetchPerf = async () => {
 setPerfLoading(true);
 setPerfError(null);
 setPerfData(null);
 try {
 const res = await fetch(`${API}/api/v1/projects/article-performance/${selectedArticleId}?days=30`);
 const data = await res.json();
 if (data.success) {
 setPerfData(data.data);
 } else {
 setPerfError(data.error || "Lỗi tải dữ liệu performance.");
 }
 } catch (err) {
 setPerfError("Lỗi kết nối.");
 } finally {
 setPerfLoading(false);
 }
 };
 fetchPerf();
 }, [selectedArticleId]);

 return (
 <div className="flex flex-col md:flex-row h-screen bg-[#0D0F11] text-gray-300">

 {/* LEFT SIDEBAR: Article List */}
 <div className="w-full md:w-[320px] md:shrink-0 max-h-[40vh] md:max-h-none border-b md:border-b-0 md:border-r border-gray-800 flex flex-col bg-[#1A1D21]">
 <div className="p-4 border-b border-gray-800">
 <h2 className="text-white font-bold flex items-center gap-2">
 <TrendingUp size={18} className="text-purple-400" />
 Post Performance (GSC)
 </h2>
 <p className="text-xs text-gray-500 mt-1">Chọn bài viết (Published) để xem dữ liệu thật</p>
 </div>
 
 <div className="flex-1 overflow-y-auto p-4 space-y-3">
 {loading ? (
 <div className="flex justify-center py-10"><Loader2 className="animate-spin text-gray-500" /></div>
 ) : articles.length === 0 ? (
 <p className="text-xs text-gray-500 text-center py-10">Chưa có bài viết published nào có URL.</p>
 ) : (
 articles.map(a => (
 <div 
 key={a.id} 
 onClick={() => setSelectedArticleId(a.id)}
 className={`p-3 rounded-lg border cursor-pointer transition-all ${
 selectedArticleId === a.id 
 ? "bg-purple-900/20 border-purple-500/50" 
 : "bg-[#0D0F11] border-gray-800 hover:border-gray-600"
 }`}
 >
 <h3 className="text-sm font-semibold text-white tracking-wide truncate">{a.title}</h3>
 <div className="flex gap-2 text-[10px] text-gray-500 mt-2 items-center">
 <Calendar size={12} /> 
 {a.published_at ? new Date(a.published_at).toLocaleDateString("vi-VN") : "Unknown"}
 <LinkIcon size={12} className="ml-2" />
 <a href={a.wp_post_url} target="_blank" rel="noreferrer" className="text-blue-400 hover:underline truncate" onClick={e => e.stopPropagation()}>
 Link
 </a>
 </div>
 </div>
 ))
 )}
 </div>
 </div>

 {/* RIGHT SIDE: Performance Dashboard */}
 <div className="flex-1 min-w-0 overflow-y-auto p-4 md:p-8">
 {!selectedArticleId ? (
 <div className="min-h-[50vh] md:h-full flex flex-col items-center justify-center text-center text-gray-600 px-4">
 <BarChart3 size={48} className="mb-4 opacity-50 shrink-0" />
 <p className="max-w-xs">Chọn bài viết ở danh sách bên trái để xem hiệu suất</p>
 </div>
 ) : perfLoading ? (
 <div className="min-h-[50vh] md:h-full flex flex-col items-center justify-center text-center text-gray-500 px-4">
 <Loader2 size={32} className="animate-spin mb-4 text-purple-500 shrink-0" />
 <p>Đang tải dữ liệu GSC trực tiếp...</p>
 </div>
 ) : perfError ? (
 <div className="min-h-[50vh] md:h-full flex flex-col items-center justify-center text-center text-red-400 px-4">
 <p>Error: {perfError}</p>
 </div>
 ) : perfData ? (
 <div className="max-w-5xl mx-auto">
 <div className="mb-8">
 <h1 className="text-xl md:text-2xl font-bold text-white mb-2 truncate" title={perfData.url}>
 {articles.find(a => a.id === selectedArticleId)?.title}
 </h1>
 <a href={perfData.url} target="_blank" rel="noreferrer" className="text-sm text-blue-400 hover:underline flex items-center gap-1">
 {perfData.url} <ArrowRight size={14} />
 </a>
 </div>

 {/* Top Stats */}
 <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
 <div className="bg-[#1A1D21] border border-gray-800 p-5 rounded-xl">
 <p className="text-xs text-gray-400 flex items-center gap-2 mb-2"><MousePointerClick size={14} /> Total Clicks</p>
 <p className="text-xl md:text-2xl font-bold text-blue-400">{perfData.total_clicks?.toLocaleString()}</p>
 </div>
 <div className="bg-[#1A1D21] border border-gray-800 p-5 rounded-xl">
 <p className="text-xs text-gray-400 flex items-center gap-2 mb-2"><Eye size={14} /> Impressions</p>
 <p className="text-xl md:text-2xl font-bold text-purple-400">{perfData.total_impressions?.toLocaleString()}</p>
 </div>
 <div className="bg-[#1A1D21] border border-gray-800 p-5 rounded-xl">
 <p className="text-xs text-gray-400 flex items-center gap-2 mb-2"><TrendingUp size={14} /> Avg. CTR</p>
 <p className="text-xl md:text-2xl font-bold text-emerald-400">{perfData.avg_ctr}%</p>
 </div>
 <div className="bg-[#1A1D21] border border-gray-800 p-5 rounded-xl">
 <p className="text-xs text-gray-400 flex items-center gap-2 mb-2"><Hash size={14} /> Avg. Position</p>
 <p className="text-xl md:text-2xl font-bold text-amber-400">{perfData.avg_position}</p>
 </div>
 </div>

 <div className="grid grid-cols-1 sm:grid-cols-3 gap-8">
 {/* Chart Area */}
 <div className="col-span-2 bg-[#1A1D21] border border-gray-800 p-6 rounded-xl">
 <h3 className="text-white font-semibold mb-4 text-sm uppercase tracking-wide">Trend (30 days)</h3>
 {perfData.trend && perfData.trend.length > 0 ? (
 <div className="h-[250px] w-full flex items-end justify-between p-2">
 {/* Extremely Simple CSS Bar Chart for clicks */}
 {perfData.trend.map((t: any, i: number) => {
 const maxClick = Math.max(...perfData.trend.map((x: any) => x.clicks), 1);
 const h = (t.clicks / maxClick) * 100;
 return (
 <div key={i} className="flex flex-col items-center gap-2 group relative w-full px-0.5">
 <div className="hidden group-hover:block absolute -top-8 bg-black text-white text-[10px] px-2 py-1 rounded whitespace-nowrap z-10">
 {t.date}: {t.clicks} clicks
 </div>
 <div className="w-full bg-blue-500/50 rounded-t-sm hover:bg-blue-400 transition-colors" style={{ height: `${Math.max(h, 1)}%` }} />
 </div>
 );
 })}
 </div>
 ) : (
 <p className="text-xs text-gray-500 text-center py-10">Không có dữ liệu lượt nhấp trong 30 ngày qua.</p>
 )}
 </div>

 {/* Top Keywords */}
 <div className="bg-[#1A1D21] border border-gray-800 p-6 rounded-xl">
 <h3 className="text-white font-semibold mb-4 text-sm uppercase tracking-wide">Top Keywords Ranking</h3>
 {perfData.keywords && perfData.keywords.length > 0 ? (
 <div className="space-y-4">
 {perfData.keywords.map((kw: any, i: number) => (
 <div key={i} className="flex justify-between items-center bg-[#0D0F11] p-3 rounded-lg border border-gray-800">
 <div className="overflow-hidden flex-1 pr-2">
 <p className="text-sm text-gray-200 truncate" title={kw.keyword}>{kw.keyword}</p>
 <p className="text-[10px] text-gray-500 mt-1">CTR: {kw.ctr}% · Clicks: {kw.clicks}</p>
 </div>
 <div className="w-8 h-8 rounded-full bg-amber-500/10 flex items-center justify-center text-amber-400 font-bold text-xs ring-1 ring-amber-500/20">
 {kw.position}
 </div>
 </div>
 ))}
 </div>
 ) : (
 <p className="text-xs text-gray-500 text-center py-10">Chưa xếp hạng cho từ khoá nào.</p>
 )}
 </div>
 </div>

 </div>
 ) : null}
 </div>
 </div>
 );
}
