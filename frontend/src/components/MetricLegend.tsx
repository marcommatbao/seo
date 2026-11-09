"use client";

import React, { useState } from "react";
import { HelpCircle, ChevronDown, ChevronUp } from "lucide-react";
import { GLOSSARY } from "@/lib/metric-glossary";

/**
 * Khối "… nghĩa là gì?" mở/gập được, dùng chung cho mọi trang.
 *
 * Mặc định ĐÓNG và chỉ cao một dòng, nên không đẩy bố cục sẵn có xuống.
 * Chỉ khi người dùng chủ động bấm mới bung ra.
 *
 * Nội dung lấy từ @/lib/metric-glossary — trang gọi chỉ liệt kê khoá, không
 * tự viết lời giải thích, để cùng một thuật ngữ ở mọi trang nói giống nhau.
 */

/** In đậm đoạn nằm giữa **hai sao**, giữ nguyên phần còn lại. */
function emphasize(text: string): React.ReactNode[] {
 return text.split("**").map((part, i) =>
  i % 2 === 1
   ? <strong key={i} className="text-gray-300 font-semibold">{part}</strong>
   : <React.Fragment key={i}>{part}</React.Fragment>
 );
}

export function MetricLegend({
 keys,
 label = "Các cột dưới đây nghĩa là gì?",
}: {
 keys: string[];
 label?: string;
}) {
 const [open, setOpen] = useState(false);
 const rows = keys.map(k => GLOSSARY[k]).filter(Boolean);
 if (!rows.length) return null;

 return (
  <div className="border-b border-gray-800">
   <button
    onClick={() => setOpen(!open)}
    className="w-full px-4 py-2 flex items-center gap-1.5 text-[11px] text-gray-500 hover:text-gray-300 transition-colors"
   >
    <HelpCircle size={13} className="text-indigo-400 shrink-0" />
    <span>{label}</span>
    {open ? <ChevronUp size={13} className="ml-auto" /> : <ChevronDown size={13} className="ml-auto" />}
   </button>
   {open && (
    <dl className="px-4 pb-3 space-y-2.5 text-[11px] leading-relaxed">
     {rows.map((e, i) => (
      <div key={`${e.term}-${i}`} className="flex flex-col sm:flex-row sm:gap-3">
       <dt className="text-gray-300 font-semibold sm:w-[132px] sm:shrink-0">{e.term}</dt>
       <dd className="text-gray-500 sm:flex-1 min-w-0">
        <p>{emphasize(e.desc)}</p>
        {e.formula && (
         <p className="mt-1 text-gray-600">
          <span className="text-gray-500">Cách tính: </span>{emphasize(e.formula)}
         </p>
        )}
        {e.source && (
         <p className="mt-1 text-gray-600">
          <span className="text-gray-500">Nguồn số liệu: </span>{e.source}
         </p>
        )}
       </dd>
      </div>
     ))}
    </dl>
   )}
  </div>
 );
}
