"use client";

import React, { useState, useRef } from "react";
import { toast } from "sonner";
import { X, UploadCloud, CheckCircle, AlertTriangle } from "lucide-react";

const SOURCES = [
 { value: "ahrefs", label: "Ahrefs Export" },
 { value: "semrush", label: "Semrush Export" },
 { value: "moz", label: "Moz Export" },
 { value: "gsc", label: "Google Search Console" },
 { value: "manual", label: "CSV Tùy chỉnh" },
];

export default function ImportModal({
 workspaceId, onDone, onClose,
}: {
 workspaceId: number;
 onDone: () => void;
 onClose: () => void;
}) {
 const [source, setSource] = useState("ahrefs");
 const [file, setFile] = useState<File | null>(null);
 const [jobId, setJobId] = useState<number | null>(null);
 const [progress, setProgress] = useState<any>(null);
 const [done, setDone] = useState(false);
 const fileRef = useRef<HTMLInputElement>(null);
 const pollRef = useRef<any>(null);

 const API = process.env.NEXT_PUBLIC_API_URL ?? "";

 const handleUpload = async () => {
 if (!file) {
 toast.error("Chọn file CSV trước");
 return;
 }
 const formData = new FormData();
 formData.append("file", file);

 setJobId(1);
 setProgress({ status: "processing", progress: 50 });

 try {
 const res = await fetch(`${API}/api/v1/link-building/backlinks/import/csv?workspace_id=${workspaceId}&source=${source}`, {
 method: "POST",
 body: formData,
 });

 if (!res.ok) throw new Error("Upload failed");
 const data = await res.json();
 
 setProgress({
 status: "completed",
 imported_count: data.imported || 0,
 skipped_count: data.skipped || 0,
 error_count: 0
 });
 setDone(true);
 toast.success(`✅ Import xong! ${data.imported || 0} links`);
 } catch {
 toast.error("Upload thất bại");
 setJobId(null);
 setProgress(null);
 }
 };

 const handleDone = () => {
 onDone();
 };

 return (
 <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm"
 onClick={e => {
 if (e.target === e.currentTarget) onClose();
 }}>
 <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl w-full max-w-[520px] shadow-2xl overflow-hidden flex flex-col max-h-[90vh]">
 <div className="flex items-center justify-between p-5 border-b border-gray-800">
 <h2 className="text-lg font-bold text-white flex items-center gap-2">
 <UploadCloud size={20} className="text-blue-400" />
 Import Backlinks
 </h2>
 <button onClick={onClose} className="p-1 rounded-lg text-gray-400 hover:text-white hover:bg-gray-800 transition-colors">
 <X size={20} />
 </button>
 </div>

 {!done ? (
 <div className="p-5 flex flex-col gap-4 overflow-y-auto">
 {/* Source select */}
 <div>
 <label className="block text-xs text-gray-400 mb-2 font-medium">Nguồn dữ liệu</label>
 <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
 {SOURCES.map(s => (
 <button
 key={s.value}
 onClick={() => setSource(s.value)}
 className={`px-2 py-2 border rounded-lg text-xs text-center transition-colors ${source === s.value
 ? "border-blue-500 bg-blue-500/10 text-blue-400 font-semibold"
 : "border-gray-800 bg-[#111315] text-gray-400 hover:border-gray-700 hover:bg-gray-800/50"
 }`}
 >
 {s.label}
 </button>
 ))}
 </div>
 </div>

 {/* Instructions */}
 <div className="bg-blue-500/5 border border-blue-500/10 rounded-xl p-3 text-sm text-gray-400">
 {source === "ahrefs" && <p>Export từ Ahrefs → <strong className="text-gray-300">Site Explorer</strong> → Backlinks → Export CSV</p>}
 {source === "semrush" && <p>Export từ Semrush → <strong className="text-gray-300">Backlink Analytics</strong> → Backlinks → Export</p>}
 {source === "moz" && <p>Export từ Moz → <strong className="text-gray-300">Link Explorer</strong> → Inbound Links → Export CSV</p>}
 {source === "gsc" && <p>Export từ GSC → <strong className="text-gray-300">Links</strong> → External links → Download</p>}
 {source === "manual" && <p>CSV cần có cột: <code className="bg-black/30 px-1 py-0.5 rounded text-blue-300 mx-1">source_url</code>, <code className="bg-black/30 px-1 py-0.5 rounded text-blue-300 mx-1">target_url</code>, <code className="bg-black/30 px-1 py-0.5 rounded text-blue-300 mx-1">anchor_text</code>, <code className="bg-black/30 px-1 py-0.5 rounded text-blue-300 mx-1">domain_rating</code></p>}
 </div>

 {/* File drop zone */}
 <div
 className={`border-2 border-dashed rounded-xl p-10 flex flex-col items-center justify-center gap-2 cursor-pointer transition-colors ${file ? "border-blue-500 bg-blue-500/5" : "border-gray-700 bg-[#111315] hover:border-blue-400 hover:bg-gray-800/50"}`}
 onClick={() => fileRef.current?.click()}
 onDragOver={e => e.preventDefault()}
 onDrop={e => {
 e.preventDefault();
 const f = e.dataTransfer.files[0];
 if (f?.name.endsWith(".csv")) setFile(f);
 }}
 >
 {file ? (
 <>
 <CheckCircle size={32} className="text-emerald-400 mb-1" />
 <strong className="text-sm text-white">{file.name}</strong>
 <span className="text-xs text-gray-500">{(file.size / 1024).toFixed(0)} KB</span>
 </>
 ) : (
 <>
 <UploadCloud size={32} className="text-gray-500 mb-1" />
 <strong className="text-sm text-white">Kéo thả file CSV vào đây</strong>
 <span className="text-xs text-gray-500">hoặc click để chọn file</span>
 </>
 )}
 <input ref={fileRef} type="file" accept=".csv" className="hidden" onChange={e => setFile(e.target.files?.[0] || null)} />
 </div>

 {/* Progress */}
 {progress && (
 <div className="flex flex-col gap-2 mt-2">
 <div className="h-2 bg-gray-800 rounded-full overflow-hidden">
 <div className="h-full bg-blue-500 rounded-full transition-all duration-300" style={{ width: `${progress.progress || 0}%` }} />
 </div>
 <div className="flex gap-4 text-xs font-medium text-gray-400">
 <span className="text-emerald-400">✅ {progress.imported_count || 0} imported</span>
 <span className="text-amber-400">⏭ {progress.skipped_count || 0} skipped</span>
 {progress.error_count > 0 && <span className="text-red-400">❌ {progress.error_count} errors</span>}
 </div>
 </div>
 )}

 <div className="flex justify-end gap-3 pt-5 mt-2 border-t border-gray-800">
 <button onClick={onClose} className="px-4 py-2 text-sm font-medium text-gray-400 hover:text-white transition-colors">Hủy</button>
 <button onClick={handleUpload} disabled={!file || !!jobId} className="px-4 py-2 text-sm font-bold bg-blue-500 text-white rounded-lg hover:bg-blue-400 disabled:opacity-50 disabled:cursor-not-allowed transition-colors">
 {jobId ? "Đang import..." : "📥 Bắt đầu Import"}
 </button>
 </div>
 </div>
 ) : (
 // Done state
 <div className="p-10 flex flex-col items-center justify-center gap-5 text-center">
 <div className="w-16 h-16 bg-emerald-500/10 text-emerald-400 rounded-full flex items-center justify-center">
 <CheckCircle size={32} />
 </div>
 <h3 className="text-xl font-bold text-white">Import hoàn tất!</h3>
 <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 w-full mt-2">
 <div className="bg-gray-800/30 p-3 rounded-lg border border-gray-800">
 <strong className="block text-xl text-emerald-400 mb-1">{progress?.imported_count || 0}</strong>
 <span className="text-[10px] text-gray-500 uppercase tracking-wider">Imported</span>
 </div>
 <div className="bg-gray-800/30 p-3 rounded-lg border border-gray-800">
 <strong className="block text-xl text-amber-400 mb-1">{progress?.skipped_count || 0}</strong>
 <span className="text-[10px] text-gray-500 uppercase tracking-wider">Đã tồn tại</span>
 </div>
 <div className="bg-gray-800/30 p-3 rounded-lg border border-gray-800">
 <strong className={`block text-xl mb-1 ${progress?.error_count > 0 ? "text-red-400" : "text-gray-400"}`}>{progress?.error_count || 0}</strong>
 <span className="text-[10px] text-gray-500 uppercase tracking-wider">Lỗi</span>
 </div>
 </div>
 <button onClick={handleDone} className="mt-4 px-6 py-2.5 font-bold bg-emerald-500 text-white rounded-xl hover:bg-emerald-400 transition-colors shadow-lg shadow-emerald-500/20">
 Xem Backlinks
 </button>
 </div>
 )}
 </div>
 </div>
 );
}
