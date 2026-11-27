"use client";
import React from "react";

interface KpiBarProps {
 kpis: {
 total: number;
 published: number;
 inProgress: number;
 overdue: number;
 progressPct: number;
 };
 loading: boolean;
}

const CARDS = [
 { key: "total", label: "Tổng items", icon: "📝", colorClass: "border-blue-500/50 hover:border-blue-500", textClass: "text-blue-400" },
 { key: "published", label: "Đã publish", icon: "✅", colorClass: "border-emerald-500/50 hover:border-emerald-500", textClass: "text-emerald-400" },
 { key: "inProgress", label: "Đang viết", icon: "✍️", colorClass: "border-amber-500/50 hover:border-amber-500", textClass: "text-amber-400" },
 { key: "overdue", label: "Overdue", icon: "⚠️", colorClass: "border-red-500/50 hover:border-red-500", textClass: "text-red-400" },
 { key: "progressPct", label: "Tiến độ (%)", icon: "📈", colorClass: "border-teal-500/50 hover:border-teal-500", textClass: "text-teal-400" },
];

export default function KpiBar({
 kpis, loading
}: KpiBarProps) {
 return (
 <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-4 mb-6">
 {CARDS.map(card => (
 <div
 key={card.key}
 className={`flex items-center gap-3 p-4 bg-[#1A1D21] border border-gray-800 rounded-xl transition-all duration-200 hover:-translate-y-0.5 shadow-sm hover:shadow-lg ${card.colorClass} border-l-[3px]`}
 >
 <span className="text-2xl shrink-0">
 {card.icon}
 </span>
 <div className="flex flex-col gap-0.5">
 <span className={`text-xl font-bold leading-none ${card.textClass}`}>
 {loading
 ? "—"
 : card.key === "progressPct"
 ? `${kpis[card.key as keyof typeof kpis]}%`
 : kpis[card.key as keyof typeof kpis]
 }
 </span>
 <span className="text-xs text-gray-500 whitespace-nowrap">
 {card.label}
 </span>
 </div>
 </div>
 ))}
 </div>
 );
}
