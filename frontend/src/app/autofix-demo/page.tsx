"use client";

import React, { useState } from "react";
import AutoFixModal from "@/components/AutoFixModal";

export default function AutoFixDemoPage() {
 const [isModalOpen, setIsModalOpen] = useState(false);
 const [currentScore, setCurrentScore] = useState(22);

 return (
 <div className="min-h-screen bg-[#111315] flex items-center justify-center p-8">
 <div
 className="bg-[#1A1D21] p-8 rounded-2xl border border-gray-800 text-center max-w-sm w-full"
 >
 <div className="text-4xl font-extrabold text-white mb-1">{currentScore}</div>
 <p className="text-sm text-gray-500 mb-6">Điểm SEO hiện tại</p>

 <button
 onClick={() => setIsModalOpen(true)}
 className="w-full bg-emerald-500 hover:bg-emerald-400 text-gray-900 font-bold py-3 rounded-xl
 flex items-center justify-center gap-2 transition shadow-[0_0_20px_rgba(16,185,129,0.25)]"
 >
 ✨ Xem Auto-Fix Demo
 </button>
 </div>

 <AutoFixModal
 isOpen={isModalOpen}
 onClose={() => setIsModalOpen(false)}
 pageId="demo-page-uuid-1234"
 fieldToFix="suggested_title"
 currentContent="Cách quản lý nhân sự - Starbucks"
 aiSuggestedContent="Bí quyết quản trị nhân sự Starbucks: 5 nguyên tắc vàng"
 currentScore={currentScore}
 onFixApplied={(newScore) => {
 setCurrentScore(newScore);
 setIsModalOpen(false);
 }}
 />
 </div>
 );
}
