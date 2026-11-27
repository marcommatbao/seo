"use client";

import React, { useState } from "react";
import { X, Sparkles, CheckCircle, AlertCircle, Loader2, ArrowRight } from "lucide-react";

/* ══════════════════════════════════════════════════════════════════════
 Types
 ══════════════════════════════════════════════════════════════════════ */

interface AutoFixModalProps {
 isOpen: boolean;
 onClose: () => void;
 pageId: string;
 fieldToFix: "suggested_title" | "suggested_h1";
 currentContent: string;
 aiSuggestedContent: string;
 currentScore: number;
 onFixApplied?: (newScore: number) => void;
}

interface ApplyResult {
 success: boolean;
 old_seo_score: number;
 new_seo_score: number;
 score_delta: number;
 new_value: string;
 error?: string;
}

/* ══════════════════════════════════════════════════════════════════════
 AutoFixModal Component
 ══════════════════════════════════════════════════════════════════════ */

export default function AutoFixModal({
 isOpen,
 onClose,
 pageId,
 fieldToFix,
 currentContent,
 aiSuggestedContent,
 currentScore,
 onFixApplied,
}: AutoFixModalProps) {
 const [status, setStatus] = useState<"idle" | "loading" | "success" | "error">("idle");
 const [result, setResult] = useState<ApplyResult | null>(null);

 if (!isOpen) return null;

 const fieldLabel =
 fieldToFix === "suggested_title" ? "Thẻ Title" : "Thẻ H1";

 // ── Gọi API ──────────────────────────────────────────────────────
 const handleApply = async () => {
 setStatus("loading");
 setResult(null);

 try {
 const res = await fetch("/api/autofix/apply", {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ page_id: pageId, field_to_fix: fieldToFix }),
 });

 const data: ApplyResult = await res.json();

 if (!res.ok || !data.success) {
 setResult({ ...data, success: false });
 setStatus("error");
 return;
 }

 setResult(data);
 setStatus("success");
 onFixApplied?.(data.new_seo_score);
 } catch (err) {
 setResult({
 success: false,
 old_seo_score: currentScore,
 new_seo_score: currentScore,
 score_delta: 0,
 new_value: aiSuggestedContent,
 error: "Lỗi kết nối server. Vui lòng thử lại.",
 });
 setStatus("error");
 }
 };

 const handleClose = () => {
 setStatus("idle");
 setResult(null);
 onClose();
 };

 return (
 /* ─── Overlay ──────────────────────────────────────────────────── */
 <div
 className="fixed inset-0 z-50 flex items-center justify-center p-4 animate-fade-in"
 style={{ background: "rgba(0,0,0,0.75)", backdropFilter: "blur(6px)" }}
 onClick={(e) => e.target === e.currentTarget && handleClose()}
 >
 {/* ─── Modal Card ─────────────────────────────────────────────── */}
 <div
 className="relative w-full max-w-3xl rounded-2xl shadow-2xl overflow-hidden"
 style={{ background: "#1A1D21", border: "1px solid #2a2d31" }}
 >
 {/* Header */}
 <div
 className="flex items-center justify-between px-6 py-4"
 style={{ borderBottom: "1px solid #2a2d31" }}
 >
 <div className="flex items-center gap-3">
 <div className="w-9 h-9 rounded-xl bg-emerald-500/20 border border-emerald-500/30 flex items-center justify-center">
 <Sparkles className="text-emerald-400" size={18} />
 </div>
 <div>
 <h2 className="text-white font-semibold text-base">
 Auto-Fix: {fieldLabel}
 </h2>
 <p className="text-xs text-gray-500">So sánh trước và sau khi áp dụng AI</p>
 </div>
 </div>
 <button
 onClick={handleClose}
 className="w-8 h-8 rounded-lg flex items-center justify-center text-gray-500 hover:text-white hover:bg-gray-700 transition"
 >
 <X size={18} />
 </button>
 </div>

 {/* Body */}
 <div className="p-6 space-y-6">
 {/* ── Side-by-side comparison ─────────────────────────── */}
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
 {/* Trước — màu đỏ */}
 <div>
 <div className="flex items-center gap-2 mb-2">
 <span className="w-2 h-2 rounded-full bg-red-500" />
 <span className="text-xs font-semibold uppercase tracking-wider text-red-400">
 Hiện tại (Before)
 </span>
 </div>
 <div
 className="rounded-xl p-4 text-sm leading-relaxed relative"
 style={{
 background: "rgba(239, 68, 68, 0.05)",
 border: "1px solid rgba(239, 68, 68, 0.2)",
 }}
 >
 <span className="line-through text-red-400/80 decoration-red-500/60">
 {currentContent}
 </span>
 <span
 className="absolute top-2 right-2 text-[10px] px-2 py-0.5 rounded-full font-medium"
 style={{ background: "rgba(239,68,68,0.15)", color: "#f87171" }}
 >
 {currentContent.length} ký tự
 </span>
 </div>
 </div>

 {/* Sau — màu xanh */}
 <div>
 <div className="flex items-center gap-2 mb-2">
 <span className="w-2 h-2 rounded-full bg-emerald-500" />
 <span className="text-xs font-semibold uppercase tracking-wider text-emerald-400">
 Đề xuất AI (After)
 </span>
 </div>
 <div
 className="rounded-xl p-4 text-sm leading-relaxed relative"
 style={{
 background: "rgba(16, 185, 129, 0.05)",
 border: "1px solid rgba(16, 185, 129, 0.2)",
 }}
 >
 <span className="text-emerald-300 font-medium">{aiSuggestedContent}</span>
 <span
 className="absolute top-2 right-2 text-[10px] px-2 py-0.5 rounded-full font-medium"
 style={{
 background: "rgba(16,185,129,0.15)",
 color: "#34d399",
 }}
 >
 {aiSuggestedContent.length} ký tự
 </span>
 </div>
 </div>
 </div>

 {/* ── Score before (only when idle) ───────────────────── */}
 {status === "idle" && (
 <div
 className="flex items-center gap-3 p-4 rounded-xl text-sm"
 style={{ background: "#111315", border: "1px solid #2a2d31" }}
 >
 <div className="text-center px-4">
 <p className="text-xs text-gray-500 mb-1">Điểm SEO hiện tại</p>
 <p className="text-xl md:text-2xl font-bold text-white">{currentScore}</p>
 </div>
 <ArrowRight className="text-gray-600 shrink-0" size={20} />
 <div className="flex-1 text-gray-400">
 Áp dụng đề xuất AI sẽ cập nhật <strong className="text-white">{fieldLabel}</strong> và
 tính lại điểm SEO tự động.
 </div>
 </div>
 )}

 {/* ── Loading ─────────────────────────────────────────── */}
 {status === "loading" && (
 <div className="flex flex-col items-center gap-3 py-4">
 <Loader2 className="text-emerald-400 animate-spin" size={32} />
 <p className="text-sm text-gray-400">Đang áp dụng và tính lại SEO Score...</p>
 </div>
 )}

 {/* ── Success toast ───────────────────────────────────── */}
 {status === "success" && result && (
 <div
 className="flex items-center gap-4 p-4 rounded-xl animate-fade-in"
 style={{
 background: "rgba(16,185,129,0.07)",
 border: "1px solid rgba(16,185,129,0.25)",
 }}
 >
 <CheckCircle className="text-emerald-400 shrink-0" size={28} />
 <div className="flex-1">
 <p className="text-white font-semibold">Áp dụng thành công! 🎉</p>
 <p className="text-sm text-gray-400 mt-0.5">
 Điểm SEO đã tăng từ{" "}
 <span className="text-red-400 font-bold">{result.old_seo_score}</span>
 {" → "}
 <span className="text-emerald-400 font-bold">{result.new_seo_score}</span>
 {result.score_delta > 0 && (
 <span className="text-emerald-500 ml-2 text-xs font-bold">
 (+{result.score_delta} điểm)
 </span>
 )}
 </p>
 </div>
 {/* Delta badge */}
 <div
 className="text-xl font-extrabold px-3 py-1 rounded-xl"
 style={{
 background: "rgba(16,185,129,0.15)",
 color: "#34d399",
 }}
 >
 +{result.score_delta}
 </div>
 </div>
 )}

 {/* ── Error toast ─────────────────────────────────────── */}
 {status === "error" && result && (
 <div
 className="flex items-center gap-4 p-4 rounded-xl animate-fade-in"
 style={{
 background: "rgba(239,68,68,0.07)",
 border: "1px solid rgba(239,68,68,0.2)",
 }}
 >
 <AlertCircle className="text-red-400 shrink-0" size={24} />
 <div>
 <p className="text-white font-semibold">Áp dụng thất bại</p>
 <p className="text-sm text-red-400/80 mt-0.5">{result.error}</p>
 </div>
 </div>
 )}
 </div>

 {/* Footer Actions */}
 <div
 className="flex justify-end gap-3 px-6 py-4"
 style={{ borderTop: "1px solid #2a2d31" }}
 >
 <button
 onClick={handleClose}
 className="px-4 py-2 rounded-lg text-sm text-gray-400 hover:text-white hover:bg-gray-700 transition"
 >
 {status === "success" ? "Đóng" : "Huỷ"}
 </button>

 {status !== "success" && (
 <button
 onClick={handleApply}
 disabled={status === "loading"}
 className="flex items-center gap-2 px-6 py-2.5 rounded-xl text-sm font-bold transition-all duration-200
 bg-emerald-500 hover:bg-emerald-400 text-gray-900
 disabled:opacity-50 disabled:cursor-not-allowed
 shadow-[0_0_15px_rgba(16,185,129,0.25)]
 hover:shadow-[0_0_20px_rgba(16,185,129,0.4)]
 active:scale-95"
 >
 {status === "loading" ? (
 <>
 <Loader2 className="animate-spin" size={16} />
 Đang xử lý...
 </>
 ) : status === "error" ? (
 <>
 <Sparkles size={16} />
 Thử lại
 </>
 ) : (
 <>
 <Sparkles size={16} />
 Áp dụng
 </>
 )}
 </button>
 )}
 </div>
 </div>
 </div>
 );
}
