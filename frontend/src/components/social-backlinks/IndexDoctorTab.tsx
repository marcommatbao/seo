"use client";

import { useState, useEffect } from "react";
import { Link2, Stethoscope, AlertTriangle, Info, CheckCircle2, RefreshCw } from "lucide-react";
import { toast } from "sonner";

interface Cause {
 code: string;
 label: string;
 severity: "info" | "warning" | "error";
}

interface Diagnosis {
 backlink_id: number;
 profile_url: string;
 platform_name: string;
 target_url: string;
 causes: Cause[];
 solutions: string[];
}

interface DoctorResponse {
 not_indexed_total: number;
 diagnoses: Diagnosis[];
}

export default function IndexDoctorTab() {
 const API = process.env.NEXT_PUBLIC_API_URL ?? "";
 const [data, setData] = useState<DoctorResponse | null>(null);
 const [loading, setLoading] = useState(true);

 const fetchDoctorData = async () => {
 try {
 setLoading(true);
 const wsId = 1;
 const res = await fetch(`${API}/api/v1/social-backlinks/index-doctor/${wsId}`);
 if (!res.ok) throw new Error("Failed to fetch Index Doctor data");
 const json = await res.json();
 setData(json);
 } catch (err) {
 console.error(err);
 toast.error("Không thể tải dữ liệu chẩn đoán Index.");
 } finally {
 setLoading(false);
 }
 };

 useEffect(() => {
 fetchDoctorData();
 }, []);

 // Không có kênh nào để "ping" Google cho trang trên site người khác (Google đã bỏ ping
 // sitemap từ 2023) — trước đây nút chỉ hiện thông báo thành công giả. Nay mở tìm kiếm
 // Google đúng URL để người dùng tự xem đã có trong kết quả chưa.
 const handleCheckOnGoogle = (url: string) => {
 window.open(`https://www.google.com/search?q=${encodeURIComponent(`"${url}"`)}`, "_blank", "noopener,noreferrer");
 };

 if (loading) {
 return (
 <div className="flex h-64 items-center justify-center rounded-xl border border-gray-800/60 bg-gray-900/20">
 <div className="flex flex-col items-center gap-3">
 <RefreshCw className="h-6 w-6 animate-spin text-purple-500" />
 <span className="text-sm text-gray-400">Đang quét và chẩn đoán dữ liệu...</span>
 </div>
 </div>
 );
 }

 if (!data?.diagnoses.length) {
 return (
 <div className="flex h-64 flex-col items-center justify-center gap-4 rounded-xl border border-emerald-900/30 bg-emerald-900/10 text-center">
 <div className="rounded-full bg-emerald-500/20 p-4">
 <CheckCircle2 className="h-8 w-8 text-emerald-400" />
 </div>
 <div>
 <h3 className="text-lg font-medium text-emerald-300">Tuyệt vời!</h3>
 <p className="text-sm text-emerald-400/80">Tất cả Backlink Social của bạn đều đã được Index.</p>
 </div>
 </div>
 );
 }

 const getSeverityColors = (sev: string) => {
 switch (sev) {
 case "error":
 return "bg-red-500/10 text-red-400 border-red-500/20";
 case "warning":
 return "bg-amber-500/10 text-amber-400 border-amber-500/20";
 default:
 return "bg-blue-500/10 text-blue-400 border-blue-500/20";
 }
 };

 const getSeverityIcon = (sev: string) => {
 switch (sev) {
 case "error":
 return <AlertTriangle className="mr-1.5 h-3.5 w-3.5" />;
 case "warning":
 return <AlertTriangle className="mr-1.5 h-3.5 w-3.5" />;
 default:
 return <Info className="mr-1.5 h-3.5 w-3.5" />;
 }
 };

 return (
 <div className="space-y-6">
 {/* Banner */}
 <div className="flex items-center gap-4 rounded-xl border border-indigo-500/30 bg-gradient-to-r from-indigo-900/20 to-purple-900/10 p-5 backdrop-blur-sm">
 <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-indigo-500/20 text-indigo-400 shadow-inner">
 <Stethoscope className="h-6 w-6" />
 </div>
 <div className="flex-1">
 <h2 className="text-lg font-semibold text-indigo-100">Index Doctor 🩺</h2>
 <p className="text-sm text-indigo-200/70">
 Hệ thống phát hiện có <strong className="text-white">{data.not_indexed_total} links</strong> chưa được Index. Xem nguyên nhân và hướng dẫn xử lý bên dưới.
 </p>
 </div>
 <button
 onClick={fetchDoctorData}
 className="flex items-center gap-2 rounded-lg border border-indigo-500/30 bg-indigo-500/10 px-4 py-2 text-sm font-medium text-indigo-300 transition-colors hover:bg-indigo-500/20"
 >
 <RefreshCw className="h-4 w-4" />
 Chẩn đoán lại
 </button>
 </div>

 {/* List */}
 <div className="grid gap-4">
 {data.diagnoses.map((d) => (
 <div key={d.backlink_id} className="rounded-xl border border-gray-800 bg-gray-900/50 p-5 transition-colors hover:border-gray-700 hover:bg-gray-800/50">
 <div className="mb-4 flex items-start justify-between">
 <div>
 <div className="flex items-center gap-2">
 <span className="text-sm font-medium text-gray-300">{d.platform_name}</span>
 <span className="text-gray-600">•</span>
 <a href={d.profile_url} target="_blank" rel="noopener noreferrer" className="flex items-center text-sm text-blue-400 hover:text-blue-300">
 <Link2 className="mr-1 h-3 w-3" />
 {new URL(d.profile_url).hostname + new URL(d.profile_url).pathname}
 </a>
 </div>
 <div className="mt-1 text-xs text-gray-500">
 Target: {d.target_url}
 </div>
 </div>
 <button 
 onClick={() => handleCheckOnGoogle(d.profile_url)}
 className="rounded-lg bg-emerald-500/10 px-3 py-1.5 text-xs font-medium text-emerald-400 transition-colors hover:bg-emerald-500/20"
 >
 Xem trên Google
 </button>
 </div>

 <div className="grid gap-4 md:grid-cols-2">
 {/* Nguyên nhân */}
 <div className="rounded-lg border border-gray-800/60 bg-gray-950/40 p-4">
 <h4 className="mb-3 text-xs font-semibold uppercase tracking-wider text-gray-500">Nguyên nhân (Chẩn đoán)</h4>
 <div className="flex flex-wrap gap-2">
 {d.causes.map((c, i) => (
 <span key={i} className={`flex items-center rounded-full border px-2.5 py-1 text-xs font-medium ${getSeverityColors(c.severity)}`}>
 {getSeverityIcon(c.severity)}
 {c.label}
 </span>
 ))}
 </div>
 </div>

 {/* Giải pháp */}
 <div className="rounded-lg border border-gray-800/60 bg-gray-950/40 p-4">
 <h4 className="mb-3 text-xs font-semibold uppercase tracking-wider text-gray-500">Đề xuất Khắc phục</h4>
 <ul className="space-y-2 text-sm text-gray-300">
 {d.solutions.map((s, i) => (
 <li key={i} className="flex items-start gap-2">
 <span className="mt-1 flex h-1.5 w-1.5 shrink-0 rounded-full bg-purple-500"></span>
 <span>{s}</span>
 </li>
 ))}
 {/* Default solution text */}
 {d.solutions.length === 0 && (
 <li className="text-gray-500 italic">Không có giải pháp cụ thể. Hãy thử chia sẻ link này lên nền tảng khác.</li>
 )}
 </ul>
 </div>
 </div>
 </div>
 ))}
 </div>
 </div>
 );
}
