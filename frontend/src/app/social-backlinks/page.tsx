"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
 Share2, RefreshCw, Loader2, List, Activity, BarChart3, Target,
 TrendingUp, CheckCircle, XCircle
} from "lucide-react";
import { toast } from "sonner";
import { WorkspaceSwitcher } from "@/components/WorkspaceSwitcher";
import { SocialDashboardTab } from "@/components/social-backlinks/SocialDashboardTab";
import { SocialBacklinksTable } from "@/components/social-backlinks/SocialBacklinksTable";
import { PlatformStatsTab } from "@/components/social-backlinks/PlatformStatsTab";
import { TopPagesTab } from "@/components/social-backlinks/TopPagesTab";
import { AnchorTextTab } from "@/components/social-backlinks/AnchorTextTab";
import IndexDoctorTab from "@/components/social-backlinks/IndexDoctorTab";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

export default function SocialBacklinksPage() {
 const [workspaces, setWorkspaces] = useState<any[]>([]);
 const [workspaceId, setWorkspaceId] = useState(1);
 const [loading, setLoading] = useState(true);
 const [scanning, setScanning] = useState(false);
 const [crawlResult, setCrawlResult] = useState<any>(null);
 const [activeTab, setActiveTab] = useState<"dashboard" | "backlinks" | "platforms" | "toppages" | "anchors" | "doctor">("dashboard");
 const [dashboardData, setDashboardData] = useState<any>(null);

 const fetchDashboard = useCallback(async () => {
 try {
 setLoading(true);
 const res = await fetch(`${API}/api/v1/social-backlinks/dashboard/${workspaceId}`);
 if (res.ok) setDashboardData(await res.json());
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

 useEffect(() => {
 if (workspaceId) fetchDashboard();
 }, [workspaceId, fetchDashboard]);

 const handleCrawlNow = async () => {
 setScanning(true);
 setCrawlResult(null);
 toast.info("🔍 Đang kiểm tra trạng thái index tất cả social links...");
 try {
 const res = await fetch(`${API}/api/v1/social-backlinks/crawl-now/${workspaceId}`, { method: "POST" });
 if (res.ok) {
 const data = await res.json();
 if (data.success === false) {
 // Backend từ chối kiểm tra (chưa cấu hình DataForSEO) — KHÔNG báo xanh
 // như thể vừa crawl xong; không có link nào được cập nhật.
 setCrawlResult(null);
 toast.error(data.message || "Chưa thể kiểm tra chỉ mục thật — DataForSEO chưa cấu hình.");
 return;
 }
 setCrawlResult(data);
 toast.success(`✅ Đã kiểm tra ${data.total_checked} links — ${data.newly_indexed} links mới được index!`);
 fetchDashboard(); // Refresh dashboard immediately
 } else {
 toast.error("Lỗi khi crawl");
 }
 } catch (e) {
 toast.error("Lỗi kết nối server");
 } finally {
 setScanning(false);
 }
 };

 const tabs = [
 { key: "dashboard", label: "Tổng quan", icon: <Activity size={14} /> },
 { key: "backlinks", label: "Backlinks", icon: <List size={14} /> },
 { key: "platforms", label: "Platforms", icon: <BarChart3 size={14} /> },
 { key: "toppages", label: "Top Pages", icon: <TrendingUp size={14} /> },
 { key: "anchors", label: "Anchor Text", icon: <Target size={14} /> },
 { key: "doctor", label: "Index Doctor", icon: <RefreshCw size={14} /> },
 ];

 return (
 <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-3 md:p-6">
 {/* Header */}
 <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
 <div>
 <h1 className="text-xl md:text-2xl font-bold text-white flex items-center gap-3">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-pink-500 to-rose-600 flex items-center justify-center">
 <Share2 size={20} className="text-white" />
 </div>
 Social Backlink Hub
 <span className="text-xs bg-pink-500/10 text-pink-400 border border-pink-500/30 px-2 py-0.5 rounded-full">Module 17</span>
 </h1>
 <p className="text-gray-500 mt-1 text-sm">Quản lý & Theo dõi Index từ kênh Social — Thị trường Việt Nam</p>
 </div>
 <div className="flex items-center gap-2 flex-wrap">
 <WorkspaceSwitcher value={workspaceId} onChange={setWorkspaceId} />
 <button
 onClick={handleCrawlNow}
 disabled={scanning}
 className="bg-pink-600 hover:bg-pink-500 text-white font-bold py-2 px-4 rounded-lg flex items-center gap-2 text-sm disabled:opacity-50 transition-all"
 >
 {scanning ? <Loader2 size={14} className="animate-spin" /> : <RefreshCw size={14} />}
 {scanning ? "Đang kiểm tra..." : "Crawl Now"}
 </button>
 </div>
 </div>

 {/* Crawl Now Result Banner */}
 {crawlResult && (
 <div className="mb-4 bg-emerald-500/10 border border-emerald-500/30 rounded-xl p-4 flex items-center justify-between animate-in fade-in">
 <div className="flex items-center gap-3">
 <CheckCircle className="text-emerald-400" size={20} />
 <div>
 <p className="text-emerald-400 text-sm font-bold">Crawl hoàn tất!</p>
 <p className="text-gray-400 text-xs">
 Đã kiểm tra <strong className="text-white">{crawlResult.total_checked}</strong> links —{" "}
 <strong className="text-emerald-400">{crawlResult.newly_indexed}</strong> links mới index —{" "}
 Tỷ lệ index: <strong className="text-white">{crawlResult.index_rate}%</strong>
 </p>
 </div>
 </div>
 <button onClick={() => setCrawlResult(null)} className="text-gray-500 hover:text-white">
 <XCircle size={16} />
 </button>
 </div>
 )}

 {/* Tabs */}
 <div className="flex gap-2 mb-4 overflow-x-auto pb-1">
 {tabs.map(t => (
 <button key={t.key} onClick={() => setActiveTab(t.key as any)}
 className={`px-4 py-2.5 rounded-lg text-sm font-medium flex items-center gap-2 transition-all whitespace-nowrap ${
 activeTab === t.key
 ? "bg-pink-500/20 text-pink-400 border border-pink-500/30"
 : "bg-[#1A1D21] text-gray-500 border border-gray-800 hover:text-gray-300"
 }`}
 >
 {t.icon}{t.label}
 </button>
 ))}
 </div>

 {/* Main Content */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5 min-h-[500px]">
 {loading && activeTab === "dashboard" ? (
 <div className="h-[400px] flex items-center justify-center">
 <Loader2 className="text-pink-500 animate-spin" size={32} />
 </div>
 ) : (
 <>
 {activeTab === "dashboard" && <SocialDashboardTab data={dashboardData} />}
 {activeTab === "backlinks" && <SocialBacklinksTable workspaceId={workspaceId} />}
 {activeTab === "platforms" && <PlatformStatsTab workspaceId={workspaceId} />}
 {activeTab === "toppages" && <TopPagesTab workspaceId={workspaceId} />}
 {activeTab === "anchors" && <AnchorTextTab workspaceId={workspaceId} />}
 {activeTab === "doctor" && <IndexDoctorTab />}
 </>
 )}
 </div>
 </div>
 );
}
