"use client";

import React from "react";
import { Sparkles, Edit3, Check, X, Target, Lightbulb } from "lucide-react";

export interface AIAnalysisResponse {
 success: boolean;
 analysis: {
 intent: string;
 audience: string;
 evaluation: string;
 strengths: string[];
 gaps: string[];
 recommended_sections: string[];
 keyword_opportunities: string[];
 };
 auto_fix: {
 suggested_h1: string;
 suggested_title: string;
 expected_impact: string;
 };
}

interface AIAnalysisTabProps {
 analysisData?: AIAnalysisResponse["analysis"];
}

/* ══════════════════════════════════════════════════════════════════════
 GenSeo AI — AI Analysis Tab Component
 ══════════════════════════════════════════════════════════════════════ */

export default function AIAnalysisTab({ analysisData }: AIAnalysisTabProps) {
 // Giả lập dữ liệu trả về từ Prompt nếu không có data truyền vào
 const data: AIAnalysisResponse["analysis"] = analysisData || {
 intent: "Informational",
 audience: "Chuyên gia nhân sự, chủ doanh nghiệp, cấp quản lý...",
 evaluation:
 "Dù văn phong lôi cuốn và có chiều sâu, nhưng khối lượng nội dung quá đồ sộ (gần 10.000 từ) đòi hỏi phải có cấu trúc heading cực kỳ chặt chẽ, bullet points và hình ảnh minh họa đan xen để giảm tải thị giác.",
 strengths: [
 "Sử dụng nghệ thuật kể chuyện (storytelling) qua nhân vật thực tế giúp bài viết có sức hút.",
 "Khai thác chi tiết các đặc trưng văn hóa độc quyền của Starbucks.",
 "Góc nhìn nhân văn, mới lạ về quản trị nhân sự.",
 ],
 gaps: [
 "Số lượng từ quá lớn (9493 từ) dễ gây loãng thông tin và mệt mỏi.",
 "Thiếu các bài học thực tiễn (actionable takeaways) để doanh nghiệp áp dụng.",
 "Đoạn mở đầu còn dính nhiều text rác từ menu/header của website.",
 ],
 recommended_sections: [
 "Bài học rút ra: Cách áp dụng triết lý Starbucks vào doanh nghiệp",
 "3 nguyên tắc cốt lõi trong quy trình đào tạo của Starbucks",
 "Tóm tắt: Những cột mốc thay đổi tư duy quản trị nhân sự",
 ],
 keyword_opportunities: [
 "văn hóa doanh nghiệp starbucks",
 "cách quản lý nhân sự của starbucks",
 "nghệ thuật quản trị của starbucks",
 ],
 };

 return (
 <div className="bg-[#111315] p-6 text-gray-300 font-sans animate-fade-in">
 {/* ─── Phân loại Intent ────────────────────────────────────────── */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5 mb-6 flex items-start gap-4 hover:border-gray-700 transition">
 <div className="bg-emerald-500/20 text-emerald-400 font-bold h-12 w-12 flex items-center justify-center rounded-xl shrink-0 border border-emerald-500/30">
 <Target size={24} />
 </div>
 <div>
 <h3 className="text-white font-semibold text-lg flex items-center gap-2">
 Ý định: <span className="text-emerald-400">{data.intent}</span>
 </h3>
 <p className="text-sm text-gray-400 mt-1">
 <span className="font-medium text-gray-300">Đối tượng:</span> {data.audience}
 </p>
 </div>
 </div>

 {/* ─── Đánh giá tổng quan ──────────────────────────────────────── */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5 mb-6 text-sm leading-relaxed relative overflow-hidden group hover:border-gray-700 transition">
 <div className="absolute top-0 left-0 w-1 h-full bg-gradient-to-b from-emerald-500 to-blue-500" />
 <div className="flex gap-3">
 <Sparkles className="text-emerald-400 shrink-0 mt-0.5" size={18} />
 <div>
 <span className="text-white font-bold block mb-1">Nhận xét từ AI:</span>
 <span className="text-gray-300">{data.evaluation}</span>
 </div>
 </div>
 </div>

 {/* ─── Điểm mạnh & Khoảng trống (Grid Layout) ──────────────────── */}
 <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
 {/* Điểm mạnh */}
 <div className="bg-[#151719] rounded-xl p-5 border border-gray-800/60">
 <h4 className="text-emerald-400 font-semibold mb-4 flex items-center gap-2">
 <Check size={18} />
 Điểm mạnh ({data.strengths.length})
 </h4>
 <ul className="space-y-3">
 {data.strengths.map((item: string, i: number) => (
 <li key={i} className="flex gap-3 text-sm text-gray-300 items-start">
 <span className="text-emerald-500 font-bold mt-0.5">+</span>
 <span>{item}</span>
 </li>
 ))}
 </ul>
 </div>

 {/* Khoảng trống */}
 <div className="bg-[#151719] rounded-xl p-5 border border-gray-800/60">
 <h4 className="text-orange-400 font-semibold mb-4 flex items-center gap-2">
 <X size={18} />
 Khoảng trống ({data.gaps.length})
 </h4>
 <ul className="space-y-3">
 {data.gaps.map((item: string, i: number) => (
 <li key={i} className="flex gap-3 text-sm text-gray-400 items-start">
 <span className="text-orange-500 font-bold mt-0.5">-</span>
 <span>{item}</span>
 </li>
 ))}
 </ul>
 </div>
 </div>

 {/* ─── Đề xuất & Từ khóa (Grid Layout) ─────────────────────────── */}
 <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
 {/* Sections bổ sung */}
 <div className="bg-[#1A1D21] rounded-xl p-5 border border-gray-800 hover:border-gray-700 transition">
 <h4 className="text-emerald-400 font-semibold mb-4 flex items-center gap-2">
 <Edit3 size={18} />
 Section nên được bổ sung
 </h4>
 <div className="flex flex-col gap-3">
 {data.recommended_sections.map((item: string, i: number) => (
 <div
 key={i}
 className="text-sm text-emerald-400/90 border-b border-gray-800/50 pb-3 last:border-0 last:pb-0 
 cursor-pointer hover:text-emerald-300 transition-colors"
 >
 {item}
 </div>
 ))}
 </div>
 </div>

 {/* Cợ hội Keyword */}
 <div className="bg-[#1A1D21] rounded-xl p-5 border border-gray-800 hover:border-gray-700 transition">
 <h4 className="text-white font-semibold mb-4 flex items-center gap-2">
 <Lightbulb size={18} className="text-yellow-400" />
 Cơ hội Keyword
 </h4>
 <div className="flex flex-wrap gap-2.5">
 {data.keyword_opportunities.map((kw: string, i: number) => (
 <span
 key={i}
 className="border border-gray-700 bg-gray-800/30 rounded-lg px-3.5 py-1.5 text-xs text-gray-300 
 hover:border-emerald-500/50 hover:text-emerald-400 cursor-pointer transition flex items-center gap-1.5"
 >
 <SearchIcon className="w-3 h-3 opacity-50" />
 {kw}
 </span>
 ))}
 </div>
 </div>
 </div>

 {/* ─── Nút Action ──────────────────────────────────────────────── */}
 <div className="mt-8 flex justify-center pb-2">
 <button
 className="bg-emerald-500 hover:bg-emerald-400 text-gray-900 font-bold py-3 px-8 rounded-xl 
 transition-all duration-300 flex items-center gap-2 shadow-[0_0_20px_rgba(16,185,129,0.3)]
 hover:shadow-[0_0_25px_rgba(16,185,129,0.5)] active:scale-95"
 >
 <Sparkles size={18} />
 Viết lại bài viết bằng AI
 </button>
 </div>
 </div>
 );
}

function SearchIcon(props: React.SVGProps<SVGSVGElement>) {
 return (
 <svg
 fill="none"
 stroke="currentColor"
 strokeLinecap="round"
 strokeLinejoin="round"
 strokeWidth="2"
 viewBox="0 0 24 24"
 {...props}
 >
 <circle cx="11" cy="11" r="8" />
 <path d="M21 21l-4.3-4.3" />
 </svg>
 );
}
